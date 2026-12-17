#!/usr/bin/env python3
"""Packs d'icônes NounoursOS : un jeu d'icônes par thème, chacun dans son propre style.

  Origami    tuile à pans coupés pliée en facettes, comme l'ourson
  Verre      verre dépoli posé sur une tache de couleur, pictogramme teinté
  Néon       tube lumineux sur fond nuit, couleurs vives
  Papier     rond de papier crème, trait d'encre, touche d'aquarelle, ombre portée nette
  Forêt      galet en forme de feuille, couleurs de sous-bois, pictogramme crème
  Rétro      pixels francs sur bouton biseauté gris, comme les vieux PC
  Contraste  noir, bord blanc épais, pictogramme blanc et jaune, très lisible
  Mac        squircle en dégradé vertical, pictogramme blanc, dossiers bleu ciel, pages blanches à coin plié
  Galet      squircle très rond en dégradé diagonal, reflet doux en haut, dossiers lavande à onglet en pilule,
             documents blancs arrondis à pastille de couleur

Chaque pack dessine les icônes les plus visibles (applications NounoursOS et KDE renommées, réglages,
dossiers, disques, types de fichiers, catégories du menu) et hérite de Papirus pour tout le reste.
Deux thèmes par pack : NounoursOS-Icones-<Pack> (clair) et …-Sombre (mêmes dessins, base Papirus-Dark).
Pas de filtre SVG (flou, ombre) : Qt SVG, qui affiche les icônes dans KDE, les ignore.

Usage : python3 iso/assets/icones_packs.py   (rsvg-convert et Pillow requis pour le pack Rétro)
"""
import colorsys
import io
import os
import shutil
import subprocess
import sys
import tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import icones as I  # noqa: E402

ICONS = os.path.join(ICI, "..", "desktop", "includes.chroot", "usr", "share", "icons")
S, F = I.S, I.F

# --- Pictogrammes en plus (grille 24) ----------------------------------------------------------------
G = {k: v[1] for k, v in I.GLYPHS.items()}
G.update({k.replace("nounoursos-app-", "app-"): v[1] for k, v in I.APPS.items()})
G.update({
    "maison": f'<path {S} d="M4 11.5 12 4.5l8 7"/><path {S} d="M6.5 10v9.5h11V10"/><path {S} d="M10 19.5v-5h4v5"/>',
    "telechargement": f'<path {S} d="M12 4v11M7.5 10.5 12 15l4.5-4.5"/><path {S} d="M5 19.5h14"/>',
    "corbeille": f'<path {S} d="M4.5 7h15M9.5 7V4.8h5V7M6.5 7l1 13h9l1-13"/><path {S} d="M10.2 10.5v6.5M13.8 10.5v6.5"/>',
    "corbeille-pleine": f'<path {S} d="M4.5 9h15M6.5 9l1 11h9l1-11"/><path {F} d="M7 7.5l2.2-3.3 2.6 1.6 2-2.3 2.6 2.4 1.4-.9.8 2.5z"/>',
    "modele": f'<rect {S} x="4.5" y="4.5" width="15" height="15" rx="2" stroke-dasharray="3 2.4"/><path {S} d="M9 10h6M9 14h4"/>',
    "tableur": f'<rect {S} x="4" y="4.5" width="16" height="15" rx="2"/><path {S} d="M4 9.5h16M4 14.5h16M9.5 4.5v15"/>',
    "diaporama": f'<rect {S} x="3.5" y="4.5" width="17" height="11" rx="1.8"/><path {S} d="M12 15.5v4M8.5 20h7"/><path {F} d="M7.5 12.5h2v-3h-2zM11 12.5h2V8h-2zM14.5 12.5h2v-2h-2z"/>',
    "optique": f'<circle {S} cx="12" cy="12" r="8.5"/><circle {S} cx="12" cy="12" r="2.4"/><path {S} d="M7.5 9.2a5.2 5.2 0 0 1 2.4-2.6"/>',
    "paquet": f'<path {S} d="M12 3.5 20 7.5v9L12 20.5 4 16.5v-9z"/><path {S} d="M4 7.5l8 4 8-4M12 11.5v9"/>',
    "inconnu": f'<path {S} d="M9.2 9a2.9 2.9 0 1 1 4.2 2.6c-.9.5-1.4 1.1-1.4 2.1v.6"/><circle {F} cx="12" cy="17.6" r="1.3"/>',
    "livre": f'<path {S} d="M4 5.5c3-1 5.5-.8 8 1 2.5-1.8 5-2 8-1v13c-3-1-5.5-.8-8 1-2.5-1.8-5-2-8-1z"/><path {S} d="M12 6.5v13"/>',
    "fiole": f'<path {S} d="M9.5 3.5h5M10.5 3.5v6l-5 9a1.4 1.4 0 0 0 1.2 2h10.6a1.4 1.4 0 0 0 1.2-2l-5-9v-6"/><path {S} d="M7.8 15h8.4"/>',
    "outils": f'<path {S} d="M14.5 4.5a4.5 4.5 0 0 0-4 6.3L4.5 16.8a1.9 1.9 0 0 0 2.7 2.7l6-6a4.5 4.5 0 0 0 6.3-4l-2.7 2.7-2.6-.7-.7-2.6z"/>',
    "ordinateur": f'<rect {S} x="3" y="4" width="18" height="12" rx="2"/><path {S} d="M8.5 20h7M12 16v4"/>',
    "nuage-reseau": f'<circle {S} cx="12" cy="6" r="2.5"/><circle {S} cx="5.5" cy="18" r="2.5"/><circle {S} cx="18.5" cy="18" r="2.5"/><path {S} d="M12 8.5v4.5M12 13l-5 3M12 13l5 3"/>',
    "ourson": f'<circle {F} cx="6.8" cy="6.6" r="2.6"/><circle {F} cx="17.2" cy="6.6" r="2.6"/><path {F} d="M12 6.2c4.4 0 7.6 3.1 7.6 7.2S16.4 20.6 12 20.6 4.4 17.5 4.4 13.4 7.6 6.2 12 6.2z"/>',
})

