"""NounoursUI — socle visuel commun des applications NounoursOS.

Couleurs, feuille de style, petits widgets (cartes, lignes de réglage,
interrupteurs, boutons) et utilitaires système partagés par :
  - nounoursos-parametres   (Paramètres)
  - nounoursos-bienvenue    (assistant de bienvenue / OOBE)
  - nounoursos-maj          (Mise à jour de NounoursOS)
"""
import configparser
import os
import pwd
import shlex
import shutil
import subprocess

from PyQt6.QtCore import (Qt, QSize, QRectF, QPropertyAnimation, QEasingCurve,
                          pyqtProperty, pyqtSignal, QPointF)
from PyQt6.QtGui import (QColor, QFont, QIcon, QPainter, QPixmap, QPainterPath,
                         QLinearGradient, QBrush, QPen)
from PyQt6.QtWidgets import (QFrame, QHBoxLayout, QVBoxLayout, QLabel,
                             QPushButton, QWidget, QSizePolicy, QAbstractButton)

# --------------------------------------------------------------------------
# Chemins (surchargeables pour tester hors d'un vrai NounoursOS)
# --------------------------------------------------------------------------
ROOT = os.environ.get("NOUNOURSOS_ROOT", "")          # préfixe de test
DATA = ROOT + "/usr/share/nounoursos"
LNF = ROOT + "/usr/share/plasma/look-and-feel"
WALLPAPERS = ROOT + "/usr/share/wallpapers"
HELPER = "/usr/libexec/nounoursos/nounoursos-root-helper"
CONFIG_DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "nounoursos")
CACHE_DIR = os.path.join(os.environ.get("XDG_CACHE_HOME", os.path.expanduser("~/.cache")), "nounoursos")
DEMO = os.environ.get("NOUNOURSOS_DEMO") == "1"     # données fictives (tests, captures)

# --------------------------------------------------------------------------
# Palette
# --------------------------------------------------------------------------
HONEY = "#D98A3F"        # caramel : couleur principale
HONEY_HOVER = "#B8733D"
HONEY_LIGHT = "#F3B562"  # miel
NIGHT = "#1F1A2E"
PLUM = "#3B2A4F"

LIGHT = dict(bg="#F6F2EE", side="#EFE9E3", card="#FFFFFF", border="#E6DED6",
             text="#2B1D3A", sub="#7A6E7E", hover="#F3ECE5", sel=HONEY,
             seltext="#FFFFFF", field="#FFFFFF")
DARK = dict(bg="#1B1329", side="#221D2D", card="#2A2436", border="#3A3247",
            text="#F4EFF7", sub="#A79FB0", hover="#332C40", sel=HONEY,
            seltext="#FFFFFF", field="#2A2436")

# Teintes NounoursOS : chacune a ses schémas de couleurs (clair/sombre) et son fond d'écran
ACCENTS = [("Miel", "#D98A3F"), ("Myrtille", "#3D7EDB"), ("Lavande", "#7E57C2"),
           ("Framboise", "#D9568C"), ("Menthe", "#3FA36B"), ("Graphite", "#6B6478")]


def is_dark():
    """Thème sombre si le schéma de couleurs KDE actif est sombre."""
    if os.environ.get("NOUNOURSOS_THEME") in ("dark", "light"):
        return os.environ["NOUNOURSOS_THEME"] == "dark"
    cfg = configparser.ConfigParser(strict=False, interpolation=None)
    try:
        cfg.read(["/etc/xdg/kdeglobals", os.path.expanduser("~/.config/kdeglobals")])
        nom = cfg.get("General", "ColorScheme", fallback="").lower()
        if nom:
            return "dark" in nom or "sombre" in nom or "night" in nom or "nuit" in nom
        # Pas de nom (thème appliqué par un thème global ou par nounoursos-theme) : la couleur du fond décide
        fond = cfg.get("Colors:Window", "BackgroundNormal", fallback="")
        r, g, b = (int(x) for x in fond.split(",")[:3])
        return 0.2126 * r + 0.7152 * g + 0.0722 * b < 128
    except Exception:
        return False


