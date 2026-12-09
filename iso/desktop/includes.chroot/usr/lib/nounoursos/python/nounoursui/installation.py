"""Moteur de l'installateur NounoursOS (sans Qt, lancé en root depuis la session d'essai).

Trois façons d'installer :
  effacer            tout le disque pour NounoursOS (GPT : EFI + Btrfs, ou BIOS boot + Btrfs) ;
  cote               à côté de Windows : la partition de Windows est réduite (ntfsresize), rien n'est supprimé ;
  remplacer-windows  Windows est remplacé SANS perdre ses fichiers :
                       1. Windows est réduit au minimum, un Btrfs temporaire occupe la place libérée ;
                       2. les fichiers et réglages des comptes Windows y sont copiés ;
                       3. Windows (et sa partition de récupération) est supprimé, sa place est ajoutée au Btrfs
                          (btrfs device add), puis la partition temporaire en est retirée (btrfs device remove
                          déplace les données) et rattachée : il ne reste qu'une partition, fichiers compris ;
                       4. le système est installé dessus.
Le système est copié depuis l'image de la session d'essai (unsquashfs), puis configuré dans un chroot.
GRUB s'installe sans Internet (paquets grub-efi-amd64 / grub-pc fournis avec l'ISO) et l'entrée de
démarrage du PC s'appelle « NounoursOS ».

Progression : une fonction rappel(etape, pourcent, detail). Toute erreur lève Erreur (message lisible).
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time

SOURCE = os.environ.get("NOUNOURSOS_INSTALL_SOURCE", "/run/live/medium/live/filesystem.squashfs")
CIBLE = os.environ.get("NOUNOURSOS_INSTALL_CIBLE", "/tmp/nounoursos-cible")
TRAVAIL = os.environ.get("NOUNOURSOS_INSTALL_TRAVAIL", "/tmp/nounoursos-installation")
JOURNAL = os.environ.get("NOUNOURSOS_INSTALL_JOURNAL", "/var/log/nounoursos-installation.log")
# Essais (image disque) : jamais toucher à la NVRAM de la machine qui fait l'essai
ESSAI = os.environ.get("NOUNOURSOS_INSTALL_TEST") == "1"
DISQUES_ESSAI = [d for d in os.environ.get("NOUNOURSOS_INSTALL_DISQUES", "").split(",") if d]

Gio = 1024 ** 3
Mio = 1024 ** 2
TAILLE_SYSTEME_MIN = 20 * Gio       # NounoursOS installé + un peu de place
MARGE_WINDOWS_COTE = 8 * Gio        # Windows doit garder de la place pour vivre (mises à jour)
MARGE_WINDOWS_REMPLACER = 1 * Gio   # Windows n'a plus qu'à être lu une dernière fois
ALIGN = 2048                        # secteurs de 512 o = 1 Mio

GUID = {"linux": "0FC63DAF-8483-4772-8E79-3D69D8477DE4", "efi": "C12A7328-F81F-11D2-BA4B-00A0C93EC93B",
        "bios": "21686148-6449-6E6F-744E-656564454649", "msr": "E3C9E316-0B5C-4DB8-817D-F92DF00215AE",
        "winre": "DE94BBA4-06D1-4D40-A16A-BFD50179D6AC", "basic": "EBD0A0A2-B9E5-4433-87C0-68B6B72699C7"}
GROUPES = ["users", "cdrom", "floppy", "sudo", "audio", "dip", "video", "plugdev", "netdev", "lpadmin", "scanner",
           "bluetooth", "docker", "kvm", "render"]
PAQUETS_LIVE = ["live-boot", "live-boot-doc", "live-boot-initramfs-tools", "live-config", "live-config-doc",
                "live-config-systemd", "live-tools", "live-task-localisation", "live-task-recommended",
                "calamares", "calamares-settings-debian"]
# Fichiers de l'installateur : retirés du système installé (l'entrée « Installer NounoursOS » disparaît)
FICHIERS_INSTALLATEUR = [
    "usr/bin/nounoursos-installer", "usr/share/applications/nounoursos-installer.desktop",
    "usr/libexec/nounoursos/nounoursos-installateur-moteur", "usr/libexec/nounoursos/nounoursos-installateur-windows",
    "usr/lib/nounoursos/python/nounoursui/installateur.py", "usr/share/nounoursos/installateur",
]


class Erreur(Exception):
    pass


# =====================================================================================
# Outils
# =====================================================================================

def journal(texte):
    try:
        os.makedirs(os.path.dirname(JOURNAL), exist_ok=True)
        with open(JOURNAL, "a", encoding="utf-8") as f:
            f.write(time.strftime("%H:%M:%S ") + texte.rstrip() + "\n")
    except OSError:
        pass


def run(cmd, entree=None, verifier=True, chroot=False, delai=None, env=None):
    if chroot:
        cmd = ["chroot", CIBLE] + cmd
    e = dict(os.environ, LC_ALL="C.UTF-8", DEBIAN_FRONTEND="noninteractive")
    e.update(env or {})
    journal("$ " + " ".join(cmd))
    try:
        r = subprocess.run(cmd, input=entree, capture_output=True, text=True, timeout=delai, env=e)
    except subprocess.TimeoutExpired:
        raise Erreur(f"« {cmd[0] if not chroot else cmd[2]} » ne répond plus.")
    except FileNotFoundError:
        if not verifier:
            journal(f"(outil absent : {cmd[0]})")
            return subprocess.CompletedProcess(cmd, 127, "", "")
        raise Erreur(f"Outil absent de la session d'essai : {cmd[0]}")
    if r.stdout.strip():
        journal(r.stdout[-4000:])
    if r.stderr.strip():
        journal(r.stderr[-4000:])
    if verifier and r.returncode != 0:
        lignes = [l.strip() for l in (r.stderr + "\n" + r.stdout).splitlines()
                  if l.strip() and "dmesg(1)" not in l and not l.strip().startswith("Run ")]
        lignes = [l for l in lignes if re.search(r"error|erreur|failed|cannot|impossible", l, re.I)] or lignes
        raise Erreur(f"Échec de « {' '.join(cmd[2:4] if chroot else cmd[:2])} » : "
                     f"{lignes[0] if lignes else 'code ' + str(r.returncode)}")
    return r


def noeud(disque, numero):
    return f"{disque}{'p' if disque[-1].isdigit() else ''}{numero}"


def attendre_noeud(chemin, delai=15):
    fin = time.time() + delai
    while time.time() < fin:
        if os.path.exists(chemin):
            return True
        run(["udevadm", "settle", "--timeout=3"], verifier=False)
        time.sleep(0.3)
    raise Erreur(f"La partition {chemin} n'apparaît pas.")


def table(disque):
    """sfdisk --json : {label, unit, firstlba, lastlba, sectorsize, partitions: [{node, start, size, type, uuid}]}."""
    r = run(["sfdisk", "--json", disque], verifier=False)
    if r.returncode != 0 or not r.stdout.strip():
        return {"label": None, "partitions": [], "sectorsize": 512}
    t = json.loads(r.stdout)["partitiontable"]
    t.setdefault("sectorsize", 512)
    for p in t.get("partitions", []):
        p["numero"] = int(re.search(r"(\d+)$", p["node"]).group(1))
        p["type"] = str(p.get("type", "")).upper()
    return t


def taille_disque_secteurs(disque):
    return int(run(["blockdev", "--getsz", disque]).stdout.strip())


def aligner_haut(s):
    return (s + ALIGN - 1) // ALIGN * ALIGN


def aligner_bas(s):
    return s // ALIGN * ALIGN


def est_live_systeme():
    return os.path.isdir("/run/live/medium") or ESSAI


def uefi():
    if os.environ.get("NOUNOURSOS_INSTALL_UEFI") in ("0", "1"):
        return os.environ["NOUNOURSOS_INSTALL_UEFI"] == "1"
    return os.path.isdir("/sys/firmware/efi")


# =====================================================================================
# Analyse des disques
# =====================================================================================

def _disque_du_live():
    """Disque qui porte la session d'essai (clé USB) : jamais proposé."""
    try:
        src = run(["findmnt", "-nvo", "SOURCE", "/run/live/medium"], verifier=False).stdout.strip()
        if src.startswith("/dev/"):
            r = run(["lsblk", "-nslo", "NAME,TYPE", src], verifier=False).stdout.split("\n")
            for l in r:
                c = l.split()
                if len(c) == 2 and c[1] == "disk":
                    return "/dev/" + c[0]
    except Erreur:
        pass
    return None


