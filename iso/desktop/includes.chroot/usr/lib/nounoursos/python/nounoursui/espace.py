"""Services NounoursAccount de NounoursOS (4.1). N'importe pas Qt.

- Espace du compte : `?r=me/hub` (notifications, messages privés, défis de la semaine, agenda, direct,
  serveur NewSky, reprise NounoursTV, pièces), gardé en cache pour un affichage immédiat.
- Notifications du compte sur le bureau : le minuteur `nounoursos-compte.timer` relève le compte et
  affiche ce qui est nouveau (notifications, messages, direct qui commence).
- Mes appareils : chaque PC connecté se déclare dans le document de préférences
  « nounoursos-appareils » (nom, modèle, édition, version, mises à jour en attente, place libre).
- Envoyer à mes appareils : un texte ou un lien, déposé dans « nounoursos-envoi » et affiché en
  notification sur l'appareil choisi au passage suivant de son minuteur.
- Mes applications : la liste des applications du Magasin et de Flathub de chaque PC
  (« nounoursos-applis »), pour les réinstaller d'un clic sur un autre.
- Photo de session : l'avatar du compte devient la photo de l'utilisateur (AccountsService).

Ces documents passent par `prefs/get|put` (un document JSON par compte et par application, 64 Kio max,
version pour les écritures concurrentes). Jamais de secret : pas de mot de passe, pas de fichier.
"""
import copy
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import time
import uuid

from . import compte as C

HUB = os.path.join(C.CACHE_DIR, "compte-hub.json")
VUS = os.path.join(C.CACHE_DIR, "compte-vus.json")
RECUS = os.path.join(os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share")), "nounoursos",
                     "recus.json")
REGLAGES = os.path.join(C.CONFIG_DIR, "compte-services.json")
DEFAUTS = {"notifications": True, "appareil": True, "applis": True, "recevoir": True}

APP_APPAREILS = "nounoursos-appareils"
APP_ENVOI = "nounoursos-envoi"
APP_APPLIS = "nounoursos-applis"
MAX_TEXTE = 2000
MAX_PAR_APPAREIL = 20
OUBLI_APPAREIL = 180 * 86400     # un appareil muet depuis 6 mois disparaît de la liste
INTERVALLE_HUB = 10 * 60


# --- Réglages ---------------------------------------------------------------------------------
def reglages():
    try:
        with open(REGLAGES) as f:
            d = json.load(f)
        return {**DEFAUTS, **{k: bool(v) for k, v in d.items() if k in DEFAUTS}}
    except (OSError, ValueError):
        return dict(DEFAUTS)


def regler(cle, valeur):
    r = reglages()
    r[cle] = bool(valeur)
    _ecrire_json(REGLAGES, r)


