"""Pilotes graphiques : détecter la ou les cartes graphiques et installer ce qui leur manque.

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


def main(argv=None):
    """nounoursos-pilotes [--verifier] : liste ; --verifier notifie s'il manque un pilote (à la connexion)."""
    import sys
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--verifier"]:
        if session_live():
            return 0
        from . import read_conf
        if read_conf("pilotes.conf", {"proposer": "true"}).get("proposer") != "true":
            return 0
        manque = a_installer()
        if not manque:
            return 0
        noms = ", ".join(c["nom"] for c in cartes() if c["famille"] in manque)
        try:
            r = subprocess.run(["notify-send", "-a", "Pilotes graphiques", "-i", "video-display",
                                "--action=voir=Installer", "--action=jamais=Ne plus proposer", "--wait",
                                "Pilote graphique à installer", noms + " : un pilote peut être installé pour de "
                                "meilleures performances."], capture_output=True, text=True, timeout=600)
        except (OSError, subprocess.TimeoutExpired):
            return 0
        if r.stdout.strip() == "voir":
            subprocess.Popen(["nounoursos-parametres", "pilotes"])
        elif r.stdout.strip() == "jamais":
            from . import write_conf
            write_conf("pilotes.conf", {"proposer": "false"})
        return 0
    for c in cartes():
        code, phrase = etat(c)
        print(f"{c['adresse']}  {c['nom']}  [pilote : {c['pilote'] or 'aucun'}]  {code} : {phrase}")
    return 0