B, R, O, V, P, GR, RO, T, PL, M, IN, J = (I.BLUE, I.RED, I.ORANGE, I.GREEN, I.PURPLE, I.GREY, I.PINK, I.TEAL,
                                          I.PLUM, I.HONEY, I.INDIGO, I.YELLOW)

# --- Ce que chaque pack dessine : nom d'icône → (contexte, forme, couleur, pictogramme) -------------------
# forme : tuile (application, réglage, appareil, catégorie), dossier, page (type de fichier)
ICONES = {}
for nom, (couleur, _g) in I.APPS.items():
    ICONES[nom] = ("apps", "tuile", couleur, nom.replace("nounoursos-app-", "app-") if nom.startswith(
        "nounoursos-app-") else nom)
    G.setdefault(nom, _g)
ICONES.update({
    "preferences-system": ("apps", "tuile", GR, "tous"),
    "system-software-update": ("apps", "tuile", B, "maj"),
    "nounoursos-jeux": ("apps", "tuile", V, "jeu"),
    "applications-internet": ("categories", "tuile", B, "app-webapps"),
    "applications-multimedia": ("categories", "tuile", RO, "app-musique"),
    "applications-graphics": ("categories", "tuile", T, "app-images"),
    "applications-office": ("categories", "tuile", R, "app-documents"),
    "applications-development": ("categories", "tuile", IN, "app-code"),
    "applications-system": ("categories", "tuile", GR, "tous"),
    "applications-utilities": ("categories", "tuile", O, "outils"),
    "applications-accessories": ("categories", "tuile", O, "outils"),
    "applications-games": ("categories", "tuile", V, "jeu"),
    "applications-education": ("categories", "tuile", J, "livre"),
    "applications-science": ("categories", "tuile", P, "fiole"),
    "applications-other": ("categories", "tuile", PL, "ourson"),
    "preferences-desktop": ("categories", "tuile", P, "apparence"),
    "computer": ("devices", "tuile", GR, "ordinateur"),
    "drive-harddisk": ("devices", "tuile", GR, "app-disques"),
    "drive-removable-media": ("devices", "tuile", O, "cleusb"),
    "drive-removable-media-usb": ("devices", "tuile", O, "cleusb"),
    "media-optical": ("devices", "tuile", T, "optique"),
    "phone": ("devices", "tuile", V, "app-telephone"),
    "input-gaming": ("devices", "tuile", V, "jeu"),
    "network-workgroup": ("places", "tuile", B, "nuage-reseau"),
    "user-trash": ("places", "tuile", GR, "corbeille"),
    "user-trash-full": ("places", "tuile", GR, "corbeille-pleine"),
})
for nom, embleme in {"folder": None, "folder-open": None, "inode-directory": None, "user-home": "maison",
                     "folder-home": "maison", "user-desktop": "bureau", "folder-desktop": "bureau",
                     "folder-documents": "app-documents", "folder-download": "telechargement",
                     "folder-downloads": "telechargement", "folder-music": "app-musique",
                     "folder-pictures": "app-images", "folder-images": "app-images", "folder-videos": "app-videos",
                     "folder-video": "app-videos", "folder-templates": "modele", "folder-publicshare": "partage",
                     "folder-public": "partage", "folder-games": "jeu", "folder-remote": "nuage-reseau",
                     "folder-network": "nuage-reseau"}.items():
    ICONES[nom] = ("mimetypes" if nom == "inode-directory" else "places", "dossier", M, embleme)
for noms, couleur, glyphe in [
        (["text-plain", "text-x-generic", "text-markdown"], GR, "app-editeur"),
        (["application-pdf"], R, "app-documents"),
        (["image-x-generic", "image-png", "image-jpeg", "image-webp", "image-gif", "image-svg+xml"], T, "app-images"),
        (["audio-x-generic", "audio-mpeg", "audio-flac", "audio-x-vorbis+ogg", "audio-x-wav"], RO, "app-musique"),
        (["video-x-generic", "video-mp4", "video-x-matroska", "video-webm"], R, "app-videos"),
        (["application-zip", "application-x-archive", "application-x-compressed-tar", "application-x-7z-compressed",
          "application-x-rar", "application-x-xz-compressed-tar", "application-gzip"], O, "app-archives"),
        (["text-html", "application-xhtml+xml"], B, "app-webapps"),
        (["x-office-document", "application-vnd.oasis.opendocument.text",
          "application-vnd.openxmlformats-officedocument.wordprocessingml.document", "application-msword"], B, "app-documents"),
        (["x-office-spreadsheet", "application-vnd.oasis.opendocument.spreadsheet",
          "application-vnd.openxmlformats-officedocument.spreadsheetml.sheet", "application-vnd.ms-excel", "text-csv"],
         V, "tableur"),
        (["x-office-presentation", "application-vnd.oasis.opendocument.presentation",
          "application-vnd.openxmlformats-officedocument.presentationml.presentation"], O, "diaporama"),
        (["application-x-executable", "application-x-sharedlib"], GR, "tous"),
        (["application-x-shellscript", "text-x-script", "text-x-python"], PL, "app-terminal"),
        (["application-x-ms-dos-executable", "application-x-msdownload", "application-x-msi",
          "application-x-ms-shortcut"], B, "windows"),
        (["application-x-cd-image", "application-x-iso9660-image"], T, "optique"),
        (["application-vnd.debian.binary-package", "application-x-deb", "application-vnd.flatpak.ref"], M, "paquet"),
        (["application-x-nounoursos-export"], M, "app-emporter"),
        (["unknown", "application-octet-stream"], GR, "inconnu")]:
    for n in noms:
        ICONES[n] = ("mimetypes", "page", couleur, glyphe)
