"""Assistant Nounours : compréhension des demandes en français, 100 % locale.

`comprendre(phrase)` renvoie une Reponse : le texte à afficher et, s'il y a lieu, la commande à lancer.
Rien n'est exécuté ici (tests faciles) : c'est `executer()` qui lance. Quand aucune règle ne
correspond, l'assistant peut demander à une IA locale (Ollama, si elle tourne sur la machine) ;
aucune phrase ne quitte l'ordinateur.
"""
import ast
import glob
import json
import operator
import os
import re
import shutil
import subprocess
import time
import unicodedata
import urllib.request
from configparser import ConfigParser
from dataclasses import dataclass, field

OLLAMA = "http://127.0.0.1:11434"
CONF = os.path.expanduser("~/.config/nounoursos/assistant.json")
CONSIGNE = ("Tu es Nounours, l'assistant de NounoursOS (Linux basé sur Debian 13, bureau KDE Plasma). "
            "Réponds en français, brièvement et simplement, en tutoyant. Si on te demande une action sur "
            "l'ordinateur que tu ne peux pas faire, explique où la trouver dans Paramètres.")

PAGES = {  # mots → page de Paramètres
    "wifi": "wifi", "wi-fi": "wifi", "bluetooth": "bluetooth", "reseau": "reseau", "son": "son",
    "ecran": "ecrans", "ecrans": "ecrans", "affichage": "ecrans", "fond": "fond", "fond d'ecran": "fond",
    "theme": "themes", "themes": "themes", "apparence": "apparence", "notifications": "notifications",
    "mise a jour": "maj", "mises a jour": "maj", "sauvegarde": "sauvegarde", "capsule": "capsule",
    "pare-feu": "parefeu", "parefeu": "parefeu", "controle parental": "parental", "parental": "parental",
    "bureau a distance": "distance", "empreinte": "empreinte", "clavier": "clavier", "souris": "souris",
    "imprimante": "imprimantes", "imprimantes": "imprimantes", "energie": "energie", "batterie": "energie",
    "compte": "compte", "nounoursaccount": "compte", "coffre": "coffre", "coffre-fort": "coffre",
    "point d'acces": "pointacces", "partage de connexion": "pointacces", "fonctions": "fonctions",
    "a propos": "apropos", "mode jeu": "jeu", "automatisations": "automatisations",
}

SUGGESTIONS = ["Mets le son à 30 %", "Active le mode sombre", "Ouvre Firefox", "Coupe le Wi-Fi",
               "Minuteur de 10 minutes", "Combien font 15 % de 80 ?", "Il reste combien de batterie ?",
               "Installe Discord", "Sauvegarde maintenant", "Ne pas déranger"]


@dataclass
class Reponse:
    texte: str
    cmd: list = field(default_factory=list)       # commande à lancer (liste d'arguments)
    minuteur: int = 0                              # secondes, pour « minuteur de … »
    ia: bool = False                               # à envoyer à l'IA locale


def normaliser(t):
    t = unicodedata.normalize("NFD", t.lower().strip())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = t.replace("’", "'").replace("œ", "oe")
    return re.sub(r"\s+", " ", re.sub(r"[?!.]+$", "", t)).strip()


# --- calcul sans eval ------------------------------------------------------------------------
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.Pow: operator.pow, ast.Mod: operator.mod, ast.USub: operator.neg, ast.UAdd: operator.pos}


def _calc(noeud):
    if isinstance(noeud, ast.Expression):
        return _calc(noeud.body)
    if isinstance(noeud, ast.Constant) and isinstance(noeud.value, (int, float)):
        return noeud.value
    if isinstance(noeud, ast.BinOp) and type(noeud.op) in _OPS:
        g, d = _calc(noeud.left), _calc(noeud.right)
        if isinstance(noeud.op, ast.Pow) and abs(d) > 100:
            raise ValueError("trop grand")
        return _OPS[type(noeud.op)](g, d)
    if isinstance(noeud, ast.UnaryOp) and type(noeud.op) in _OPS:
        return _OPS[type(noeud.op)](_calc(noeud.operand))
    raise ValueError("expression refusée")