# --------------------------------------------------------------------------
# Style propre à un thème : Galet (esprit One UI) habille aussi les applications NounoursOS
# (couleurs du thème, cartes sans bord très arrondies, grands titres en gras, boutons en pilule)
# --------------------------------------------------------------------------
def pack_actif():
    """Thème NounoursOS choisi (« origami », « galet »…). NOUNOURSOS_PACK le force (tests, captures)."""
    if os.environ.get("NOUNOURSOS_PACK"):
        return os.environ["NOUNOURSOS_PACK"]
    cfg = configparser.ConfigParser(interpolation=None)
    try:
        cfg.read(os.path.join(CONFIG_DIR, "apparence.conf"))
        return cfg.get("main", "pack", fallback="origami")
    except configparser.Error:
        return "origami"


def _palettes_theme(ident):
    import json
    try:
        with open(os.path.join(DATA, "themes", "themes.json"), encoding="utf-8") as f:
            return next((t.get("palettes") for t in json.load(f) if t.get("id") == ident), None)
    except (OSError, ValueError):
        return None


def _melange(a, b, t):
    """Couleur entre a et b (t = 0 → a, 1 → b), en #rrggbb."""
    ca, cb = QColor(a), QColor(b)
    return QColor(int(ca.red() + (cb.red() - ca.red()) * t), int(ca.green() + (cb.green() - ca.green()) * t),
                  int(ca.blue() + (cb.blue() - ca.blue()) * t)).name()


STYLE = "galet" if pack_actif() == "galet" else "nounoursos"
GALET = STYLE == "galet"
if GALET:
    _pal = _palettes_theme("galet") or {
        "clair": {"fenetre": "#F6F6F8", "vue": "#FFFFFF", "texte": "#111114", "doux": "#7B7B83",
                  "accent": "#2D7FF9", "lien": "#1C6AE0"},
        "sombre": {"fenetre": "#000000", "vue": "#17171A", "texte": "#FAFAFC", "doux": "#9D9DA5",
                   "accent": "#4A94FF", "lien": "#79AFFF"}}
    _c, _s = _pal["clair"], _pal["sombre"]
    # One UI : page gris perle presque blanche, cartes blanches sans bord ; le soir, page noire et cartes
    # anthracite (la plus sombre des deux couleurs du thème fait la page, l'autre les cartes)
    LIGHT = dict(bg=_c["fenetre"], side=_c["fenetre"], card=_c["vue"], border=_melange(_c["fenetre"], _c["texte"], 0.08),
                 text=_c["texte"], sub=_c["doux"], hover=_melange(_c["fenetre"], _c["texte"], 0.05),
                 sel=_melange(_c["fenetre"], _c["accent"], 0.16), seltext=_c["lien"], field=_c["vue"])
    _page, _carte = sorted((_s["fenetre"], _s["vue"]), key=lambda c: QColor(c).lightness())
    DARK = dict(bg=_page, side=_page, card=_carte,
                border=_melange(_carte, _s["texte"], 0.10), text=_s["texte"], sub=_s["doux"],
                hover=_melange(_page, _s["texte"], 0.10), sel=_melange(_page, _s["accent"], 0.28),
                seltext=_s["lien"], field=_melange(_carte, _s["texte"], 0.06))
    # La couleur principale des applis devient l'accent du thème (les modules importent HONEY après ceci)
    HONEY = _s["accent"] if is_dark() else _c["accent"]
    HONEY_HOVER = QColor(HONEY).darker(112).name()
    HONEY_LIGHT = _melange(HONEY, "#FFFFFF", 0.35)
elif pack_actif() == "mac" and _palettes_theme("mac"):
    # Mac : gris clair du Mac, réglages groupés dans des cartes blanches, sélection et boutons en bleu ; le soir,
    # fond #1E1E1E et cartes gris foncé (même forme que le style NounoursOS, seules les couleurs changent)
    _pal = _palettes_theme("mac")
    _c, _s = _pal["clair"], _pal["sombre"]
    LIGHT = dict(bg=_c["fenetre"], side=_melange(_c["fenetre"], _c["texte"], 0.035), card=_c["vue"],
                 border=_melange(_c["fenetre"], _c["texte"], 0.10), text=_c["texte"], sub=_c["doux"],
                 hover=_melange(_c["fenetre"], _c["texte"], 0.06), sel=_c["accent"], seltext="#FFFFFF",
                 field=_c["vue"])
    DARK = dict(bg=_s["vue"], side=_melange(_s["vue"], _s["texte"], 0.04), card=_s["fenetre"],
                border=_melange(_s["fenetre"], _s["texte"], 0.10), text=_s["texte"], sub=_s["doux"],
                hover=_melange(_s["vue"], _s["texte"], 0.08), sel=_s["accent"], seltext="#FFFFFF",
                field=_s["bouton"])
    HONEY = _s["accent"] if is_dark() else _c["accent"]
    HONEY_HOVER = QColor(HONEY).darker(112).name()
    HONEY_LIGHT = _melange(HONEY, "#FFFFFF", 0.35)