# Icônes des réglages (Paramètres les prend dans le pack actif quand il les a)
for cle, (couleur, _g) in I.GLYPHS.items():
    ICONES[f"nounoursos-reglage-{cle}"] = ("apps", "tuile", couleur, cle)


# --- Couleurs ---------------------------------------------------------------------------------------
def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def hexa(c):
    return "#" + "".join(f"{max(0, min(255, round(v * 255))):02X}" for v in c)


def nuance(h, l=None, s=None, dl=0.0):
    hh, ll, ss = colorsys.rgb_to_hls(*rgb(h))
    return hexa(colorsys.hls_to_rgb(hh, (l if l is not None else ll) + dl, s if s is not None else ss))


def melange(a, b, t):
    return hexa(tuple(x + (y - x) * t for x, y in zip(rgb(a), rgb(b))))


def teinte(couleur, palette):
    """Couleur de la palette la plus proche en teinte (gris → premier gris de la palette)."""
    hh, ll, ss = colorsys.rgb_to_hls(*rgb(couleur))
    if ss < 0.18:
        return palette[0]
    def dist(p):
        h2 = colorsys.rgb_to_hls(*rgb(p))[0]
        d = abs(h2 - hh)
        return min(d, 1 - d)
    return min(palette[1:], key=dist)


def picto(glyphe, encre, plein=None, largeur=None):
    """Pictogramme recoloré : traits et pleins de la couleur demandée."""
    g = G[glyphe].replace('stroke="#fff"', f'stroke="{encre}"').replace('fill="#fff"', f'fill="{plein or encre}"')
    if largeur:
        g = g.replace('stroke-width="2"', f'stroke-width="{largeur}"').replace('stroke-width="2.6"',
                                                                              f'stroke-width="{largeur + 0.6}"')
    return g


def place(g, x, y, taille):
    """Pictogramme de la grille 24 posé en (x, y), large de « taille »."""
    return f'<g transform="translate({x} {y}) scale({taille / 24:.4f})">{g}</g>'


def svg(corps, defs=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">'
            f'{"<defs>" + defs + "</defs>" if defs else ""}{corps}</svg>\n')


DOSSIER_DOS = "M5 15a4 4 0 0 1 4-4h14.5a3 3 0 0 1 2.2 1l3.3 3.5H55a4 4 0 0 1 4 4V50a4 4 0 0 1-4 4H9a4 4 0 0 1-4-4z"
DOSSIER_FACE = "M5 24.5a3 3 0 0 1 3-3h48a3 3 0 0 1 3 3V50a4 4 0 0 1-4 4H9a4 4 0 0 1-4-4z"
PAGE = "M14 4h25l13 13v40a3 3 0 0 1-3 3H14a3 3 0 0 1-3-3V7a3 3 0 0 1 3-3z"
PAGE_COIN = "M39 4v10a3 3 0 0 0 3 3h10z"


# --- Styles ---------------------------------------------------------------------------------------------
class Origami:
    nom, desc = "Origami", "Tuiles à pans coupés pliées en facettes, comme l'ourson NounoursOS"
    BORD = "M12 3H52L61 12V52L52 61H12L3 52V12Z"
    POINTS = [(12, 3), (52, 3), (61, 12), (61, 52), (52, 61), (12, 61), (3, 52), (3, 12)]
    OMBRES = [0.16, 0.10, 0.0, -0.06, -0.14, -0.10, 0.0, 0.08]       # éclairage venu d'en haut à gauche

    def tuile(self, couleur, glyphe, _nom):
        out = f'<path d="{self.BORD}" fill="{couleur}"/>'
        for i, (a, b) in enumerate(zip(self.POINTS, self.POINTS[1:] + self.POINTS[:1])):
            o = self.OMBRES[i]
            if o:
                out += (f'<path d="M32 32L{a[0]} {a[1]}L{b[0]} {b[1]}Z" fill="{"#fff" if o > 0 else "#000"}" '
                        f'opacity="{abs(o):.2f}"/>')
        out += f'<path d="{self.BORD}" fill="none" stroke="#000" stroke-opacity="0.12" stroke-width="1.2"/>'
        return svg(out + place(picto(glyphe, "#fff"), 14, 14, 36))

    def dossier(self, embleme, _nom):
        fonce, clair = nuance(I.HONEY, dl=-0.12), nuance(I.HONEY, dl=0.08)
        out = (f'<path d="{DOSSIER_DOS}" fill="{fonce}"/>'
               f'<path d="M5 24.5L8 21.5H56L59 24.5V50L55 54H9L5 50Z" fill="{I.HONEY}"/>'
               f'<path d="M5 24.5L8 21.5H56L59 24.5L32 38Z" fill="{clair}"/>'
               f'<path d="M5 50L9 54H55L59 50L32 38Z" fill="#000" opacity="0.10"/>')
        if embleme:
            out += place(picto(embleme, "#fff"), 22, 27, 20)
        return svg(out)

    def page(self, couleur, glyphe, _nom):
        out = (f'<path d="{PAGE}" fill="#FBF7F1"/><path d="M11 60L32 36L52 60Z" fill="#000" opacity="0.04"/>'
               f'<path d="{PAGE_COIN}" fill="{couleur}"/><path d="M39 17L52 17L39 4Z" fill="#000" opacity="0.15"/>'
               f'<path d="{PAGE}" fill="none" stroke="#000" stroke-opacity="0.14" stroke-width="1.2"/>')
        return svg(out + place(picto(glyphe, couleur), 17, 26, 28))