def calculer(expr):
    e = expr.replace(",", ".").replace("x", "*").replace("×", "*").replace("÷", "/").replace("^", "**")
    e = re.sub(r"\bfois\b", "*", e)
    e = re.sub(r"\b(plus)\b", "+", e)
    e = re.sub(r"\b(moins)\b", "-", e)
    e = re.sub(r"\b(divise par|sur)\b", "/", e)
    e = re.sub(r"(\d+(?:\.\d+)?)\s*% de\s*(\d+(?:\.\d+)?)", r"(\1/100*\2)", e)
    if not re.fullmatch(r"[\d\s.+\-*/()%]+", e):
        raise ValueError("pas un calcul")
    v = _calc(ast.parse(e, mode="eval"))
    return int(v) if isinstance(v, float) and v.is_integer() else round(v, 6)


def nombre_fr(v):
    return f"{v:,}".replace(",", " ").replace(".", ",") if isinstance(v, int) else str(v).replace(".", ",")


# --- applications --------------------------------------------------------------------------
def applis():
    """{nom normalisé: chemin .desktop} pour les applis visibles du menu."""
    dossiers = [os.path.expanduser("~/.local/share/applications"), "/usr/share/applications",
                os.path.expanduser("~/.local/share/flatpak/exports/share/applications"),
                "/var/lib/flatpak/exports/share/applications"]
    res = {}
    for d in dossiers:
        for f in glob.glob(os.path.join(d, "*.desktop")):
            cp = ConfigParser(interpolation=None, strict=False)
            try:
                cp.read(f, encoding="utf-8")
                e = cp["Desktop Entry"]
            except Exception:
                continue
            if e.get("NoDisplay", "false") == "true" or e.get("Type") != "Application":
                continue
            for cle in ("Name[fr]", "Name", "GenericName[fr]"):
                if e.get(cle):
                    res.setdefault(normaliser(e[cle]), f)
            res.setdefault(normaliser(os.path.basename(f)[:-8].split(".")[-1]), f)
    return res


def trouver_appli(nom, catalogue=None):
    catalogue = catalogue if catalogue is not None else applis()
    n = normaliser(nom)
    if n in catalogue:
        return catalogue[n]
    proches = [k for k in catalogue if k.startswith(n) or n in k.split()]
    return catalogue[min(proches, key=len)] if proches else None


# --- état de la machine ----------------------------------------------------------------------
def batterie():
    for b in sorted(glob.glob("/sys/class/power_supply/BAT*")):
        try:
            pc = open(os.path.join(b, "capacity")).read().strip()
            st = open(os.path.join(b, "status")).read().strip()
        except OSError:
            continue
        etat = {"Charging": "en charge", "Discharging": "sur batterie", "Full": "chargée"}.get(st, "")
        return f"La batterie est à {pc} %" + (f" ({etat})." if etat else ".")
    return "Cet ordinateur n'a pas de batterie (il est sur secteur)."


def disque():
    t, u, l = shutil.disk_usage(os.path.expanduser("~"))
    return f"Il reste {l / 1e9:.0f} Go de libres sur {t / 1e9:.0f} Go ({u * 100 // t} % utilisés)."


