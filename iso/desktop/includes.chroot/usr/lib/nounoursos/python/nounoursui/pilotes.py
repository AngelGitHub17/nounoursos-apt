"""Pilotes : la carte graphique (et ce qui lui manque), tout le reste du matériel, les firmwares
manquants, le microcode du processeur et les mises à jour de pilotes (APT et micrologiciels fwupd).

Sans Qt (utilisé par Paramètres, la notification de connexion et l'assistant).
- NVIDIA : le pilote propriétaire choisi par nvidia-detect (nvidia-driver ou une branche Tesla),
  avec les en-têtes du noyau (module DKMS) ; nouveau reste utilisé tant que ce n'est pas fait.
- AMD et Intel : le pilote est dans le noyau ; il manque parfois le microcode (firmware) et
  l'accélération vidéo / Vulkan.
- Machine virtuelle : les outils invités (presse-papiers partagé, taille d'écran automatique).
L'installation passe par le helper root (`pilotes installer <famille>`) : liste de paquets fermée.
"""
import glob
import os
import re
import subprocess

RACINE = os.environ.get("NOUNOURSOS_SYSFS", "/sys")
ETAT = os.environ.get("NOUNOURSOS_ETAT", "/var/lib/nounoursos")    # repères écrits par le helper root

FAMILLES = {
    "10de": "nvidia", "1002": "amd", "1022": "amd", "8086": "intel",
    "1af4": "virtuelle", "1b36": "virtuelle", "1234": "virtuelle", "15ad": "vmware", "80ee": "virtualbox",
    "1414": "virtuelle",
}
MARQUES = {"nvidia": "NVIDIA", "amd": "AMD", "intel": "Intel", "virtuelle": "Machine virtuelle",
           "vmware": "VMware", "virtualbox": "VirtualBox"}
# Paquets installés par le helper (même liste là-bas). NVIDIA : choisi par nvidia-detect.
PAQUETS = {
    "amd": ["firmware-amd-graphics", "mesa-vulkan-drivers", "mesa-va-drivers"],
    "intel": ["firmware-intel-graphics", "intel-media-va-driver-non-free", "mesa-vulkan-drivers"],
    "virtuelle": ["spice-vdagent", "qemu-guest-agent"],
    "vmware": ["open-vm-tools-desktop"],
    "nvidia": ["nvidia-driver", "firmware-misc-nonfree"],
}
# Ce qui suffit à dire « le pilote est là » (le reste est un bonus)
ESSENTIEL = {"amd": "firmware-amd-graphics", "intel": "firmware-intel-graphics", "virtuelle": "spice-vdagent",
             "vmware": "open-vm-tools-desktop"}


def _lire(chemin):
    try:
        with open(chemin) as f:
            return f.read().strip()
    except OSError:
        return ""