class Verre:
    nom, desc = "Verre", "Verre dépoli posé sur une tache de couleur"

    def _defs(self, couleur, i):
        return (f'<radialGradient id="t{i}" cx="0.3" cy="0.25" r="0.9"><stop offset="0" stop-color="{nuance(couleur, dl=0.1)}"/>'
                f'<stop offset="1" stop-color="{couleur}" stop-opacity="0"/></radialGradient>'
                f'<linearGradient id="v{i}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity="0.78"/>'
                f'<stop offset="0.5" stop-color="#fff" stop-opacity="0.46"/><stop offset="1" stop-color="#fff" stop-opacity="0.34"/>'
                f'</linearGradient>')

    def tuile(self, couleur, glyphe, _nom):
        encre = nuance(couleur, l=0.34, s=0.7)
        out = (f'<rect x="5" y="5" width="54" height="54" rx="16" fill="{nuance(couleur, l=0.86, s=0.5)}"/>'
               f'<rect x="5" y="5" width="54" height="54" rx="16" fill="url(#t0)"/>'
               f'<rect x="5" y="5" width="54" height="54" rx="16" fill="url(#v0)"/>'
               f'<rect x="5.6" y="5.6" width="52.8" height="52.8" rx="15.4" fill="none" stroke="#fff" stroke-width="1.2" stroke-opacity="0.95"/>'
               f'<path d="M14 9.5h26" stroke="#fff" stroke-width="2" stroke-linecap="round" opacity="0.9"/>')
        return svg(out + place(picto(glyphe, encre), 15, 16, 34), self._defs(couleur, 0))

    def dossier(self, embleme, _nom):
        bleu = "#2E7DD7"
        out = (f'<path d="{DOSSIER_DOS}" fill="{bleu}" opacity="0.55"/>'
               f'<path d="{DOSSIER_FACE}" fill="url(#v0)"/>'
               f'<path d="{DOSSIER_FACE}" fill="none" stroke="#fff" stroke-width="1.3"/>'
               f'<path d="M10 25.5h44" stroke="#fff" stroke-width="1.8" stroke-linecap="round" opacity="0.9"/>')
        if embleme:
            out += place(picto(embleme, nuance(bleu, l=0.32)), 22, 28, 20)
        return svg(out, self._defs(bleu, 0))

    def page(self, couleur, glyphe, _nom):
        out = (f'<path d="{PAGE}" fill="{nuance(couleur, l=0.86, s=0.5)}"/>'
               f'<path d="{PAGE}" fill="url(#v0)"/><path d="{PAGE}" fill="none" stroke="#fff" stroke-width="1.3"/>'
               f'<path d="{PAGE_COIN}" fill="#fff" opacity="0.85"/>')
        return svg(out + place(picto(glyphe, nuance(couleur, l=0.34, s=0.7)), 17, 25, 28), self._defs(couleur, 0))


class Neon:
    nom, desc = "Néon", "Tubes lumineux sur fond nuit"
    PALETTE = ["#C9C2FF", "#FF2BD6", "#22E5FF", "#7CFF4F", "#FFE13B", "#FF8A2B", "#B26BFF", "#FF4F7B"]

    def _tube(self, g, c, x, y, t):
        return (place(picto(g, c, largeur=5.5), x, y, t).replace("<g ", '<g opacity="0.22" ', 1)
                + place(picto(g, c, largeur=3.4), x, y, t).replace("<g ", '<g opacity="0.35" ', 1)
                + place(picto(g, nuance(c, dl=0.12), largeur=1.7), x, y, t))

    def tuile(self, couleur, glyphe, _nom):
        c = teinte(couleur, self.PALETTE)
        out = (f'<rect x="4" y="4" width="56" height="56" rx="16" fill="#0E0A1F"/>'
               f'<rect x="4.8" y="4.8" width="54.4" height="54.4" rx="15.2" fill="none" stroke="{c}" stroke-width="1.6" stroke-opacity="0.55"/>')
        return svg(out + self._tube(glyphe, c, 14, 14, 36))

    def dossier(self, embleme, _nom):
        c = "#22E5FF"
        out = (f'<path d="{DOSSIER_DOS}" fill="#0E0A1F"/><path d="{DOSSIER_FACE}" fill="#160F2E"/>'
               f'<path d="{DOSSIER_DOS}" fill="none" stroke="{c}" stroke-width="4.5" stroke-opacity="0.18"/>'
               f'<path d="{DOSSIER_DOS}" fill="none" stroke="{c}" stroke-width="1.8"/>'
               f'<path d="{DOSSIER_FACE}" fill="none" stroke="#FF2BD6" stroke-width="1.8"/>')
        if embleme:
            out += self._tube(embleme, "#FF2BD6", 22, 28, 20)
        return svg(out)

    def page(self, couleur, glyphe, _nom):
        c = teinte(couleur, self.PALETTE)
        out = (f'<path d="{PAGE}" fill="#0E0A1F"/><path d="{PAGE}" fill="none" stroke="{c}" stroke-width="4.5" stroke-opacity="0.18"/>'
               f'<path d="{PAGE}" fill="none" stroke="{c}" stroke-width="1.8"/><path d="{PAGE_COIN}" fill="{c}" opacity="0.5"/>')
        return svg(out + self._tube(glyphe, c, 17, 25, 28))