def _taille_min_ntfs(part):
    """(taille minimale en octets, état) d'un NTFS : ok, hiberne (démarrage rapide), sale ou illisible."""
    r = run(["ntfsresize", "--info", "--force", "--no-progress-bar", part], verifier=False, delai=180)
    texte = (r.stdout + r.stderr).lower()
    if "hibernat" in texte or "fast restart" in texte:
        return None, "hiberne"
    m = re.search(r"you might resize at (\d+) bytes", texte)
    if m:
        return int(m.group(1)), "ok"
    if "unclean" in texte or "chkdsk" in texte or "inconsistent" in texte:
        return None, "sale"
    return None, "illisible"


def _monter_ro(part, ou):
    os.makedirs(ou, exist_ok=True)
    for essai in (["mount", "-t", "ntfs3", "-o", "ro", part, ou], ["mount", "-t", "ntfs-3g", "-o", "ro", part, ou],
                  ["mount", "-o", "ro", part, ou]):
        if run(essai, verifier=False).returncode == 0:
            return True
    return False


def _demonter(ou):
    run(["umount", ou], verifier=False)


NOMS_XDG = {
    "fr": {"DESKTOP": "Bureau", "DOWNLOAD": "Téléchargements", "TEMPLATES": "Modèles", "PUBLICSHARE": "Public",
           "DOCUMENTS": "Documents", "MUSIC": "Musique", "PICTURES": "Images", "VIDEOS": "Vidéos"},
    "en": {"DESKTOP": "Desktop", "DOWNLOAD": "Downloads", "TEMPLATES": "Templates", "PUBLICSHARE": "Public",
           "DOCUMENTS": "Documents", "MUSIC": "Music", "PICTURES": "Pictures", "VIDEOS": "Videos"},
}


def user_dirs(langue):
    noms = NOMS_XDG["fr" if langue.startswith("fr") else "en"]
    return "".join(f'XDG_{k}_DIR="$HOME/{v}"\n' for k, v in noms.items())


def _importer_recuperation(langue="fr_FR.UTF-8"):
    # Dossier personnel vide, avec les noms de dossiers de la langue choisie : ceux du futur compte
    maison = os.path.join(TRAVAIL, "maison")
    os.makedirs(os.path.join(maison, ".config"), exist_ok=True)
    with open(os.path.join(maison, ".config/user-dirs.dirs"), "w", encoding="utf-8") as f:
        f.write(user_dirs(langue))
    os.environ["HOME"] = maison
    sys.path.insert(0, os.environ.get("NOUNOURSOS_PY", "/usr/lib/nounoursos/python"))
    from nounoursui import recuperation as R
    return R


def analyser_windows(part, detail=True):
    """Ce qu'il y a dans une partition Windows : comptes, applications, taille des fichiers, taille minimale."""
    res = {"partition": part["chemin"], "uuid": part.get("uuid", ""), "systeme": "Windows", "comptes": [],
           "applis": [], "fichiers": 0, "elements": 0, "taille_min": None, "etat": "ok"}
    if part.get("fs") == "BitLocker":
        res["etat"] = "bitlocker"
        return res
    ou = os.path.join(TRAVAIL, "analyse-" + os.path.basename(part["chemin"]))
    if not _monter_ro(part["chemin"], ou):
        res["etat"] = "illisible"
        return res
    try:
        if not os.path.isdir(os.path.join(ou, "Windows")):
            return None
        if detail:
            R = _importer_recuperation()
            profils = [x for x in R.analyser(ou) if x["type"] == "windows"]
            vus = set()
            for prof in profils:
                res["systeme"] = prof["systeme"]
                res["comptes"].append(prof["compte"])
                for f in R.fichiers(prof) + R.reglages(prof):
                    res["fichiers"] += f.get("taille") or 0
                    res["elements"] += 1
                for a in R.applis_windows(prof):
                    if a["nom"].lower() not in vus:
                        vus.add(a["nom"].lower())
                        res["applis"].append(a)
    finally:
        _demonter(ou)
    res["taille_min"], res["etat"] = _taille_min_ntfs(part["chemin"])
    return res


def _blkid(part):
    r = run(["blkid", "-p", "-o", "export", part], verifier=False)
    return dict(l.split("=", 1) for l in r.stdout.splitlines() if "=" in l)


def analyser():
    """Disques où installer : [{chemin, nom, taille, table, partitions, windows, efi}] + uefi."""
    live = _disque_du_live()
    r = run(["lsblk", "-J", "-b", "-o", "NAME,PATH,SIZE,TYPE,TRAN,RO,RM,MODEL,VENDOR,FSTYPE,LABEL,UUID,PARTTYPE"])
    disques = []
    for d in json.loads(r.stdout).get("blockdevices", []):
        chemin = d["path"]
        if DISQUES_ESSAI:
            if chemin not in DISQUES_ESSAI:
                continue
        elif d.get("type") != "disk" or d.get("ro") or chemin == live or chemin.startswith(("/dev/zram", "/dev/loop",
                                                                                          "/dev/sr")):
            continue
        taille = int(d.get("size") or 0)
        if taille < TAILLE_SYSTEME_MIN:
            continue
        t = table(chemin)
        parts = []
        for c in d.get("children") or []:
            info = next((p for p in t.get("partitions", []) if p["node"] == c["path"]), None)
            fs, lab, uu = c.get("fstype"), c.get("label"), c.get("uuid")
            if not fs:                      # sans udev, lsblk ne connaît pas le contenu : sonde directe
                sonde = _blkid(c["path"])
                fs, lab, uu = sonde.get("TYPE"), sonde.get("LABEL"), sonde.get("UUID")
            parts.append({"chemin": c["path"], "taille": int(c.get("size") or 0), "fs": fs, "label": lab, "uuid": uu,
                          "type": (c.get("parttype") or (info or {}).get("type") or "").upper(),
                          "numero": info["numero"] if info else None})
        win = None
        for p in parts:
            if p["fs"] in ("ntfs", "BitLocker") and p["type"] not in (GUID["winre"], "27"):
                w = analyser_windows(p)
                if w:
                    win = w
                    break
        nom = " ".join(x for x in ((d.get("vendor") or "").strip(), (d.get("model") or "").strip()) if x)
        disques.append({"chemin": chemin, "nom": nom or chemin, "taille": taille, "table": t.get("label"),
                        "usb": d.get("tran") == "usb", "partitions": parts, "windows": win,
                        "efi": next((p["chemin"] for p in parts if p["type"] in (GUID["efi"], "EF")), None),
                        "autres_systemes": [p["label"] for p in parts if p["fs"] in ("ext4", "btrfs", "xfs")]})
    return {"uefi": uefi(), "disques": disques}