# --- règles ------------------------------------------------------------------------------------
def _volume(n):
    m = re.search(r"(\d{1,3})\s*%?", n)
    if re.search(r"\b(coupe|muet|mute|silence)\b", n) and not re.search(r"\b(remets|reactive|retablis)\b", n):
        return Reponse("Son coupé.", ["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "1"])
    if re.search(r"\b(remets|reactive|retablis|active)\b", n) and not m:
        return Reponse("Son rétabli.", ["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0"])
    if m:
        v = min(int(m.group(1)), 150)
        return Reponse(f"Volume à {v} %.", ["sh", "-c", f"wpctl set-mute @DEFAULT_AUDIO_SINK@ 0; "
                                                        f"wpctl set-volume @DEFAULT_AUDIO_SINK@ {v}%"])
    if re.search(r"\b(monte|augmente|plus fort|hausse)\b", n):
        return Reponse("Un peu plus fort.", ["wpctl", "set-volume", "-l", "1.5", "@DEFAULT_AUDIO_SINK@", "10%+"])
    if re.search(r"\b(baisse|diminue|moins fort)\b", n):
        return Reponse("Un peu moins fort.", ["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "10%-"])
    return None


def _luminosite(n):
    m = re.search(r"(\d{1,3})\s*%?", n)
    if m:
        v = max(5, min(int(m.group(1)), 100))
        return Reponse(f"Luminosité à {v} %.", ["brightnessctl", "set", f"{v}%"])
    if re.search(r"\b(monte|augmente|plus)\b", n):
        return Reponse("Écran plus lumineux.", ["brightnessctl", "set", "+10%"])
    if re.search(r"\b(baisse|diminue|moins)\b", n):
        return Reponse("Écran moins lumineux.", ["brightnessctl", "set", "10%-"])
    return None


def _on_off(n):
    if re.search(r"\b(coupe|desactive|eteins|arrete|off|stop)\b", n):
        return False
    if re.search(r"\b(active|allume|mets|lance|on|demarre|reactive|remets)\b", n):
        return True
    return None


def comprendre(phrase, catalogue=None):
    n = normaliser(phrase)
    if not n:
        return Reponse("Je t'écoute ! Par exemple : « " + SUGGESTIONS[0] + " ».")

    if re.fullmatch(r"(salut|bonjour|bonsoir|coucou|hello|hey)( nounours)?", n):
        return Reponse("Bonjour ! Que puis-je faire pour toi ?")
    if re.fullmatch(r"(merci|merci beaucoup|super|genial|top)( nounours)?", n):
        return Reponse("Avec plaisir.")
    if re.search(r"\b(que sais-tu faire|tu sais faire quoi|aide|aide-moi|help)\b", n):
        return Reponse("Je peux régler le son, la luminosité, le Wi-Fi, le Bluetooth et le thème, ouvrir ou "
                       "installer des applis, lancer un minuteur, faire des calculs, dire l'heure, l'état de la "
                       "batterie ou du disque, lancer une sauvegarde, verrouiller l'écran… Essaie : « "
                       + SUGGESTIONS[4] + " ».")

    # Heure et date
    if re.search(r"\b(quelle heure|l'heure|heure est-il)\b", n):
        return Reponse(time.strftime("Il est %H h %M."))
    if re.search(r"\b(quel jour|la date|on est le|quelle date)\b", n):
        jours = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
        mois = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
                "novembre", "décembre"]
        t = time.localtime()
        return Reponse(f"Nous sommes le {jours[t.tm_wday]} {t.tm_mday} {mois[t.tm_mon - 1]} {t.tm_year}.")

    # Extinction programmée : « éteins l'ordinateur dans 1 heure », « à 23h », « annule l'extinction »
    if re.search(r"\b(annule|annuler|arrete|stoppe)\b.*\bextinction\b", n):
        from . import extinction as E
        return Reponse("Extinction annulée." if E.annuler() else "Aucune extinction n'était prévue.")
    if re.search(r"\b(eteins|eteindre|eteint|eteins-toi|extinction)\b", n) \
            and not re.search(r"\b(wi-?fi|bluetooth|ecran|son|lumiere|micro|camera|notifications?)\b", n) \
            and re.search(r"\bdans (\d+|une?)\b|\b(a|vers) (\d|minuit|midi)|\bce soir\b|\bcette nuit\b", n):
        from . import extinction as E, rappels as Rp
        res = Rp.comprendre(phrase)
        if not res:
            return Reponse("Je n'ai pas compris quand. Par exemple : « éteins l'ordinateur dans 1 heure ».")
        ok, msg = E.programmer(res[1])
        return Reponse(msg + (" Pour annuler : « annule l'extinction »." if ok else ""))
    if re.search(r"\bmode presentation\b|\bje (presente|fais une presentation)\b", n):
        if re.search(r"\b(desactive|arrete|quitte|coupe|fin)\b", n):
            return Reponse("Mode présentation désactivé.", ["nounoursos-presentation", "desactiver"])
        return Reponse("Mode présentation activé : ni notification, ni écran de veille, ni mise en veille.",
                       ["nounoursos-presentation", "activer"])
    if re.search(r"\b(envoie|envoyer|transfere|transferer|mets|mettre)\b.*\b(sur|vers|a|au) (mon |le )?(telephone|iphone|portable|smartphone|android)\b", n):
        return Reponse("Fais un clic droit sur le fichier dans Dolphin, puis « Envoyer vers un téléphone » : un code QR "
                       "apparaît, vise-le avec l'appareil photo du téléphone.")

    # 3.6 : temps d'écran, verrouillage dynamique, économiseur de batterie, bloqueur de publicités, installateur
    if re.search(r"\btemps d'?ecran\b|\bcombien de temps\b.*\b(ordi|ordinateur|ecran|application|appli)", n):
        return Reponse("J'ouvre « Temps d'écran » : le temps passé dans chaque application, aujourd'hui et cette semaine.",
                       ["nounoursos-parametres", "tempsecran"])
    if re.search(r"\b(verrouill\w*|verrouiller)\b.*\b(telephone|portable|iphone|bluetooth|eloigne|m'eloigne|absent)", n):
        return Reponse("J'ouvre « Verrouillage dynamique » : choisis ton téléphone, l'ordinateur se verrouillera quand il s'éloigne.",
                       ["nounoursos-parametres", "verroudyn"])
    if re.search(r"\b(economiseur|economie d'?energie|economiser)\b.*\bbatterie\b|\bbatterie\b.*\b(dure|tenir|economiser|faible)\b", n):
        return Reponse("J'ouvre « Économiseur de batterie » : sous le seuil choisi, NounoursOS passe en économie d'énergie.",
                       ["nounoursos-parametres", "economie"])
    if re.search(r"\b(bloque\w*|enleve\w*|retire\w*|plus de)\b.*\b(pubs?|publicites?|traqueurs?|pistage)\b|\badblock", n):
        return Reponse("J'ouvre « Bloqueur de publicités » : un interrupteur, et c'est valable pour tout l'ordinateur.",
                       ["nounoursos-parametres", "bloqueur"])

    # 4.1 : NounoursAccount (envoyer à mes appareils, mes appareils, notifications du compte)
    m = re.search(r"^(?:envoie|envoyer|partage|transfere)\s+(.+?)\s+(?:a|sur|vers)\s+(?:mon autre (?:pc|ordi\w*)|"
                  r"mes (?:autres )?(?:pc|ordis|ordinateurs|appareils))$", n)
    if m:
        brut = phrase.strip().split(None, 1)[1] if " " in phrase.strip() else ""
        # Le texte tel qu'il a été tapé (avec majuscules et accents), sans « à mon autre PC »
        texte = brut[:len(m.group(1))] if len(brut) >= len(m.group(1)) else m.group(1)
        return Reponse(f"J'envoie « {texte} » à tes autres PC NounoursOS : il s'y affichera en notification.",
                       ["nounoursos-compte", "envoyer", "tous", texte])
    if re.search(r"\b(mes (autres )?(appareils|pc|ordinateurs)|nounoursaccount|mon compte nounours|mes pieces|"
                 r"defis? de la semaine)\b", n):
        return Reponse("J'ouvre « NounoursAccount » : ton profil, tes notifications, tes défis et tes autres PC.",
                       ["nounoursos-parametres", "compte"])

    # 3.5 : pilotes, tester le matériel, sites en applications, clé d'installation
    if re.search(r"\b(pilotes?|drivers?|firmwares?|microcode|micrologiciels?|bios)\b", n) \
            or re.search(r"\b(carte graphique|gpu|nvidia|geforce|radeon)\b", n):
        return Reponse("J'ouvre « Pilotes » : tout le matériel est détecté, ce qui manque ou attend une mise à jour "
                       "s'installe d'un clic.", ["nounoursos-parametres", "pilotes"])
    if re.search(r"\b(teste|tester|test|verifie|verifier)\b.*\b(ecran|clavier|micro|webcam|camera|haut-parleurs?|enceintes?|materiel|pixels?)\b", n) \
            or re.search(r"\bpixels? morts?\b", n):
        return Reponse("J'ouvre « Tester mon matériel » : écran, clavier, son, micro et webcam.", ["nounoursos-materiel"])
    if re.search(r"\b(site|youtube|netflix|deezer|spotify|chatgpt|whatsapp)\b.*\b(application|appli|app|menu|fenetre)\b", n):
        return Reponse("J'ouvre « Sites en applications » : tape l'adresse, le site arrive dans le menu avec son icône.",
                       ["nounoursos-parametres", "webapps"])
    if re.search(r"\bcle\b.*\b(usb|installation|demarrable|bootable)\b|\b(graver|creer)\b.*\biso\b", n):
        return Reponse("J'ouvre « Clé d'installation » : choisis la clé, NounoursOS est téléchargé, vérifié puis écrit dessus.",
                       ["nounoursos-parametres", "cleusb"])

    # 3.4 : télécommande, fichiers en double, exporter mon NounoursOS, fenêtre incrustée
    if re.search(r"\btelecommande\b|\b(piloter|controler|commander)\b.*\b(depuis|avec) (mon |le )?(telephone|iphone|portable)\b", n):
        return Reponse("J'ouvre la télécommande : vise le code QR avec l'appareil photo du téléphone.",
                       ["nounoursos-telecommande"])
    if re.search(r"\b(doublons?|en double|fichiers? identiques?|copies? (identiques?|en trop))\b", n):
        return Reponse("J'ouvre « Fichiers en double » : clique sur Chercher, les copies partiront à la Corbeille.",
                       ["nounoursos-parametres", "doublons"])
    if re.search(r"\b(exporte|exporter|emporte|emporter|sauvegarde|sauvegarder|transfere|transferer|importe|importer)\b.*"
                 r"\b(reglages|configuration|config|bureau|mon nounoursos|nouvel ordinateur|autre (pc|ordinateur))\b", n):
        return Reponse("J'ouvre « Exporter mon NounoursOS » : un seul fichier .nounours avec tout ton bureau, "
                       "à importer sur l'autre ordinateur.", ["nounoursos-parametres", "emporter"])
    if re.search(r"\b(image dans l'image|fenetre incrustee|incruster|pip)\b", n):
        return Reponse("Sélectionne la fenêtre puis appuie sur Meta+Alt+P : elle passe en petit dans un coin, "
                       "toujours visible. Encore Meta+Alt+P pour la remettre en place.")

    # Rappel daté : « rappelle-moi demain à 9h d'appeler Paul » (sans texte : c'est un minuteur)
    if re.search(r"\b(rappelle|rappeler|rappel|previens|fais-moi penser)\b", n):
        from . import rappels as R
        res = R.comprendre(phrase)
        if res and res[0] != "Rappel":
            r = R.ajouter(res[0], res[1].timestamp())
            return Reponse(f"C'est noté : « {r['texte']} », {R.libelle(r['quand'])}.")
        if re.search(r"\b(mes rappels|liste des rappels|quels rappels)\b", n):
            return Reponse("J'ouvre tes rappels.", ["nounoursos-parametres", "rappels"])
    if re.search(r"\b(mes rappels|liste des rappels|quels rappels)\b", n):
        return Reponse("J'ouvre tes rappels.", ["nounoursos-parametres", "rappels"])
    if re.search(r"\b(lis|lire|scanne|scanner|decode)\b.*\bqr\b|\bqr ?code\b.*\b(ecran|lire|lis)\b", n):
        return Reponse("Entoure le QR code à l'écran.", ["nounoursos-qr-ecran"])
    if re.search(r"\b(partage|partager|donne|donner)\b.*\b(wi-?fi|mot de passe (du )?wi-?fi)\b|\bcode (du )?wi-?fi\b", n):
        return Reponse("J'ouvre le partage du Wi-Fi : clique sur « Afficher le code ».", ["nounoursos-parametres", "wifi"])
    if re.search(r"\b(range|ranger|nettoie|nettoyer|trie|trier)\b.*\btelechargements?\b", n):
        return Reponse("J'ouvre le rangement des téléchargements.", ["nounoursos-parametres", "rangement"])

    # Minuteur : « minuteur de 5 minutes », « rappelle-moi dans 1 h 30 »
    m = re.search(r"\b(minuteur|chrono|compte a rebours|rappelle-moi dans|previens-moi dans)\b(.*)", n)
    if m and re.search(r"\d+\s*(h|heure|min|minute|s|seconde)", m.group(2)):
        s = 0
        for v, u in re.findall(r"(\d+)\s*(h|heures?|min|minutes?|s|secondes?)\b", m.group(2)):
            s += int(v) * (3600 if u.startswith("h") else 60 if u.startswith("min") else 1)
        hm = re.search(r"(\d+)\s*h\s*(\d{1,2})\b", m.group(2))
        if hm:
            s = int(hm.group(1)) * 3600 + int(hm.group(2)) * 60
        if s:
            return Reponse(f"Minuteur lancé : je te préviens dans {_duree(s)}.", minuteur=s)

    # Calcul
    c = re.sub(r"^(combien font|combien fait|calcule|ca fait combien|c'est combien)\s*", "", n)
    if c != n or re.fullmatch(r"[\d\s.,+\-*/x×÷()%^]+", n) or re.search(r"\d+\s*% de\s*\d", n):
        try:
            return Reponse(f"{c.strip().rstrip('?= ')} = {nombre_fr(calculer(c))}")
        except (ValueError, SyntaxError, ZeroDivisionError, OverflowError):
            pass

    # Son
    if re.search(r"\b(son|volume|musique|haut-parleurs?)\b", n) and not re.search(r"\b(parametres|reglages)\b", n):
        r = _volume(n)
        if r:
            return r
    if re.fullmatch(r"(coupe|mute|muet|silence)", n):
        return _volume("coupe")

    # Luminosité
    if re.search(r"\b(luminosite|ecran plus|ecran moins|lumiere de l'ecran)\b", n):
        r = _luminosite(n)
        if r:
            return r

    # Wi-Fi / Bluetooth / avion
    if re.search(r"\b(wi-?fi)\b", n) and not re.search(r"\b(parametres|reglages|mot de passe)\b", n):
        v = _on_off(n)
        if v is not None:
            return Reponse("Wi-Fi " + ("activé." if v else "coupé."), ["nmcli", "radio", "wifi", "on" if v else "off"])
    if "bluetooth" in n and not re.search(r"\b(parametres|reglages)\b", n):
        v = _on_off(n)
        if v is not None:
            return Reponse("Bluetooth " + ("activé." if v else "coupé."),
                           ["bluetoothctl", "power", "on" if v else "off"])
    if re.search(r"\bmode avion\b", n):
        v = _on_off(n)
        v = True if v is None else v
        return Reponse("Mode avion " + ("activé." if v else "désactivé."),
                       ["nmcli", "radio", "all", "off" if v else "on"])

    # 4.0 : changer de thème (« thème Mac », « comme un Mac », « mets le thème néon ») ;
    # 4.1 : thème Galet (« thème galet », « comme un Samsung », « façon One UI »)
    m = re.search(r"\btheme (origami|verre|neon|retro|papier|foret|contraste|mac|galet)\b", n) or \
        re.search(r"\b(?:facon|comme un|style|look|esprit) (mac|samsung|one ?ui)\b", n) or \
        re.search(r"\btheme (samsung|one ?ui)\b", n)
    if m:
        ident = m.group(1)
        if ident not in ("origami", "verre", "neon", "retro", "papier", "foret", "contraste", "mac"):
            ident = "galet"
        noms = {"neon": "Néon", "retro": "Rétro", "foret": "Forêt", "contraste": "Contraste élevé"}
        return Reponse(f"Thème {noms.get(ident, ident.capitalize())} appliqué.",
                       ["nounoursos-theme", "appliquer", ident])
    # Thème clair / sombre
    if re.search(r"\b(mode|theme) (sombre|nuit|noir)\b", n) or re.fullmatch(r"(passe en )?sombre", n):
        return Reponse("Mode sombre activé.", ["nounoursos-theme", "mode", "sombre"])
    if re.search(r"\b(mode|theme) (clair|jour)\b", n) or re.fullmatch(r"(passe en )?clair", n):
        return Reponse("Mode clair activé.", ["nounoursos-theme", "mode", "clair"])

    # Concentration / ne pas déranger
    if re.search(r"\bne (pas )?(me )?deranger\b", n):
        v = _on_off(n)
        v = True if v is None else v
        return Reponse("Ne pas déranger " + ("activé : plus de notifications." if v else "désactivé."),
                       ["nounoursos-concentration", "ndp", "on" if v else "off"])
    m = re.search(r"\bmode (travail|jeu|stream)\b", n)
    if m:
        if _on_off(n) is False:
            return Reponse("Mode Concentration désactivé.", ["nounoursos-concentration", "desactiver"])
        return Reponse(f"Mode {m.group(1)} activé.", ["nounoursos-concentration", "activer", m.group(1)])

    # Session
    if re.search(r"\b(verrouille|verrouiller|bloque l'ecran)\b", n):
        return Reponse("Écran verrouillé.", ["loginctl", "lock-session"])
    m = re.search(r"\b(?:trouve|cherche|retrouve|ou est|ou sont)\b(?: moi)?(?: le| la| les| l'| mon| ma| mes)? (.+?)"
                  r"(?: dans (?:mes|les) (?:fichiers|documents|dossiers))$", n) or \
        re.search(r"\b(?:trouve|retrouve|ou est|ou sont)\b(?: moi)?(?: le| la| les| l'| mon| ma| mes)? (.+)", n)
    if m and not re.search(r"\b(appli|application|logiciel)\b", n):
        try:
            from . import indexfichiers
            trouves = indexfichiers.chercher(m.group(1), limite=3)
        except Exception:
            trouves = []
        if trouves:
            noms = ", ".join(f"« {t['nom']} »" for t in trouves)
            return Reponse(f"J'ai trouvé {noms}. J'ouvre le premier.", ["xdg-open", trouves[0]["chemin"]])
        return Reponse(f"Je ne trouve rien sur « {m.group(1)} » dans tes fichiers. Si tu viens de l'ajouter, "
                       "l'index se met à jour toutes les heures (Paramètres › Recherche dans les fichiers).")
    if re.search(r"\b(recopie|affiche|montre|projette) (l'ecran de )?(mon |l'|un )?(iphone|ipad|mac|ecran du telephone)\b|\bairplay\b", n):
        return Reponse("J'ouvre la recopie d'écran AirPlay.", ["nounoursos-parametres", "airplay"])
    if re.search(r"\b(recupere|recuperer|transfere|transferer|importe|importer|migre|migrer)\b.*\b(windows|ubuntu|linux|mint|"
                 r"fedora|ancien (pc|ordinateur|disque|systeme)|autre (pc|ordinateur|disque|systeme))\b", n) or \
            re.search(r"\bvenir de windows\b", n):
        return Reponse("J'ouvre la récupération : choisis l'ancien disque ou un dossier.", ["nounoursos-recuperer"])
    if re.search(r"\b(sante|diagnostic|va bien|probleme|rame|lent|lente|chauffe|surchauffe)\b", n) and \
            re.search(r"\b(ordi|ordinateur|pc|systeme|machine|disque|nounoursos)\b", n):
        return Reponse("J'ouvre la santé du système : disques, température, mémoire et démarrage.",
                       ["nounoursos-parametres", "sante"])
    if re.search(r"\b(nouvelle note|ajoute une note|post-?it|note adhesive)\b", n):
        return Reponse("Une note est posée sur le bureau.", ["nounoursos-note"])
    if re.search(r"\b(copie|copier|lis|lire|recupere) (le )?texte (de l'ecran|d'une image|a l'ecran)|\bocr\b", n):
        return Reponse("Entoure la zone : son texte sera copié.", ["nounoursos-texte-ecran"])
    if re.search(r"\b(capture d'ecran|screenshot|capture l'ecran)\b", n):
        return Reponse("Capture en cours…", ["spectacle"])
    if re.search(r"\b(mets en veille|veille|suspend)\b", n) and not re.search(r"ecran de veille", n):
        return Reponse("Mise en veille…", ["systemctl", "suspend"])

    # Infos machine
    if re.search(r"\bbatterie\b", n) and not re.search(r"\b(parametres|reglages)\b", n):
        return Reponse(batterie())
    if re.search(r"\b(espace|place) (disque|libre|restant)|\bdisque (plein|libre)\b", n):
        return Reponse(disque())
    if re.search(r"\b(version de nounoursos|quelle version)\b", n):
        try:
            d = dict(l.strip().split("=", 1) for l in open("/etc/os-release") if "=" in l)
            return Reponse(f"Tu utilises {d.get('PRETTY_NAME', 'NounoursOS').strip(chr(34))}.")
        except OSError:
            return Reponse("Tu utilises NounoursOS.")

    # Sauvegarde, mises à jour, nettoyage
    if re.search(r"\b(sauvegarde|sauvegarder)\b", n) and re.search(r"\b(maintenant|lance|fais|tout de suite)\b", n):
        return Reponse("Sauvegarde lancée ; je te préviens si elle échoue.",
                       ["sh", "-c", "nounoursos-sauvegarde maintenant >/dev/null 2>&1 || notify-send -a "
                                    "Sauvegarde 'La sauvegarde a échoué' \"$(nounoursos-sauvegarde etat | tail -1)\""])
    if re.search(r"\b(mises? a jour|mets a jour|update)\b", n):
        return Reponse("J'ouvre Mise à jour.", ["nounoursos-maj"])

    # Installer → Magasin
    m = re.match(r"(?:installe|installer|telecharge|je veux installer|ajoute l'appli) (.+)", n)
    if m:
        nom = re.sub(r"^(l'appli |l'application |le logiciel |la |le |l')", "", m.group(1))
        return Reponse(f"J'ouvre le Magasin sur « {nom} ».", ["nounoursos-magasin", nom])

    # Paramètres : « ouvre les réglages du wifi », « paramètres bluetooth »
    m = re.search(r"\b(parametres|reglages|options)\b(?: (?:du|de la|de l'|des|de|d'))?\s*(.*)", n)
    if m:
        cible = m.group(2).strip()
        page = PAGES.get(cible) or next((p for k, p in PAGES.items() if k in cible), None) if cible else None
        return Reponse("J'ouvre Paramètres" + (f" › {cible}." if page else "."),
                       ["nounoursos-parametres"] + ([page] if page else []))

    # Ouvrir une appli
    m = re.match(r"(?:ouvre|ouvrir|lance|lancer|demarre|demarrer|affiche|va sur|je veux) (?:l'appli |l'application "
                 r"|le |la |l'|les )?(.+)", n)
    if m:
        cible = m.group(1)
        if cible in PAGES:
            return Reponse(f"J'ouvre Paramètres › {cible}.", ["nounoursos-parametres", PAGES[cible]])
        if cible in ("magasin", "store", "boutique"):
            return Reponse("J'ouvre le Magasin.", ["nounoursos-magasin"])
        if cible in ("centre de jeux", "jeux"):
            return Reponse("J'ouvre le Centre de jeux.", ["nounoursos-jeux"])
        if re.match(r"(https?://|www\.)|\w+\.(fr|com|org|net)\b", cible):
            url = cible if cible.startswith("http") else "https://" + cible
            return Reponse(f"J'ouvre {url}.", ["xdg-open", url])
        f = trouver_appli(cible, catalogue)
        if f:
            return Reponse(f"J'ouvre {_nom_appli(f)}.", ["kioclient", "exec", f])
        return Reponse(f"Je ne trouve pas « {cible} » sur cet ordinateur. Tu veux le chercher dans le Magasin ?",
                       ["nounoursos-magasin", cible])

    # Recherche web
    m = re.match(r"(?:cherche|recherche|google) (?:sur (?:internet|le web) )?(.+)", n)
    if m:
        q = urllib.request.quote(phrase.split(" ", 1)[1] if " " in phrase else m.group(1))
        return Reponse("Je lance la recherche.", ["xdg-open", f"https://duckduckgo.com/?q={q}"])

    return Reponse("", ia=True)


def _duree(s):
    h, r = divmod(s, 3600)
    m, s = divmod(r, 60)
    morceaux = [f"{h} h"] if h else []
    morceaux += [f"{m} min"] if m else []
    morceaux += [f"{s} s"] if s and not h else []
    return " ".join(morceaux) or "0 s"


def _nom_appli(f):
    cp = ConfigParser(interpolation=None, strict=False)
    try:
        cp.read(f, encoding="utf-8")
        e = cp["Desktop Entry"]
        return e.get("Name[fr]") or e.get("Name") or os.path.basename(f)
    except Exception:
        return os.path.basename(f)


def executer(rep):
    if rep.cmd and shutil.which(rep.cmd[0]):
        subprocess.Popen(rep.cmd, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    return not rep.cmd


# --- IA locale (facultative) -----------------------------------------------------------------
MODELES = [("llama3.2:3b", "Llama 3.2 3B — équilibré (2 Go, 8 Go de mémoire conseillés)"),
           ("llama3.2:1b", "Llama 3.2 1B — rapide, pour les petites machines (1,3 Go)"),
           ("qwen2.5:3b", "Qwen 2.5 3B — très bon en français (1,9 Go)"),
           ("gemma3:4b", "Gemma 3 4B — plus précis, plus lent (3,3 Go)")]


def ecrire_reglages(r):
    os.makedirs(os.path.dirname(CONF), exist_ok=True)
    with open(CONF, "w", encoding="utf-8") as f:
        json.dump(r, f)


def reglages():
    r = {"ia": True, "modele": ""}
    try:
        with open(CONF, encoding="utf-8") as f:
            r.update(json.load(f))
    except (OSError, ValueError):
        pass
    return r


def modeles_ia():
    """Modèles installés dans Ollama ([] si Ollama ne tourne pas)."""
    try:
        with urllib.request.urlopen(OLLAMA + "/api/tags", timeout=1.5) as r:
            return [m["name"] for m in json.load(r).get("models", [])]
    except Exception:
        return []


def demander_ia(historique, morceau=lambda t: None):
    """Envoie la conversation au modèle local et renvoie la réponse (diffusée morceau par morceau)."""
    modeles = modeles_ia()
    if not modeles:
        return None
    modele = reglages().get("modele") or modeles[0]
    if modele not in modeles:
        modele = modeles[0]
    corps = json.dumps({"model": modele, "stream": True,
                        "messages": [{"role": "system", "content": CONSIGNE}] + historique[-12:]}).encode()
    req = urllib.request.Request(OLLAMA + "/api/chat", corps, {"Content-Type": "application/json"})
    texte = ""
    with urllib.request.urlopen(req, timeout=120) as r:
        for ligne in r:
            try:
                d = json.loads(ligne)
            except ValueError:
                continue
            bout = d.get("message", {}).get("content", "")
            texte += bout
            morceau(bout)
            if d.get("done"):
                break
    return texte