class Papier:
    nom, desc = "Papier", "Papier crème, trait d'encre et touche d'aquarelle"
    ENCRE, CREME = "#2B2A28", "#FBF8F2"

    def tuile(self, couleur, glyphe, _nom):
        aqua = nuance(couleur, s=0.55, l=0.62)
        out = (f'<circle cx="34.5" cy="34.5" r="27" fill="{self.ENCRE}" opacity="0.22"/>'
               f'<circle cx="32" cy="32" r="27" fill="{self.CREME}" stroke="{self.ENCRE}" stroke-width="1.7"/>'
               f'<path d="M20 16c7-5 17-4 21 2 4 6-1 13-8 15-8 2-17-1-18-7-.5-4 1.5-7.5 5-10z" fill="{aqua}" opacity="0.75"/>')
        return svg(out + place(picto(glyphe, self.ENCRE, largeur=1.7), 16, 16, 32))

    def dossier(self, embleme, _nom):
        out = (f'<path d="{DOSSIER_DOS}" transform="translate(2.5 2.5)" fill="{self.ENCRE}" opacity="0.2"/>'
               f'<path d="{DOSSIER_DOS}" fill="#E9E2D4" stroke="{self.ENCRE}" stroke-width="1.6" stroke-linejoin="round"/>'
               f'<path d="{DOSSIER_FACE}" fill="{self.CREME}" stroke="{self.ENCRE}" stroke-width="1.6" stroke-linejoin="round"/>'
               f'<path d="M12 30c8-3 18-3 26 0" fill="none" stroke="#3C6E71" stroke-width="5" opacity="0.35" stroke-linecap="round"/>')
        if embleme:
            out += place(picto(embleme, self.ENCRE, largeur=1.7), 22, 28, 20)
        return svg(out)

    def page(self, couleur, glyphe, _nom):
        aqua = nuance(couleur, s=0.55, l=0.62)
        out = (f'<path d="{PAGE}" transform="translate(2.5 2.5)" fill="{self.ENCRE}" opacity="0.2"/>'
               f'<path d="{PAGE}" fill="{self.CREME}" stroke="{self.ENCRE}" stroke-width="1.6" stroke-linejoin="round"/>'
               f'<path d="{PAGE_COIN}" fill="#E9E2D4" stroke="{self.ENCRE}" stroke-width="1.6" stroke-linejoin="round"/>'
               f'<circle cx="31" cy="39" r="11" fill="{aqua}" opacity="0.7"/>')
        return svg(out + place(picto(glyphe, self.ENCRE, largeur=1.7), 17, 25, 28))


class Foret:
    nom, desc = "Forêt", "Galets en forme de feuille, couleurs de sous-bois"
    PALETTE = ["#6B6F5A", "#3F7A3C", "#2F6E66", "#7A5A3A", "#A6782E", "#5C7A2E", "#6A4E6E", "#9A4F3A"]
    FEUILLE = "M30 4H54a6 6 0 0 1 6 6V34C60 50.6 48.6 60 34 60H10a6 6 0 0 1-6-6V30C4 14.6 15.4 4 30 4z"
    CREME = "#F3EEDC"

    def tuile(self, couleur, glyphe, _nom):
        c = teinte(couleur, self.PALETTE)
        out = (f'<path d="{self.FEUILLE}" fill="{c}"/>'
               f'<path d="M8 56L56 8" stroke="#fff" stroke-width="1.4" opacity="0.14"/>'
               f'<path d="M20 44L13 37M30 34L21 27M40 24L33 15" stroke="#fff" stroke-width="1.1" opacity="0.10"/>'
               f'<path d="{self.FEUILLE}" fill="none" stroke="#000" stroke-opacity="0.18" stroke-width="1.2"/>')
        return svg(out + place(picto(glyphe, self.CREME), 15, 15, 34))

    def dossier(self, embleme, _nom):
        mousse, sapin = "#5C7A2E", "#3F5A24"
        out = (f'<path d="M5 15a4 4 0 0 1 4-4h12c6 0 7 4.5 11 4.5H55a4 4 0 0 1 4 4V50a4 4 0 0 1-4 4H9a4 4 0 0 1-4-4z" fill="{sapin}"/>'
               f'<path d="M5 30C5 25 9 21.5 14 21.5H56a3 3 0 0 1 3 3V45C59 50 55 54 50 54H8a3 3 0 0 1-3-3z" fill="{mousse}"/>'
               f'<path d="M12 48L52 26" stroke="#fff" stroke-width="1.2" opacity="0.12"/>')
        if embleme:
            out += place(picto(embleme, self.CREME), 22, 28, 20)
        return svg(out)

    def page(self, couleur, glyphe, _nom):
        c = teinte(couleur, self.PALETTE)
        out = (f'<path d="{PAGE}" fill="#F1ECDD"/><path d="{PAGE_COIN}" fill="#D9D1BA"/>'
               f'<path d="M18 30H45a3 3 0 0 1 3 3V44C48 51 43 55 36 55H18a3 3 0 0 1-3-3V36C15 32.7 16 30 18 30z" fill="{c}"/>'
               f'<path d="{PAGE}" fill="none" stroke="#000" stroke-opacity="0.18" stroke-width="1.2"/>')
        return svg(out + place(picto(glyphe, self.CREME), 20.5, 31, 22))