# =====================================================================================
# Vérification du plan
# =====================================================================================

def verifier_plan(plan, disque):
    """Lève Erreur si le plan ne peut pas marcher sur ce disque ; renvoie les tailles prévues."""
    mode = plan["mode"]
    if mode == "effacer":
        if disque["taille"] < TAILLE_SYSTEME_MIN:
            raise Erreur("Le disque est trop petit : 20 Go au moins.")
        return {}
    w = disque.get("windows")
    if not w:
        raise Erreur("Aucun Windows trouvé sur ce disque.")
    messages = {"bitlocker": "Windows est chiffré avec BitLocker : désactivez-le dans Windows (Paramètres › "
                             "Confidentialité et sécurité › Chiffrement de l'appareil), puis recommencez.",
                "hiberne": "Windows n'est pas complètement arrêté (démarrage rapide). Dans Windows, maintenez Maj "
                           "en cliquant sur Arrêter, ou désactivez le démarrage rapide, puis recommencez.",
                "sale": "Le disque de Windows a besoin d'une vérification : dans Windows, lancez « chkdsk /f C: », "
                        "redémarrez, puis recommencez.",
                "illisible": "La partition de Windows n'a pas pu être lue."}
    if w["etat"] != "ok":
        raise Erreur(messages.get(w["etat"], messages["illisible"]))
    part = next(p for p in disque["partitions"] if p["chemin"] == w["partition"])
    if disque["table"] == "dos" and len(disque["partitions"]) >= 4:
        raise Erreur("Ce disque a déjà 4 partitions principales (table MBR) : choisissez « Effacer le disque » ou "
                     "le partitionnement avancé.")
    if mode == "cote":
        voulu = int(plan.get("taille_nounoursos") or 0)
        if voulu < TAILLE_SYSTEME_MIN:
            raise Erreur("NounoursOS a besoin de 20 Go au moins.")
        reste = part["taille"] - voulu
        if reste < w["taille_min"] + MARGE_WINDOWS_COTE:
            raise Erreur("Windows n'a pas assez de place libre pour céder autant d'espace.")
        return {"windows": reste, "nounoursos": voulu}
    if mode == "remplacer-windows":
        libere = part["taille"] - (w["taille_min"] + MARGE_WINDOWS_REMPLACER)
        besoin = int(w.get("fichiers") or 0) * 1.1 + 2 * Gio
        if libere < besoin:
            raise Erreur("Windows est trop plein pour copier vos fichiers à côté : libérez de la place dans Windows "
                         f"(il en faut {int(besoin / Gio) + 1} Go), ou copiez-les sur un disque externe et effacez "
                         "le disque.")
        if disque["taille"] - (w.get("fichiers") or 0) < TAILLE_SYSTEME_MIN:
            raise Erreur("Le disque est trop petit pour NounoursOS et vos fichiers.")
        return {"temporaire": libere}
    raise Erreur(f"Mode d'installation inconnu : {mode}")


# =====================================================================================
# Partitions
# =====================================================================================

def _relire(disque):
    run(["partprobe", disque], verifier=False)
    run(["udevadm", "settle", "--timeout=10"], verifier=False)


def _ajouter_partition(disque, debut, taille, genre, nom):
    t = table(disque)
    ty = GUID[genre] if t["label"] == "gpt" else {"linux": "83", "efi": "ef"}[genre]
    ligne = f"start={debut}, size={taille}, type={ty}" + (f', name="{nom}"' if t["label"] == "gpt" else "")
    avant = {p["numero"] for p in t["partitions"]}
    run(["sfdisk", "--append", "--no-reread", "--no-tell-kernel", disque], entree=ligne + "\n")
    t2 = table(disque)
    nouvelle = next(p for p in t2["partitions"] if p["numero"] not in avant)
    run(["partx", "-a", "--nr", str(nouvelle["numero"]), disque], verifier=False)
    attendre_noeud(nouvelle["node"])
    return nouvelle


def _supprimer_partition(disque, numero):
    run(["sfdisk", "--delete", "--no-reread", "--no-tell-kernel", disque, str(numero)])
    run(["partx", "-d", "--nr", str(numero), disque], verifier=False)


def _redimensionner_partition(disque, numero, secteurs=None):
    """Garde le début ; secteurs=None : jusqu'à la fin de l'espace libre qui suit."""
    entree = f", {secteurs}\n" if secteurs else ", +\n"
    run(["sfdisk", "--no-reread", "--no-tell-kernel", "-N", str(numero), disque], entree=entree)
    t = table(disque)
    p = next(x for x in t["partitions"] if x["numero"] == numero)
    # Le noyau doit connaître la nouvelle taille, même si la partition est montée (Btrfs en cours d'utilisation)
    if run(["resizepart", disque, str(numero), str(p["size"])], verifier=False).returncode != 0:
        _blkpg_taille(disque, numero, p["start"] * 512, p["size"] * 512)
    run(["partx", "-u", "--nr", str(numero), disque], verifier=False)
    return p


def _blkpg_taille(disque, numero, debut, longueur):
    """BLKPG_RESIZE_PARTITION (ce que fait resizepart) : change la taille d'une partition dans le noyau."""
    import ctypes
    import fcntl
    import struct
    BLKPG, RESIZE = 0x1269, 3
    donnees = struct.pack("qqi64s64s", debut, longueur, numero, b"", b"")
    tampon = ctypes.create_string_buffer(donnees, len(donnees))
    arg = struct.pack("iiiP", RESIZE, 0, len(donnees), ctypes.addressof(tampon))
    try:
        fd = os.open(disque, os.O_RDONLY)
        try:
            fcntl.ioctl(fd, BLKPG, arg)
        finally:
            os.close(fd)
    except OSError as e:
        journal(f"BLKPG {disque} {numero} : {e}")