# Rayons et hauteurs des éléments, selon le style
RAYON_CARTE = 26 if GALET else 14
RAYON_IMAGE = 20 if GALET else 12
HAUTEUR_LIGNE = 60 if GALET else 52
MARGE_LIGNE = 20 if GALET else 14


def colors():
    return DARK if is_dark() else LIGHT


def stylesheet(c=None, scoped=False):
    qss = _stylesheet(c or colors())
    return _scope(qss) if scoped else qss


# Conteneurs NounoursOS : le style ne s'applique qu'à l'intérieur (pas aux modules KDE)
_SCOPES = ("#Sidebar", "#NPage", "#Card")
_KEEP = ("QMainWindow", "QDialog", "#Page", "#Sidebar", "#Card", "QToolTip", "QScrollArea")


def _scope(qss):
    out = []
    for block in qss.split("}"):
        if "{" not in block:
            continue
        sel, body = block.split("{", 1)
        new = []
        for one in (x.strip() for x in sel.split(",")):
            if not one:
                continue
            if one.startswith(_KEEP):
                new.append(one)
            else:
                new.extend(f"{scope} {one}" for scope in _SCOPES)
        out.append(", ".join(new) + " {" + body + "}")
    return "\n".join(out)


def _translucide(couleur):
    """Couleur de fond avec l'opacité de « Transparence des fenêtres » (le flou vient de KWin)."""
    try:
        from .transparence import opacite
        a = opacite()
    except Exception:
        a = 1.0
    if a >= 1 or not couleur.startswith("#") or len(couleur) != 7:
        return couleur
    r, g, b = (int(couleur[i:i + 2], 16) for i in (1, 3, 5))
    return f"rgba({r}, {g}, {b}, {int(a * 255)})"


def _stylesheet(c):
    c = dict(c, bg=_translucide(c["bg"]), side=_translucide(c["side"]))
    return _base(c) + (_galet(c) if GALET else "")


def _galet(c):
    """Surcharges du style Galet (One UI) : viennent après la feuille de base, donc l'emportent.
    Qt ignore un border-radius plus grand que la demi-hauteur (coins carrés) : les pilules ont une hauteur
    minimale fixée et un rayon un peu plus petit que la moitié."""
    return f"""
    QLabel[role="title"]    {{ font-size: 26pt; font-weight: 800; }}
    QLabel[role="h1"]       {{ font-size: 24pt; font-weight: 800; padding: 22px 0 12px 6px; }}
    QLabel[role="h2"]       {{ font-size: 12pt; font-weight: 700; }}
    QLabel[role="section"]  {{ color: {c['sub']}; font-size: 10pt; font-weight: 600; padding: 14px 20px 2px 20px; }}
    #Card {{ background: {c['card']}; border: none; border-radius: {RAYON_CARTE}px; }}
    #Sidebar {{ background: {c['side']}; border-right: none; }}
    QLineEdit {{ background: {c['field']}; border: 2px solid transparent; border-radius: 17px; padding: 6px 14px;
                 min-height: 22px; font-size: 10pt; selection-background-color: {HONEY}; }}
    QLineEdit:focus {{ border: 2px solid {HONEY}; padding: 6px 14px; }}
    QComboBox {{ background: {c['hover']}; border: none; border-radius: 15px; padding: 6px 16px; min-height: 20px; }}
    QComboBox:focus {{ border: none; }}
    QComboBox QAbstractItemView {{ border: none; border-radius: 14px; padding: 6px; }}
    QPushButton {{ background: {c['hover']}; border: none; border-radius: 17px; padding: 8px 20px; min-height: 20px;
                   font-size: 10pt; font-weight: 600; }}
    QPushButton:hover {{ background: {c['border']}; }}
    QPushButton[role="primary"] {{ background: {HONEY}; color: white; border: none; border-radius: 17px; }}
    QPushButton[role="primary"]:hover {{ background: {HONEY_HOVER}; }}
    QPushButton[role="link"] {{ background: transparent; color: {HONEY}; padding: 4px; font-weight: 600; }}
    QProgressBar {{ border-radius: 5px; height: 10px; max-height: 10px; }}
    QProgressBar::chunk {{ border-radius: 5px; }}
    QSlider::groove:horizontal {{ height: 8px; border-radius: 4px; }}
    QSlider::sub-page:horizontal {{ border-radius: 4px; }}
    QSlider::handle:horizontal {{ background: white; border: 2px solid {HONEY}; width: 20px; height: 20px;
                                  margin: -8px 0; border-radius: 12px; }}
    QListWidget::item {{ padding: 8px 12px; border-radius: 14px; margin: 1px 4px; }}
    QListWidget::item:selected {{ background: {c['sel']}; color: {c['seltext']}; font-weight: 600; }}
    QScrollBar:vertical {{ width: 6px; }}
    QScrollBar::handle:vertical {{ border-radius: 3px; }}
    QToolTip {{ border: none; border-radius: 10px; padding: 6px 10px; }}
    """