class Retro:
    """Pixels : chaque pictogramme est rendu sur une grille de 16 points (rsvg-convert), puis redessiné en carrés
    nets (shape-rendering crispEdges) sur un bouton biseauté gris."""
    nom, desc = "Rétro", "Pixels francs sur boutons biseautés, comme les vieux PC"
    PALETTE = ["#404040", "#0000A8", "#00A8A8", "#00A800", "#A8A800", "#A85400", "#A800A8", "#A80000"]
    CASE = 4                                               # 16 × 16 cases de 4 unités

    def __init__(self):
        self.cache = {}

    def _pixels(self, glyphe, cases):
        cle = (glyphe, cases)
        if cle not in self.cache:
            from PIL import Image
            src = (f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">'
                   f'{picto(glyphe, "#000", largeur=1.9)}</svg>')
            with tempfile.NamedTemporaryFile("w", suffix=".svg", delete=False) as f:
                f.write(src)
            png = subprocess.run(["rsvg-convert", "-w", str(cases), "-h", str(cases), f.name],
                                 capture_output=True, check=True).stdout
            os.unlink(f.name)
            im = Image.open(io.BytesIO(png)).convert("RGBA")
            self.cache[cle] = {(x, y) for y in range(cases) for x in range(cases) if im.getpixel((x, y))[3] > 90}
        return self.cache[cle]

    def _carres(self, points, couleur, ox, oy, case):
        d = "".join(f"M{ox + x * case} {oy + y * case}h{case}v{case}h-{case}z" for x, y in sorted(points))
        return f'<path d="{d}" fill="{couleur}"/>' if d else ""

    def _bouton(self, fond="#C0C0C0"):
        return (f'<rect x="2" y="2" width="60" height="60" fill="{fond}"/>'
                '<path d="M2 2h60v4H6v56H2z" fill="#FFFFFF"/><path d="M62 62H2v-4h56V2h4z" fill="#404040"/>'
                '<path d="M58 58H6v-2h50V6h2z" fill="#808080"/>')

    def tuile(self, couleur, glyphe, _nom):
        c = teinte(couleur, self.PALETTE)
        pts = self._pixels(glyphe, 16)
        out = self._bouton() + self._carres({(x + 1, y + 1) for x, y in pts}, "#808080", 8, 8, 3)
        out += self._carres(pts, c, 8, 8, 3)
        return svg(f'<g shape-rendering="crispEdges">{out}</g>')

    def dossier(self, embleme, _nom):
        out = ('<path d="M4 12h20v4h36v42H4z" fill="#000"/><path d="M6 14h16v4h36v38H6z" fill="#E0B030"/>'
               '<path d="M6 24h52v32H6z" fill="#F8D858"/><path d="M6 24h52v2H6z" fill="#FFF0A0"/>'
               '<path d="M6 54h52v2H6z" fill="#A87810"/>')
        if embleme:
            out += self._carres(self._pixels(embleme, 12), "#000", 20, 27, 2)
        return svg(f'<g shape-rendering="crispEdges">{out}</g>')

    def page(self, couleur, glyphe, _nom):
        c = teinte(couleur, self.PALETTE)
        out = ('<path d="M10 2h30l14 14v46H10z" fill="#000"/><path d="M12 4h26v14h14v42H12z" fill="#FFFFFF"/>'
               '<path d="M40 6l10 10H40z" fill="#C0C0C0"/>')
        out += self._carres(self._pixels(glyphe, 14), c, 15, 24, 2.5)
        return svg(f'<g shape-rendering="crispEdges">{out}</g>')


class Contraste:
    nom, desc = "Contraste élevé", "Noir, bord blanc épais, pictogrammes très lisibles"
    JAUNE = "#FFD400"

    def tuile(self, couleur, glyphe, _nom):
        out = '<rect x="3" y="3" width="58" height="58" rx="12" fill="#000" stroke="#fff" stroke-width="4"/>'
        return svg(out + place(picto(glyphe, "#fff", self.JAUNE, largeur=2.8), 13, 13, 38))

    def dossier(self, embleme, _nom):
        out = (f'<path d="{DOSSIER_DOS}" fill="#000" stroke="#fff" stroke-width="3.5" stroke-linejoin="round"/>'
               f'<path d="{DOSSIER_FACE}" fill="{self.JAUNE}" stroke="#000" stroke-width="3.5" stroke-linejoin="round"/>')
        if embleme:
            out += place(picto(embleme, "#000", largeur=3), 21, 27, 22)
        return svg(out)

    def page(self, couleur, glyphe, _nom):
        out = (f'<path d="{PAGE}" fill="#fff" stroke="#000" stroke-width="3.5" stroke-linejoin="round"/>'
               f'<path d="{PAGE_COIN}" fill="#000"/>')
        return svg(out + place(picto(glyphe, "#000", largeur=2.8), 16, 24, 30))