def _noms_lspci():
    """{adresse PCI: nom lisible} d'après lspci (facultatif)."""
    try:
        r = subprocess.run(["lspci", "-D", "-mm"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return {}
    noms = {}
    for l in r.stdout.splitlines():
        champs = re.findall(r'"([^"]*)"', l)
        if len(champs) >= 3:
            adr = l.split()[0]
            fab = champs[1].replace(" Corporation", "").replace(", Inc.", "").replace(" [AMD/ATI]", "")
            fab = re.sub(r"^Advanced Micro Devices.*", "AMD", fab)
            modele = champs[2]
            m = re.search(r"\[([^\]]+)\]", modele)     # « GA106 [GeForce RTX 3060] » → « GeForce RTX 3060 »
            noms[adr] = f"{fab} {m.group(1) if m else modele}".strip()
    return noms


def cartes():
    """[{adresse, fabricant, famille, nom, pilote, id}] des contrôleurs d'affichage (classe PCI 03xx)."""
    noms = _noms_lspci()
    res = []
    for d in sorted(glob.glob(os.path.join(RACINE, "bus/pci/devices/*"))):
        classe = _lire(os.path.join(d, "class"))
        if not classe.startswith("0x03"):
            continue
        fab = _lire(os.path.join(d, "vendor")).removeprefix("0x").lower()
        dev = _lire(os.path.join(d, "device")).removeprefix("0x").lower()
        pilote = os.path.basename(os.path.realpath(os.path.join(d, "driver"))) \
            if os.path.exists(os.path.join(d, "driver")) else ""
        adr = os.path.basename(d)
        famille = FAMILLES.get(fab, "autre")
        res.append({"adresse": adr, "fabricant": fab, "id": f"{fab}:{dev}", "famille": famille,
                    "nom": noms.get(adr) or f"{MARQUES.get(famille, 'Carte graphique')} ({fab}:{dev})",
                    "pilote": pilote})
    return res


def _installes(paquets):
    try:
        r = subprocess.run(["dpkg-query", "-W", "-f", "${Package} ${db:Status-Abbrev}\n", *paquets],
                           capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return set()
    return {l.split()[0] for l in r.stdout.splitlines() if len(l.split()) > 1 and l.split()[1].startswith("ii")}


def _nvidia_installe():
    try:
        r = subprocess.run(["dpkg-query", "-W", "-f", "${Package} ${db:Status-Abbrev}\n", "nvidia-driver",
                            "nvidia-tesla-*-driver"], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return any(len(l.split()) > 1 and l.split()[1].startswith("ii") for l in r.stdout.splitlines())


def _nvidia_incompatible():
    """True si le helper a constaté que le module NVIDIA ne se compile pas pour le noyau en cours."""
    return _lire(os.path.join(ETAT, "pilote-nvidia-incompatible")).strip() == os.uname().release


def secure_boot():
    """True si Secure Boot est actif (le module NVIDIA devra alors être signé : clé MOK)."""
    for f in glob.glob(os.path.join(RACINE, "firmware/efi/efivars/SecureBoot-*")):
        try:
            with open(f, "rb") as fh:
                return fh.read()[-1:] == b"\x01"
        except OSError:
            pass
    return False


def etat(carte):
    """(code, phrase) ; code ∈ ok, a_installer, redemarrer, rien, non_pris_en_charge."""
    f = carte["famille"]
    if f == "nvidia":
        if carte["pilote"] == "nvidia":
            return "ok", "Pilote NVIDIA actif."
        if _nvidia_incompatible():
            return "non_pris_en_charge", ("Le pilote NVIDIA de Debian ne se compile pas pour ce noyau "
                                          f"({os.uname().release}) : le pilote libre « nouveau » reste utilisé. "
                                          "Il sera proposé de nouveau avec un autre noyau.")
        if _nvidia_installe():
            return "redemarrer", "Pilote NVIDIA installé : redémarrez pour l'utiliser."
        return "a_installer", ("Pilote libre « nouveau » utilisé : moins rapide, pas de CUDA ni de DLSS. "
                               "Le pilote NVIDIA est recommandé.")
    if f in ("amd", "intel"):
        manque = [p for p in PAQUETS[f] if p not in _installes(PAQUETS[f])]
        if ESSENTIEL[f] in manque:
            return "a_installer", "Il manque le microcode de la carte et l'accélération vidéo."
        if manque:
            return "a_installer", "Pilote actif ; l'accélération vidéo et Vulkan peuvent être complétées."
        return "ok", f"Pilote {carte['pilote'] or 'intégré au noyau'} actif, accélération vidéo et Vulkan présentes."
    if f in ("virtuelle", "vmware"):
        if ESSENTIEL[f] in _installes([ESSENTIEL[f]]):
            return "ok", "Outils de machine virtuelle installés (presse-papiers partagé, taille d'écran)."
        return "a_installer", ("Machine virtuelle : les outils invités ajoutent le presse-papiers partagé et "
                               "la taille d'écran automatique.")
    if f == "virtualbox":
        return "rien", "VirtualBox : les additions invité s'installent depuis le menu Périphériques de VirtualBox."
    return "rien", "Aucun pilote supplémentaire nécessaire."


def a_installer():
    """Familles qui ont quelque chose à installer (une fois chacune)."""
    res = []
    for c in cartes():
        if etat(c)[0] == "a_installer" and c["famille"] not in res:
            res.append(c["famille"])
    return res


def commande(famille):
    return ["pkexec", "/usr/libexec/nounoursos/nounoursos-root-helper", "pilotes", "installer", famille]


def session_live():
    return os.path.exists("/run/live/medium") or "boot=live" in _lire("/proc/cmdline")


def description(famille):
    """Ce que l'installation va faire, en une phrase."""
    if famille == "nvidia":
        t = ("Le pilote NVIDIA (choisi selon votre carte) et ses dépendances, environ 400 Mo. Un redémarrage "
             "est nécessaire.")
        if secure_boot():
            t += (" Secure Boot est actif : au redémarrage, un écran bleu « MOK management » demandera "
                  "d'enregistrer la clé du pilote avec le mot de passe affiché pendant l'installation.")
        return t
    return {"amd": "Microcode AMD, accélération vidéo (VA-API) et Vulkan.",
            "intel": "Microcode Intel, accélération vidéo (VA-API) et Vulkan.",
            "virtuelle": "Agent SPICE et agent QEMU : presse-papiers partagé et taille d'écran automatique.",
            "vmware": "Outils VMware : presse-papiers partagé et taille d'écran automatique."}.get(famille, "")


# --- Tout le matériel ---------------------------------------------------------------------------
# Catégories affichées (classe PCI sur 2 ou 4 chiffres hexadécimaux) ; les ponts, contrôleurs système et
# autres pièces internes sans réglage possible ne sont pas listés.
CATEGORIES = [("0280", "wifi", "Wi-Fi"), ("0d", "wifi", "Wi-Fi"), ("0200", "ethernet", "Réseau filaire"),
              ("02", "ethernet", "Réseau"), ("0403", "son", "Son"), ("0401", "son", "Son"),
              ("0108", "stockage", "Stockage"), ("0106", "stockage", "Stockage"), ("0104", "stockage", "Stockage"),
              ("0c03", "usb", "USB et Thunderbolt"), ("0c0a", "usb", "USB et Thunderbolt"),
              ("0480", "multimedia", "Multimédia"), ("0400", "multimedia", "Multimédia"),
              ("0c05", None, None), ("06", None, None), ("05", None, None), ("03", None, None)]
ORDRE = ["graphique", "wifi", "ethernet", "bluetooth", "son", "webcam", "stockage", "usb", "multimedia", "interne"]
# Sans pilote, ces appareils-là empêchent vraiment quelque chose de marcher
ESSENTIELS = {"wifi", "ethernet", "bluetooth", "son", "webcam", "stockage", "usb"}
MODPROBE = next((p for p in ("/usr/sbin/modprobe", "/sbin/modprobe") if os.path.exists(p)), "modprobe")
MODINFO = next((p for p in ("/usr/sbin/modinfo", "/sbin/modinfo") if os.path.exists(p)), "modinfo")
FIRMWARE = os.environ.get("NOUNOURSOS_FIRMWARE", "/lib/firmware")

# Fichier de firmware → paquet Debian (préfixe le plus long d'abord)
PAQUETS_FIRMWARE = [
    ("iwlwifi-", "firmware-iwlwifi"), ("intel/ibt-", "firmware-iwlwifi"), ("intel/iwlwifi", "firmware-iwlwifi"),
    ("intel/sof", "firmware-sof-signed"), ("intel/avs", "firmware-intel-sound"), ("intel/ipu", "firmware-intel-misc"),
    ("intel/vsc", "firmware-intel-misc"), ("i915/", "firmware-intel-graphics"), ("xe/", "firmware-intel-graphics"),
    ("amdgpu/", "firmware-amd-graphics"), ("radeon/", "firmware-amd-graphics"), ("amd-ucode", "amd64-microcode"),
    ("amd/", "firmware-amd-graphics"), ("nvidia/", "firmware-nvidia-graphics"),
    ("rtw88/", "firmware-realtek"), ("rtw89/", "firmware-realtek"), ("rtlwifi/", "firmware-realtek"),
    ("rtl_nic/", "firmware-realtek"), ("rtl_bt/", "firmware-realtek"), ("rtl8", "firmware-realtek"),
    ("ath", "firmware-atheros"), ("qca/", "firmware-atheros"), ("brcm/", "firmware-brcm80211"),
    ("cypress/", "firmware-brcm80211"), ("mediatek/", "firmware-mediatek"), ("mt7", "firmware-mediatek"),
    ("cirrus/", "firmware-cirrus"), ("ti-connectivity/", "firmware-ti-connectivity"),
    ("libertas/", "firmware-libertas"), ("mrvl/", "firmware-libertas"), ("qcom/", "firmware-qcom-soc"),
    ("bnx2", "firmware-bnx2"), ("tigon/", "firmware-misc-nonfree"),
]
# Paquets que le helper accepte d'installer pour un firmware (liste fermée, même motif là-bas)
NOM_FIRMWARE = re.compile(r"^(firmware-[a-z0-9-]+|bluez-firmware|intel-microcode|amd64-microcode|fwupd)$")
# Paquets qui sont des pilotes (mises à jour mises en avant) : même motif dans le helper
MOTIF_MAJ = re.compile(r"^(linux-image-[0-9a-z.+-]+|linux-headers-[0-9a-z.+-]+|firmware-[a-z0-9-]+|"
                       r"intel-microcode|amd64-microcode|bluez-firmware|nvidia-[a-z0-9-]+|libnvidia-[a-z0-9-]+|"
                       r"mesa-[a-z0-9-]+|libgl1-mesa-dri|libglx-mesa0|libegl-mesa0|libgbm1|"
                       r"intel-media-va-driver(-non-free)?|xserver-xorg-video-[a-z0-9-]+|spice-vdagent|"
                       r"qemu-guest-agent|open-vm-tools(-desktop)?)$")
GROUPES_MAJ = [("linux-", "Noyau Linux", "les pilotes intégrés : Wi-Fi, son, disques, cartes graphiques AMD et Intel"),
               ("nvidia", "Pilote NVIDIA", "carte graphique NVIDIA"),
               ("libnvidia", "Pilote NVIDIA", "carte graphique NVIDIA"),
               ("mesa", "Mesa", "OpenGL, Vulkan et accélération vidéo pour AMD et Intel"),
               ("libg", "Mesa", "OpenGL, Vulkan et accélération vidéo pour AMD et Intel"),
               ("libegl", "Mesa", "OpenGL, Vulkan et accélération vidéo pour AMD et Intel"),
               ("intel-media", "Accélération vidéo Intel", "lecture des vidéos par la carte graphique"),
               ("intel-microcode", "Microcode du processeur", "corrections de sécurité et de stabilité"),
               ("amd64-microcode", "Microcode du processeur", "corrections de sécurité et de stabilité"),
               ("firmware-", "Firmwares", "Wi-Fi, Bluetooth, son et cartes graphiques"),
               ("bluez-", "Firmwares", "Wi-Fi, Bluetooth, son et cartes graphiques"),
               ("xserver", "Pilotes X11", "affichage des sessions X11"),
               ("", "Outils de machine virtuelle", "presse-papiers partagé et taille d'écran")]


def _lspci_complet():
    """{adresse: (classe lisible, nom lisible)}."""
    try:
        r = subprocess.run(["lspci", "-D", "-mm"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return {}
    res = {}
    for l in r.stdout.splitlines():
        champs = re.findall(r'"([^"]*)"', l)
        if len(champs) >= 3:
            fab = re.sub(r"^Advanced Micro Devices.*", "AMD", champs[1].replace(" Corporation", "")
                         .replace(", Inc.", "").replace(" Co., Ltd.", "").replace(" Semiconductor", ""))
            m = re.search(r"\[([^\]]+)\]", champs[2])
            res[l.split()[0]] = (champs[0], f"{fab} {m.group(1) if m else champs[2]}".strip())
    return res


def _categorie(classe):
    for prefixe, cle, nom in CATEGORIES:
        if classe.startswith(prefixe):
            return cle, nom
    return "interne", "Contrôleurs internes"


def _module_disponible(modalias):
    if not modalias:
        return ""
    try:
        r = subprocess.run([MODPROBE, "-R", modalias], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return r.stdout.split()[0] if r.returncode == 0 and r.stdout.split() else ""


def _pilote(dossier):
    lien = os.path.join(dossier, "driver")
    return os.path.basename(os.path.realpath(lien)) if os.path.exists(lien) else ""


def appareils():
    """Tout le matériel utile : [{cle, categorie, nom, pilote, module, adresse}] (hors cartes graphiques)."""
    noms = _lspci_complet()
    res = []
    for d in sorted(glob.glob(os.path.join(RACINE, "bus/pci/devices/*"))):
        classe = _lire(os.path.join(d, "class")).removeprefix("0x")[:4]
        cle, nom_cat = _categorie(classe)
        if cle is None:
            continue
        adr = os.path.basename(d)
        pilote = _pilote(d)
        module = pilote or _module_disponible(_lire(os.path.join(d, "modalias")))
        fab = _lire(os.path.join(d, "vendor")).removeprefix("0x")
        dev = _lire(os.path.join(d, "device")).removeprefix("0x")
        res.append({"cle": cle, "categorie": nom_cat, "nom": noms.get(adr, ("", f"Appareil PCI {fab}:{dev}"))[1],
                    "pilote": pilote, "module": module, "adresse": adr})
    # Bluetooth : adaptateurs hci (souvent en USB, à l'intérieur de la carte Wi-Fi)
    vus = set()
    for h in sorted(glob.glob(os.path.join(RACINE, "class/bluetooth/hci*"))):
        dev = os.path.realpath(os.path.join(h, "device"))
        if dev in vus:
            continue
        vus.add(dev)
        usb = os.path.dirname(dev) if os.path.basename(dev).count(":") else dev
        nom = " ".join(x for x in (_lire(os.path.join(usb, "manufacturer")), _lire(os.path.join(usb, "product")))
                       if x) or "Adaptateur Bluetooth"
        pilote = _pilote(dev)
        res.append({"cle": "bluetooth", "categorie": "Bluetooth", "nom": nom, "pilote": pilote, "module": pilote,
                    "adresse": os.path.basename(h)})
    # Webcams (une entrée par caméra, pas par flux)
    noms_vus = set()
    for v in sorted(glob.glob(os.path.join(RACINE, "class/video4linux/video*"))):
        nom = _lire(os.path.join(v, "name")).split(":")[0].strip() or "Caméra"
        dev = os.path.realpath(os.path.join(v, "device"))
        if nom in noms_vus or "/pci" not in dev and "/usb" not in dev:
            continue
        noms_vus.add(nom)
        pilote = _pilote(dev)
        res.append({"cle": "webcam", "categorie": "Webcam", "nom": nom, "pilote": pilote, "module": pilote,
                    "adresse": os.path.basename(v)})
    return sorted(res, key=lambda a: (ORDRE.index(a["cle"]) if a["cle"] in ORDRE else 99, a["nom"]))


def etat_appareil(a):
    """(code, phrase) ; code ∈ ok, rien, sans_pilote, non_charge."""
    if a["pilote"]:
        return "ok", f"Pilote {a['pilote']}"
    if a["cle"] not in ESSENTIELS:
        return "rien", "Pièce interne : aucun pilote n'est nécessaire pour l'usage courant."
    if a["module"]:
        return "non_charge", (f"Le pilote {a['module']} existe mais ne s'est pas chargé : souvent un firmware "
                              "manquant (voir plus haut), ou l'appareil est désactivé.")
    return "sans_pilote", "Aucun pilote Linux connu pour cet appareil."


# --- Firmwares manquants ------------------------------------------------------------------------
def paquet_firmware(fichier):
    for prefixe, paquet in PAQUETS_FIRMWARE:
        if fichier.startswith(prefixe):
            return paquet
    return "firmware-misc-nonfree"


def _firmware_present(fichier):
    base = os.path.join(FIRMWARE, fichier)
    return any(os.path.exists(base + ext) for ext in ("", ".xz", ".zst"))


def _firmwares_du_module(module):
    try:
        r = subprocess.run([MODINFO, "-F", "firmware", module], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return []
    return [l.strip() for l in r.stdout.splitlines() if l.strip()]


def _echecs_journal():
    """Fichiers que le noyau n'a pas trouvés à ce démarrage (si le journal est lisible : groupe adm)."""
    try:
        r = subprocess.run(["journalctl", "-k", "-b", "-q", "--no-pager", "-o", "cat"], capture_output=True,
                           text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return set()
    res = set()
    for l in r.stdout.splitlines():
        m = re.search(r"Direct firmware load for (\S+) failed|firmware: failed to load (\S+)", l)
        if m:
            res.add((m.group(1) or m.group(2)).rstrip(":"))
    return res


def firmwares_manquants(liste_appareils=None, cartes_=None):
    """[{paquet, appareils: [noms], fichiers: [...], installe}] des firmwares qui manquent au matériel présent."""
    liste_appareils = appareils() if liste_appareils is None else liste_appareils
    cartes_ = cartes() if cartes_ is None else cartes_
    par_paquet = {}

    def noter(fichier, nom):
        p = paquet_firmware(fichier)
        e = par_paquet.setdefault(p, {"paquet": p, "appareils": [], "fichiers": []})
        if nom and nom not in e["appareils"]:
            e["appareils"].append(nom)
        if fichier not in e["fichiers"]:
            e["fichiers"].append(fichier)
    tous = [(a["module"], a["nom"]) for a in liste_appareils if a.get("module")] + \
           [(c["pilote"], c["nom"]) for c in cartes_ if c.get("pilote") and c["pilote"] not in ("nvidia", "nouveau")]
    for module, nom in tous:
        fichiers = _firmwares_du_module(module)
        # Le module demande des firmwares et AUCUN n'est installé : le paquet manque
        if fichiers and not any(_firmware_present(f) for f in fichiers):
            noter(fichiers[0], nom)
    for f in _echecs_journal():
        if not _firmware_present(f):
            noter(f, "")
    if not par_paquet:
        return []
    installes = _installes(list(par_paquet))
    return [dict(v, installe=v["paquet"] in installes) for v in par_paquet.values()]


# --- Processeur -----------------------------------------------------------------------------------
def microcode():
    """{fabricant, nom, paquet, installe, revision} du processeur."""
    info = {}
    try:
        with open("/proc/cpuinfo") as f:
            for l in f:
                if ":" in l:
                    k, v = (x.strip() for x in l.split(":", 1))
                    info.setdefault(k, v)
                if not l.strip() and info:
                    break
    except OSError:
        pass
    fab = info.get("vendor_id", "")
    paquet = {"GenuineIntel": "intel-microcode", "AuthenticAMD": "amd64-microcode"}.get(fab)
    nom = re.sub(r"\s+", " ", info.get("model name", "Processeur")).replace("(R)", "").replace("(TM)", "")
    return {"fabricant": fab, "nom": nom, "paquet": paquet, "revision": info.get("microcode", ""),
            "installe": bool(paquet) and paquet in _installes([paquet])}


# --- Mises à jour de pilotes ----------------------------------------------------------------------
def mises_a_jour():
    """[{paquet, avant, apres}] des pilotes à mettre à jour, d'après les listes APT déjà téléchargées
    (la recherche de Mise à jour, ou le bouton « Vérifier » de la page, les rafraîchit)."""
    try:
        r = subprocess.run(["apt-get", "-s", "-o", "Debug::NoLocking=1", "dist-upgrade"], capture_output=True,
                           text=True, timeout=90, env={**os.environ, "LC_ALL": "C"})
    except (OSError, subprocess.TimeoutExpired):
        return []
    res = []
    for l in r.stdout.splitlines():
        m = re.match(r"Inst (\S+) (?:\[(\S+)\] )?\((\S+)", l)
        if m and MOTIF_MAJ.match(m.group(1)):
            res.append({"paquet": m.group(1), "avant": m.group(2) or "", "apres": m.group(3)})
    return res


def groupes_maj(maj):
    """[(titre, description, [paquets], version)] : les mises à jour regroupées pour l'affichage."""
    groupes = {}
    for m in maj:
        titre, desc = next((t, d) for p, t, d in GROUPES_MAJ if m["paquet"].startswith(p))
        g = groupes.setdefault(titre, [titre, desc, [], ""])
        g[2].append(m["paquet"])
        if m["paquet"].startswith(("linux-image-", "nvidia-driver", "mesa-vulkan", "intel-microcode",
                                   "amd64-microcode", "libgl1-mesa-dri")) or not g[3]:
            g[3] = m["apres"]
    return [tuple(g) for g in groupes.values()]


def micrologiciels():
    """Micrologiciels (BIOS/UEFI, SSD, Thunderbolt…) qui ont une mise à jour, d'après fwupd :
    [{nom, fabricant, version, nouvelle, resume}] ; None si fwupd n'est pas installé."""
    import json
    if not os.path.exists("/usr/bin/fwupdmgr"):
        return None
    try:
        r = subprocess.run(["fwupdmgr", "get-updates", "--json", "--no-unreported-check"], capture_output=True,
                           text=True, timeout=60)
        d = json.loads(r.stdout or "{}")
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return []
    res = []
    for dev in d.get("Devices") or []:
        rel = (dev.get("Releases") or [{}])[0]
        res.append({"nom": dev.get("Name") or "Micrologiciel", "fabricant": dev.get("Vendor") or "",
                    "version": dev.get("Version") or "", "nouvelle": rel.get("Version") or "",
                    "resume": rel.get("Summary") or ""})
    return res


def bios():
    """Version du BIOS/UEFI (affichage)."""
    v, date = _lire(os.path.join(RACINE, "class/dmi/id/bios_version")), _lire(os.path.join(RACINE, "class/dmi/id/bios_date"))
    return f"{v} du {date}" if v and date else v


def commande_helper(*args):
    return ["pkexec", "/usr/libexec/nounoursos/nounoursos-root-helper", "pilotes", *args]


def analyse():
    """Tout ce qu'affiche la page Pilotes, en une fois (quelques secondes : à lancer dans un fil)."""
    cs = cartes()
    aps = appareils()
    return {"cartes": [(c, etat(c)) for c in cs], "appareils": [(a, etat_appareil(a)) for a in aps],
            "firmwares": [f for f in firmwares_manquants(aps, cs) if not f["installe"]],
            "microcode": microcode(), "maj": mises_a_jour(), "micrologiciels": micrologiciels(),
            "bios": bios()}


def _proposer(titre, texte, bouton="Installer"):
    try:
        r = subprocess.run(["notify-send", "-a", "Pilotes", "-i", "video-display",
                            f"--action=voir={bouton}", "--action=jamais=Ne plus proposer", "--wait",
                            titre, texte], capture_output=True, text=True, timeout=600)
    except (OSError, subprocess.TimeoutExpired):
        return 0
    if r.stdout.strip() == "voir":
        subprocess.Popen(["nounoursos-parametres", "pilotes"])
    elif r.stdout.strip() == "jamais":
        from . import write_conf
        write_conf("pilotes.conf", {"proposer": "false"})
    return 0


def main(argv=None):
    """nounoursos-pilotes [--verifier] : tout le matériel et ses pilotes ; --verifier notifie à la connexion
    s'il manque un pilote ou un firmware, ou si une mise à jour de pilote est disponible."""
    import sys
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--verifier"]:
        if session_live():
            return 0
        from . import read_conf
        if read_conf("pilotes.conf", {"proposer": "true"}).get("proposer") != "true":
            return 0
        manque = a_installer()
        if manque:
            noms = ", ".join(c["nom"] for c in cartes() if c["famille"] in manque)
            return _proposer("Pilote graphique à installer", noms + " : un pilote peut être installé pour de "
                             "meilleures performances.")
        firmwares = [f for f in firmwares_manquants() if not f["installe"]]
        if firmwares:
            noms = ", ".join(n for f in firmwares for n in f["appareils"]) or "un appareil"
            return _proposer("Firmware manquant", f"{noms} : il manque un firmware pour bien fonctionner.")
        # Mises à jour de pilotes : une seule notification par ensemble de versions
        maj = mises_a_jour()
        cle = ",".join(sorted(f"{m['paquet']}={m['apres']}" for m in maj))
        deja = os.path.join(os.environ.get("XDG_CACHE_HOME", os.path.expanduser("~/.cache")), "nounoursos",
                            "pilotes-maj-vues")
        if maj and _lire(deja) != cle:
            os.makedirs(os.path.dirname(deja), exist_ok=True)
            with open(deja, "w") as f:
                f.write(cle)
            titres = ", ".join(g[0] for g in groupes_maj(maj))
            return _proposer("Mise à jour de pilote", f"{titres} : une nouvelle version est disponible.",
                             bouton="Mettre à jour")
        return 0
    a = analyse()
    for c, (code, phrase) in a["cartes"]:
        print(f"Carte graphique  {c['nom']}  [pilote : {c['pilote'] or 'aucun'}]  {code} : {phrase}")
    for x, (code, phrase) in a["appareils"]:
        print(f"{x['categorie']}  {x['nom']}  {code} : {phrase}")
    for f in a["firmwares"]:
        print(f"Firmware manquant : {f['paquet']} ({', '.join(f['appareils']) or ', '.join(f['fichiers'][:3])})")
    mc = a["microcode"]
    if mc["paquet"]:
        print(f"Processeur  {mc['nom']}  microcode {mc['revision']} ({mc['paquet']} "
              f"{'installé' if mc['installe'] else 'absent'})")
    for titre, _desc, paquets, version in groupes_maj(a["maj"]):
        print(f"Mise à jour : {titre} → {version} ({' '.join(paquets)})")
    for m in a["micrologiciels"] or []:
        print(f"Micrologiciel : {m['nom']} {m['version']} → {m['nouvelle']}")
    return 0