def _lire_json(chemin, defaut):
    try:
        with open(chemin, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return defaut


def _ecrire_json(chemin, donnees):
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    tmp = chemin + ".tmp"
    ancien = os.umask(0o077)
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(donnees, f, ensure_ascii=False)
        os.replace(tmp, chemin)
    finally:
        os.umask(ancien)


def _jeton():
    jeton = (C.lire() or {}).get("token")
    if not jeton:
        raise C.ErreurCompte("Connectez-vous à NounoursAccount d'abord.")
    return jeton


# --- Cet appareil ------------------------------------------------------------------------------
def id_appareil():
    """Identifiant stable et anonyme de ce PC (jamais le machine-id lui-même)."""
    for chemin in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
        try:
            with open(chemin) as f:
                mid = f.read().strip()
            if mid:
                return hashlib.sha256(("nounoursos-appareil:" + mid).encode()).hexdigest()[:16]
        except OSError:
            pass
    return hashlib.sha256(("nounoursos-appareil:" + socket.gethostname()).encode()).hexdigest()[:16]


def _lire(chemin):
    try:
        with open(chemin) as f:
            return f.read().strip()
    except OSError:
        return ""


def _modele():
    fab = _lire("/sys/class/dmi/id/sys_vendor")
    nom = _lire("/sys/class/dmi/id/product_name")
    if nom.lower() in ("", "to be filled by o.e.m.", "system product name", "default string"):
        nom = _lire("/sys/class/dmi/id/board_name")
    if fab.lower() in ("to be filled by o.e.m.", "system manufacturer", "default string"):
        fab = ""
    if fab.upper() == "LENOVO" and _lire("/sys/class/dmi/id/product_version"):
        nom = _lire("/sys/class/dmi/id/product_version")      # product_name = référence interne chez Lenovo
    fab = {"micro-star international co., ltd.": "MSI", "asustek computer inc.": "ASUS", "lenovo": "Lenovo",
           "hewlett-packard": "HP", "dell inc.": "Dell", "acer": "Acer"}.get(fab.lower(), fab)
    fab = re.sub(r",? (Co\.,? )?(Ltd\.?|Inc\.?|Corporation|GmbH)$", "", fab)
    texte = f"{fab} {nom}".strip() if nom and fab and not nom.lower().startswith(fab.lower()) else (nom or fab)
    return texte[:80] or "Ordinateur"


def _type_appareil():
    chassis = _lire("/sys/class/dmi/id/chassis_type")
    if os.path.exists("/sys/class/power_supply/BAT0") or chassis in ("8", "9", "10", "14", "31", "32"):
        return "portable"
    return "fixe"


def _mises_a_jour_en_attente():
    """Nombre de paquets à mettre à jour d'après les listes APT déjà téléchargées (sans root)."""
    try:
        r = subprocess.run(["apt-get", "-s", "-o", "Debug::NoLocking=1", "dist-upgrade"], capture_output=True,
                           text=True, timeout=60, env={**os.environ, "LC_ALL": "C"})
    except (OSError, subprocess.TimeoutExpired):
        return None
    return sum(1 for l in r.stdout.splitlines() if l.startswith("Inst "))


def _espace_libre():
    try:
        s = os.statvfs(os.path.expanduser("~"))
        return round(s.f_bavail * s.f_frsize / 1e9, 1), round(s.f_blocks * s.f_frsize / 1e9, 1)
    except OSError:
        return None, None


def cet_appareil():
    from . import os_release
    info = os_release()
    libre, total = _espace_libre()
    return {"nom": socket.gethostname()[:60], "modele": _modele(), "type": _type_appareil(),
            "systeme": info.get("PRETTY_NAME", "NounoursOS")[:60], "version": info.get("VERSION_ID", ""),
            "maj": _mises_a_jour_en_attente(), "libre_go": libre, "total_go": total, "vu": int(time.time())}


# --- Documents de préférences ------------------------------------------------------------------
def _get(app, jeton):
    d = C._appel(f"prefs/get&app={app}", jeton=jeton)
    data = d.get("data")
    return (data if isinstance(data, dict) else {}), int(d.get("version") or 0)


def _modifier(app, fonction, jeton=None, essais=3):
    """Lit le document `app`, le passe à `fonction` (qui renvoie le nouveau contenu), l'écrit.
    Si un autre appareil a écrit entre-temps (409), recommence avec la version à jour."""
    jeton = jeton or _jeton()
    for i in range(essais):
        data, version = _get(app, jeton)
        nouveau = fonction(copy.deepcopy(data))
        if nouveau is None or nouveau == data:
            return data
        try:
            C._appel("prefs/put", {"app": app, "data": nouveau, "base_version": version,
                                   "by": socket.gethostname()[:80]}, jeton=jeton)
            return nouveau
        except C.ErreurCompte as e:
            if "autre appareil" not in str(e) or i == essais - 1:
                raise
    return None


# --- Espace du compte (me/hub) -----------------------------------------------------------------
def hub_cache():
    return _lire_json(HUB, None)


def hub(jeton=None):
    """Relève l'espace du compte et le garde en cache."""
    r = C._appel("me/hub", jeton=jeton or _jeton(), delai=20)
    r["_quand"] = int(time.time())
    _ecrire_json(HUB, r)
    return r


def marquer_lu(jeton=None):
    C._appel("me/read", {}, jeton=jeton or _jeton())
    h = hub_cache()
    if h and isinstance(h.get("notifications"), dict):
        h["notifications"]["unread"] = 0
        for n in h["notifications"].get("items") or []:
            n["read"] = True
        _ecrire_json(HUB, h)


# --- Mes appareils -----------------------------------------------------------------------------
def declarer(jeton=None):
    """Met à jour la fiche de ce PC dans « nounoursos-appareils » et oublie les appareils très anciens."""
    moi, fiche = id_appareil(), cet_appareil()

    def maj(d):
        d[moi] = fiche
        limite = time.time() - OUBLI_APPAREIL
        return {k: v for k, v in d.items() if isinstance(v, dict) and v.get("vu", 0) > limite}
    return _modifier(APP_APPAREILS, maj, jeton)


def appareils(jeton=None):
    """[{id, nom, modele, systeme, version, maj, libre_go, vu, moi}] du plus récent au plus ancien."""
    data, _ = _get(APP_APPAREILS, jeton or _jeton())
    moi = id_appareil()
    res = [{**v, "id": k, "moi": k == moi} for k, v in data.items() if isinstance(v, dict)]
    return sorted(res, key=lambda a: (not a["moi"], -a.get("vu", 0)))


def oublier(ident, jeton=None):
    """Retire un appareil de la liste (et ses messages, et sa liste d'applications)."""
    for app in (APP_APPAREILS, APP_ENVOI, APP_APPLIS):
        _modifier(app, lambda d: {k: v for k, v in d.items() if k != ident}, jeton)


def il_y_a(quand):
    if not quand:
        return "jamais"
    s = max(0, time.time() - quand)
    if s < 120:
        return "à l'instant"
    if s < 3600:
        return f"il y a {int(s // 60)} min"
    if s < 86400:
        return f"il y a {int(s // 3600)} h"
    j = int(s // 86400)
    return "hier" if j == 1 else f"il y a {j} jours"


def resume_appareil(a):
    """Une phrase sur l'état d'un appareil, pour la liste."""
    morceaux = [a.get("systeme") or "NounoursOS"]
    if a.get("maj"):
        morceaux.append(f"{a['maj']} mise{'s' if a['maj'] > 1 else ''} à jour en attente")
    elif a.get("maj") == 0:
        morceaux.append("à jour")
    if a.get("libre_go") is not None and a.get("total_go"):
        if a["libre_go"] < max(5, a["total_go"] * 0.05):
            morceaux.append(f"presque plein ({a['libre_go']:g} Go libres)".replace('.', ','))
        else:
            morceaux.append(f"{a['libre_go']:g} Go libres".replace('.', ','))
    morceaux.append("cet ordinateur" if a.get("moi") else "vu " + il_y_a(a.get("vu")))
    return " · ".join(morceaux)


# --- Envoyer à mes appareils -------------------------------------------------------------------
def envoyer(destination, texte, jeton=None):
    """Dépose `texte` pour l'appareil `destination` (son id, ou « tous » = tous les autres)."""
    texte = (texte or "").strip()
    if not texte:
        raise C.ErreurCompte("Rien à envoyer.")
    if len(texte) > MAX_TEXTE:
        raise C.ErreurCompte(f"Texte trop long ({MAX_TEXTE} caractères au plus).")
    jeton = jeton or _jeton()
    moi = id_appareil()
    if destination == "tous":
        cibles = [a["id"] for a in appareils(jeton) if not a["moi"]]
        if not cibles:
            raise C.ErreurCompte("Aucun autre appareil n'est connecté à votre compte.")
    else:
        cibles = [destination]
    message = {"id": uuid.uuid4().hex[:12], "de": moi, "de_nom": socket.gethostname()[:60], "texte": texte,
               "quand": int(time.time())}

    def ajout(d):
        for c in cibles:
            boite = [m for m in d.get(c, []) if isinstance(m, dict)]
            d[c] = (boite + [message])[-MAX_PAR_APPAREIL:]
        return d
    _modifier(APP_ENVOI, ajout, jeton)
    return len(cibles)


def relever(jeton=None):
    """Messages en attente pour ce PC : les retire du compte, les garde dans RECUS. Renvoie les nouveaux."""
    jeton = jeton or _jeton()
    moi = id_appareil()
    data, _ = _get(APP_ENVOI, jeton)
    nouveaux = [m for m in data.get(moi, []) if isinstance(m, dict) and m.get("texte")]
    if not nouveaux:
        return []
    ids = {m.get("id") for m in nouveaux}
    _modifier(APP_ENVOI, lambda d: {**d, moi: [m for m in d.get(moi, []) if m.get("id") not in ids]}
              if d.get(moi) else None, jeton)
    recus = recus_liste()
    deja = {m.get("id") for m in recus}
    nouveaux = [m for m in nouveaux if m.get("id") not in deja]
    _ecrire_json(RECUS, (recus + nouveaux)[-50:])
    return nouveaux


def recus_liste():
    r = _lire_json(RECUS, [])
    return r if isinstance(r, list) else []


def effacer_recus():
    _ecrire_json(RECUS, [])


def est_lien(texte):
    return bool(re.fullmatch(r"https?://\S+", (texte or "").strip()))


def copier(texte):
    """Copie dans le presse-papiers (Wayland, sinon X11, sinon Klipper)."""
    for cmd in (["wl-copy"], ["xclip", "-selection", "clipboard"], ["xsel", "-ib"]):
        if shutil.which(cmd[0]):
            try:
                subprocess.run(cmd, input=texte, text=True, timeout=5)
                return True
            except (OSError, subprocess.TimeoutExpired):
                continue
    try:
        subprocess.run(["qdbus6", "org.kde.klipper", "/klipper", "setClipboardContents", texte], timeout=5,
                       capture_output=True)
        return True
    except (OSError, subprocess.TimeoutExpired):
        return False


# --- Mes applications --------------------------------------------------------------------------
def applis_locales():
    """{apt: [...], flatpak: [...]} : applications du Magasin installées ici, et celles de Flathub."""
    from . import magasin as M
    cat = M.charger_catalogue().get("applis", [])
    noms = [a["apt"] for a in cat if a.get("apt") and not a.get("flatpak")]
    apt = sorted(M.paquets_installes(noms))
    flat = sorted(M.flatpaks_installes())
    return {"apt": apt[:300], "flatpak": flat[:300]}


def publier_applis(jeton=None):
    moi = id_appareil()
    fiche = {**applis_locales(), "nom": socket.gethostname()[:60], "quand": int(time.time())}

    def maj(d):
        ancien = d.get(moi) or {}
        if ancien.get("apt") == fiche["apt"] and ancien.get("flatpak") == fiche["flatpak"]:
            return None
        d[moi] = fiche
        return d
    return _modifier(APP_APPLIS, maj, jeton)


def applis_des_appareils(jeton=None):
    """{id: {nom, apt, flatpak, quand}} des autres PC."""
    data, _ = _get(APP_APPLIS, jeton or _jeton())
    moi = id_appareil()
    return {k: v for k, v in data.items() if k != moi and isinstance(v, dict)}


def applis_manquantes(fiche):
    """Ce qu'il faudrait installer ici pour retrouver les applications de `fiche`."""
    from . import magasin as M
    nom_ok = M.NOM_PAQUET.match
    apt = [p for p in fiche.get("apt") or [] if isinstance(p, str) and nom_ok(p)]
    flat = [p for p in fiche.get("flatpak") or [] if isinstance(p, str) and M.NOM_FLATPAK.match(p)]
    deja_apt, deja_flat = M.paquets_installes(apt), M.flatpaks_installes()
    return {"apt": [p for p in apt if p not in deja_apt], "flatpak": [p for p in flat if p not in deja_flat]}


def noms_applis(manque):
    """Noms lisibles (catalogue du Magasin) des paquets et Flatpak de `manque`."""
    from . import magasin as M
    cat = M.charger_catalogue().get("applis", [])
    par_apt = {a["apt"]: a.get("nom") for a in cat if a.get("apt")}
    par_flat = {a["flatpak"]: a.get("nom") for a in cat if a.get("flatpak")}
    return [par_apt.get(p) or p for p in manque.get("apt", [])] + \
           [par_flat.get(p) or p.rsplit(".", 1)[-1] for p in manque.get("flatpak", [])]


# --- Photo de session --------------------------------------------------------------------------
def photo_de_session():
    """L'avatar du compte devient la photo de l'utilisateur (menu, écran de connexion, verrouillage)."""
    if not os.path.exists(C.AVATAR):
        user = C.utilisateur()
        if not user or not C.telecharger_avatar(user):
            raise C.ErreurCompte("Votre compte n'a pas de photo de profil.")
    face = os.path.expanduser("~/.face.icon")
    try:
        from PIL import Image          # facultatif : recadrage carré 256 px
        im = Image.open(C.AVATAR).convert("RGBA")
        c = min(im.size)
        im = im.crop(((im.width - c) // 2, (im.height - c) // 2, (im.width + c) // 2, (im.height + c) // 2))
        im.resize((256, 256)).save(face, "PNG")
    except Exception:
        shutil.copyfile(C.AVATAR, face)
    os.chmod(face, 0o644)
    # AccountsService : un utilisateur peut changer sa propre photo sans mot de passe
    try:
        subprocess.run(["gdbus", "call", "--system", "-d", "org.freedesktop.Accounts",
                        "-o", f"/org/freedesktop/Accounts/User{os.getuid()}",
                        "-m", "org.freedesktop.Accounts.User.SetIconFile", face],
                       capture_output=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        pass
    return face


# --- Minuteur ----------------------------------------------------------------------------------
def _notifier_detache(args):
    """Lance une notification qui attend la réponse, hors du service du minuteur (qui s'arrête)."""
    if shutil.which("systemd-run"):
        try:
            if subprocess.run(["systemd-run", "--user", "--collect", "--quiet", "--", *args],
                              capture_output=True, timeout=15).returncode == 0:
                return
        except (OSError, subprocess.TimeoutExpired):
            pass
    subprocess.Popen(args, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _vus():
    v = _lire_json(VUS, {})
    return v if isinstance(v, dict) else {}


def nouveautes_hub(h, vus):
    """[(titre, texte, url)] de ce qui est nouveau depuis la dernière relève ; met `vus` à jour."""
    res = []
    premiere = "notifs" not in vus
    deja = set(vus.get("notifs", []))
    items = ((h.get("notifications") or {}).get("items") or [])
    for n in items:
        if not n.get("read") and n.get("id") not in deja and not premiere:
            res.append((n.get("title") or "NounoursAccount", n.get("body") or "", n.get("url")))
    vus["notifs"] = sorted(deja | {n.get("id") for n in items if n.get("id") is not None})[-200:]
    nb_msg = int((h.get("messages") or {}).get("unread") or 0)
    if nb_msg > int(vus.get("messages", 0)) and not premiere:
        res.append(("Messages", f"{nb_msg} message{'s' if nb_msg > 1 else ''} non lu{'s' if nb_msg > 1 else ''} "
                    "sur votre compte.", (h.get("messages") or {}).get("url")))
    vus["messages"] = nb_msg
    direct = bool((h.get("live") or {}).get("live"))
    if direct and not vus.get("direct") and not premiere:
        res.append(("En direct", (h.get("live") or {}).get("title") or "Le direct vient de commencer.",
                    (h.get("live") or {}).get("url")))
    vus["direct"] = direct
    return res


def tache():
    """Passage du minuteur (toutes les 5 minutes) : messages reçus, fiche de l'appareil, espace du compte."""
    d = C.lire()
    if not d.get("token"):
        return "Pas connecté."
    jeton, r, vus = d["token"], reglages(), _vus()
    faits = []
    if r["recevoir"]:
        for m in relever(jeton):
            _notifier_detache(["nounoursos-compte", "afficher", m["id"]])
            faits.append("message reçu")
    maintenant = time.time()
    if r["appareil"] and maintenant - vus.get("declare", 0) > 30 * 60:
        declarer(jeton)
        vus["declare"] = int(maintenant)
        faits.append("appareil déclaré")
    if r["applis"] and maintenant - vus.get("applis", 0) > 6 * 3600:
        publier_applis(jeton)
        vus["applis"] = int(maintenant)
    if maintenant - vus.get("hub", 0) > INTERVALLE_HUB:
        try:
            h = hub(jeton)
        except C.ErreurCompte:
            h = None
        if h:
            vus["hub"] = int(maintenant)
            for titre, texte, url in nouveautes_hub(h, vus):
                if r["notifications"]:
                    _notifier_detache(["nounoursos-compte", "notifier", titre, texte, url or ""])
                    faits.append("notification")
    _ecrire_json(VUS, vus)
    return ", ".join(faits) or "Rien de nouveau."


def afficher(ident):
    """Notification d'un message reçu, avec Ouvrir (lien) ou Copier (texte)."""
    m = next((x for x in recus_liste() if x.get("id") == ident), None)
    if not m:
        return
    lien = est_lien(m["texte"])
    action = "--action=ouvrir=Ouvrir" if lien else "--action=copier=Copier"
    try:
        rep = subprocess.run(["notify-send", "-a", "NounoursAccount", "-i", "document-send", action, "--wait",
                              f"Envoyé depuis {m.get('de_nom') or 'un autre appareil'}", m["texte"][:400]],
                             capture_output=True, text=True, timeout=3600).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return
    if rep == "ouvrir":
        subprocess.Popen(["xdg-open", m["texte"].strip()], start_new_session=True)
    elif rep == "copier":
        copier(m["texte"])


def notifier(titre, texte, url=""):
    args = ["notify-send", "-a", "NounoursAccount", "-i", "user-identity", "--wait"]
    if url.startswith(("https://", "http://")):
        args.append("--action=ouvrir=Ouvrir")
    try:
        rep = subprocess.run(args + [titre, texte[:400]], capture_output=True, text=True,
                             timeout=3600).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return
    if rep == "ouvrir":
        subprocess.Popen(["xdg-open", url], start_new_session=True)