def squircle(x, y, taille, n=5.0, pas=72):
    """Chemin d'une superellipse (|x|^n + |y|^n = 1), la forme des icônes du Mac, posée en (x, y)."""
    import math
    r = taille / 2
    cx, cy = x + r, y + r
    pts = []
    for k in range(pas):
        t = 2 * math.pi * k / pas
        c, s_ = math.cos(t), math.sin(t)
        px = cx + r * (abs(c) ** (2 / n)) * (1 if c >= 0 else -1)
        py = cy + r * (abs(s_) ** (2 / n)) * (1 if s_ >= 0 else -1)
        pts.append(f"{px:.2f} {py:.2f}")
    return "M" + " L".join(pts) + "Z"


class Mac:
    """Icônes façon Mac : squircle (superellipse) en dégradé vertical, du plus clair en haut au plus profond en bas,
    pictogramme blanc ; ombre portée sous l'icône par une forme décalée (Qt SVG ignore les filtres)."""
    nom, desc = "Mac", "Squircles en dégradé, dossiers bleu ciel, documents blancs à coin plié"
    FORME = squircle(6, 5, 52)
    OMBRE = squircle(6.5, 7, 51)
    BLEU, BLEU_DOS = "#6CC4F5", "#4AA6E6"

    def _vive(self, couleur):
        """Teintes franches et lumineuses (le Mac évite les couleurs ternes)."""
        hh, ll, ss = colorsys.rgb_to_hls(*rgb(couleur))
        if ss < 0.15:
            return "#8E8E93"
        return hexa(colorsys.hls_to_rgb(hh, min(0.56, max(0.44, ll)), max(0.72, ss)))

    def tuile(self, couleur, glyphe, _nom):
        c = self._vive(couleur)
        haut, bas = nuance(c, dl=0.12), nuance(c, dl=-0.10)
        defs = (f'<linearGradient id="d" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{haut}"/>'
                f'<stop offset="1" stop-color="{bas}"/></linearGradient>')
        out = (f'<path d="{self.OMBRE}" fill="#000" opacity="0.18"/>'
               f'<path d="{self.FORME}" fill="url(#d)"/>'
               f'<path d="{self.FORME}" fill="none" stroke="#000" stroke-opacity="0.10" stroke-width="0.8"/>')
        return svg(out + place(picto(glyphe, "#fff"), 15, 14, 34), defs)

    def dossier(self, embleme, _nom):
        defs = (f'<linearGradient id="d" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#8ED3F8"/>'
                f'<stop offset="1" stop-color="{self.BLEU}"/></linearGradient>')
        out = (f'<path d="{DOSSIER_DOS}" fill="{self.BLEU_DOS}"/>'
               f'<path d="{DOSSIER_FACE}" fill="url(#d)"/>'
               f'<path d="M8 22.5h48" stroke="#fff" stroke-opacity="0.55" stroke-width="1.2" stroke-linecap="round"/>'
               f'<path d="{DOSSIER_FACE}" fill="none" stroke="#1B6FB5" stroke-opacity="0.25" stroke-width="0.9"/>')
        if embleme:
            out += place(picto(embleme, "#2D86C8"), 22, 28, 20)
        return svg(out, defs)

    def page(self, couleur, glyphe, _nom):
        c = self._vive(couleur)
        out = (f'<path d="{PAGE}" transform="translate(0 1.5)" fill="#000" opacity="0.12"/>'
               f'<path d="{PAGE}" fill="#FFFFFF"/>'
               f'<path d="{PAGE_COIN}" fill="#E5E5EA"/>'
               f'<path d="{PAGE}" fill="none" stroke="#000" stroke-opacity="0.16" stroke-width="0.9"/>')
        return svg(out + place(picto(glyphe, c), 18, 24, 28))


class Galet:
    """Icônes Galet : squircle plus rond que celui du Mac (n = 3,6), dégradé en diagonale du clair (en haut à
    gauche) au profond, reflet doux en haut et pictogramme blanc un peu plus gras ; couleurs vives et un peu
    pastel, comme les interfaces de téléphone très arrondies."""
    nom, desc = "Galet", "Squircles très ronds en dégradé, dossiers lavande à onglet en pilule"
    FORME = squircle(5, 5, 54, n=3.6)
    OMBRE = squircle(5.5, 6.8, 53, n=3.6)
    REFLET = squircle(11, 7, 42, n=3.6)
    LAVANDE, LAVANDE_DOS = "#8E9BF5", "#6E79E0"

    def _couleur(self, couleur):
        hh, ll, ss = colorsys.rgb_to_hls(*rgb(couleur))
        if ss < 0.15:
            return "#8B8FA3"
        return hexa(colorsys.hls_to_rgb(hh, min(0.62, max(0.50, ll + 0.04)), min(0.92, max(0.62, ss))))

    def tuile(self, couleur, glyphe, _nom):
        c = self._couleur(couleur)
        haut, bas = nuance(c, dl=0.14), nuance(c, dl=-0.08)
        defs = (f'<linearGradient id="d" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{haut}"/>'
                f'<stop offset="1" stop-color="{bas}"/></linearGradient>'
                '<linearGradient id="r" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" '
                'stop-opacity="0.30"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>')
        out = (f'<path d="{self.OMBRE}" fill="#000" opacity="0.12"/>'
               f'<path d="{self.FORME}" fill="url(#d)"/>'
               f'<path d="{self.REFLET}" transform="translate(0 -1) scale(1 0.55) translate(0 6)" fill="url(#r)"/>')
        return svg(out + place(picto(glyphe, "#fff", largeur=2.3), 15, 15, 34), defs)

    def dossier(self, embleme, _nom):
        defs = (f'<linearGradient id="d" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#B3BDFB"/>'
                f'<stop offset="1" stop-color="{self.LAVANDE}"/></linearGradient>')
        out = (f'<rect x="7" y="11" width="22" height="10" rx="5" fill="{self.LAVANDE_DOS}"/>'
               f'<rect x="5" y="15" width="54" height="40" rx="12" fill="{self.LAVANDE_DOS}"/>'
               f'<rect x="5" y="21" width="54" height="34" rx="12" fill="url(#d)"/>'
               f'<path d="M14 25.5h36" stroke="#fff" stroke-opacity="0.45" stroke-width="1.4" stroke-linecap="round"/>')
        if embleme:
            out += place(picto(embleme, "#fff", largeur=2.3), 22, 28, 20)
        return svg(out, defs)

    def page(self, couleur, glyphe, _nom):
        c = self._couleur(couleur)
        out = (f'<rect x="12" y="6" width="40" height="54" rx="10" fill="#000" opacity="0.10" transform="translate(0 1.5)"/>'
               f'<rect x="12" y="5" width="40" height="54" rx="10" fill="#FFFFFF"/>'
               f'<rect x="12" y="5" width="40" height="54" rx="10" fill="none" stroke="#000" stroke-opacity="0.10" stroke-width="0.9"/>'
               f'<rect x="19" y="22" width="26" height="26" rx="9" fill="{c}"/>'
               f'<rect x="19" y="12" width="16" height="3" rx="1.5" fill="#C7CAD6"/>')
        return svg(out + place(picto(glyphe, "#fff", largeur=2.4), 23, 26, 18))