def _base(c):
    return f"""
    * {{ font-family: "Inter", "Noto Sans", "DejaVu Sans", sans-serif; color: {c['text']}; }}
    QMainWindow, QDialog, #Page {{ background: {c['bg']}; }}
    QLabel {{ background: transparent; }}
    QLabel[role="title"]    {{ font-size: 22pt; font-weight: 700; }}
    QLabel[role="h1"]       {{ font-size: 17pt; font-weight: 700; }}
    QLabel[role="h2"]       {{ font-size: 11pt; font-weight: 700; }}
    QLabel[role="sub"]      {{ color: {c['sub']}; font-size: 10pt; }}
    QLabel[role="section"]  {{ color: {c['text']}; font-size: 11pt; font-weight: 600;
                               padding: 12px 4px 2px 4px; }}
    #Card {{ background: {c['card']}; border: 1px solid {c['border']}; border-radius: 14px; }}
    #Sidebar {{ background: {c['side']}; border-right: 1px solid {c['border']}; }}
    QLineEdit {{ background: {c['field']}; border: 1px solid {c['border']}; border-radius: 9px;
                 padding: 7px 10px; font-size: 10pt; selection-background-color: {HONEY}; }}
    QLineEdit:focus {{ border: 2px solid {HONEY}; padding: 6px 9px; }}
    QComboBox {{ background: {c['field']}; color: {c['text']}; border: 1px solid {c['border']};
                 border-radius: 9px; padding: 5px 10px; min-width: 110px; }}
    QComboBox:focus {{ border: 1px solid {HONEY}; }}
    QComboBox QAbstractItemView {{ background: {c['card']}; color: {c['text']}; border: 1px solid {c['border']};
                                   selection-background-color: {c['sel']}; selection-color: {c['seltext']}; }}
    QPushButton {{ background: {c['card']}; border: 1px solid {c['border']}; border-radius: 9px;
                   padding: 8px 16px; font-size: 10pt; }}
    QPushButton:hover {{ background: {c['hover']}; }}
    QPushButton[role="primary"] {{ background: {HONEY}; color: white; border: none; font-weight: 600; }}
    QPushButton[role="primary"]:hover {{ background: {HONEY_HOVER}; }}
    QPushButton[role="primary"]:disabled {{ background: {c['border']}; color: {c['sub']}; }}
    QPushButton[role="link"] {{ background: transparent; border: none; color: {HONEY}; padding: 4px; }}
    QPushButton[role="link"]:hover {{ text-decoration: underline; }}
    QProgressBar {{ background: {c['border']}; border: none; border-radius: 4px; height: 8px;
                    max-height: 8px; text-align: center; color: transparent; }}
    QProgressBar::chunk {{ background: {HONEY}; border-radius: 4px; }}
    QSlider::groove:horizontal {{ height: 4px; background: {c['border']}; border-radius: 2px; }}
    QSlider::sub-page:horizontal {{ background: {HONEY}; border-radius: 2px; }}
    QSlider::handle:horizontal {{ background: white; border: 1px solid {c['border']};
                                  width: 18px; height: 18px; margin: -8px 0; border-radius: 9px; }}
    QScrollArea {{ background: transparent; border: none; }}
    QScrollArea > QWidget > QWidget {{ background: transparent; }}
    QScrollBar:vertical {{ background: transparent; width: 8px; margin: 2px; }}
    QScrollBar::handle:vertical {{ background: {c['border']}; border-radius: 4px; min-height: 30px; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
    QListWidget {{ background: transparent; border: none; outline: none; font-size: 10pt; }}
    QListWidget::item {{ padding: 6px 8px; border-radius: 8px; margin: 1px 4px; }}
    QListWidget::item:hover {{ background: {c['hover']}; }}
    QListWidget::item:selected {{ background: {c['sel']}; color: {c['seltext']}; }}
    QToolTip {{ background: {c['card']}; color: {c['text']}; border: 1px solid {c['border']}; }}
    """