def _fin_libre(disque, apres_secteur):
    """Dernier secteur utilisable après `apres_secteur` (avant la partition suivante ou la fin du disque)."""
    t = table(disque)
    suivantes = sorted(p["start"] for p in t["partitions"] if p["start"] > apres_secteur)
    if suivantes:
        return suivantes[0] - 1
    fin = int(t.get("lastlba") or (taille_disque_secteurs(disque) - 34))
    return fin


def effacer_disque(disque, est_uefi):
    for p in table(disque)["partitions"]:
        run(["umount", "-q", p["node"]], verifier=False)
        run(["swapoff", p["node"]], verifier=False)
    run(["wipefs", "-a", disque], verifier=False)
    lignes = ["label: gpt"]
    if est_uefi:
        lignes.append(f'size={512 * Mio // 512}, type={GUID["efi"]}, name="EFI"')
    else:
        lignes.append(f'size={ALIGN}, type={GUID["bios"]}, name="BIOS"')
    lignes.append(f'type={GUID["linux"]}, name="NounoursOS"')
    run(["sfdisk", "--no-reread", disque], entree="\n".join(lignes) + "\n")
    _relire(disque)
    t = table(disque)
    efi = noeud(disque, 1) if est_uefi else None
    racine = noeud(disque, 2)
    for n in filter(None, (efi, racine)):
        attendre_noeud(n)
    if efi:
        run(["mkfs.vfat", "-F", "32", "-n", "EFI", efi])
    return {"racine": racine, "efi": efi, "efi_neuve": True, "table": t["label"]}