PACKS = {"Origami": Origami(), "Verre": Verre(), "Neon": Neon(), "Papier": Papier(), "Foret": Foret(),
         "Retro": Retro(), "Contraste": Contraste(), "Mac": Mac(), "Galet": Galet()}
# Base des icônes non dessinées, en clair et en sombre
HERITAGE = {"Contraste": ("breeze", "breeze-dark")}
CONTEXTES = {"apps": "Applications", "categories": "Categories", "devices": "Devices", "places": "Places",
             "mimetypes": "MimeTypes"}


def index(nom, desc, heritage):
    dirs = ",".join(f"scalable/{c}" for c in CONTEXTES)
    out = (f"[Icon Theme]\nName={nom}\nComment={desc}\nInherits={heritage},hicolor\nExample=folder\n"
           f"DisplayDepth=32\nDirectories={dirs}\n")
    for c, ctx in CONTEXTES.items():
        out += f"\n[scalable/{c}]\nSize=48\nMinSize=8\nMaxSize=512\nType=Scalable\nContext={ctx}\n"
    return out


def generer(ident):
    style = PACKS[ident]
    racine = os.path.join(ICONS, f"NounoursOS-Icones-{ident}")
    sombre = racine + "-Sombre"
    for d in (racine, sombre):
        shutil.rmtree(d, ignore_errors=True)
    for c in CONTEXTES:
        os.makedirs(os.path.join(racine, "scalable", c))
    for nom, (ctx, forme, couleur, glyphe) in sorted(ICONES.items()):
        if forme == "tuile":
            contenu = style.tuile(couleur, glyphe, nom)
        elif forme == "dossier":
            contenu = style.dossier(glyphe, nom)
        else:
            contenu = style.page(couleur, glyphe, nom)
        with open(os.path.join(racine, "scalable", ctx, nom + ".svg"), "w") as f:
            f.write(contenu)
    clair, fonce = HERITAGE.get(ident, ("Papirus", "Papirus-Dark"))
    with open(os.path.join(racine, "index.theme"), "w") as f:
        f.write(index(f"NounoursOS {style.nom}", style.desc, f"{clair},breeze"))
    os.makedirs(sombre)
    os.symlink(f"../NounoursOS-Icones-{ident}/scalable", os.path.join(sombre, "scalable"))
    with open(os.path.join(sombre, "index.theme"), "w") as f:
        f.write(index(f"NounoursOS {style.nom} (sombre)", style.desc + " — base sombre", f"{fonce},breeze-dark"))
    print(f"NounoursOS-Icones-{ident} : {len(ICONES)} icônes")


def planche(sortie, noms=("nounoursos-app-fichiers", "nounoursos-app-terminal", "preferences-system",
                          "nounoursos-magasin", "nounoursos-console", "folder", "folder-documents", "folder-download",
                          "user-home", "application-pdf", "image-x-generic", "x-office-spreadsheet", "user-trash")):
    """Aperçu de tous les packs (une ligne par pack), pour vérifier d'un coup d'œil."""
    from PIL import Image
    t = 64
    im = Image.new("RGBA", (len(noms) * (t + 8) + 8, len(PACKS) * (t + 8) + 8), (236, 232, 226, 255))
    for j, ident in enumerate(PACKS):
        for i, n in enumerate(noms):
            ctx = ICONES[n][0]
            p = os.path.join(ICONS, f"NounoursOS-Icones-{ident}", "scalable", ctx, n + ".svg")
            png = subprocess.run(["rsvg-convert", "-w", str(t), "-h", str(t), p], capture_output=True, check=True).stdout
            im.alpha_composite(Image.open(io.BytesIO(png)).convert("RGBA"), (8 + i * (t + 8), 8 + j * (t + 8)))
    im.save(sortie)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--planche=")]
    for ident in args or PACKS:
        generer(ident)
    for a in sys.argv[1:]:
        if a.startswith("--planche="):
            planche(a.split("=", 1)[1])