# Mots à garder tels quels quand un titre de section passe en minuscules
_MOTS = {"nt": "NT", "wine": "Wine", "libernt": "LiberNT", "winboat": "WinBoat", "windows": "Windows",
         "ia": "IA", "wi-fi": "Wi-Fi", "nounoursos": "NounoursOS", "obs": "OBS", "kde": "KDE"}


def titre_section(texte):
    """« DOCK ET BARRE DES TÂCHES » → « Dock et barre des tâches » (les capitales espacées font « fait IA »)."""
    if not texte or texte != texte.upper() or not any(ch.isalpha() for ch in texte):
        return texte
    import re
    t = re.sub(r"[\w-]+", lambda m: _MOTS.get(m.group(0), m.group(0)), texte.lower())
    return t[0].upper() + t[1:]


def label(text, role=None, wrap=False, align=None):
    if role == "section":
        text = titre_section(text)
    lbl = QLabel(text)
    if role:
        lbl.setProperty("role", role)
    if wrap:
        lbl.setWordWrap(True)
    if align is not None:
        lbl.setAlignment(align)
    return lbl


def button(text, role=None, slot=None):
    b = QPushButton(text)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    if role:
        b.setProperty("role", role)
    if slot:
        b.clicked.connect(slot)
    return b


# --------------------------------------------------------------------------
# Icônes
# --------------------------------------------------------------------------
def logo_pixmap(size):
    for path in (DATA + "/logo-256.png", "/usr/share/icons/hicolor/256x256/apps/nounoursos.png"):
        if os.path.exists(path):
            return QPixmap(path).scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio,
                                        Qt.TransformationMode.SmoothTransformation)
    return QIcon.fromTheme("nounoursos").pixmap(size, size)


def tile_icon(icon_name, color, size=28, glyph=None):
    """Icône façon macOS : carré arrondi coloré avec pictogramme blanc."""
    dpr = 2
    pm = QPixmap(size * dpr, size * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    grad = QLinearGradient(0, 0, 0, size)
    base = QColor(color)
    grad.setColorAt(0, base.lighter(115))
    grad.setColorAt(1, base)
    path = QPainterPath()
    rayon = size * (0.5 if GALET else 0.24)       # Galet : pastilles rondes, comme les réglages de One UI
    path.addRoundedRect(QRectF(0, 0, size, size), rayon, rayon)
    p.fillPath(path, QBrush(grad))
    inner = int(size * 0.62)
    off = (size - inner) / 2
    icon = QIcon.fromTheme(icon_name + "-symbolic") if icon_name else QIcon()
    if icon.isNull() and icon_name:
        icon = QIcon.fromTheme(icon_name)
    if not icon.isNull():
        glyph_pm = icon.pixmap(QSize(inner * dpr, inner * dpr))
        white = QPixmap(glyph_pm.size())
        white.fill(Qt.GlobalColor.transparent)
        gp = QPainter(white)
        gp.drawPixmap(0, 0, glyph_pm)
        gp.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        gp.fillRect(white.rect(), QColor("white"))
        gp.end()
        p.drawPixmap(QRectF(off, off, inner, inner), white, QRectF(white.rect()))
    else:  # pas de thème d'icônes : lettre
        p.setPen(QColor("white"))
        f = QFont("Inter", int(size * 0.42))
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(0, 0, size, size), Qt.AlignmentFlag.AlignCenter, glyph or "•")
    p.end()
    return pm