def reduire_windows(disque, part_windows, nouvelle_taille):
    """Réduit le NTFS puis sa partition (même début, même identifiant) ; renvoie le secteur de fin."""
    p = next(x for x in table(disque)["partitions"] if x["node"] == part_windows)
    secteurs = aligner_haut(-(-nouvelle_taille // 512))
    if secteurs >= p["size"]:
        raise Erreur("Windows ne peut pas être réduit davantage.")
    run(["umount", "-q", part_windows], verifier=False)
    run(["ntfsresize", "--force", "--no-progress-bar", "--size", str(secteurs * 512), part_windows],
        entree="y\n", delai=3600)
    _redimensionner_partition(disque, p["numero"], secteurs)
    return p["start"] + secteurs - 1


def _btrfs(part):
    run(["wipefs", "-a", part], verifier=False)
    run(["mkfs.btrfs", "-f", "-L", "NounoursOS", part])


# =====================================================================================
# Montages
# =====================================================================================
SOUS_VOLUMES = [("@", ""), ("@home", "home"), ("@log", "var/log"), ("@cache", "var/cache"), ("@swap", "swap")]
OPTIONS_BTRFS = "noatime,compress=zstd:1"


def creer_sous_volumes(racine):
    haut = os.path.join(TRAVAIL, "btrfs-haut")
    os.makedirs(haut, exist_ok=True)
    run(["mount", "-o", "subvolid=5", racine, haut])
    try:
        for sv, _p in SOUS_VOLUMES:
            if not os.path.isdir(os.path.join(haut, sv)):
                run(["btrfs", "subvolume", "create", os.path.join(haut, sv)])
    finally:
        run(["umount", haut], verifier=False)


def monter_vfat(part, ou):
    """Partition EFI ; repli FUSE (fusefat) si le noyau ne connaît pas FAT (machines d'essai)."""
    os.makedirs(ou, exist_ok=True)
    if run(["mount", part, ou], verifier=False).returncode == 0:
        return True
    if shutil.which("fusefat") and run(["fusefat", "-o", f"rw+,fsname={part}", part, ou], verifier=False).returncode == 0:
        return True
    raise Erreur(f"Impossible d'ouvrir la partition EFI {part}.")


def monter_cible(racine, efi=None):
    os.makedirs(CIBLE, exist_ok=True)
    for sv, point in SOUS_VOLUMES:
        ou = os.path.join(CIBLE, point)
        os.makedirs(ou, exist_ok=True)
        if not os.path.ismount(ou):
            run(["mount", "-o", f"subvol={sv},{OPTIONS_BTRFS}", racine, ou])
    if efi:
        ou = os.path.join(CIBLE, "boot/efi")
        if not os.path.ismount(ou):
            monter_vfat(efi, ou)


def monter_chroot(est_uefi):
    for src, point, opts in (("/dev", "dev", ["--bind"]), ("/dev/pts", "dev/pts", ["--bind"]),
                             ("proc", "proc", ["-t", "proc"]), ("sysfs", "sys", ["-t", "sysfs"]),
                             ("tmpfs", "run", ["-t", "tmpfs"])):
        ou = os.path.join(CIBLE, point)
        os.makedirs(ou, exist_ok=True)
        if not os.path.ismount(ou):
            run(["mount"] + opts + [src, ou])
    if est_uefi and not ESSAI and os.path.isdir("/sys/firmware/efi/efivars"):
        run(["mount", "-t", "efivarfs", "efivarfs", os.path.join(CIBLE, "sys/firmware/efi/efivars")],
            verifier=False)
    os.makedirs(os.path.join(CIBLE, "run/udev"), exist_ok=True)
    if os.path.isdir("/run/udev"):
        run(["mount", "--bind", "/run/udev", os.path.join(CIBLE, "run/udev")], verifier=False)


def tout_demonter():
    if os.path.isdir(CIBLE):
        run(["swapoff", os.path.join(CIBLE, "swap/swapfile")], verifier=False)
        run(["umount", "-R", CIBLE], verifier=False)
        if os.path.ismount(CIBLE):
            run(["umount", "-R", "-l", CIBLE], verifier=False)
    for d in glob.glob(os.path.join(TRAVAIL, "*")):
        if os.path.ismount(d):
            run(["umount", "-l", d], verifier=False)


# =====================================================================================
# Remplacer Windows en gardant les fichiers
# =====================================================================================

def copier_fichiers_windows(part_windows, rappel, langue="fr_FR.UTF-8"):
    """Copie fichiers et réglages de tous les comptes Windows dans /home/.recuperation-windows/<compte>."""
    R = _importer_recuperation(langue)
    ou = os.path.join(TRAVAIL, "windows")
    if not _monter_ro(part_windows, ou):
        raise Erreur("Impossible d'ouvrir Windows pour copier vos fichiers.")
    copies, echecs = 0, []
    try:
        profils = [x for x in R.analyser(ou) if x["type"] == "windows"]
        elements = []
        for prof in profils:
            dest = os.path.join(CIBLE, "home/.recuperation-windows", prof["compte"])
            for e in R.fichiers(prof) + [x for x in R.reglages(prof) if x.get("defaut", True)]:
                e = dict(e)
                # Les cibles sont calculées pour le compte qui lance l'analyse : on les rebase
                e["cible"] = os.path.join(dest, os.path.relpath(e["cible"], R.MAISON)) \
                    if e.get("cible", "").startswith(R.MAISON) else os.path.join(dest, os.path.basename(e["cible"]))
                elements.append(e)
        for i, e in enumerate(elements):
            rappel(f"Copie de vos fichiers Windows : {e['titre']}", int(i * 100 / max(1, len(elements))))
            if e["cle"] == "reglages:fond":
                continue                                    # appliqué au premier démarrage
            try:
                if R.copier(e):
                    copies += 1
                else:
                    echecs.append(e["titre"])
            except Exception as ex:                          # un élément raté n'arrête pas les autres
                journal(f"copie {e['titre']} : {ex}")
                echecs.append(e["titre"])
    finally:
        _demonter(ou)
    if not copies and echecs:
        raise Erreur("Aucun de vos fichiers Windows n'a pu être copié : Windows n'a pas été supprimé.")
    return copies, echecs


def supprimer_windows_et_recuperer(disque, part_windows, temporaire, efi):
    """Supprime Windows (et sa récupération), puis fait de toute la place une seule partition Btrfs."""
    t = table(disque)
    pw = next(p for p in t["partitions"] if p["node"] == part_windows)
    pt = next(p for p in t["partitions"] if p["node"] == temporaire)
    # Partitions de récupération de Windows (inutiles sans Windows) placées après la partition temporaire
    recup = [p for p in t["partitions"] if p["type"] in (GUID["winre"], "27") and p["start"] > pt["start"]]
    debut, fin = pw["start"], pw["start"] + pw["size"] - 1
    _supprimer_partition(disque, pw["numero"])
    for p in recup:
        _supprimer_partition(disque, p["numero"])
    nouvelle = _ajouter_partition(disque, debut, fin - debut + 1, "linux", "NounoursOS")
    run(["wipefs", "-a", nouvelle["node"]], verifier=False)
    run(["btrfs", "device", "add", "-f", nouvelle["node"], CIBLE])
    # Les données quittent la partition temporaire pour l'ancienne place de Windows
    run(["btrfs", "device", "remove", temporaire, CIBLE], delai=6 * 3600)
    _supprimer_partition(disque, pt["numero"])
    p = _redimensionner_partition(disque, nouvelle["numero"])
    devid = _devid(nouvelle["node"])
    run(["btrfs", "filesystem", "resize", f"{devid}:max", CIBLE])
    # Fichiers de démarrage de Windows : sinon GRUB proposerait un Windows qui n'existe plus
    if efi:
        ou = os.path.join(TRAVAIL, "efi")
        try:
            monter_vfat(efi, ou)
            shutil.rmtree(os.path.join(ou, "EFI/Microsoft"), ignore_errors=True)
        except Erreur:
            pass
        finally:
            run(["umount", ou], verifier=False)
    if not ESSAI and uefi():
        r = run(["efibootmgr"], verifier=False)
        for m in re.finditer(r"^Boot([0-9A-F]{4})\*?\s+Windows Boot Manager", r.stdout, re.M):
            run(["efibootmgr", "-q", "-b", m.group(1), "-B"], verifier=False)
    return nouvelle["node"], p


def _devid(part):
    r = run(["btrfs", "filesystem", "show", CIBLE])
    for l in r.stdout.splitlines():
        m = re.search(r"devid\s+(\d+).*\s(\S+)$", l)
        if m and os.path.realpath(m.group(2)) == os.path.realpath(part):
            return int(m.group(1))
    return 1


# =====================================================================================
# Système
# =====================================================================================

def copier_systeme(rappel):
    if not os.path.isfile(SOURCE):
        raise Erreur("Image du système introuvable (" + SOURCE + ").")
    cmd = ["unsquashfs", "-f", "-percentage", "-d", CIBLE, SOURCE]
    journal("$ " + " ".join(cmd))
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    dernier = -1
    for ligne in p.stdout:
        ligne = ligne.strip()
        if ligne.isdigit() and int(ligne) != dernier:
            dernier = int(ligne)
            rappel("Copie de NounoursOS", dernier)
        elif ligne and not ligne.isdigit():
            journal(ligne)
    if p.wait() != 0:
        raise Erreur("La copie du système a échoué (voir le journal).")


def _ecrire(chemin, texte, mode=None):
    p = os.path.join(CIBLE, chemin.lstrip("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(texte)
    if mode is not None:
        os.chmod(p, mode)


def _uuid(part):
    return run(["blkid", "-s", "UUID", "-o", "value", part]).stdout.strip()


def ecrire_fstab(racine, efi, swap):
    u = _uuid(racine)
    lignes = ["# /etc/fstab : écrit par l'installateur NounoursOS", "# <système de fichiers> <point> <type> <options> <dump> <pass>"]
    for sv, point in SOUS_VOLUMES:
        lignes.append(f"UUID={u} /{point} btrfs subvol=/{sv},{OPTIONS_BTRFS} 0 0")
    if efi:
        lignes.append(f"UUID={_uuid(efi)} /boot/efi vfat umask=0077 0 1")
    if swap:
        lignes.append("/swap/swapfile none swap defaults 0 0")
    _ecrire("/etc/fstab", "\n".join(lignes) + "\n")


def configurer(plan, rappel):
    rappel("Réglages du système", 10)
    # Identifiant de machine propre à cet ordinateur (créé au premier démarrage)
    _ecrire("/etc/machine-id", "")
    for f in ("var/lib/dbus/machine-id",):
        try:
            os.remove(os.path.join(CIBLE, f))
        except OSError:
            pass
    nom_pc = re.sub(r"[^a-z0-9-]", "", plan.get("machine", "nounoursos").lower())[:40] or "nounoursos"
    _ecrire("/etc/hostname", nom_pc + "\n")
    _ecrire("/etc/hosts", f"127.0.0.1\tlocalhost\n127.0.1.1\t{nom_pc}\n\n::1\tlocalhost ip6-localhost ip6-loopback\n"
                          "ff02::1\tip6-allnodes\nff02::2\tip6-allrouters\n")
    # Langue
    langue = plan.get("langue", "fr_FR.UTF-8")
    gen = os.path.join(CIBLE, "etc/locale.gen")
    try:
        texte = open(gen, encoding="utf-8").read()
    except OSError:
        texte = ""
    for loc in {langue, "en_US.UTF-8"}:
        motif = re.compile(r"^#\s*(" + re.escape(loc) + r"\s+UTF-8)\s*$", re.M)
        if motif.search(texte):
            texte = motif.sub(r"\1", texte)
        elif not re.search(r"^" + re.escape(loc) + r"\s", texte, re.M):
            texte += f"{loc} UTF-8\n"
    _ecrire("/etc/locale.gen", texte)
    run(["locale-gen"], chroot=True, verifier=False, delai=600)
    _ecrire("/etc/default/locale", f"LANG={langue}\n")
    rappel("Réglages du système", 30)
    # Clavier (console, X11/Wayland)
    cl = plan.get("clavier", {"disposition": "fr", "variante": ""})
    _ecrire("/etc/default/keyboard", f'XKBMODEL="pc105"\nXKBLAYOUT="{cl["disposition"]}"\n'
                                     f'XKBVARIANT="{cl.get("variante", "")}"\nXKBOPTIONS=""\nBACKSPACE="guess"\n')
    _ecrire("/etc/X11/xorg.conf.d/00-keyboard.conf",
            'Section "InputClass"\n        Identifier "system-keyboard"\n        MatchIsKeyboard "on"\n'
            f'        Option "XkbLayout" "{cl["disposition"]}"\n        Option "XkbVariant" "{cl.get("variante", "")}"\n'
            'EndSection\n')
    # Fuseau horaire
    fuseau = plan.get("fuseau", "Europe/Paris")
    if os.path.exists(os.path.join(CIBLE, "usr/share/zoneinfo", fuseau)):
        lien = os.path.join(CIBLE, "etc/localtime")
        if os.path.lexists(lien):
            os.remove(lien)
        os.symlink(f"/usr/share/zoneinfo/{fuseau}", lien)
        _ecrire("/etc/timezone", fuseau + "\n")
    rappel("Réglages du système", 50)
    # Compte
    u = plan["utilisateur"]
    nom = u["nom"]
    if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", nom):
        raise Erreur("Nom d'utilisateur invalide.")
    groupes_ok = {l.split(":")[0] for l in open(os.path.join(CIBLE, "etc/group"), encoding="utf-8")}
    groupes = ",".join(g for g in GROUPES if g in groupes_ok and g != "users")
    if run(["id", nom], chroot=True, verifier=False).returncode != 0:
        run(["useradd", "-m", "-s", "/bin/bash", "-c", u.get("nom_complet", nom), "-G", groupes, nom], chroot=True)
    run(["chpasswd"], entree=f"{nom}:{u['mot_de_passe']}\n", chroot=True)
    run(["passwd", "-l", "root"], chroot=True, verifier=False)
    # Noms des dossiers personnels dans la langue choisie (xdg-user-dirs les garde à la première connexion)
    _ecrire(f"/home/{nom}/.config/user-dirs.dirs", user_dirs(langue))
    _ecrire(f"/home/{nom}/.config/user-dirs.locale", langue.split(".")[0] + "\n")
    # Les dossiers doivent exister : xdg-user-dirs-update remet sur « $HOME/ » ceux qui manquent
    # (sinon Bureau et Images disparaissent quand Windows n'en avait pas à copier)
    for d in NOMS_XDG["fr" if langue.startswith("fr") else "en"].values():
        os.makedirs(os.path.join(CIBLE, "home", nom, d), exist_ok=True)
    run(["chown", "-R", f"{nom}:{nom}", f"/home/{nom}/.config"], chroot=True, verifier=False)
    if u.get("connexion_auto"):
        _ecrire("/etc/sddm.conf.d/50-connexion-automatique.conf",
                f"[Autologin]\nUser={nom}\nSession=plasma\nRelogin=false\n")
    rappel("Réglages du système", 70)
    # Fichiers récupérés de Windows : dans le dossier du nouveau compte
    staging = os.path.join(CIBLE, "home/.recuperation-windows")
    if os.path.isdir(staging):
        maison = os.path.join(CIBLE, "home", nom)
        comptes = sorted(os.listdir(staging))

        def simple(t):
            import unicodedata
            t = unicodedata.normalize("NFD", t.lower())
            return re.sub(r"[^a-z0-9]", "", "".join(c for c in t if unicodedata.category(c) != "Mn"))
        # Le compte Windows qui correspond au nouveau compte (ou le seul) va directement dans le dossier personnel,
        # les autres dans « Windows - <compte> »
        principal = comptes[0] if len(comptes) == 1 else next(
            (c for c in comptes if simple(c) in (simple(nom), simple(u.get("nom_complet", "")).split(" ")[0])
             or simple(u.get("nom_complet", "")).startswith(simple(c))), None)
        for compte in comptes:
            src = os.path.join(staging, compte)
            dest = maison if compte == principal else os.path.join(maison, f"Windows - {compte}")
            run(["rsync", "-a", "--remove-source-files", src + "/", dest + "/"], verifier=False, delai=6 * 3600)
        shutil.rmtree(staging, ignore_errors=True)
        run(["chown", "-R", f"{nom}:{nom}", f"/home/{nom}"], chroot=True, verifier=False)
    rappel("Réglages du système", 100)


def retirer_live(rappel):
    rappel("Retrait des outils de la session d'essai", 0)
    r = run(["dpkg-query", "-W", "-f", "${Package} ${db:Status-Abbrev}\n", *PAQUETS_LIVE], chroot=True, verifier=False)
    presents = [l.split()[0] for l in r.stdout.splitlines() if len(l.split()) > 1 and l.split()[1].startswith("ii")]
    if presents:
        run(["apt-get", "purge", "-y", *presents], chroot=True, verifier=False, delai=1800)
    for f in FICHIERS_INSTALLATEUR:
        p = os.path.join(CIBLE, f)
        if os.path.isdir(p) and not os.path.islink(p):
            continue                    # le dossier des paquets GRUB est retiré après le chargeur de démarrage
        if os.path.lexists(p):
            os.remove(p)
    for f in glob.glob(os.path.join(CIBLE, "home/*/Desktop/*nstall*.desktop")) + \
            glob.glob(os.path.join(CIBLE, "etc/skel/Desktop/*nstall*.desktop")):
        os.remove(f)
    rappel("Retrait des outils de la session d'essai", 100)


def appliquer_fonctions(plan):
    """Fonctions décochées dans l'installateur (même logique que l'ancien module Calamares)."""
    try:
        with open(os.path.join(CIBLE, "usr/share/nounoursos/fonctions.json"), encoding="utf-8") as f:
            fonctions = json.load(f)
    except (OSError, ValueError):
        return
    choisies = plan.get("fonctions")
    if choisies is None:
        return
    choisies = set(choisies)
    eteintes = [f for f in fonctions if f["cle"] not in choisies]
    a_retirer = []
    for f in eteintes:
        for p in f.get("paquets", []):
            r = run(["dpkg-query", "-W", "-f", "${db:Status-Abbrev}", p], chroot=True, verifier=False)
            if r.stdout.startswith("ii"):
                a_retirer.append(p)
    if a_retirer:
        run(["apt-get", "purge", "-y", *a_retirer], chroot=True, verifier=False, delai=1800)
    lignes = ["# Fonctions choisies à l'installation (modifiables dans Paramètres › Fonctions)", "[fonctions]"]
    lignes += [f"{f['cle']} = {'true' if f['cle'] in choisies else 'false'}" for f in fonctions]
    _ecrire("/etc/nounoursos/fonctions.conf", "\n".join(lignes) + "\n")
    cles = {f["cle"] for f in eteintes}
    if "veille" in cles:
        _ecrire("/etc/nounoursos/veille.conf", "[main]\nactive = false\n")
    if "instantanes" in cles:
        run(["systemctl", "disable", "nounoursos-instantanes.service"], chroot=True, verifier=False)
    if "maj_auto" in cles:
        _ecrire("/etc/apt/apt.conf.d/20auto-upgrades",
                'APT::Periodic::Update-Package-Lists "1";\nAPT::Periodic::Unattended-Upgrade "0";\n')


def plan_windows(plan, w):
    """Applications Windows choisies : plan lu au premier démarrage (WinBoat et équivalents Linux)."""
    if not w:
        return
    choix = plan.get("windows") or {}
    applis = w.get("applis", [])
    winboat = [{"nom": applis[i]["nom"], "winget": applis[i].get("winget")} for i in choix.get("winboat", [])
               if i < len(applis)]
    linux = [applis[i]["linux"] for i in choix.get("linux", []) if i < len(applis) and applis[i].get("linux")]
    copie = plan["mode"] == "remplacer-windows"
    donnees = {"systeme": w.get("systeme", "Windows"),
               "partition": {} if copie else {"chemin": w["partition"], "uuid": w.get("uuid", "")},
               "comptes": w.get("comptes", []), "recuperer": bool(choix.get("recuperer")) and not copie,
               "fichiers_copies": copie, "linux": linux, "winboat": winboat}
    _ecrire("/etc/nounoursos/installation-windows.json", json.dumps(donnees, ensure_ascii=False, indent=1))
    nom = plan["utilisateur"]["nom"]
    if winboat:
        sys.path.insert(0, os.environ.get("NOUNOURSOS_PY", "/usr/lib/nounoursos/python"))
        try:
            from nounoursui import winboat_transfert as T
            _ecrire(f"/home/{nom}/.config/nounoursos/winboat-applis.json",
                    json.dumps({"origine": donnees["systeme"], "fait": False, "applis": winboat},
                               ensure_ascii=False, indent=1))
            for f in (T.SCRIPT, T.SCRIPT_COURT):
                _ecrire(f"/home/{nom}/WinBoat/{f}", T.script(winboat))
            run(["chown", "-R", f"{nom}:{nom}", f"/home/{nom}/.config", f"/home/{nom}/WinBoat"], chroot=True,
                verifier=False)
        except Exception as e:
            journal(f"plan WinBoat non écrit : {e}")


def fichier_echange():
    swap = os.path.join(CIBLE, "swap")
    try:
        ram = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    except (ValueError, OSError):
        ram = 4 * Gio
    taille = max(1, min(8, round(ram / Gio / 2)))
    st = os.statvfs(swap)
    if st.f_bavail * st.f_frsize < (taille + 15) * Gio:
        return False
    r = run(["btrfs", "filesystem", "mkswapfile", "--size", f"{taille}g", os.path.join(swap, "swapfile")],
            verifier=False)
    return r.returncode == 0


def chargeur(plan, disque, racine, efi, est_uefi, efi_neuve):
    paquets = os.path.join(CIBLE, "usr/share/nounoursos/installateur/paquets")
    meta = "grub-efi-amd64" if est_uefi else "grub-pc"
    debs = sorted(glob.glob(os.path.join(paquets, f"{meta}_*.deb")))
    if not debs:
        raise Erreur(f"Paquet {meta} absent de l'ISO.")
    if not est_uefi:
        run(["debconf-set-selections"], entree=f"grub-pc grub-pc/install_devices multiselect {disque}\n", chroot=True,
            verifier=False)
    run(["dpkg", "-i", "/" + os.path.relpath(debs[-1], CIBLE)], chroot=True, delai=600)
    # Windows à côté : GRUB le propose au démarrage
    if plan["mode"] == "cote":
        _ecrire("/etc/default/grub.d/60-nounoursos-installation.cfg", "GRUB_DISABLE_OS_PROBER=false\n")
    if est_uefi:
        # Le GRUB signé (Secure Boot) cherche sa configuration dans \EFI\debian : on garde ce dossier,
        # mais l'entrée de démarrage du PC s'appelle « NounoursOS » (créée ci-dessous, sans grub-install).
        commun = ["grub-install", "--target=x86_64-efi", "--efi-directory=/boot/efi", "--bootloader-id=debian",
                  "--uefi-secure-boot", "--no-nvram"]
        run(commun, chroot=True, delai=600)
        if efi_neuve or plan["mode"] == "remplacer-windows" or ESSAI:
            run(commun + ["--removable"], chroot=True, delai=600)     # démarre même sans entrée NVRAM
        if not ESSAI:
            entree_nvram(disque, efi)
    else:
        run(["grub-install", "--target=i386-pc", disque], chroot=True, delai=600)
    # GRUB écrit root=UUID=… seulement si /dev/disk/by-uuid/<uuid> existe : sinon il mettrait le nom du disque
    # (sda2, nvme0n1p2), qui peut changer d'un démarrage à l'autre
    u = _uuid(racine)
    lien = f"/dev/disk/by-uuid/{u}"
    if not os.path.exists(lien):
        run(["udevadm", "trigger", "--subsystem-match=block", "--action=change"], verifier=False)
        run(["udevadm", "settle", "--timeout=10"], verifier=False)
    if not os.path.exists(lien):
        os.makedirs("/dev/disk/by-uuid", exist_ok=True)
        os.symlink(racine, lien)
    langue = plan.get("langue", "fr_FR.UTF-8")
    run(["update-grub"], chroot=True, delai=900, env={"LC_ALL": langue, "LANGUAGE": langue.split(".")[0]})
    sortie = open(os.path.join(CIBLE, "boot/grub/grub.cfg"), encoding="utf-8", errors="replace").read()
    if f"root=UUID={u}" not in sortie:
        raise Erreur("La configuration de démarrage ne désigne pas le disque par son identifiant.")
    shutil.rmtree(os.path.join(CIBLE, "usr/share/nounoursos/installateur"), ignore_errors=True)


def entree_nvram(disque, efi):
    num = re.search(r"(\d+)$", efi).group(1)
    chargeur_efi = r"\EFI\debian\shimx64.efi" if os.path.exists(os.path.join(CIBLE, "boot/efi/EFI/debian/shimx64.efi")) \
        else r"\EFI\debian\grubx64.efi"
    r = run(["efibootmgr"], verifier=False)
    for m in re.finditer(r"^Boot([0-9A-F]{4})\*?\s+(NounoursOS|debian)\b", r.stdout, re.M | re.I):
        run(["efibootmgr", "-q", "-b", m.group(1), "-B"], verifier=False)
    run(["efibootmgr", "-q", "-c", "-d", disque, "-p", num, "-L", "NounoursOS", "-l", chargeur_efi], verifier=False)


def nommer_efi():
    """Entrées de démarrage « debian » (Calamares, mode avancé) → « NounoursOS », même chargeur."""
    if ESSAI or not uefi():
        return 0
    r = run(["efibootmgr", "-v"], verifier=False)
    n = 0
    for m in re.finditer(r"^Boot([0-9A-F]{4})\*?\s+debian\s+HD\((\d+),GPT,([0-9a-f-]+),[^)]*\)/\\?File\(([^)]+)\)",
                         r.stdout, re.M | re.I):
        num, part, partuuid, fichier = m.group(1), m.group(2), m.group(3).lower(), m.group(4)
        lien = f"/dev/disk/by-partuuid/{partuuid}"
        if not os.path.exists(lien):
            continue
        noeud_part = os.path.realpath(lien)
        disque = "/dev/" + run(["lsblk", "-no", "PKNAME", noeud_part], verifier=False).stdout.strip()
        run(["efibootmgr", "-q", "-c", "-d", disque, "-p", part, "-L", "NounoursOS", "-l", fichier], verifier=False)
        run(["efibootmgr", "-q", "-b", num, "-B"], verifier=False)
        n += 1
    return n


def initramfs():
    run(["update-initramfs", "-u", "-k", "all"], chroot=True, delai=1800)


# =====================================================================================
# Déroulement
# =====================================================================================
ETAPES = [("disque", 6), ("windows", 14), ("systeme", 45), ("reglages", 10), ("nettoyage", 8),
          ("demarrage", 12), ("fin", 5)]


def installer(plan, rappel_brut=None):
    """Exécute le plan. rappel_brut(etape, pourcent_global, detail)."""
    if not est_live_systeme():
        raise Erreur("L'installateur ne fonctionne que depuis la session d'essai de NounoursOS.")
    rappel_brut = rappel_brut or (lambda *a: None)
    poids = dict(ETAPES)
    if plan["mode"] != "remplacer-windows":
        poids["windows"] = 0
    total = sum(poids.values())
    fait = {"avant": 0}

    def etape(nom):
        ordre = [e for e, _p in ETAPES]
        fait["avant"] = sum(poids[e] for e in ordre[:ordre.index(nom)])

        def r(detail, pourcent=0):
            g = (fait["avant"] + poids[nom] * max(0, min(100, pourcent)) / 100) * 100 / total
            rappel_brut(nom, round(g, 1), detail)
        return r

    open(JOURNAL, "a").close()
    journal("=== Installation : " + json.dumps({k: v for k, v in plan.items() if k != "utilisateur"},
                                                ensure_ascii=False))
    os.makedirs(TRAVAIL, exist_ok=True)
    disque = plan["disque"]
    infos = next((d for d in analyser()["disques"] if d["chemin"] == disque), None) if plan.get("infos") is None \
        else plan["infos"]
    if not infos:
        raise Erreur("Le disque choisi n'est plus disponible.")
    verifier_plan(plan, infos)
    est_uefi = uefi()
    w = infos.get("windows")
    tout_demonter()
    try:
        # 1. Disque
        r = etape("disque")
        r("Préparation du disque", 5)
        if plan["mode"] == "effacer":
            p = effacer_disque(disque, est_uefi)
            racine, efi, efi_neuve = p["racine"], p["efi"], True
            _btrfs(racine)
        else:
            if est_uefi and not infos.get("efi"):
                raise Erreur("Partition EFI de Windows introuvable : choisissez « Effacer le disque ».")
            efi, efi_neuve = (infos["efi"] if est_uefi else None), False
            if plan["mode"] == "cote":
                nouvelle = next(x for x in infos["partitions"] if x["chemin"] == w["partition"])["taille"] \
                    - int(plan["taille_nounoursos"])
            else:
                nouvelle = w["taille_min"] + MARGE_WINDOWS_REMPLACER
            r("Réduction de Windows (cela peut prendre plusieurs minutes)", 20)
            fin_win = reduire_windows(disque, w["partition"], nouvelle)
            debut = aligner_haut(fin_win + 1)
            fin = _fin_libre(disque, fin_win)
            taille = aligner_bas(fin - debut + 1)
            r("Création de la partition NounoursOS", 80)
            racine = _ajouter_partition(disque, debut, taille, "linux", "NounoursOS")["node"]
            _btrfs(racine)
        creer_sous_volumes(racine)
        monter_cible(racine, efi)
        r("Disque prêt", 100)

        # 2. Remplacer Windows : copier, supprimer Windows, une seule partition
        if plan["mode"] == "remplacer-windows":
            r = etape("windows")
            copies, echecs = copier_fichiers_windows(w["partition"], lambda d, p: r(d, p * 0.8), plan.get("langue", "fr_FR.UTF-8"))
            journal(f"Windows : {copies} éléments copiés, échecs : {echecs}")
            r("Suppression de Windows et récupération de sa place", 85)
            run(["umount", os.path.join(CIBLE, "boot/efi")], verifier=False)
            racine, _p = supprimer_windows_et_recuperer(disque, w["partition"], racine, efi)
            if efi:
                monter_cible(racine, efi)
            r("Place de Windows récupérée", 100)

        # 3. Système
        r = etape("systeme")
        copier_systeme(r)

        # 4. Réglages
        r = etape("reglages")
        monter_chroot(est_uefi)
        swap = fichier_echange()
        ecrire_fstab(racine, efi, swap)
        configurer(plan, r)

        # 5. Nettoyage, fonctions et Windows
        r = etape("nettoyage")
        retirer_live(lambda d, p: r(d, p * 0.6))
        r("Fonctions choisies", 70)
        appliquer_fonctions(plan)
        plan_windows(plan, w)
        r("Fonctions choisies", 100)

        # 6. Démarrage
        r = etape("demarrage")
        r("Préparation du démarrage", 10)
        initramfs()
        r("Installation du chargeur de démarrage", 60)
        chargeur(plan, disque, racine, efi, est_uefi, efi_neuve)
        r("Chargeur de démarrage prêt", 100)

        r = etape("fin")
        r("Finitions", 50)
        try:
            shutil.copyfile(JOURNAL, os.path.join(CIBLE, "var/log/nounoursos-installation.log"))
            os.chmod(os.path.join(CIBLE, "var/log/nounoursos-installation.log"), 0o600)
        except OSError:
            pass
        run(["sync"], verifier=False)
        r("NounoursOS est installé", 100)
    finally:
        tout_demonter()
    return True


def main(argv=None):
    """nounoursos-installateur-moteur analyser | installer <plan.json> (lignes JSON sur la sortie)."""
    argv = sys.argv[1:] if argv is None else argv
    if os.geteuid() != 0:
        print(json.dumps({"erreur": "L'installateur doit être lancé en administrateur."}), flush=True)
        return 1

    def sortie(**d):
        print(json.dumps(d, ensure_ascii=False), flush=True)
    try:
        if argv[:1] == ["nommer-efi"]:
            sortie(renommees=nommer_efi())
            return 0
        if argv[:1] == ["analyser"]:
            sortie(analyse=analyser())
            return 0
        if len(argv) == 2 and argv[0] == "installer":
            with open(argv[1], encoding="utf-8") as f:
                plan = json.load(f)
            try:
                os.remove(argv[1])          # contient le mot de passe
            except OSError:
                pass
            installer(plan, lambda e, p, d: sortie(etape=e, pourcent=p, detail=d))
            sortie(fin=True)
            return 0
    except Erreur as e:
        journal("ERREUR : " + str(e))
        sortie(erreur=str(e))
        return 1
    except Exception as e:                       # erreur imprévue : message + journal complet
        import traceback
        journal(traceback.format_exc())
        sortie(erreur=f"Erreur inattendue : {e}. Le journal est dans {JOURNAL}.")
        return 1
    sortie(erreur="usage : analyser | installer <plan.json>")
    return 2