def badge_pixmap(count, size=20):
    dpr = 2
    pm = QPixmap(size * dpr, size * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QColor("#E5484D"))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QRectF(0, 0, size, size))
    p.setPen(QColor("white"))
    f = QFont("Inter", 8)
    f.setBold(True)
    p.setFont(f)
    p.drawText(QRectF(0, 0, size, size), Qt.AlignmentFlag.AlignCenter, str(count))
    p.end()
    return pm


# --------------------------------------------------------------------------
# Widgets
# --------------------------------------------------------------------------
class Card(QFrame):
    """Bloc arrondi blanc contenant des lignes séparées par un filet."""

    def __init__(self, parent=None, margins=(0, 0, 0, 0)):
        super().__init__(parent)
        self.setObjectName("Card")
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(*margins)
        self.lay.setSpacing(0)
        self._rows = 0

    def add(self, w):
        if self._rows:
            sep = QFrame()
            sep.setFixedHeight(1)
            sep.setStyleSheet(f"background: {colors()['border']}; margin: 0 {MARGE_LIGNE}px;")
            self.lay.addWidget(sep)
        self.lay.addWidget(w)
        self._rows += 1
        return w


def carte_principale(card):
    """Carte de l'interrupteur principal d'une page (Wi-Fi, Bluetooth…). Galet : teintée de l'accent, comme la
    ligne « Activé » en tête des réglages de One UI ; sinon inchangée."""
    if GALET:
        card.setStyleSheet(f"#Card {{ background: {colors()['sel']}; }}")
    return card


def mettre_en_avant(row):
    """Ligne mise en avant (réseau connecté…) : titre en gras de la couleur d'accent avec Galet."""
    if GALET and hasattr(row, "titre"):
        row.titre.setStyleSheet(f"font-size: 10.5pt; font-weight: 700; color: {colors()['seltext']};")
    return row


class Toggle(QAbstractButton):
    """Interrupteur on/off façon macOS, animé."""

    def __init__(self, checked=False, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(44, 26)
        self._pos = 1.0 if checked else 0.0
        self._anim = QPropertyAnimation(self, b"pos", self)
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.toggled.connect(self._animate)

    def _animate(self, on):
        self._anim.stop()
        self._anim.setEndValue(1.0 if on else 0.0)
        self._anim.start()

    def getPos(self):
        return self._pos

    def setPos(self, v):
        self._pos = v
        self.update()

    pos = pyqtProperty(float, getPos, setPos)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        off = QColor(colors()["border"])
        on = QColor(HONEY)
        r = self._pos
        track = QColor(int(off.red() + (on.red() - off.red()) * r),
                       int(off.green() + (on.green() - off.green()) * r),
                       int(off.blue() + (on.blue() - off.blue()) * r))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(track)
        p.drawRoundedRect(QRectF(0, 0, 44, 26), 13, 13)
        p.setBrush(QColor("white"))
        p.drawEllipse(QPointF(13 + 18 * r, 13), 10, 10)


class SettingRow(QFrame):
    """Ligne de réglage : [icône] Titre / sous-titre ......... [widget]"""
    clicked = pyqtSignal()

    def __init__(self, title, subtitle=None, widget=None, icon=None, chevron=False):
        super().__init__()
        self.setMinimumHeight(HAUTEUR_LIGNE)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(MARGE_LIGNE, 8, MARGE_LIGNE, 8)
        lay.setSpacing(14 if GALET else 12)
        if icon is not None:
            ic = QLabel()
            ic.setPixmap(icon)
            lay.addWidget(ic)
        texts = QVBoxLayout()
        texts.setSpacing(1)
        t = self.titre = label(title)
        t.setStyleSheet("font-size: 10.5pt; font-weight: 600;" if GALET else "font-size: 10pt;")
        texts.addWidget(t)
        if subtitle:
            self.sub = label(subtitle, "sub", wrap=True)
            texts.addWidget(self.sub)
        lay.addLayout(texts, 1)
        if widget is not None:
            lay.addWidget(widget, 0, Qt.AlignmentFlag.AlignVCenter)
        if chevron:
            ch = label("›")
            ch.setStyleSheet(f"font-size: 16pt; color: {colors()['sub']};")
            lay.addWidget(ch)
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._chevron = chevron

    def mouseReleaseEvent(self, e):
        if self._chevron and e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(e)


class ChoiceCard(QAbstractButton):
    """Grande carte sélectionnable avec image (thème, disposition…)."""

    def __init__(self, title, pixmap, parent=None, w=220, h=150):
        super().__init__(parent)
        self.setCheckable(True)
        self.setAutoExclusive(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._title = title
        self._pm = pixmap
        self._w, self._h = w, h
        self.setFixedSize(w, h + 36)

    def paintEvent(self, _):
        c = colors()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        rect = QRectF(3, 3, self._w - 6, self._h - 6)
        path = QPainterPath()
        path.addRoundedRect(rect, RAYON_IMAGE, RAYON_IMAGE)
        p.setClipPath(path)
        if self._pm and not self._pm.isNull():
            p.drawPixmap(rect, self._pm, QRectF(self._pm.rect()))
        else:
            p.fillPath(path, QColor(c["card"]))
        p.setClipping(False)
        pen = QPen(QColor(HONEY) if self.isChecked() else QColor(c["border"]))
        pen.setWidthF(3 if self.isChecked() else 1)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(rect, RAYON_IMAGE, RAYON_IMAGE)
        f = QFont("Inter", 10)
        f.setBold(self.isChecked())
        p.setFont(f)
        p.setPen(QColor(c["text"]))
        p.drawText(QRectF(0, self._h, self._w, 30), Qt.AlignmentFlag.AlignCenter, self._title)


class Swatch(QAbstractButton):
    def __init__(self, color, name):
        super().__init__()
        self.color = color
        self.setToolTip(name)
        self.setCheckable(True)
        self.setAutoExclusive(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(30, 30)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.isChecked():
            p.setPen(QPen(QColor(self.color), 2))
            p.drawEllipse(QRectF(1, 1, 28, 28))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(self.color))
        p.drawEllipse(QRectF(5, 5, 20, 20))


def hline():
    f = QFrame()
    f.setFixedHeight(1)
    f.setStyleSheet(f"background: {colors()['border']};")
    return f


def spacer_h():
    w = QWidget()
    w.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
    return w


# --------------------------------------------------------------------------
# Système
# --------------------------------------------------------------------------
def run(cmd, timeout=20):
    """Lance une commande et renvoie sa sortie (chaîne vide si échec)."""
    if DEMO:
        return ""
    try:
        return subprocess.run(cmd if isinstance(cmd, list) else shlex.split(cmd),
                              capture_output=True, text=True, timeout=timeout).stdout
    except Exception:
        return ""


def spawn(cmd):
    """Lance une commande en arrière-plan, sans attendre."""
    if DEMO:
        print("[demo] spawn:", cmd)
        return
    try:
        subprocess.Popen(cmd if isinstance(cmd, list) else shlex.split(cmd),
                         start_new_session=True)
    except Exception as e:
        print("Impossible de lancer", cmd, e)


def has(cmd):
    return shutil.which(cmd) is not None


def open_kcm(kcm):
    """Ouvre un module de réglage KDE seul, sans la grosse fenêtre de KDE."""
    if has("kcmshell6"):
        spawn(["kcmshell6", kcm])
    else:
        spawn(["systemsettings", kcm])


def root_helper(*args):
    """Action administrateur (demande le mot de passe via polkit)."""
    if DEMO:
        print("[demo] root-helper", args)
        return True
    return subprocess.run(["pkexec", HELPER, *args]).returncode == 0


def user_info():
    p = pwd.getpwuid(os.getuid())
    full = (p.pw_gecos or "").split(",")[0] or p.pw_name
    return p.pw_name, full


def os_release():
    info = {}
    for path in (ROOT + "/etc/os-release", "/etc/os-release"):
        try:
            with open(path) as f:
                for line in f:
                    if "=" in line:
                        k, v = line.rstrip("\n").split("=", 1)
                        info[k] = v.strip('"')
            break
        except OSError:
            continue
    if DEMO or info.get("ID") != "nounoursos":
        # Démo / hors NounoursOS : la version du dépôt (iso/VERSION) si on la trouve
        demo = {"VERSION": "4.1", "CODENAME": "Noisette"}
        here = os.path.dirname(os.path.abspath(__file__))
        for cand in [os.path.join(here, *[".."] * k, "VERSION") for k in range(6, 9)]:
            try:
                with open(cand) as f:
                    demo.update(l.rstrip("\n").replace('"', "").split("=", 1) for l in f if "=" in l)
                break
            except OSError:
                continue
        info.update(NAME="NounoursOS", VERSION_ID=demo["VERSION"], NOUNOURSOS_CODENAME=demo["CODENAME"],
                    DEBIAN_CODENAME="trixie")
    return info


def read_conf(name, defaults):
    cfg = configparser.ConfigParser()
    cfg["main"] = defaults
    for chemin in ("/etc/nounoursos/" + name, os.path.join(CONFIG_DIR, name)):
        try:
            cfg.read(chemin)
        except configparser.Error:      # fichier retouché à la main et mal formé : on garde le reste
            pass
    return cfg["main"]


def write_conf(name, values):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    cfg = configparser.ConfigParser()
    path = os.path.join(CONFIG_DIR, name)
    cfg.read(path)
    if "main" not in cfg:
        cfg["main"] = {}
    for k, v in values.items():
        cfg["main"][k] = str(v)
    with open(path, "w") as f:
        cfg.write(f)


def teinte_de(accent):
    """Nom de la teinte NounoursOS pour une couleur d'accent (Miel par défaut)."""
    for nom, col in ACCENTS:
        if accent and col.lower() == accent.lower():
            return nom
    return "Miel"


def apply_color_scheme(dark, accent=None):
    """Applique le schéma clair ou sombre du thème choisi (teinte comprise pour Origami)."""
    pack = read_conf("apparence.conf", {"pack": "origami"}).get("pack", "origami")
    if pack != "origami":
        from . import themes
        if themes.changer_mode("sombre" if dark else "clair"):
            return
    nom = teinte_de(accent or read_conf("apparence.conf", {"accent": HONEY}).get("accent"))
    schema = f"NounoursOS{nom}{'Sombre' if dark else 'Clair'}"
    spawn(["plasma-apply-colorscheme", schema])
    if os.path.isdir(f"/usr/share/Kvantum/{schema}"):       # style des applis assorti
        spawn(["kwriteconfig6", "--file", "Kvantum/kvantum.kvconfig", "--group", "General", "--key", "theme", schema])


def apply_accent(accent):
    apply_color_scheme(is_dark(), accent)


def fond_anime(teinte=None, actif=True):
    """Active (ou retire) le fond d'écran animé NounoursOS sur tous les bureaux."""
    if not actif:
        plasma_script("desktops().forEach(function(d){ d.wallpaperPlugin = 'org.kde.image'; })")
        return
    plasma_script("desktops().forEach(function(d){ d.wallpaperPlugin = 'org.nounoursos.fond';"
                  " d.currentConfigGroup = ['Wallpaper', 'org.nounoursos.fond', 'General'];"
                  " d.writeConfig('Teinte', '%s'); d.reloadConfig(); })" % (teinte or "Miel"))


def plasma_query(js):
    """Exécute un script Plasma et renvoie ce qu'il affiche avec print()."""
    return run(["gdbus", "call", "--session", "--dest", "org.kde.plasmashell", "--object-path",
                "/PlasmaShell", "--method", "org.kde.PlasmaShell.evaluateScript", js], timeout=5)


def plasma_script(js):
    """Exécute un script Plasma (réglage des panneaux / dock)."""
    spawn(["dbus-send", "--session", "--type=method_call", "--dest=org.kde.plasmashell",
           "/PlasmaShell", "org.kde.PlasmaShell.evaluateScript", "string:" + js])


def nom_version(version, edition="NounoursOS"):
    """Nom commercial depuis la 3.0 : « NounoursOS 3 » pour une grande version (3.0),
    « NounoursOS 3.1 » pour les suivantes ; avant la 3, la version telle quelle."""
    v = str(version or "").strip()
    if not v:
        return edition
    majeure, _, mineure = v.partition(".")
    if not majeure.isdigit() or int(majeure) < 3:
        return f"{edition} {v}"
    suffixe = edition[len("NounoursOS"):] if edition.startswith("NounoursOS") else ""
    numero = majeure if mineure in ("", "0") else v
    return f"NounoursOS {numero}{suffixe}"
