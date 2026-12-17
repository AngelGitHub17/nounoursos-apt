"""Paramètres NounoursOS — TOUS les réglages au même endroit, façon macOS.

- Pages NounoursOS : Wi-Fi, Bluetooth, Son, Apparence, Fond d'écran, Bureau et
  Dock, Mise à jour, À propos, Applications Windows.
- Tous les autres réglages sont les modules KDE eux-mêmes, affichés DANS la
  fenêtre (via libnounoursos-kcm.so), avec Appliquer / Rétablir / Par défaut.
- « Tous les réglages » liste chaque module installé : rien n'oblige à sortir.
"""
from . import nom_version
import glob
import json
import os
import subprocess
import time
import re
import shutil
import socket
import sys

from PyQt6.QtCore import Qt, QSize, QRectF, QTimer, QFileSystemWatcher, QThread, pyqtSignal, QProcess
from PyQt6.QtGui import QIcon, QPixmap, QPainter, QColor, QFont, QPainterPath
from PyQt6.QtWidgets import (QPushButton, QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
                             QListWidget, QListWidgetItem, QStackedWidget, QLineEdit, QLabel,
                             QScrollArea, QSlider, QGridLayout, QButtonGroup, QFrame,
                             QStyledItemDelegate, QStyle, QMessageBox, QComboBox, QProgressBar)

from . import (label, button, Card, SettingRow, Toggle, ChoiceCard, Swatch, tile_icon,
               logo_pixmap, colors, stylesheet, run, spawn, has, open_kcm, root_helper,
               user_info, os_release, read_conf, write_conf, apply_color_scheme, apply_accent, fond_anime, teinte_de,
               plasma_script, plasma_query, is_dark, ACCENTS, HONEY, LNF, WALLPAPERS, DEMO, CONFIG_DIR, DATA, HELPER,
               GALET, carte_principale, mettre_en_avant)
from . import updates as U
from . import kcm as K
from .maj import CheckThread

BLUE, RED, ORANGE, GREEN, PURPLE, GREY, PINK, TEAL = (
    "#3D7EDB", "#E5484D", "#E8833A", "#3FA36B", "#7E57C2", "#7C7586", "#D9568C", "#2BA3A3")

# clé, libellé, icônes (thème, candidats séparés par |), couleur et lettre de secours,
# module KDE (None = page NounoursOS), description, mots-clés pour la recherche
SECTIONS = [
    [("wifi", "Wi-Fi", "network-wireless-connected-100|network-wireless|preferences-system-network", BLUE, "W", None, "",
      "internet sans fil reseau"),
     ("bluetooth", "Bluetooth", "preferences-system-bluetooth|bluetooth|preferences-system-network", BLUE, "B", None, "", "casque souris"),
     ("reseau", "Réseau", "preferences-system-network", BLUE, "R", "kcm_networkmanagement",
      "", "vpn ethernet proxy filaire")],
    [("notifications", "Notifications", "preferences-desktop-notification-bell", RED, "N",
      "kcm_notifications", "", "ne pas deranger alertes"),
     ("pointacces", "Point d'accès Wi-Fi", "network-wireless-hotspot|network-wireless", BLUE, "P", None, "",
      "partage connexion hotspot point acces wifi modem qr"),
     ("parefeu", "Pare-feu", "security-high|firewall-config", "#B42318", "P", None, "",
      "pare-feu firewall ufw securite ports connexions entrantes bloquer public maison"),
     ("airplay", "Recopie d'écran (AirPlay)", "video-display|preferences-desktop-display", "#2F6FDB", "A", None, "",
      "airplay iphone ipad mac recopie ecran mirroring uxplay obs diffuser telephone apple"),
     ("extinction", "Extinction programmée", "system-shutdown", "#E5484D", "E", None, "",
      "extinction programmee eteindre minuterie shutdown arret soir nuit telechargement heure"),
     ("presentation", "Mode présentation", "video-display", "#7B5BD6", "P", None, "",
      "mode presentation projecteur film live stream veille notifications ne pas deranger reunion"),
     ("rappels", "Rappels", "appointment-soon|alarm-symbolic", "#E5484D", "R", None, "",
      "rappels rappel rappelle-moi date heure agenda penser oublier alarme notification"),
     ("rangement", "Rangement des téléchargements", "folder-download|folder", "#2E9E6B", "T", None, "",
      "rangement telechargements downloads corbeille trier ranger nettoyer anciens fichiers automatique"),
     ("sante", "Santé du système", "utilities-system-monitor|dialog-information", "#2E9E6B", "S", None, "",
      "sante diagnostic disque smart temperature memoire services lent demarrage probleme panne verifier ordinateur"),
     ("wireguard", "VPN WireGuard", "network-vpn|preferences-system-network", "#2F6FDB", "V", None, "",
      "vpn wireguard tunnel acces a distance freebox serveur conf joignable reseau prive"),
     ("distance", "Bureau à distance", "krdc|preferences-desktop-remote-desktop", "#2F6FDB", "D", None, "",
      "bureau a distance rdp prendre la main partage ecran aide depannage krdp krdc"),
     ("son", "Son", "preferences-desktop-sound", RED, "S", None, "", "volume haut-parleur micro audio")],
    [("compte", "NounoursAccount", "user-identity|im-user", HONEY, "N", None, "",
      "compte nounoursaccount connexion nounourscorp pieces profil sites notifications messages defis appareils "
      "envoyer lien autre pc mes applications reinstaller newsky nounourstv photo"),
     ("maj", "Mise à jour", "system-software-update", GREY, "M", None, "", "mises a jour version securite"),
     ("migration", "Récupérer une installation", "transform-move|go-next", "#2F6FDB", "W", None, "",
      "migration windows linux ubuntu recuperer fichiers applications reglages documents favoris ancien ordinateur "
      "importer transfert venir de windows"),
     ("retour", "Retour en arrière", "edit-undo|document-revert", "#C2410C", "R", None, "",
      "instantane instantanes snapshot snapper restaurer restauration point btrfs annuler mise a jour"),
     ("capsule", "Capsule temporelle", "backup|document-save", TEAL, "C", None, "",
      "sauvegarde backup time machine restaurer disque externe fichiers perdus"),
     ("assistant", "Assistant Nounours", "help-about|dialog-question", HONEY, "A", None, "",
      "assistant nounours ia intelligence artificielle ollama llama question demander meta+n chat"),
     ("sauvegarde", "Sauvegarde", "backup|cloud-upload", "#2F6FDB", "S", None, "",
      "sauvegarde cloud chiffree restic serveur sftp disque externe nounoursos server restaurer copie hors site"),
     ("fonctions", "Fonctions", "preferences-system|configure", "#8A5A2B", "F", None, "",
      "fonctions installer retirer activer desactiver winboat launcher browser minecraft telephone localsend "
      "widgets veille instantanes mises a jour automatiques"),
     ("apropos", "À propos", "hwinfo|computer|help-about", GREY, "i", None, "",
      "version systeme info materiel"),
     ("windows", "Applications Windows", "winboat|computer", "#2F6FDB", "⊞", None, "",
      "winboat windows exe logiciels office photoshop"),
     ("jeu", "Mode jeu", "input-gaming|applications-games", GREEN, "J", None, "",
      "jeux steam gamemode proton pilote nvidia vulkan manette"),
     ("console", "Mode Console", "nounoursos-console|input-gaming", "#7A3FD9", "C", None, "",
      "console manette emulateur emulation retro es-de emulationstation retroarch nes snes playstation salon tele"),
     ("minecraft", "Serveur Minecraft", "minecraft|applications-games", "#3F8E3C", "M", None, "",
      "minecraft serveur paper jouer amis monde sauvegarde console java"),
     ("streamer", "Kit streamer", "com.obsproject.Studio|obs|camera-web", "#9146FF", "S", None, "",
      "stream live obs twitch youtube kick direct scenes cle diffusion streamer"),
     ("automatisations", "Automatisations", "system-run|chronometer", "#0E7C86", "A", None, "",
      "automatisation regle quand alors heure batterie secteur wifi appli raccourcis routine"),
     ("concentration", "Concentration", "preferences-desktop-notification-bell|notifications-disabled", "#5B5BD6",
      "C", None, "", "ne pas deranger focus travail jeu stream notifications horaire mode"),
     ("telephone", "Téléphone", "kdeconnect|smartphone|phone", GREEN, "T", "kcm_kdeconnect", "",
      "iphone android kde connect sms notifications fichiers partage"),
     ("partage", "Partage de fichiers", "document-send|folder-network", BLUE, "P", None, "",
      "airdrop localsend envoyer fichiers iphone mac windows android partager"),
     ("nettoyage", "Nettoyage", "edit-clear-all|user-trash-full", TEAL, "N", None, "",
      "espace disque plein libérer cache corbeille stockage"),
     ("doublons", "Fichiers en double", "edit-copy|document-duplicate", TEAL, "D", None, "",
      "doublons double copie copies identiques fichiers espace disque plein liberer place photos"),
     ("emporter", "Exporter mon NounoursOS", "document-export|document-save-as", "#2F6FDB", "E", None, "",
      "exporter importer emporter configuration reglages theme barre nouvel ordinateur reinstaller cle usb "
      "transferer nounours fichier"),
     ("pilotes", "Pilotes", "video-display|preferences-desktop-display", "#2E9E6B", "P", None, "",
      "pilotes pilote carte graphique gpu nvidia geforce rtx amd radeon intel driver vulkan cuda jeux lent ecran "
      "wifi bluetooth son webcam firmware microcode processeur bios uefi micrologiciel fwupd mise a jour materiel"),
     ("materiel", "Tester mon matériel", "preferences-desktop-peripherals|input-keyboard", "#7B5BD6", "T", None, "",
      "tester test materiel ecran pixels morts clavier touches haut-parleurs son micro microphone webcam camera"),
     ("webapps", "Sites en applications", "applications-internet|internet-web-browser", "#2F6FDB", "S", None, "",
      "site web application webapp youtube netflix deezer chatgpt raccourci menu fenetre separee pwa"),
     ("cleusb", "Clé d'installation", "drive-removable-media-usb|drive-removable-media", "#C2410C", "C", None, "",
      "cle usb installation demarrable bootable iso graver installer nounoursos autre ordinateur creer media"),
     ("tempsecran", "Temps d'écran", "preferences-system-time|chronometer", "#5B5BD6", "T", None, "",
      "temps ecran utilisation applications heures journee semaine bien-etre statistiques usage"),
     ("verroudyn", "Verrouillage dynamique", "system-lock-screen|bluetooth", "#2F6FDB", "V", None, "",
      "verrouillage dynamique telephone bluetooth eloigne verrouiller automatique absence securite"),
     ("economie", "Économiseur de batterie", "battery-caution|battery-low", GREEN, "E", None, "",
      "economiseur batterie economie energie autonomie faible pourcentage profil power saver"),
     ("bloqueur", "Bloqueur de publicités", "security-high|edit-delete", "#C0392B", "B", None, "",
      "bloqueur publicites pubs traqueurs pistage malveillants adblock hosts sites securite vie privee"),
     ("telecommande", "Télécommande", "smartphone|phone", GREEN, "T", None, "",
      "telecommande telephone iphone android piloter musique volume luminosite presentation qr code distance")],
    [("apparence", "Apparence", "preferences-desktop-theme-global", "#3B2A4F", "A", None, "",
      "theme sombre clair couleur accent"),
     ("bureau", "Bureau et Dock", "preferences-desktop", "#3B2A4F", "D", None, "",
      "dock barre panneau disposition mac classique galet dex samsung"),
     ("fond", "Fond d'écran", "preferences-desktop-wallpaper", TEAL, "F", None, "", "image wallpaper"),
     ("ecrans", "Écrans", "preferences-desktop-display-randr|preferences-desktop-display", BLUE, "É",
      "kcm_kscreen", "", "resolution moniteur luminosite nuit echelle"),
     ("polices", "Polices", "preferences-desktop-font", GREY, "P", "kcm_fonts", "", "texte taille"),
     ("couleurs", "Couleurs", "preferences-desktop-color", GREY, "C", "kcm_colors", "", "schema"),
     ("icones", "Icônes", "preferences-desktop-icons", GREY, "I", "kcm_icons", "", "theme icones"),
     ("pointeur", "Pointeur", "preferences-desktop-cursors", GREY, "P", "kcm_cursortheme", "",
      "curseur souris"),
     ("effets", "Effets", "preferences-desktop-effects", PURPLE, "E", "kcm_kwin_effects", "",
      "animation transparence flou"),
     ("splash", "Écran de chargement", "preferences-system-splash", PURPLE, "C", "kcm_splashscreen", "",
      "demarrage session")],
    [("fenetres", "Fenêtres", "preferences-system-windows-behavior|preferences-system-windows", GREY, "F",
      "kcm_kwinoptions", "", "focus clic barre titre"),
     ("bureaux", "Bureaux virtuels", "preferences-desktop-virtual", GREY, "B", "kcm_kwin_virtualdesktops",
      "", "espaces"),
     ("raccourcis", "Raccourcis clavier", "preferences-desktop-keyboard-shortcut", GREY, "R", "kcm_keys",
      "", "touches combinaison"),
     ("recherche", "Recherche", "system-search", GREY, "R", "kcm_plasmasearch", "", "krunner spotlight"),
     ("recherchefichiers", "Recherche dans les fichiers", "edit-find|system-search", GREY, "F", None, "",
      "contenu documents pdf photos scans ocr index alt espace trouver texte")],
    [("veille", "Écran de veille", "preferences-desktop-screensaver", "#5B5BD6", "V", None, "",
      "economiseur screensaver horloge inactivite"),
     ("verrouillage", "Écran de verrouillage", "system-lock-screen", GREY, "V", "kcm_screenlocker", "",
      "mot de passe veille"),
     ("parental", "Contrôle parental", "preferences-system-parental-controls|user-identity", "#2E8B57", "P", None, "",
      "controle parental enfant enfants temps d ecran horaires limite applis bloquees filtrage sites famille"),
     ("coffre", "Coffre-fort", "folder-locked|security-high", "#6B4E9B", "C", None, "",
      "coffre fort chiffre chiffrement secret prive dossier mot de passe vault"),
     ("empreinte", "Empreinte et visage", "preferences-desktop-user-password", PINK, "E", None, "",
      "empreinte digitale doigt touch id visage howdy deverrouillage"),
     ("utilisateurs", "Utilisateurs", "preferences-system-users|system-users", GREY, "U", "kcm_users", "",
      "compte mot de passe photo"),
     ("invite", "Session invité", "system-users|user-identity", GREY, "I", None, "",
      "invite visiteur session invité compte temporaire prêter ordinateur"),
     ("connexion", "Écran de connexion", "preferences-system-login", GREY, "C", "kcm_sddm", "",
      "sddm ouverture session"),
     ("energie", "Énergie", "preferences-system-power-management", GREEN, "É",
      "kcm_powerdevilprofilesconfig", "", "batterie veille"),
     ("batterie", "Santé de la batterie", "battery-good|battery", GREEN, "B", None, "",
      "batterie charge 80 limite santé usure portable"),
     ("accessibilite", "Accessibilité", "preferences-desktop-accessibility", BLUE, "A", "kcm_access", "",
      "malvoyant loupe")],
    [("langue", "Langue et région", "preferences-desktop-locale", BLUE, "L", "kcm_regionandlang", "",
      "francais format"),
     ("date", "Date et heure", "preferences-system-time", BLUE, "H", "kcm_clock", "", "fuseau horloge"),
     ("clavier", "Clavier", "preferences-desktop-keyboard|input-keyboard", GREY, "C", "kcm_keyboard", "",
      "azerty disposition"),
     ("souris", "Souris", "preferences-desktop-mouse|input-mouse", GREY, "S", "kcm_mouse", "",
      "pointeur vitesse"),
     ("pave", "Pavé tactile", "preferences-desktop-touchpad|input-touchpad", GREY, "P", "kcm_touchpad", "",
      "touchpad trackpad gestes"),
     ("imprimantes", "Imprimantes", "printer", GREY, "I", "kcm_printer_manager", "", "imprimer scanner"),
     ("applis", "Applications par défaut", "preferences-desktop-default-applications", GREY, "A",
      "kcm_componentchooser", "", "navigateur defaut"),
     ("fichiers", "Associations de fichiers", "preferences-desktop-filetype-association", GREY, "F",
      "kcm_filetypes", "", "ouvrir avec type"),
     ("demarrage", "Ouverture au démarrage", "preferences-system-session-services|system-run", GREY, "O",
      "kcm_autostart", "", "autostart"),
     ("session", "Session", "preferences-system-session-services", GREY, "S", "kcm_smserver", "",
      "eteindre redemarrer"),
     ("disques", "Disques et clés USB", "preferences-system-disks|drive-harddisk", GREY, "D",
      "kcm_device_automounter", "", "montage usb")],
    [("tous", "Tous les réglages", "applications-system|preferences-system", GREY, "…", None, "",
      "avance avances kde configuration")],
]
ITEMS = {s[0]: s for group in SECTIONS for s in group}

# Barre latérale : quelques catégories au lieu de 65 entrées. Une catégorie d'une seule section
# ouvre directement sa page ; les autres affichent la liste de leurs réglages.
# (clé, libellé, icône = celle d'une section, sous-titre, sections)
BARRE = [
    [("wifi", "Wi-Fi", "wifi", "", ["wifi"]),
     ("bluetooth", "Bluetooth", "bluetooth", "", ["bluetooth"]),
     ("cat-reseau", "Réseau et Internet", "reseau", "Connexions, partage et protection",
      ["reseau", "wireguard", "pointacces", "partage", "telecommande", "distance", "bloqueur", "parefeu"]),
     ("cat-appareils", "Appareils", "telephone", "Téléphone, iPhone, imprimantes, clavier, souris",
      ["telephone", "airplay", "pilotes", "materiel", "imprimantes", "clavier", "souris", "pave", "disques"]),
     ("cat-ecrans", "Écrans et son", "ecrans", "Affichage, volume, écran de veille, présentation",
      ["ecrans", "son", "veille", "presentation"]),
     ("cat-notifications", "Notifications", "notifications", "Alertes, concentration, rappels, temps d'écran",
      ["notifications", "concentration", "rappels", "tempsecran"])],
    [("cat-perso", "Personnalisation", "apparence", "Thème, fond d'écran, barre et icônes",
      ["apparence", "fond", "bureau", "couleurs", "icones", "polices", "pointeur", "effets", "splash",
       "connexion"]),
     ("cat-productivite", "Recherche et productivité", "recherche", "Recherche, assistant, fenêtres et raccourcis",
      ["recherche", "recherchefichiers", "assistant", "automatisations", "fenetres", "bureaux", "raccourcis"])],
    [("cat-comptes", "Comptes et sécurité", "compte", "NounoursAccount, utilisateurs, verrouillage",
      ["compte", "utilisateurs", "invite", "empreinte", "verrouillage", "verroudyn", "parental", "coffre"]),
     ("cat-sauvegarde", "Sauvegarde et restauration", "capsule", "Capsule temporelle, sauvegarde, retour en arrière",
      ["capsule", "sauvegarde", "retour", "emporter", "cleusb"]),
     ("cat-applis", "Applications", "applis", "Par défaut, au démarrage, Windows, fonctions",
      ["applis", "webapps", "fichiers", "demarrage", "windows", "migration", "fonctions"]),
     ("cat-jeux", "Jeux et création", "jeu", "Mode jeu, mode Console, Minecraft, streaming",
      ["jeu", "console", "minecraft", "streamer"])],
    [("maj", "Mise à jour", "maj", "", ["maj"]),
     ("cat-systeme", "Système", "apropos", "Énergie, batterie, langue, date, stockage",
      ["sante", "energie", "extinction", "batterie", "economie", "nettoyage", "doublons", "rangement", "langue", "date", "accessibilite", "session", "apropos",
       "tous"])],
]
CATS = {c[0]: c for groupe in BARRE for c in groupe}
CATEGORIE_DE = {k: c[0] for c in CATS.values() for k in c[4]}

# Phrase courte affichée sous chaque réglage dans la liste d'une catégorie
RESUMES = {
    "reseau": "Câble, VPN et proxy", "pointacces": "Partager la connexion de l'ordinateur",
    "wireguard": "Tunnel vers votre box ou votre serveur", "partage": "Envoyer des fichiers aux appareils proches", "distance": "Prendre la main ou se faire aider",
    "parefeu": "Bloquer les connexions indésirables", "telephone": "Notifications, SMS et fichiers du téléphone",
    "airplay": "Afficher l'écran d'un iPhone, d'un iPad ou d'un Mac", "imprimantes": "Imprimantes et scanners",
    "clavier": "Disposition et répétition des touches", "souris": "Vitesse et boutons",
    "pave": "Gestes et défilement", "disques": "Clés USB et disques externes",
    "ecrans": "Résolution, taille du texte, lumière nocturne", "son": "Haut-parleurs, casque et micro",
    "veille": "Animation quand l'ordinateur ne sert pas", "notifications": "Ce qui s'affiche et comment",
    "concentration": "Mettre les notifications en pause", "apparence": "Clair, sombre, thème et couleur d'accent",
    "fond": "Image ou fond animé", "bureau": "Barre, dock et menu Démarrer", "couleurs": "Schéma de couleurs",
    "icones": "Thème d'icônes", "polices": "Police et taille du texte", "pointeur": "Thème et taille du curseur",
    "effets": "Animations, transparence et flou", "splash": "Animation à l'ouverture de session",
    "connexion": "Écran où l'on choisit son compte", "recherche": "Alt+Espace : ce qui est cherché",
    "recherchefichiers": "Trouver un document par son contenu", "assistant": "Demander en français (Meta+N)",
    "automatisations": "Quand… alors… : des règles automatiques", "fenetres": "Comportement des fenêtres",
    "bureaux": "Plusieurs bureaux", "raccourcis": "Combinaisons de touches",
    "compte": "Votre compte, vos appareils, notifications et défis", "utilisateurs": "Comptes, mots de passe et photos",
    "invite": "Prêter l'ordinateur sans rien partager", "empreinte": "Déverrouiller avec le doigt",
    "verrouillage": "Mot de passe et délai de verrouillage", "parental": "Temps d'écran et applications des enfants",
    "coffre": "Un dossier chiffré pour vos secrets", "capsule": "Copies régulières de vos fichiers",
    "sauvegarde": "Copie chiffrée sur un serveur ou un disque", "retour": "Revenir à un état précédent du système",
    "applis": "Navigateur, courriel, lecteur…", "fichiers": "Quelle application ouvre quel fichier",
    "demarrage": "Applications lancées à la connexion", "windows": "Lancer des logiciels Windows",
    "migration": "Fichiers, applications et réglages d'un autre système", "fonctions": "Ajouter ou retirer des fonctions",
    "jeu": "Performances et manettes", "console": "Jouer à la manette, comme sur une console", "minecraft": "Un serveur pour jouer entre amis",
    "streamer": "OBS prêt pour Twitch, YouTube et Kick", "energie": "Veille et économie d'énergie",
    "batterie": "Limiter la charge pour qu'elle dure", "nettoyage": "Libérer de l'espace disque",
    "langue": "Langue et formats", "date": "Fuseau horaire et horloge", "accessibilite": "Loupe, contraste, aides",
    "session": "Ouverture et fermeture de session", "apropos": "Version et matériel",
    "tous": "Chaque réglage du système, en liste",
    "sante": "Disques, température, mémoire, démarrage : tout va bien ?",
    "rappels": "« Rappelle-moi demain à 9 h d'appeler Paul »",
    "extinction": "Éteindre l'ordinateur dans une heure, ou à 23 h",
    "presentation": "Ni notification, ni écran de veille pendant une présentation",
    "rangement": "Les vieux téléchargements partent à la Corbeille",
    "pilotes": "Tout le matériel, ses pilotes et leurs mises à jour",
    "tempsecran": "Le temps passé dans chaque application",
    "verroudyn": "Verrouiller quand le téléphone s'éloigne",
    "economie": "Économie d'énergie automatique quand la batterie baisse",
    "bloqueur": "Publicités et traqueurs bloqués partout",
    "materiel": "Écran, clavier, son, micro et webcam",
    "webapps": "Un site dans sa propre fenêtre, dans le menu",
    "cleusb": "Créer une clé USB pour installer NounoursOS",
    "doublons": "Retrouver les copies identiques et libérer de la place",
    "emporter": "Tout son bureau dans un fichier, pour un autre ordinateur",
    "telecommande": "Piloter la musique et l'écran depuis le téléphone",
}


# --------------------------------------------------------------------------

class GraphiqueSemaine(QWidget):
    """Barres des 7 derniers jours (temps d'écran)."""
    JOURS = ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."]

    def __init__(self, donnees):
        super().__init__()
        self.donnees = donnees
        self.setMinimumHeight(140)

    def paintEvent(self, _e):
        from PyQt6.QtGui import QPainter, QColor
        from PyQt6.QtCore import QRectF
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = colors()
        haut = max([s for _d, s in self.donnees] + [3600])
        n = len(self.donnees) or 1
        larg = self.width() / n
        for i, (jour, sec) in enumerate(self.donnees):
            h = (self.height() - 34) * sec / haut
            x = i * larg + larg * 0.25
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#D98A3F") if i == n - 1 else QColor(c["border"]))
            p.drawRoundedRect(QRectF(x, self.height() - 20 - h, larg * 0.5, max(2, h)), 4, 4)
            p.setPen(QColor(c["sub"]))
            p.drawText(QRectF(i * larg, self.height() - 18, larg, 18), Qt.AlignmentFlag.AlignCenter,
                       self.JOURS[jour.weekday()])

class SidebarDelegate(QStyledItemDelegate):
    """Dessine la pastille rouge (nombre de mises à jour) à droite de l'élément."""

    def paint(self, p, opt, idx):
        super().paint(p, opt, idx)
        n = idx.data(Qt.ItemDataRole.UserRole + 1)
        if n:
            p.save()
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            r = opt.rect
            d = 20
            rect = QRectF(r.right() - d - 12, r.center().y() - d / 2, d, d)
            p.setBrush(QColor("#E5484D"))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(rect)
            p.setPen(QColor("white"))
            f = QFont("Inter", 8)
            f.setBold(True)
            p.setFont(f)
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter, str(n))
            p.restore()


ICONES = DATA + "/icones"


def marque_etat(etat):
    """Petite icône d'état (True = bon, False = à vérifier, None = absent), sans emoji."""
    noms = {True: ("emblem-ok-symbolic", "dialog-ok"), False: ("dialog-warning-symbolic", "dialog-warning"),
            None: ("list-remove-symbolic", "list-remove")}[etat]
    ic = next((QIcon.fromTheme(n) for n in noms if QIcon.hasThemeIcon(n)), QIcon())
    m = QLabel()
    if not ic.isNull():
        m.setPixmap(ic.pixmap(20, 20))
    else:
        m.setText({True: "OK", False: "À vérifier", None: "—"}[etat])
    return m


def nounours_icon(key, size):
    """Icône NounoursOS dessinée pour Paramètres : celle du pack d'icônes actif s'il en a une
    (nounoursos-reglage-<clé>), sinon celle de usr/share/nounoursos/icones."""
    if key and QIcon.hasThemeIcon("nounoursos-reglage-" + key):
        return QIcon.fromTheme("nounoursos-reglage-" + key).pixmap(QSize(size, size))
    path = os.path.join(ICONES, key + ".svg")
    if key and os.path.exists(path):
        return QIcon(path).pixmap(QSize(size, size))
    return None


def real_icon(names, size, color=GREY, glyph="•", key=None):
    """Icône NounoursOS si elle existe, sinon icône du thème, sinon pastille de secours."""
    pm = nounours_icon(key, size) if key else None
    if pm is not None and not pm.isNull():
        return pm
    for n in (names or "").split("|"):
        if n and QIcon.hasThemeIcon(n):
            return QIcon.fromTheme(n).pixmap(QSize(size, size))
    return tile_icon(None, color, size, glyph)


def page(title, subtitle=None):
    """Page de réglages défilante, contenu centré (largeur max 660 px)."""
    scroll = QScrollArea()
    scroll.setObjectName("NPage")
    scroll.setWidgetResizable(True)
    inner = QWidget()
    outer = QHBoxLayout(inner)
    outer.setContentsMargins(28, 22, 28, 28)
    col = QWidget()
    col.setMaximumWidth(660)
    lay = QVBoxLayout(col)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(12)
    lay.addWidget(label(title, "h1"))
    if subtitle:
        lay.addWidget(label(subtitle, "sub", wrap=True))
    outer.addWidget(col)
    scroll.setWidget(inner)
    scroll.body = lay
    return scroll


def finish(pg):
    pg.body.addStretch()
    return pg


def window_preview(dark, w=200, h=124):
    """Miniature d'un bureau clair ou sombre (choix du thème)."""
    pm = QPixmap(w * 2, h * 2)
    pm.setDevicePixelRatio(2)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.fillRect(0, 0, w, h, QColor("#2B2238" if dark else "#E9E1D8"))
    p.fillRect(QRectF(0, h - 18, w, 18), QColor("#1B1329" if dark else "#FFFFFF"))
    win = QColor("#2A2436" if dark else "#FFFFFF")
    bar = QColor("#3A3247" if dark else "#EFE9E3")
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(win)
    p.drawRoundedRect(QRectF(26, 16, w - 52, h - 46), 6, 6)
    p.setBrush(bar)
    p.drawRoundedRect(QRectF(26, 16, w - 52, 14), 6, 6)
    p.setBrush(QColor(HONEY))
    p.drawRoundedRect(QRectF(40, 44, 50, 9), 4, 4)
    p.setBrush(QColor("#4A4258" if dark else "#E6DED6"))
    for i in range(3):
        p.drawRoundedRect(QRectF(40, 60 + i * 11, w - 90 - i * 20, 6), 3, 3)
    p.end()
    return pm


def disposition_preview(cle):
    """Aperçu d'une disposition : celui du thème global (Classique, Mac) ou, pour Galet, celui du thème."""
    if cle == "galet":
        from . import themes
        chemin = themes.apercu("galet")
        return QPixmap(chemin) if chemin else QPixmap()
    return lnf_preview(f"org.nounoursos.{cle}")


def lnf_preview(lnf_id):
    path = os.path.join(LNF, lnf_id, "contents", "previews", "preview.png")
    return QPixmap(path) if os.path.exists(path) else QPixmap()


# ==========================================================================
CATEGORIES = {
    "appearance": "Apparence", "appearanceandstyle": "Apparence", "colors": "Apparence",
    "fonts": "Apparence", "icons": "Apparence", "themes": "Apparence", "decorations": "Apparence",
    "workspace": "Espace de travail", "workspacetheme": "Espace de travail", "desktopbehavior": "Espace de travail",
    "windowmanagement": "Fenêtres", "shortcuts": "Raccourcis", "search": "Recherche",
    "personalization": "Personnalisation", "applications": "Applications",
    "applications-defaults": "Applications", "notifications": "Notifications",
    "regionalsettings": "Langue et région", "accessibility": "Accessibilité",
    "network": "Réseau", "connectivity": "Réseau", "networksettings": "Réseau", "bluetooth": "Réseau",
    "hardware": "Matériel", "input-devices": "Matériel", "display": "Matériel",
    "multimedia": "Matériel", "audio": "Matériel", "power-management": "Énergie",
    "removable_devices": "Matériel", "printers": "Matériel",
    "system-administration": "Système", "session": "Système", "security-privacy": "Sécurité et confidentialité",
    "infos": "Informations",
}


class KcmPage(QWidget):
    """Un module de réglage KDE affiché dans Paramètres, avec ses boutons."""

    def __init__(self, kcm_id, title, icon_pm, back=None):
        super().__init__()
        self.title = title
        self.kcm_id = kcm_id
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)

        head = QWidget()
        head.setObjectName("NPage")
        hl = QHBoxLayout(head)
        hl.setContentsMargins(24, 16, 24, 10)
        if back:
            hl.addWidget(button("‹ Retour", "link", back))
        ic = QLabel()
        ic.setPixmap(icon_pm)
        hl.addWidget(ic)
        hl.addWidget(label(title, "h1"))
        hl.addStretch()
        v.addWidget(head)

        self.module = K.Module(kcm_id)
        if self.module.ok:
            body = QWidget()
            bl = QVBoxLayout(body)
            bl.setContentsMargins(12, 0, 12, 0)
            bl.addWidget(self.module.widget)
            v.addWidget(body, 1)

            bar = QWidget()
            bar.setObjectName("NPage")
            b = QHBoxLayout(bar)
            b.setContentsMargins(24, 10, 24, 14)
            self.b_def = button("Par défaut", None, self.module.par_defaut)
            self.b_reset = button("Rétablir", None, self.module.recharger)
            self.b_apply = button("Appliquer", "primary", self.module.enregistrer)
            b.addWidget(self.b_def)
            b.addStretch()
            b.addWidget(self.b_reset)
            b.addWidget(self.b_apply)
            v.addWidget(bar)
            self._timer = QTimer(self)
            self._timer.timeout.connect(self._update_buttons)
            self._timer.start(400)
            self._update_buttons()
        else:
            # Pont indisponible ou module introuvable : ouverture dans une fenêtre à part
            box = QWidget()
            box.setObjectName("NPage")
            bl = QVBoxLayout(box)
            bl.setContentsMargins(24, 10, 24, 24)
            bl.addWidget(label("Ce réglage s'ouvre dans sa propre fenêtre.", "sub"))
            bl.addWidget(button(f"Ouvrir « {title} »", "primary", lambda: open_kcm(kcm_id)),
                         0, Qt.AlignmentFlag.AlignLeft)
            bl.addStretch()
            v.addWidget(box, 1)

    def _update_buttons(self):
        dirty = self.module.a_enregistrer()
        self.b_apply.setEnabled(dirty)
        self.b_reset.setEnabled(dirty)


class Settings(QMainWindow):
    def __init__(self, start=None):
        super().__init__()
        self.setWindowTitle("Paramètres")
        self.setWindowIcon(QIcon.fromTheme("preferences-system"))
        self.resize(1000, 680)
        self.pages = {}

        central = QWidget()
        central.setObjectName("Page")
        h = QHBoxLayout(central)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)

        # --- Barre latérale ---
        side = QFrame()
        side.setObjectName("Sidebar")
        side.setFixedWidth(260)
        sv = QVBoxLayout(side)
        sv.setContentsMargins(10, 14, 10, 10)
        sv.setSpacing(8)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Rechercher")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.filter)
        sv.addWidget(self.search)
        carte = self.user_card()
        carte.setObjectName("CarteCompte")
        sv.addWidget(carte)
        self.list = QListWidget()
        self.list.setIconSize(QSize(24, 24))
        self.list.setItemDelegate(SidebarDelegate(self.list))
        self.list.currentItemChanged.connect(self.on_select)
        sv.addWidget(self.list, 1)

        h.addWidget(side)

        droite = QWidget()
        dv = QVBoxLayout(droite)
        dv.setContentsMargins(0, 0, 0, 0)
        dv.setSpacing(0)
        self.ariane = QPushButton()
        self.ariane.setObjectName("Ariane")
        self.ariane.setFlat(True)
        self.ariane.setCursor(Qt.CursorShape.PointingHandCursor)
        self.ariane.setStyleSheet("QPushButton#Ariane { text-align: left; padding: 12px 28px 0 26px; border: none;"
                                  f" background: transparent; color: {HONEY}; font-size: 10pt; }}")
        self.ariane.clicked.connect(lambda: self.select(self.ariane.property("cat")))
        self.ariane.hide()
        dv.addWidget(self.ariane)
        self.stack = QStackedWidget()
        dv.addWidget(self.stack, 1)
        h.addWidget(droite, 1)
        self.setCentralWidget(central)

        self.inline = None          # page de module ouverte depuis une autre page
        self.fill_list()
        self.select(start or "maj" if U.load_state().count else (start or "wifi"))
        # Mises à jour : la page et la pastille suivent le service en direct
        os.makedirs(U.CACHE_DIR, exist_ok=True)
        self.watch = QFileSystemWatcher([U.CACHE_DIR], self)
        if os.path.exists(U.STATE_FILE):
            self.watch.addPath(U.STATE_FILE)
        self.watch.directoryChanged.connect(self.on_state_changed)
        self.watch.fileChanged.connect(self.on_state_changed)
        self.badge_timer = QTimer(self)
        self.badge_timer.timeout.connect(self.on_state_changed)
        self.badge_timer.start(60_000)

    # --- Barre latérale ------------------------------------------------------
    def user_card(self):
        from . import compte
        login, full = user_info()
        na = compte.utilisateur() or ({"name": "Camille", "username": "camille"} if DEMO else None)
        w = QFrame()
        w.setCursor(Qt.CursorShape.PointingHandCursor)
        lay = QHBoxLayout(w)
        lay.setContentsMargins(6, 6, 6, 6)
        av = QLabel()
        face = os.path.expanduser("~/.face.icon")
        if na and os.path.exists(compte.AVATAR):
            face = compte.AVATAR
        if os.path.exists(face):
            pm = QPixmap(face).scaled(44, 44, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                      Qt.TransformationMode.SmoothTransformation)
        else:
            pm = tile_icon(None, HONEY, 44, ((na or {}).get("name") or full or login)[:1].upper())
        av.setPixmap(pm)
        lay.addWidget(av)
        v = QVBoxLayout()
        v.setSpacing(0)
        n = label((na or {}).get("name") or full)
        n.setStyleSheet("font-weight: 700; font-size: 10.5pt;")
        v.addWidget(n)
        v.addWidget(label("NounoursAccount · @" + na.get("username", "") if na else
                          "Se connecter à NounoursAccount", "sub"))
        lay.addLayout(v, 1)
        w.mouseReleaseEvent = lambda e: self.select("compte")
        return w

    @staticmethod
    def section_dispo(key):
        """Section affichable : page NounoursOS, ou module KDE réellement installé."""
        e = ITEMS.get(key)
        return e is not None and (not e[5] or K.existe(e[5]))

    def sections_de(self, cat):
        return [k for k in CATS[cat][4] if self.section_dispo(k)]

    def fill_list(self):
        """Catégories (affichage normal) + toutes les sections (cachées, montrées par la recherche)."""
        self.list.clear()
        count = U.load_state().count
        first = True
        for groupe in BARRE:
            groupe = [c for c in groupe if self.sections_de(c[0])]
            if not groupe:
                continue
            if not first:
                sep = QListWidgetItem()
                sep.setFlags(Qt.ItemFlag.NoItemFlags)
                sep.setSizeHint(QSize(10, 10))
                sep.setData(Qt.ItemDataRole.UserRole, None)
                self.list.addItem(sep)
            first = False
            for ckey, titre, icone, _sous, _secs in groupe:
                _, _, icon, color, glyph, *_ = ITEMS[icone]
                it = QListWidgetItem(QIcon(real_icon(icon, 24, color, glyph, icone)), titre)
                it.setData(Qt.ItemDataRole.UserRole, ckey)
                it.setData(Qt.ItemDataRole.UserRole + 2, "cat")
                it.setSizeHint(QSize(200, 36))
                if ckey == "maj" and count:
                    it.setData(Qt.ItemDataRole.UserRole + 1, count)
                self.list.addItem(it)
        # Sections une par une, pour les résultats de recherche
        for group in SECTIONS:
            for key, title, icon, color, glyph, kcm, desc, kw in group:
                if key in CATS or not self.section_dispo(key):
                    continue
                it = QListWidgetItem(QIcon(real_icon(icon, 24, color, glyph, key)), title)
                it.setData(Qt.ItemDataRole.UserRole, key)
                it.setData(Qt.ItemDataRole.UserRole + 2, "section")
                it.setSizeHint(QSize(200, 34))
                self.list.addItem(it)
                it.setHidden(True)        # (sans effet avant addItem)

    def on_state_changed(self, *_):
        if os.path.exists(U.STATE_FILE) and U.STATE_FILE not in self.watch.files():
            self.watch.addPath(U.STATE_FILE)
        self.refresh_badge()
        if "maj" in self.pages:
            self._maj_refresh()

    def refresh_badge(self):
        count = U.load_state().count
        for i in range(self.list.count()):
            it = self.list.item(i)
            if it.data(Qt.ItemDataRole.UserRole) == "maj":
                it.setData(Qt.ItemDataRole.UserRole + 1, count or None)

    def filter(self, text):
        """Sans recherche : les catégories. Avec : les réglages qui correspondent, à plat."""
        t_norm = _strip_accents(text.strip().lower())
        for i in range(self.list.count()):
            it = self.list.item(i)
            key = it.data(Qt.ItemDataRole.UserRole)
            genre = it.data(Qt.ItemDataRole.UserRole + 2)
            if not t_norm:
                it.setHidden(genre == "section")
                continue
            if key is None or (genre == "cat" and key.startswith("cat-")):
                it.setHidden(True)
                continue
            entry = ITEMS[key]
            hay = _strip_accents((entry[1] + " " + entry[7] + " " + entry[6] + " " + RESUMES.get(key, "")).lower())
            it.setHidden(t_norm not in hay)
        if not t_norm:
            # Revenir à la catégorie de la page affichée
            cle = getattr(self, "cle_affichee", None)
            self._surligner(CATEGORIE_DE.get(cle, cle))
        if hasattr(self, "tous_filtre"):
            self.tous_filtre.setText(text)

    def open_page(self, key):
        """Reconstruit une page (après un changement qui modifie son contenu) et l'affiche."""
        old = self.pages.pop(key, None)
        if old is not None:
            self.stack.removeWidget(old)
            old.deleteLater()
        self.pages[key] = self.build(key)
        self.stack.addWidget(self.pages[key])
        self.stack.setCurrentWidget(self.pages[key])

    def _surligner(self, key):
        """Met en évidence une entrée visible de la barre, sans ouvrir de page."""
        for i in range(self.list.count()):
            it = self.list.item(i)
            if it.data(Qt.ItemDataRole.UserRole) == key and not it.isHidden():
                self.list.blockSignals(True)
                self.list.setCurrentRow(i)
                self.list.blockSignals(False)
                return True
        return False

    def select(self, key):
        """Ouvre une catégorie ou un réglage (depuis le code, la ligne de commande ou un lien)."""
        if not key:
            return
        if key in CATS or not self._surligner(key):
            self._surligner(key if key in CATS else CATEGORIE_DE.get(key))
        self.afficher(key)

    def confirm_leave(self):
        """True si on peut quitter la page actuelle (changements appliqués ou abandonnés)."""
        cur = self.stack.currentWidget()
        if isinstance(cur, KcmPage) and cur.module and cur.module.a_enregistrer():
            r = QMessageBox.question(self, "Paramètres",
                                     f"Appliquer les changements de « {cur.title} » ?",
                                     QMessageBox.StandardButton.Apply | QMessageBox.StandardButton.Discard
                                     | QMessageBox.StandardButton.Cancel)
            if r == QMessageBox.StandardButton.Cancel:
                return False
            if r == QMessageBox.StandardButton.Apply:
                cur.module.enregistrer()
            else:
                cur.module.recharger()
        return True

    def on_select(self, cur, _prev):
        if not cur:
            return
        key = cur.data(Qt.ItemDataRole.UserRole)
        if key is None:
            return
        if not self.afficher(key):
            self.list.blockSignals(True)
            self.list.setCurrentItem(_prev)
            self.list.blockSignals(False)

    def afficher(self, key):
        """Affiche la page d'une catégorie ou d'un réglage. False si l'utilisateur annule."""
        if key in CATS and key not in ITEMS:
            secs = self.sections_de(key)
            if len(secs) == 1:
                key = secs[0]
        if not self.confirm_leave():
            return False
        self.close_inline()
        if key not in self.pages:
            self.pages[key] = self.page_categorie(key) if key in CATS and key not in ITEMS else self.build(key)
            self.stack.addWidget(self.pages[key])
        self.stack.setCurrentWidget(self.pages[key])
        self.cle_affichee = key
        cat = CATEGORIE_DE.get(key)
        if key in ITEMS and cat and cat.startswith("cat-") and len(self.sections_de(cat)) > 1:
            self.ariane.setText("‹  " + CATS[cat][1])
            self.ariane.setProperty("cat", cat)
            self.ariane.show()
        else:
            self.ariane.hide()
        return True

    def page_categorie(self, cat):
        """Liste des réglages d'une catégorie."""
        _ck, titre, _ic, sous, _secs = CATS[cat]
        pg = page(titre, sous or None)
        card = Card()
        for key in self.sections_de(cat):
            _, title, icon, color, glyph, *_ = ITEMS[key]
            r = SettingRow(title, RESUMES.get(key), None, real_icon(icon, 28, color, glyph, key), chevron=True)
            r.clicked.connect(lambda k=key: self.afficher(k))
            card.add(r)
        pg.body.addWidget(card)
        return finish(pg)

    # --- Pages ------------------------------------------------------------------
    def build(self, key):
        builder = getattr(self, "page_" + key, None)
        if builder:
            return builder()
        return self.page_kcm(key)

    def page_kcm(self, key):
        _, title, icon, color, glyph, kcm, desc, _kw = ITEMS[key]
        return KcmPage(kcm, title, real_icon(icon, 32, color, glyph, key))

    def open_inline(self, kcm, title, icon_names="preferences-system"):
        """Ouvre un module KDE dans la fenêtre, avec « ‹ Retour » vers la page actuelle."""
        if not self.confirm_leave():
            return
        back_to = self.stack.currentWidget()
        self.close_inline()
        pg = KcmPage(kcm, title, real_icon(icon_names, 32), back=lambda: self.back_from_inline(back_to))
        self.inline = pg
        self.stack.addWidget(pg)
        self.stack.setCurrentWidget(pg)

    def back_from_inline(self, target):
        if not self.confirm_leave():
            return
        self.stack.setCurrentWidget(target)
        self.close_inline()

    def close_inline(self):
        if self.inline is not None:
            self.stack.removeWidget(self.inline)
            self.inline.deleteLater()
            self.inline = None

    # Tous les réglages ----------------------------------------------------------
    def page_tous(self):
        pg = page("Tous les réglages", "Chaque réglage du système, sans quitter Paramètres.")
        self.tous_filtre = QLineEdit()
        self.tous_filtre.setPlaceholderText("Rechercher un réglage")
        self.tous_filtre.setClearButtonEnabled(True)
        pg.body.addWidget(self.tous_filtre)
        mods = [m for m in K.liste() if not m.get("cache")]
        if not mods:
            pg.body.addWidget(label("La liste complète n'est pas disponible sur ce système.", "sub"))
            pg.body.addWidget(button("Ouvrir la configuration KDE", None, lambda: spawn(["systemsettings"])),
                              0, Qt.AlignmentFlag.AlignLeft)
            return finish(pg)
        groups = {}
        for m in mods:
            groups.setdefault(CATEGORIES.get(m.get("categorie") or "", "Autres réglages"), []).append(m)
        self._tous_rows = []
        for gname in sorted(groups, key=lambda g: (g == "Autres réglages", g == "Informations", g)):
            sec = label(gname.upper(), "section")
            pg.body.addWidget(sec)
            card = Card()
            for m in sorted(groups[gname], key=lambda m: m["nom"].lower()):
                r = SettingRow(m["nom"], m.get("description") or None, None,
                               real_icon(m.get("icone"), 28, GREY, m["nom"][:1]), chevron=True)
                r.clicked.connect(lambda m=m: self.open_inline(m["id"], m["nom"], m.get("icone") or ""))
                card.add(r)
                self._tous_rows.append((r, _strip_accents((m["nom"] + " " + (m.get("description") or "")
                                                            + " " + m["id"]).lower()), card, sec))
            pg.body.addWidget(card)

        def filtrer(text):
            t = _strip_accents(text.strip().lower())
            visible_cards = set()
            for r, hay, card, sec in self._tous_rows:
                show = not t or t in hay
                r.setVisible(show)
                if show:
                    visible_cards.add(id(card))
            for r, hay, card, sec in self._tous_rows:
                card.setVisible(id(card) in visible_cards)
                sec.setVisible(id(card) in visible_cards)
        self.tous_filtre.textChanged.connect(filtrer)
        return finish(pg)

    # Wi-Fi ---------------------------------------------------------------------
    def page_wifi(self):
        pg = page("Wi-Fi")
        on = DEMO or "enabled" in run("nmcli radio wifi")
        tog = Toggle(on)
        tog.toggled.connect(lambda v: spawn(["nmcli", "radio", "wifi", "on" if v else "off"]))
        card = Card()
        cur = self._current_wifi() if on else ""
        etat = (f"Connecté à « {cur} »" if cur else "Non connecté : choisissez un réseau ci-dessous") if on \
            else "Désactivé"
        card.add(SettingRow("Wi-Fi", etat, tog, tile_icon("network-wireless", BLUE, 30, "W")))
        pg.body.addWidget(carte_principale(card))
        if cur or DEMO:
            # Partager le réseau : un code QR à scanner avec l'appareil photo d'un téléphone
            partage = Card()
            self.wifi_qr = QLabel()
            self.wifi_qr.hide()
            self.wifi_mdp = label("", "sub")
            self.wifi_mdp.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self.wifi_mdp.hide()
            b = button("Afficher le code", None, self._wifi_partager)
            partage.add(SettingRow("Partager ce réseau", "Un code QR à scanner avec l'appareil photo d'un iPhone "
                                   "ou d'un téléphone Android : il se connecte sans taper le mot de passe.", b,
                                   tile_icon("view-barcode-qr", BLUE, 30, "Q")))
            # Le code s'ajoute sous la ligne, sans filet : rien ne reste visible tant qu'il est masqué
            boite = QWidget()
            bl = QVBoxLayout(boite)
            bl.setContentsMargins(16, 4, 16, 14)
            bl.addWidget(self.wifi_qr, 0, Qt.AlignmentFlag.AlignHCenter)
            bl.addWidget(self.wifi_mdp, 0, Qt.AlignmentFlag.AlignHCenter)
            boite.hide()
            partage.lay.addWidget(boite)
            self.wifi_partage_boite = boite
            self.wifi_partage_bouton = b
            pg.body.addWidget(partage)

        pg.body.addWidget(label("RÉSEAUX DISPONIBLES", "section"))
        nets = Card()
        found = self._wifi_list() if on else []
        # Le réseau actuel en tête de liste
        found.sort(key=lambda n: n[0] != cur)
        if not on:
            nets.add(SettingRow("Wi-Fi désactivé", "Activez le Wi-Fi pour voir les réseaux autour de vous.", None))
        elif not found:
            nets.add(SettingRow("Aucun réseau détecté", "Aucun point d'accès à portée pour l'instant.", None))
        for ssid, signal, secure in found[:8]:
            sig = int(signal) if str(signal).isdigit() else 0
            r = SettingRow(ssid, ("Connecté · " if ssid == cur else "") +
                           ("Sécurisé" if secure else "Ouvert") + f" · signal {sig} %",
                           self._icone_signal(sig, secure, ssid == cur), chevron=True)
            r.clicked.connect(lambda: self.open_inline("kcm_networkmanagement", "Réseau", "preferences-system-network"))
            if ssid == cur:
                mettre_en_avant(r)
            nets.add(r)
        pg.body.addWidget(nets)
        pg.body.addWidget(label("Pour vous connecter à un réseau protégé, cliquez dessus ou utilisez "
                                "l'icône réseau dans la barre.", "sub", wrap=True))
        pg.body.addWidget(button("Réglages réseau avancés…", None,
                                 lambda: self.open_inline("kcm_networkmanagement", "Réseau",
                                                          "preferences-system-network")),
                          0, Qt.AlignmentFlag.AlignLeft)
        return finish(pg)

    def _icone_signal(self, signal, securise, connecte):
        """Barres de signal dessinées (les caractères ▂▄▆█ n'ont ni la même largeur ni la même
        ligne de base selon la police) + petit cadenas si le réseau est protégé.
        Galet : éventail du Wi-Fi (quarts de cercle) plutôt que des barres, comme sur un téléphone."""
        c = colors()
        plein = QApplication.palette().highlight().color() if connecte else QColor(c["text"])
        if GALET and connecte:
            plein = QColor(HONEY)
        vide = QColor(c["text"])
        vide.setAlphaF(0.18)
        n = max(1, min(4, (signal + 12) // 25))
        dpr = QApplication.instance().devicePixelRatio() if QApplication.instance() else 1
        lw, h = 34, 18
        pix = QPixmap(int(lw * dpr), int(h * dpr))
        pix.setDevicePixelRatio(dpr)
        pix.fill(Qt.GlobalColor.transparent)
        p = QPainter(pix)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        if GALET:
            # Quatre parts d'éventail emboîtées, pointe en bas ; celles au-delà du signal restent pâles
            cx, cy = 24.0, h - 1.5
            for i in range(3, -1, -1):
                rr = 4.5 + i * 4
                p.setBrush(plein if i < n else vide)
                chemin = QPainterPath()
                chemin.moveTo(cx, cy)
                chemin.arcTo(QRectF(cx - rr, cy - rr, 2 * rr, 2 * rr), 45, 90)
                chemin.closeSubpath()
                if i:
                    trou = QPainterPath()
                    ri = rr - 2.6
                    trou.moveTo(cx, cy)
                    trou.arcTo(QRectF(cx - ri, cy - ri, 2 * ri, 2 * ri), 45, 90)
                    trou.closeSubpath()
                    chemin = chemin.subtracted(trou)
                p.drawPath(chemin)
        else:
            for i in range(4):
                bh = 5 + i * 4
                p.setBrush(plein if i < n else vide)
                p.drawRoundedRect(QRectF(14 + i * 5, h - 1 - bh, 3.4, bh), 1.5, 1.5)
        if securise:
            p.setBrush(QColor(c["sub"]))
            p.drawRoundedRect(QRectF(1, 9, 9, 7), 1.5, 1.5)
            from PyQt6.QtGui import QPen
            p.setPen(QPen(QColor(c["sub"]), 1.4))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawArc(QRectF(2.6, 4.5, 5.8, 8), 0, 180 * 16)
        p.end()
        lab = QLabel()
        lab.setPixmap(pix)
        lab.setToolTip(f"Signal {signal} %" + (" · protégé par un mot de passe" if securise else ""))
        return lab

    def _current_wifi(self):
        if DEMO:
            return "Freebox-NounoursCorp"
        for line in run("nmcli -t -f ACTIVE,SSID dev wifi").splitlines():
            if line.startswith("yes:") or line.startswith("oui:"):
                return line.split(":", 1)[1]
        return ""

    def _wifi_list(self):
        if DEMO:
            return [("Freebox-NounoursCorp", "92", True), ("Livebox-4F2A", "64", True),
                    ("Wi-Fi Invités", "41", False)]
        seen, out = set(), []
        for line in run("nmcli -t -f SSID,SIGNAL,SECURITY dev wifi list").splitlines():
            parts = re.split(r"(?<!\\):", line)
            if len(parts) >= 3 and parts[0] and parts[0] not in seen:
                seen.add(parts[0])
                out.append((parts[0].replace("\\:", ":"), parts[1] or "0", parts[2] not in ("", "--")))
        return out

    # Bluetooth ----------------------------------------------------------------
    def page_bluetooth(self):
        pg = page("Bluetooth")
        on = DEMO or "Powered: yes" in run("bluetoothctl show")
        tog = Toggle(on)
        tog.toggled.connect(lambda v: spawn(["bluetoothctl", "power", "on" if v else "off"]))
        card = Card()
        card.add(SettingRow("Bluetooth", "Visible sous le nom « " + socket.gethostname() + " »", tog,
                            tile_icon("preferences-system-bluetooth", BLUE, 30, "B")))
        pg.body.addWidget(carte_principale(card))
        pg.body.addWidget(label("MES APPAREILS", "section"))
        devs = Card()
        lst = [("Casque Nounours", "Connecté")] if DEMO else [
            (l.split(" ", 2)[2], "Associé") for l in run("bluetoothctl devices Paired").splitlines()
            if l.startswith("Device ") and len(l.split(" ", 2)) == 3]
        if not lst:
            devs.add(SettingRow("Aucun appareil", "Ajoutez un casque, une souris, un clavier…", None))
        for name, st in lst:
            devs.add(SettingRow(name, st, None))
        pg.body.addWidget(devs)
        rowb = QHBoxLayout()
        rowb.addWidget(button("Ajouter un appareil…", "primary", lambda: spawn(["bluedevil-wizard"])))
        rowb.addWidget(button("Réglages Bluetooth avancés…", None,
                              lambda: self.open_inline("kcm_bluetooth", "Bluetooth",
                                                       "preferences-system-bluetooth")))
        rowb.addStretch()
        wb = QWidget()
        wb.setLayout(rowb)
        pg.body.addWidget(wb)
        return finish(pg)

    # Son ------------------------------------------------------------------------
    def page_son(self):
        pg = page("Son")
        vol, muted = self._volume()
        card = Card()
        sl = QSlider(Qt.Orientation.Horizontal)
        sl.setRange(0, 100)
        sl.setValue(vol)
        sl.setFixedWidth(260)
        sl.valueChanged.connect(lambda v: spawn(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{v}%"]))
        card.add(SettingRow("Volume de sortie", None, sl, tile_icon("audio-volume-high", RED, 30, "♪")))
        mute = Toggle(muted)
        mute.toggled.connect(lambda v: spawn(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "1" if v else "0"]))
        card.add(SettingRow("Couper le son", None, mute))
        card.add(SettingRow("Sortie", self._sink_name(), None))
        pg.body.addWidget(card)
        pg.body.addWidget(button("Choisir la sortie et l'entrée (micro)…", None,
                                 lambda: self.open_inline("kcm_pulseaudio", "Son : sorties et micros",
                                                          "preferences-desktop-sound")),
                          0, Qt.AlignmentFlag.AlignLeft)
        return finish(pg)

    def _volume(self):
        if DEMO:
            return 65, False
        out = run("wpctl get-volume @DEFAULT_AUDIO_SINK@")
        m = re.search(r"Volume:\s*([\d.]+)", out)
        return (int(float(m.group(1)) * 100) if m else 50), "MUTED" in out

    def _sink_name(self):
        if DEMO:
            return "Haut-parleurs intégrés"
        m = re.search(r'node\.description = "([^"]+)"', run("wpctl inspect @DEFAULT_AUDIO_SINK@"))
        return m.group(1) if m else "Sortie audio par défaut"

    # Apparence ------------------------------------------------------------------
    def page_apparence(self):
        from . import themes as TH
        pg = page("Apparence", "Un thème change tout d'un coup : couleurs, fenêtres, icônes, pointeur, sons, "
                               "police, effets et fond d'écran.")
        pack, mode = TH.actuel()
        t_actuel = TH.theme(pack) or {"modes": ["clair", "sombre"], "teintes": True}
        pg.body.addWidget(label("THÈMES", "section"))
        grille_w = QWidget()
        grille = QGridLayout(grille_w)
        grille.setContentsMargins(0, 0, 0, 0)
        grille.setSpacing(14)
        grp_t = QButtonGroup(self)
        for i, t in enumerate(TH.liste()):
            ap = TH.apercu(t["id"])
            c = ChoiceCard(t["nom"], QPixmap(ap) if ap else window_preview(False), w=196, h=122)
            c.setToolTip(t["desc"])
            c.setChecked(t["id"] == pack)
            c.clicked.connect(lambda _=False, t=t: self._set_pack(t["id"]))
            grp_t.addButton(c)
            grille.addWidget(c, i // 3, i % 3)
        pg.body.addWidget(grille_w)
        self.th_msg = label((TH.theme(pack) or {}).get("desc", ""), "sub", wrap=True)
        pg.body.addWidget(self.th_msg)

        if len(t_actuel["modes"]) > 1:
            pg.body.addWidget(label("MODE", "section"))
            card = Card(margins=(16, 16, 16, 12))
            row = QHBoxLayout()
            grp = QButtonGroup(self)
            for title, d in (("Clair", False), ("Sombre", True)):
                c = ChoiceCard(title, window_preview(d), w=200, h=124)
                c.setChecked(d == (mode == "sombre"))
                c.clicked.connect(lambda _=False, d=d: self._set_theme(d))
                grp.addButton(c)
                row.addWidget(c)
            row.addStretch()
            w = QWidget()
            w.setLayout(row)
            card.add(w)
            auto = read_conf("apparence.conf", {"auto": "false"}).get("auto") == "true"
            ta = Toggle(auto)
            ta.toggled.connect(self._set_auto_theme)
            card.add(SettingRow("Automatique", "Clair le jour, sombre le soir (au coucher et au lever du soleil).",
                                ta))
            pg.body.addWidget(card)

        if not t_actuel.get("teintes"):
            self._apparence_fin(pg)
            return finish(pg)

        pg.body.addWidget(label("TEINTE", "section"))
        acc = Card(margins=(16, 12, 16, 12))
        r2 = QHBoxLayout()
        cur = read_conf("apparence.conf", {"accent": HONEY}).get("accent")
        for name, col in ACCENTS:
            s = Swatch(col, name)
            s.setChecked(col.lower() == cur.lower())
            s.clicked.connect(lambda _=False, col=col: self._set_accent(col))
            r2.addWidget(s)
        r2.addStretch()
        w2 = QWidget()
        w2.setLayout(r2)
        acc.add(w2)
        assortir = Toggle(read_conf("apparence.conf", {"assortir": "true"}).get("assortir") == "true")
        assortir.toggled.connect(lambda on: write_conf("apparence.conf", {"assortir": str(on).lower()}))
        acc.add(SettingRow("Assortir le fond d'écran", "Change aussi le fond selon la teinte choisie.", assortir))
        pg.body.addWidget(acc)
        self._apparence_fin(pg)
        return finish(pg)

    def _apparence_fin(self, pg):
        from . import transparence as TR
        pg.body.addWidget(label("TRANSPARENCE", "section"))
        tc = Card()
        choix = QComboBox()
        for cle, nom in TR.NOMS.items():
            choix.addItem(nom, cle)
        choix.setCurrentIndex(list(TR.NOMS).index(TR.niveau()))
        self.tr_msg = label("", "sub", wrap=True)

        def changer(_i):
            if DEMO:
                return
            try:
                ok = TR.appliquer(choix.currentData())
            except OSError as e:
                self.tr_msg.setText(f"Impossible : {e}")
                return
            self.tr_msg.setText("Les applications prennent la transparence à leur prochaine ouverture."
                                if ok else "Ce thème n'utilise pas le style NounoursOS : pas de transparence possible.")
            QApplication.instance().setStyleSheet(stylesheet(scoped=True))
        choix.currentIndexChanged.connect(changer)
        tc.add(SettingRow("Transparence des fenêtres", "Le fond des applications laisse deviner le bureau, "
                          "flouté comme du verre dépoli.", choix))
        pg.body.addWidget(tc)
        pg.body.addWidget(self.tr_msg)
        pg.body.addWidget(label("DÉTAILS", "section"))
        more = Card()
        for t, k in (("Polices", "kcm_fonts"), ("Icônes", "kcm_icons"), ("Pointeur de la souris", "kcm_cursortheme")):
            r = SettingRow(t, None, chevron=True)
            r.clicked.connect(lambda k=k, t=t: self.open_inline(k, t))
            more.add(r)
        pg.body.addWidget(more)

    def _set_pack(self, ident):
        from . import themes as TH
        manque = TH.manquants(ident) if not DEMO else []
        if manque:
            self.th_msg.setText("Installation de ce qu'il faut pour ce thème…")
            QApplication.processEvents()
            if not root_helper("themes-paquets", *manque):
                self.th_msg.setText("Ce thème a besoin de paquets qui n'ont pas pu être installés "
                                    "(connexion à Internet ?).")
                return
        _p, mode = TH.actuel()
        self.th_msg.setText("Application du thème…")
        QApplication.processEvents()

        class Fil(QThread):
            fini = pyqtSignal()

            def run(self):
                TH.appliquer(ident, mode)
                self.fini.emit()
        self._th_fil = Fil()
        self._th_fil.fini.connect(lambda: (self.open_page("apparence"), self.th_msg.setText(
            (TH.theme(ident) or {}).get("desc", "") + " Les applis déjà ouvertes changent de style à leur "
            "prochain lancement.")))
        self._th_fil.start()

    def _set_auto_theme(self, on):
        write_conf("apparence.conf", {"auto": str(on).lower()})
        if on and not DEMO:
            spawn(["nounoursos-automatisations", "--une-fois"])

    def _set_theme(self, dark):
        accent = read_conf("apparence.conf", {"accent": HONEY}).get("accent")
        apply_color_scheme(dark, accent)
        write_conf("apparence.conf", {"theme": "sombre" if dark else "clair"})

    def _set_accent(self, col):
        write_conf("apparence.conf", {"accent": col})
        apply_accent(col)
        conf = read_conf("apparence.conf", {"assortir": "true", "fond": "image"})
        if conf.get("assortir") != "true":
            return
        nom = teinte_de(col)
        if conf.get("fond") == "anime":
            fond_anime(nom)
        else:
            d = os.path.join(WALLPAPERS, "NounoursOS" if nom == "Miel" else "NounoursOS-" + nom)
            if os.path.isdir(d):
                spawn(["plasma-apply-wallpaperimage", d])

    # Fond d'écran ---------------------------------------------------------------
    def page_fond(self):
        pg = page("Fond d'écran")
        anime = Card()
        conf = read_conf("apparence.conf", {"fond": "image", "accent": HONEY})
        t = Toggle(conf.get("fond") == "anime")

        def basculer(on):
            write_conf("apparence.conf", {"fond": "anime" if on else "image"})
            fond_anime(teinte_de(read_conf("apparence.conf", {"accent": HONEY}).get("accent")), on)
        t.toggled.connect(basculer)
        anime.add(SettingRow("Fond animé NounoursOS", "Lumières qui dérivent doucement aux couleurs de votre "
                             "teinte. Choisir une image ci-dessous le désactive.", t,
                             real_icon("", 30, key="fond")))
        self._fond_toggle = t
        pg.body.addWidget(anime)
        pg.body.addWidget(label("IMAGES", "section"))
        grid_w = QWidget()
        grid = QGridLayout(grid_w)
        grid.setSpacing(14)
        grp = QButtonGroup(self)
        for i, (name, target, thumb) in enumerate(self._wallpapers()):
            c = ChoiceCard(name, QPixmap(thumb), w=196, h=112)
            c.clicked.connect(lambda _=False, t=target: self._set_image(t))
            grp.addButton(c)
            grid.addWidget(c, i // 3, i % 3)
        pg.body.addWidget(grid_w)
        pg.body.addWidget(button("Ajouter une photo…", None, self._pick_wallpaper), 0, Qt.AlignmentFlag.AlignLeft)
        return finish(pg)

    def _set_image(self, chemin):
        write_conf("apparence.conf", {"fond": "image"})
        self._fond_toggle.blockSignals(True)
        self._fond_toggle.setChecked(False)
        self._fond_toggle.blockSignals(False)
        spawn(["plasma-apply-wallpaperimage", chemin])

    def _wallpapers(self):
        out = []
        for d in sorted(glob.glob(os.path.join(WALLPAPERS, "*"))):
            if os.path.isdir(d):
                imgs = sorted(glob.glob(os.path.join(d, "contents", "images", "*")))
                shot = os.path.join(d, "contents", "screenshot.png")
                thumb = shot if os.path.exists(shot) else (imgs[0] if imgs else None)
                if thumb:
                    out.append((os.path.basename(d).replace("NounoursOS-", ""), d, thumb))
            elif d.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                out.append((os.path.splitext(os.path.basename(d))[0], d, d))
        out.sort(key=lambda x: x[0] != "NounoursOS")
        return out[:24]

    def _pick_wallpaper(self):
        from PyQt6.QtWidgets import QFileDialog
        f, _ = QFileDialog.getOpenFileName(self, "Choisir une image", os.path.expanduser("~/Images"),
                                           "Images (*.png *.jpg *.jpeg *.webp)")
        if f:
            self._set_image(f)

    # Bureau et Dock -------------------------------------------------------------
    def page_bureau(self):
        pg = page("Bureau et Dock")
        pg.body.addWidget(label("DISPOSITION", "section"))
        card = Card(margins=(16, 16, 16, 12))
        row = QHBoxLayout()
        grp = QButtonGroup(self)
        cur = "classique"
        try:
            with open(os.path.join(CONFIG_DIR, "disposition")) as f:
                cur = f.read().strip() or "classique"
        except OSError:
            pass
        for title, key in (("Classique", "classique"), ("Mac", "mac"), ("Galet", "galet")):
            c = ChoiceCard(title, disposition_preview(key), w=200, h=125)
            c.setChecked(key == cur)
            c.clicked.connect(lambda _=False, k=key: spawn(["nounoursos-disposition", k]))
            grp.addButton(c)
            row.addWidget(c)
        row.addStretch()
        w = QWidget()
        w.setLayout(row)
        card.add(w)
        pg.body.addWidget(card)
        pg.body.addWidget(label("Changer de disposition réinitialise la barre et le dock.", "sub"))

        pg.body.addWidget(label("MENU DÉMARRER", "section"))
        from . import barre
        from PyQt6.QtWidgets import QComboBox
        menu_actuel, place_actuelle = barre.reglages()
        mc = Card()
        self.menu_style = QComboBox()
        self.menu_style.addItem("Menu de l'ourson", "ourson")
        self.menu_style.addItem("Façon Windows 7", "windows7")
        self.menu_style.setCurrentIndex(max(0, self.menu_style.findData(menu_actuel)))
        mc.add(SettingRow("Style", "L'ourson : une courte liste (Paramètres, Magasin, Éteindre…). Windows 7 : "
                          "programmes les plus utilisés, recherche, dossiers et bouton Arrêter.", self.menu_style))
        self.menu_place = QComboBox()
        for lib, cle in (("À gauche", "gauche"), ("Au centre", "centre"), ("À droite", "droite")):
            self.menu_place.addItem(lib, cle)
        self.menu_place.setCurrentIndex(max(0, self.menu_place.findData(place_actuelle)))
        mc.add(SettingRow("Emplacement", "Dans la barre des tâches (ou la barre du haut en disposition Mac). "
                          "Au centre, les applications se regroupent avec lui.", self.menu_place))
        self.menu_style.currentIndexChanged.connect(self._menu_changer)
        self.menu_place.currentIndexChanged.connect(self._menu_changer)
        pg.body.addWidget(mc)

        pg.body.addWidget(label("DOCK ET BARRE DES TÂCHES", "section"))
        opts = Card()
        hide = Toggle(False)
        hide.toggled.connect(lambda v: plasma_script(
            "panels().forEach(function(p){ if (p.location == 'bottom') p.hiding = '%s'; })"
            % ("autohide" if v else "dodgewindows")))
        opts.add(SettingRow("Masquer automatiquement", "Le dock apparaît quand la souris touche le bas de l'écran.",
                            hide))
        size = QSlider(Qt.Orientation.Horizontal)
        size.setRange(32, 96)
        size.setValue(56)
        size.setFixedWidth(220)
        size.sliderReleased.connect(lambda: plasma_script(
            "panels().forEach(function(p){ if (p.location == 'bottom') p.height = %d; })" % size.value()))
        opts.add(SettingRow("Taille", None, size))
        pg.body.addWidget(opts)

        pg.body.addWidget(label("SUR LE BUREAU", "section"))
        wid = Card()
        for plugin, titre, sous, y, w, h, gauche in (
                ("org.nounoursos.horloge", "Horloge", "Grande heure et date, en haut à droite", 2, 22, 10, False),
                ("org.nounoursos.moniteur", "Moniteur", "Processeur, mémoire, disque, température, réseau", 13, 18, 11,
                 False),
                ("org.nounoursos.meteo", "Météo", "Le temps qu'il fait et les prochains jours (clic droit › "
                 "Configurer pour choisir la ville)", 25, 18, 12, False),
                ("org.nounoursos.agenda", "Agenda", "Vos prochains rendez-vous iCloud, Google… (clic droit › "
                 "Configurer pour ajouter le lien)", 3, 18, 15, True)):
            present = DEMO or "true" in plasma_query(
                "print(desktops().some(function(d){ return d.widgets('%s').length > 0; }))" % plugin)
            t = Toggle(present)

            def basculer(on, plugin=plugin, y=y, w=w, h=h, gauche=gauche):
                if on:
                    x = "3 * u" if gauche else "g.width - (%d + 3) * u" % w
                    plasma_script("desktops().forEach(function(d){ if (!d.widgets('%s').length) {"
                                  " var g = screenGeometry(d.screen); var u = gridUnit;"
                                  " d.addWidget('%s', %s, %d * u, %d * u, %d * u); } })"
                                  % (plugin, plugin, x, y, w, h))
                else:
                    plasma_script("desktops().forEach(function(d){ d.widgets('%s').forEach("
                                  "function(x){ x.remove(); }); })" % plugin)
            t.toggled.connect(basculer)
            wid.add(SettingRow(titre, sous, t))
        pg.body.addWidget(wid)
        return finish(pg)

    def _menu_changer(self, *_):
        from . import barre
        if DEMO:
            return
        barre.reconstruire(self.menu_style.currentData(), self.menu_place.currentData())

    # Mise à jour ------------------------------------------------------------------
    def page_maj(self):
        pg = page("Mise à jour")
        self.maj_card = Card(margins=(20, 18, 20, 18))
        box = QWidget()
        h = QHBoxLayout(box)
        h.setContentsMargins(0, 0, 0, 0)
        logo = QLabel()
        logo.setPixmap(logo_pixmap(72))
        h.addWidget(logo, 0, Qt.AlignmentFlag.AlignTop)
        v = QVBoxLayout()
        self.maj_title = label("", "h2")
        self.maj_title.setStyleSheet("font-size: 13pt; font-weight: 700;")
        self.maj_sub = label("", "sub", wrap=True)
        v.addWidget(self.maj_title)
        v.addWidget(self.maj_sub)
        btns = QHBoxLayout()
        self.maj_btn = button("", "primary", self._maj_action)
        btns.addWidget(self.maj_btn)
        btns.addStretch()
        v.addLayout(btns)
        h.addLayout(v, 1)
        self.maj_card.add(box)
        pg.body.addWidget(self.maj_card)
        self._maj_refresh()

        pg.body.addWidget(label("RÉGLAGES", "section"))
        conf = read_conf("maj.conf", {"recherche_auto": "true"})
        auto = Toggle(conf.get("recherche_auto") == "true")
        auto.toggled.connect(lambda v: write_conf("maj.conf", {"recherche_auto": "true" if v else "false"}))
        sec = Toggle(_auto_security_enabled())
        def set_sec(v):
            if not root_helper("auto-securite", "on" if v else "off"):
                sec.blockSignals(True)       # mot de passe refusé : on remet l'interrupteur
                sec.setChecked(not v)
                sec.blockSignals(False)
        sec.toggled.connect(set_sec)
        opts = Card()
        opts.add(SettingRow("Rechercher automatiquement",
                            "Vous êtes prévenu dès qu'une mise à jour de NounoursOS est disponible.", auto))
        opts.add(SettingRow("Installer les correctifs de sécurité automatiquement",
                            "Recommandé. Installés en arrière-plan, sans redémarrage forcé.", sec))
        pg.body.addWidget(opts)
        return finish(pg)

    def _maj_action(self):
        if U.load_state().count:
            spawn(["nounoursos-maj"])
            return
        self.maj_title.setText("Recherche de mises à jour…")
        self.maj_sub.setText("Connexion aux serveurs NounoursOS et Debian.")
        self.maj_btn.setEnabled(False)
        self._maj_th = CheckThread()
        self._maj_th.done.connect(lambda _s: (self.maj_btn.setEnabled(True), self._maj_refresh(),
                                              self.refresh_badge()))
        self._maj_th.etape.connect(self.maj_sub.setText)
        self._maj_th.start()

    def _maj_refresh(self):
        s = U.load_state()
        rel = os_release()
        if s.error and not s.count:
            self.maj_title.setText("Impossible de vérifier les mises à jour")
            self.maj_sub.setText(s.error)
            self.maj_btn.setText("Réessayer")
        elif s.count:
            self.maj_title.setText(s.headline() + " est disponible")
            self.maj_sub.setText(s.summary() + ("\nRecommandé : contient des correctifs de sécurité."
                                                if s.security_count else ""))
            self.maj_btn.setText("Mettre à jour maintenant…")
        else:
            self.maj_title.setText("NounoursOS est à jour")
            self.maj_sub.setText(f"{nom_version(rel.get('VERSION_ID', ''))} « {rel.get('NOUNOURSOS_CODENAME', '')} »")
            self.maj_btn.setText("Rechercher des mises à jour")

    # Modes Concentration ----------------------------------------------------------------
    APPLIS_MODE = {"jeu": [("steam.desktop", "Ouvrir Steam")],
                   "stream": [("com.obsproject.Studio.desktop", "Ouvrir OBS Studio")],
                   "travail": []}

    def page_concentration(self):
        from . import concentration as C
        from PyQt6.QtWidgets import QTimeEdit, QFileDialog
        from PyQt6.QtCore import QTime
        pg = page("Concentration", "Un clic pour couper les notifications et préparer l'ordinateur selon ce que "
                                   "vous faites. Aussi dans le Centre de contrôle, en haut à droite.")
        d = C.lire()
        for cle, m in d["modes"].items():
            pg.body.addWidget(label(m['nom'].upper(), "section"))
            card = Card()
            actif = Toggle(d["actif"] == cle)
            actif.toggled.connect(lambda on, k=cle: (C.activer(k if on else None), self.open_page("concentration")))
            card.add(SettingRow(f"Mode {m['nom']}", "Actif en ce moment" if d["actif"] == cle else "Inactif",
                                actif))
            ndp = Toggle(m.get("ne_pas_deranger", True))
            ndp.toggled.connect(lambda on, k=cle: C.regler(k, ne_pas_deranger=on))
            card.add(SettingRow("Ne pas déranger", "Aucune notification tant que le mode est actif.", ndp))
            for appli, texte in self.APPLIS_MODE.get(cle, []):
                if not (DEMO or os.path.exists(os.path.join("/usr/share/applications", appli))
                        or os.path.exists(os.path.join("/var/lib/flatpak/exports/share/applications", appli))):
                    continue
                t = Toggle(appli in m.get("applis", []))
                t.toggled.connect(lambda on, k=cle, a=appli: C.regler(
                    k, applis=sorted(set(C.lire()["modes"][k].get("applis", [])) ^ {a})))
                card.add(SettingRow(texte, "À l'activation du mode.", t))
            fond = m.get("fond", "")
            rf = SettingRow("Fond d'écran du mode", os.path.basename(fond) if fond else
                            "Aucun changement (cliquez pour en choisir un)", None, chevron=True)

            def choisir(k=cle):
                f, _ = QFileDialog.getOpenFileName(self, "Fond d'écran du mode", WALLPAPERS,
                                                   "Images (*.png *.jpg *.jpeg *.webp)")
                C.regler(k, fond=f or "")
                self.open_page("concentration")
            rf.clicked.connect(choisir)
            card.add(rf)
            h = m.get("horaire", {})
            box = QWidget()
            row = QHBoxLayout(box)
            row.setContentsMargins(0, 0, 0, 0)
            auto = Toggle(h.get("actif", False))
            debut, fin = QTimeEdit(QTime.fromString(h.get("debut", "09:00"), "HH:mm")), \
                QTimeEdit(QTime.fromString(h.get("fin", "17:00"), "HH:mm"))
            for te in (debut, fin):
                te.setDisplayFormat("HH:mm")
            semaine = Toggle(h.get("jours") == [1, 2, 3, 4, 5])

            def sauver(_=None, k=cle, auto=auto, debut=debut, fin=fin, semaine=semaine):
                C.regler(k, horaire={"actif": auto.isChecked(), "debut": debut.time().toString("HH:mm"),
                                     "fin": fin.time().toString("HH:mm"),
                                     "jours": [1, 2, 3, 4, 5] if semaine.isChecked() else [1, 2, 3, 4, 5, 6, 7]})
            for wdg in (auto, semaine):
                wdg.toggled.connect(sauver)
            for te in (debut, fin):
                te.timeChanged.connect(sauver)
            row.addWidget(label("de"))
            row.addWidget(debut)
            row.addWidget(label("à"))
            row.addWidget(fin)
            row.addSpacing(10)
            row.addWidget(label("en semaine seulement"))
            row.addWidget(semaine)
            row.addSpacing(10)
            row.addWidget(auto)
            card.add(SettingRow("Automatiquement", None, box))
            pg.body.addWidget(card)
        return finish(pg)

    # NounoursAccount -----------------------------------------------------------------------
    def page_compte(self):
        from . import compte
        pg = page("NounoursAccount", "Votre compte NounoursCorp, le même que sur les sites et NounoursLauncher.")
        user = compte.utilisateur() or ({"name": "Camille", "username": "camille", "coins": 120} if DEMO else None)
        card = Card(margins=(18, 16, 18, 16))
        if user:
            from . import espace as E
            hub = self._na_demo_hub() if DEMO else (E.hub_cache() or {})
            cache = getattr(self, "_na_cache", None) or (self._na_demo_cache() if DEMO else {})
            box = QWidget()
            h = QHBoxLayout(box)
            h.setContentsMargins(0, 0, 0, 0)
            av = QLabel()
            pm = QPixmap(compte.AVATAR) if os.path.exists(compte.AVATAR) else \
                tile_icon(None, HONEY, 64, (user.get("name") or "?")[:1].upper())
            av.setPixmap(pm.scaled(64, 64, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                   Qt.TransformationMode.SmoothTransformation))
            h.addWidget(av)
            v = QVBoxLayout()
            v.addWidget(label(user.get("name") or user.get("username", ""), "h2"))
            v.addWidget(label(f"@{user.get('username', '')}" + (" · administrateur" if user.get("admin") else ""),
                              "sub"))
            pieces = (hub.get("user") or {}).get("coins", user.get("coins"))
            if pieces is not None:
                v.addWidget(label(f"{pieces} pièces", "sub"))
            h.addLayout(v, 1)
            profil = (hub.get("user") or {}).get("profile")
            if profil:
                h.addWidget(button("Voir mon profil", None, lambda: spawn(["xdg-open", profil])), 0,
                            Qt.AlignmentFlag.AlignVCenter)
            card.add(box)
            pg.body.addWidget(card)
            self.na_etat = label("", "sub", wrap=True)
            pg.body.addWidget(self.na_etat)

            # Notifications et messages du compte
            notifs = hub.get("notifications") or {}
            messages = hub.get("messages") or {}
            items = notifs.get("items") or []
            if items or messages.get("unread"):
                pg.body.addWidget(label("Notifications", "section"))
                nc = Card()
                nb = int(notifs.get("unread") or 0)
                if nb:
                    nc.add(SettingRow(f"{nb} notification{'s' if nb > 1 else ''} non lue{'s' if nb > 1 else ''}",
                                      None, button("Tout marquer comme lu", None, self._na_marquer_lu),
                                      real_icon("preferences-desktop-notification-bell|notifications", 26)))
                if messages.get("unread"):
                    n = int(messages["unread"])
                    r = SettingRow("Messages privés", f"{n} message{'s' if n > 1 else ''} non lu{'s' if n > 1 else ''}",
                                   None, real_icon("mail-unread|mail-message", 26), chevron=True)
                    r.clicked.connect(lambda u=messages.get("url"): u and spawn(["xdg-open", u]))
                    nc.add(r)
                for n in items[:5]:
                    sous = (n.get("body") or "") + (" · non lue" if not n.get("read") else "")
                    r = SettingRow(n.get("title") or "Notification", sous.strip(" ·") or None, None,
                                   real_icon("dialog-information|emblem-information", 22), chevron=bool(n.get("url")))
                    if n.get("url"):
                        r.clicked.connect(lambda u=n["url"]: spawn(["xdg-open", u]))
                    nc.add(r)
                pg.body.addWidget(nc)

            # Défis de la semaine
            defis = hub.get("challenges") or []
            if defis:
                pg.body.addWidget(label("Défis de la semaine", "section"))
                dc = Card()
                for d in defis:
                    but = max(1, int(d.get("goal") or 1))
                    fait = int(d.get("progress") or 0)
                    if d.get("done"):
                        droite = marque_etat(True)
                    else:
                        droite = QProgressBar()
                        droite.setRange(0, but)
                        droite.setValue(min(fait, but))
                        droite.setTextVisible(False)
                        droite.setFixedWidth(120)
                    dc.add(SettingRow(d.get("title") or "Défi", f"{min(fait, but)} sur {but} · "
                                      f"{d.get('coins', 0)} pièces à gagner" if not d.get("done") else
                                      f"Réussi · {d.get('coins', 0)} pièces", droite,
                                      real_icon("games-highscores|trophy|emblem-favorite", 22)))
                pg.body.addWidget(dc)

            # En ce moment : direct, agenda, NounoursTV, NewSky
            live = hub.get("live") or {}
            agenda = hub.get("agenda") or []
            ntv = hub.get("ntv") or []
            ns = hub.get("newsky")
            if live.get("live") or agenda or ntv or ns:
                pg.body.addWidget(label("En ce moment", "section"))
                ec = Card()
                if live.get("live"):
                    r = SettingRow("En direct", live.get("title") or "Le direct a commencé.", None,
                                   real_icon("media-record|camera-video", 22), chevron=True)
                    r.clicked.connect(lambda u=live.get("url"): u and spawn(["xdg-open", u]))
                    ec.add(r)
                for e in agenda[:3]:
                    quand = self._na_date(e.get("start"))
                    r = SettingRow(e.get("title") or "Événement", " · ".join(x for x in (e.get("kind"), quand) if x),
                                   None, real_icon("view-calendar|office-calendar", 22), chevron=bool(e.get("url")))
                    if e.get("url"):
                        r.clicked.connect(lambda u=e["url"]: spawn(["xdg-open", u]))
                    ec.add(r)
                for t in ntv[:3]:
                    r = SettingRow(f"Reprendre « {t.get('title')} »",
                                   f"NounoursTV · vu à {int(round(float(t.get('progress') or 0) * 100))} %", None,
                                   real_icon("media-playback-start|video-x-generic", 22), chevron=True)
                    r.clicked.connect(lambda u=t.get("url"): u and spawn(["xdg-open", u]))
                    ec.add(r)
                if ns:
                    n = int(ns.get("online") or 0)
                    sous = (f"{n} joueur{'s' if n > 1 else ''} en ligne" if n else "Personne en ligne") + \
                        f" · {ns.get('address', 'play.nsdkplus.fr')}"
                    if ns.get("me"):
                        sous += f" · vous : {str(ns['me'].get('hours', 0)).replace('.', ',')} h de jeu"
                    adresse = ns.get("address", "play.nsdkplus.fr")
                    b = button("Copier l'adresse", None, None)
                    b.clicked.connect(lambda _=False, a=adresse, bt=b: (QApplication.clipboard().setText(a),
                                                                         bt.setText("Copiée")))
                    ec.add(SettingRow("Serveur Minecraft NewSky", sous, b, real_icon("", 22, key="minecraft")))
                pg.body.addWidget(ec)

            # Mes appareils + envoyer
            pg.body.addWidget(label("Mes appareils", "section"))
            ac = Card()
            appareils = cache.get("appareils")
            if appareils is None:
                ac.add(SettingRow("Recherche de vos appareils…", "Les PC NounoursOS connectés à ce compte.", None,
                                  real_icon("computer|computer-laptop", 26)))
            for a in appareils or []:
                ic = "computer-laptop|computer" if a.get("type") == "portable" else "computer|computer-laptop"
                if a.get("moi"):
                    droite = None
                else:
                    droite = QWidget()
                    hb = QHBoxLayout(droite)
                    hb.setContentsMargins(0, 0, 0, 0)
                    hb.addWidget(button("Envoyer…", None, lambda _=False, x=a: self._na_envoyer(x["id"], x.get("nom"))))
                    hb.addWidget(button("Oublier", None, lambda _=False, x=a: self._na_oublier(x)))
                ac.add(SettingRow(f"{a.get('nom')}" + (f" · {a['modele']}" if a.get("modele") else ""),
                                  E.resume_appareil(a), droite, real_icon(ic, 26)))
            if appareils is not None and len(appareils) <= 1:
                ac.add(SettingRow("Un seul appareil", "Connectez vos autres PC NounoursOS à ce compte pour voir leur "
                                  "état ici et leur envoyer des liens.", None))
            pg.body.addWidget(ac)
            env = Card(margins=(14, 10, 14, 10))
            ligne = QWidget()
            hl = QHBoxLayout(ligne)
            hl.setContentsMargins(0, 0, 0, 0)
            self.na_texte = QLineEdit()
            self.na_texte.setPlaceholderText("Un lien ou un texte à envoyer à tous vos autres appareils")
            self.na_texte.returnPressed.connect(lambda: self._na_envoyer("tous", None, self.na_texte.text()))
            hl.addWidget(self.na_texte, 1)
            hl.addWidget(button("Envoyer", "primary", lambda: self._na_envoyer("tous", None, self.na_texte.text())))
            env.add(ligne)
            pg.body.addWidget(env)
            recus = list(reversed(E.recus_liste()))[:5] if not DEMO else \
                [{"id": "x", "de_nom": "pc-salon", "texte": "https://nounourscorp.fr/", "quand": time.time() - 600}]
            if recus:
                rc = Card()
                for m in recus:
                    lien = E.est_lien(m.get("texte"))
                    b = button("Ouvrir" if lien else "Copier", None, None)
                    if lien:
                        b.clicked.connect(lambda _=False, t=m["texte"]: spawn(["xdg-open", t.strip()]))
                    else:
                        b.clicked.connect(lambda _=False, t=m["texte"], bt=b: (QApplication.clipboard().setText(t),
                                                                                bt.setText("Copié")))
                    rc.add(SettingRow(m.get("texte", "")[:120], f"Reçu de {m.get('de_nom') or 'un appareil'}, "
                                      f"{E.il_y_a(m.get('quand'))}", b, real_icon("document-send|mail-receive", 22)))
                pg.body.addWidget(rc)

            # Mes applications sur les autres appareils
            applis = cache.get("applis") or {}
            lignes = []
            for ident, fiche in applis.items():
                manque = cache.get("manque", {}).get(ident)
                if manque and (manque["apt"] or manque["flatpak"]):
                    lignes.append((fiche, manque))
            if lignes:
                pg.body.addWidget(label("Mes applications", "section"))
                mc = Card()
                for fiche, manque in lignes:
                    noms = E.noms_applis(manque)
                    sous = ", ".join(noms[:6]) + (f" et {len(noms) - 6} autres" if len(noms) > 6 else "")
                    mc.add(SettingRow(f"{len(noms)} application{'s' if len(noms) > 1 else ''} de "
                                      f"{fiche.get('nom') or 'un autre PC'} absente{'s' if len(noms) > 1 else ''} ici",
                                      sous, button("Installer", "primary", lambda _=False, m=manque:
                                                   self._na_installer_applis(m)),
                                      real_icon("system-software-install|applications-other", 26)))
                pg.body.addWidget(mc)

            pg.body.addWidget(label("Synchronisation", "section"))
            from . import synchro as SY
            sy = Card()
            tog = Toggle(SY.active() or DEMO)
            tog.toggled.connect(lambda v: (SY.activer(v), v and self._synchro_maintenant()))
            sy.add(SettingRow("Synchroniser mes préférences", "Thème, mode clair/sombre, disposition, fond d'écran, "
                              "Concentration, automatisations et assistant : retrouvez-les sur tous vos PC "
                              "NounoursOS. Aucun mot de passe ni fichier personnel n'est envoyé.", tog,
                              real_icon("", 26, key="sauvegarde")))
            quand = SY.derniere()
            self.sy_ligne = SettingRow("Dernière synchronisation", time.strftime("%d/%m/%Y à %H:%M", time.localtime(quand))
                                       if quand else "Jamais", button("Synchroniser", None, self._synchro_maintenant))
            sy.add(self.sy_ligne)
            pg.body.addWidget(sy)

            pg.body.addWidget(label("Options", "section"))
            oc = Card()
            regl = E.reglages()
            for cle, titre, sous in (
                    ("notifications", "Notifications du compte sur le bureau",
                     "Nouvelles notifications, messages privés et début du direct, même navigateur fermé."),
                    ("recevoir", "Recevoir les envois de mes appareils",
                     "Un lien ou un texte envoyé depuis un autre PC s'affiche ici en notification."),
                    ("appareil", "Afficher cet ordinateur dans Mes appareils",
                     "Nom, modèle, version, mises à jour en attente et place libre, visibles par vos autres PC."),
                    ("applis", "Partager la liste de mes applications",
                     "Pour réinstaller les mêmes applications d'un clic sur un autre PC.")):
                t = Toggle(regl[cle])
                t.toggled.connect(lambda on, c=cle: E.regler(c, on))
                oc.add(SettingRow(titre, sous, t))
            oc.add(SettingRow("Photo de session", "Utiliser la photo de votre compte dans le menu, sur l'écran de "
                              "verrouillage et l'écran de connexion.", button("Utiliser ma photo", None,
                                                                              self._na_photo)))
            pg.body.addWidget(oc)

            pg.body.addWidget(label("Vos sites", "section"))
            sites = Card()
            for nom, url in compte.SITES:
                r = SettingRow(nom, url.replace("https://", "").rstrip("/"), None, chevron=True)
                r.clicked.connect(lambda u=url: spawn(["xdg-open", u]))
                sites.add(r)
            pg.body.addWidget(sites)
            pg.body.addWidget(button("Se déconnecter de cet ordinateur", None, lambda: (
                compte.deconnecter(), setattr(self, "_na_cache", None), self._rafraichir_compte())), 0,
                Qt.AlignmentFlag.AlignLeft)
            if not DEMO and time.time() - getattr(self, "_na_releve", 0) > 60:
                QTimer.singleShot(0, self._na_relever)
            return finish(pg)

        card.add(SettingRow("Pas encore connecté", "Connectez-vous pour retrouver votre profil et vos pièces, "
                            "les notifications et défis de votre compte, vos autres PC NounoursOS (et leur envoyer "
                            "des liens), vos applications et vos préférences.", None, real_icon("", 30, key="compte")))
        pg.body.addWidget(card)
        self.na_btn = button("Se connecter avec NounoursAccount", "primary", self._compte_commencer)
        pg.body.addWidget(self.na_btn, 0, Qt.AlignmentFlag.AlignLeft)
        self.na_code = label("", "title", align=Qt.AlignmentFlag.AlignCenter)
        self.na_code.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.na_code.hide()
        pg.body.addWidget(self.na_code)
        self.na_msg = label("", "sub", wrap=True)
        pg.body.addWidget(self.na_msg)
        return finish(pg)

    # NounoursAccount : données du compte (en arrière-plan) et actions ------------------------
    @staticmethod
    def _na_date(iso):
        from datetime import datetime
        try:
            d = datetime.fromisoformat(str(iso).replace("Z", "+00:00")).astimezone()
        except ValueError:
            return ""
        jours = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
        return f"{jours[d.weekday()]} {d.day}/{d.month:02d} à {d.hour} h {d.minute:02d}"

    @staticmethod
    def _na_demo_hub():
        return {"user": {"coins": 120, "profile": "https://didikaria.fr/u/camille"},
                "notifications": {"unread": 2, "items": [
                    {"id": 1, "title": "Nouveau commentaire", "body": "Léo a répondu à votre message.", "read": False,
                     "url": "https://didikaria.fr/"},
                    {"id": 2, "title": "Défi réussi", "body": "+20 pièces", "read": True, "url": None}]},
                "messages": {"unread": 1, "url": "https://didikaria.fr/messages/"},
                "challenges": [{"title": "Regarder 3 épisodes", "goal": 3, "progress": 1, "coins": 30, "done": False},
                               {"title": "Jouer 1 h sur NewSky", "goal": 1, "progress": 1, "coins": 20, "done": True}],
                "agenda": [{"title": "Soirée jeux", "kind": "Live", "start": "2026-12-12T20:30:00+01:00",
                            "url": "https://didikaria.fr/"}],
                "live": {"live": True, "title": "On construit la base NewSky", "url": "https://didikaria.fr/live/"},
                "newsky": {"online": 4, "players": ["Leo"], "me": {"name": "camille", "hours": 12.5},
                           "address": "play.nsdkplus.fr"},
                "ntv": [{"title": "Le Grand Voyage", "progress": 0.42, "url": "https://ntvbydidikaria.fr/"}]}

    @staticmethod
    def _na_demo_cache():
        maintenant = time.time()
        return {"appareils": [
            {"id": "a", "moi": True, "nom": "portable-camille", "modele": "LENOVO IdeaPad 5", "type": "portable",
             "systeme": "NounoursOS 4.1", "maj": 0, "libre_go": 182.4, "total_go": 476.0, "vu": maintenant},
            {"id": "b", "moi": False, "nom": "pc-salon", "modele": "ASUS PRIME B550", "type": "fixe",
             "systeme": "NounoursOS NT 4", "maj": 12, "libre_go": 8.2, "total_go": 238.0, "vu": maintenant - 7200}],
            "applis": {"b": {"nom": "pc-salon", "apt": ["krita", "gimp"], "flatpak": ["com.discordapp.Discord"]}},
            "manque": {"b": {"apt": ["gimp"], "flatpak": []}}}

    def _na_relever(self):
        """Espace du compte, appareils et applications des autres PC, sans bloquer la fenêtre."""
        from . import espace as E

        class Fil(QThread):
            fini = pyqtSignal(object, str)

            def run(self):
                res, erreur = {}, ""
                try:
                    E.hub()
                except Exception as e:
                    erreur = str(e)
                try:
                    if E.reglages()["appareil"]:
                        E.declarer()
                    res["appareils"] = E.appareils()
                    if E.reglages()["applis"]:
                        E.publier_applis()
                    res["applis"] = E.applis_des_appareils()
                    res["manque"] = {k: E.applis_manquantes(v) for k, v in res["applis"].items()}
                except Exception as e:
                    erreur = erreur or str(e)
                    res.setdefault("appareils", [])
                self.fini.emit(res, erreur)
        self._na_releve = time.time()
        self._na_fil = Fil()

        def fini(res, erreur):
            self._na_cache = res
            courant = self.pages.get("compte")
            if courant is not None and self.stack.currentWidget() is courant:
                barre = courant.verticalScrollBar().value()
                self.open_page("compte")
                QTimer.singleShot(0, lambda: self.pages["compte"].verticalScrollBar().setValue(barre))
                if erreur and hasattr(self, "na_etat"):
                    self.na_etat.setText(erreur)
            else:
                ancien = self.pages.pop("compte", None)
                if ancien is not None:
                    self.stack.removeWidget(ancien)
                    ancien.deleteLater()
        self._na_fil.fini.connect(fini)
        self._na_fil.start()

    def _na_marquer_lu(self):
        from . import espace as E
        if not DEMO:
            try:
                E.marquer_lu()
            except Exception as e:
                return self.na_etat.setText(str(e))
        self.open_page("compte")

    def _na_envoyer(self, ident, nom, texte=None):
        from . import espace as E
        from PyQt6.QtWidgets import QInputDialog
        if texte is None:
            texte, ok = QInputDialog.getText(self, "Envoyer à " + (nom or "un appareil"),
                                             "Lien ou texte (il s'affichera en notification sur l'autre PC) :")
            if not ok:
                return
        if not texte.strip():
            return
        if DEMO:
            return self.na_etat.setText("Envoyé.")
        self.na_etat.setText("Envoi…")

        class Fil(QThread):
            fini = pyqtSignal(str)

            def run(self):
                try:
                    n = E.envoyer(ident, texte)
                    self.fini.emit(f"Envoyé à {n} appareil{'s' if n > 1 else ''} : il s'affichera dans les "
                                   "5 minutes.")
                except Exception as e:
                    self.fini.emit(str(e))
        self._na_fil_env = Fil()

        def fini(m):
            self.na_etat.setText(m)
            if m.startswith("Envoyé") and ident == "tous" and hasattr(self, "na_texte"):
                self.na_texte.clear()
        self._na_fil_env.fini.connect(fini)
        self._na_fil_env.start()

    def _na_oublier(self, a):
        from . import espace as E
        if QMessageBox.question(self, "Oublier un appareil", f"Retirer « {a.get('nom')} » de vos appareils ? "
                                "Il reviendra s'il est encore connecté à votre compte.") \
                != QMessageBox.StandardButton.Yes:
            return
        if not DEMO:
            try:
                E.oublier(a["id"])
            except Exception as e:
                return self.na_etat.setText(str(e))
        self._na_releve = 0
        self._na_cache = None
        self.open_page("compte")

    def _na_photo(self):
        from . import espace as E
        if DEMO:
            return self.na_etat.setText("Photo de session mise à jour.")
        try:
            E.photo_de_session()
            self.na_etat.setText("Photo de session mise à jour. Elle s'affiche dans le menu et à la prochaine "
                                 "ouverture de session.")
        except Exception as e:
            self.na_etat.setText(str(e))

    def _na_installer_applis(self, manque):
        """Paquets Debian en une fois (un mot de passe), puis Flathub pour ce compte (sans mot de passe)."""
        from . import magasin as M
        if DEMO:
            return self.na_etat.setText("Applications installées.")
        etapes = []
        if manque.get("apt"):
            etapes.append(["pkexec", HELPER, "magasin", "installer-plusieurs", *manque["apt"]])
        if manque.get("flatpak"):
            etapes.append(["sh", "-c", "flatpak remote-add --user --if-not-exists flathub \"$1\" && shift && "
                           "flatpak install --user -y --noninteractive flathub \"$@\"", "sh", M.FLATHUB,
                           *manque["flatpak"]])
        self.na_etat.setText("Installation des applications…")
        self._na_echecs = 0

        def suivante(code=0, _statut=None):
            if code:
                self._na_echecs += 1
            if not etapes:
                self.na_etat.setText("Applications installées." if not self._na_echecs else
                                     "Certaines applications n'ont pas pu être installées.")
                self._na_releve = 0
                return QTimer.singleShot(500, lambda: self._na_relever())
            cmd = etapes.pop(0)
            self._na_proc = QProcess(self)
            self._na_proc.finished.connect(suivante)
            self._na_proc.start(cmd[0], cmd[1:])
        suivante()

    def _rafraichir_compte(self):
        self.open_page("compte")
        old = self.findChild(QFrame, "CarteCompte")
        if old is not None:
            nouveau = self.user_card()
            nouveau.setObjectName("CarteCompte")
            old.parentWidget().layout().replaceWidget(old, nouveau)
            old.deleteLater()

    def _compte_commencer(self):
        from . import compte
        if DEMO:
            self.na_code.setText("K7QM-2XPA")
            self.na_code.show()
            self.na_msg.setText("[démo] Ouvrez nounourscorp.fr/launcher/connect.php et saisissez ce code.")
            return
        self.na_btn.setEnabled(False)
        self.na_msg.setText("Connexion à NounoursAccount…")
        try:
            d = compte.commencer()
        except compte.ErreurCompte as e:
            self.na_btn.setEnabled(True)
            self.na_msg.setText(str(e))
            return
        self.na_code.setText(d["code"])
        self.na_code.show()
        self.na_msg.setText("Une page de connexion s'ouvre dans le navigateur : validez-y ce code (déjà connecté "
                            "à NounoursAccount ? un clic suffit). Le code est valable 10 minutes.")
        spawn(["xdg-open", d["url"]])
        self._na_poll = d["poll"]
        self._na_essais = int(d.get("expires_in", 600)) // 3
        self._na_timer = QTimer(self)
        self._na_timer.timeout.connect(self._compte_verifier)
        self._na_timer.start(3000)

    def _compte_verifier(self):
        from . import compte
        self._na_essais -= 1
        try:
            user = compte.verifier(self._na_poll)
        except compte.ErreurCompte as e:
            self._na_timer.stop()
            self.na_btn.setEnabled(True)
            self.na_code.hide()
            self.na_msg.setText(str(e))
            return
        if user:
            self._na_timer.stop()
            self._rafraichir_compte()
        elif self._na_essais <= 0:
            self._na_timer.stop()
            self.na_btn.setEnabled(True)
            self.na_code.hide()
            self.na_msg.setText("Le code a expiré. Recommencez la connexion.")

    # Partage de fichiers (LocalSend) ------------------------------------------------------
    @staticmethod
    def _localsend_desktop():
        for d in ("/usr/share/applications", os.path.expanduser("~/.local/share/applications")):
            try:
                for f in sorted(os.listdir(d)):
                    if f.endswith(".desktop") and "localsend" in f.lower():
                        return os.path.join(d, f)
            except OSError:
                pass
        return "/usr/share/applications/localsend_app.desktop" if DEMO else None

    def page_partage(self):
        pg = page("Partage de fichiers",
                  "Envoyez photos, vidéos et documents entre NounoursOS, votre iPhone, votre Mac, un PC Windows "
                  "ou un téléphone Android, comme avec AirDrop. Tout passe par votre réseau Wi-Fi, sans Internet "
                  "ni compte.")
        bureau = self._localsend_desktop()
        card = Card()
        card.add(SettingRow("LocalSend", "Installé et prêt" if bureau else
                            "Pas installé : il arrive avec les mises à jour de NounoursOS.",
                            None, real_icon("", 30, key="partage")))
        if bureau:
            auto = os.path.join(os.path.expanduser("~/.config/autostart"), os.path.basename(bureau))
            t = Toggle(os.path.exists(auto))

            def demarrage(on):
                if on:
                    os.makedirs(os.path.dirname(auto), exist_ok=True)
                    with open(bureau) as f:
                        txt = f.read()
                    # Démarre discrètement dans la zone de notification pour pouvoir recevoir
                    txt = re.sub(r"^Exec=(\S+).*$", r"Exec=\1 --hidden", txt, count=1, flags=re.M)
                    with open(auto, "w") as f:
                        f.write(txt)
                elif os.path.exists(auto):
                    os.unlink(auto)
            t.toggled.connect(demarrage)
            card.add(SettingRow("Pouvoir recevoir à tout moment",
                                "LocalSend démarre avec l'ordinateur, discrètement, pour accepter les envois.", t))
        pg.body.addWidget(card)
        if bureau:
            pg.body.addWidget(button("Ouvrir LocalSend", "primary", lambda: spawn(["kioclient", "exec", bureau])),
                              0, Qt.AlignmentFlag.AlignLeft)
        pg.body.addWidget(label("SUR VOS AUTRES APPAREILS", "section"))
        aide = Card()
        for titre, detail in (("iPhone et iPad", "Installez « LocalSend » depuis l'App Store."),
                              ("Mac", "Installez « LocalSend » depuis l'App Store ou localsend.org."),
                              ("Windows et Android", "Installez « LocalSend » depuis le Microsoft Store, "
                                                     "le Play Store ou localsend.org.")):
            aide.add(SettingRow(titre, detail, None))
        pg.body.addWidget(aide)
        pg.body.addWidget(label("Les appareils doivent être sur le même réseau Wi-Fi. Ils apparaissent tout seuls "
                                "dans LocalSend : choisissez-en un, puis les fichiers à envoyer.", "sub", wrap=True))
        return finish(pg)

    # Mode jeu ----------------------------------------------------------------------------
    def page_jeu(self):
        from PyQt6.QtWidgets import QProgressBar
        pg = page("Mode jeu", "Steam, les jeux Windows grâce à Proton, et un ordinateur qui donne tout "
                              "pendant que vous jouez.")
        gpu = "AMD Radeon RX 6600" if DEMO else ""
        if not DEMO:
            cartes = [re.sub(r"\s*\(rev .*\)$", "", l.split(": ", 1)[-1])
                      for l in run(["lspci"], timeout=5).splitlines() if re.search(r"VGA|3D|Display", l)]
            # Portable à deux cartes : montrer la carte dédiée (NVIDIA/AMD) plutôt que celle du processeur
            cartes.sort(key=lambda c: "intel" in c.lower())
            gpu = cartes[0] if cartes else ""
        nvidia = "nvidia" in gpu.lower()
        verifs = [
            ("Steam", DEMO or bool(shutil.which("steam")), "Installé" if DEMO or shutil.which("steam")
             else "Pas encore installé"),
            ("GameMode", DEMO or bool(shutil.which("gamemoded")),
             "Donne la priorité au jeu pendant qu'il tourne"),
            ("Jeux 32 bits (Vulkan)", DEMO or os.path.exists("/usr/lib/i386-linux-gnu/libvulkan.so.1"),
             "Nécessaire à beaucoup de jeux Windows"),
            ("Carte graphique", True, gpu or "Inconnue"),
        ]
        if nvidia:
            verifs.append(("Pilote NVIDIA", bool(shutil.which("nvidia-smi")), "Pilote officiel, plus rapide"))
        if os.path.exists("/dev/ntsync") or DEMO:
            verifs.append(("Synchronisation NT (ntsync)", True, "Proton l'utilise : jeux Windows plus fluides"))
        card = Card()
        for titre, ok, detail in verifs:
            card.add(SettingRow(titre, detail, marque_etat(bool(ok))))
        pg.body.addWidget(card)
        # Le pilote NVIDIA s'installe par Paramètres › Pilotes (pas par le mode jeu)
        manque = [t for t, ok, _ in verifs if not ok and t != "Pilote NVIDIA"]
        row = QHBoxLayout()
        if manque:
            self.jeu_btn = button("Installer le mode jeu", "primary", None)
            self.jeu_btn.clicked.connect(self._installer_jeu)
            row.addWidget(self.jeu_btn)
        if DEMO or shutil.which("steam"):
            row.addWidget(button("Ouvrir Steam", None if manque else "primary", lambda: spawn(["steam"])))
        row.addStretch()
        w = QWidget()
        w.setLayout(row)
        pg.body.addWidget(w)
        self.jeu_prog = QProgressBar()
        self.jeu_prog.setRange(0, 100)
        self.jeu_prog.hide()
        pg.body.addWidget(self.jeu_prog)
        self.jeu_msg = label(
            "Un clic installe Steam, GameMode et les bibliothèques des jeux (environ 1 Go)."
            + (" Le pilote NVIDIA s'installe dans Paramètres › Pilotes." if nvidia else "") if manque else
            "Pour les jeux Windows, activez Proton dans Steam › Paramètres › Compatibilité. Astuce : "
            "ajoutez « gamemoderun %command% » aux options de lancement d'un jeu.", "sub", wrap=True)
        pg.body.addWidget(self.jeu_msg)
        return finish(pg)

    def _installer_jeu(self):
        from PyQt6.QtCore import QProcess
        self.jeu_btn.setEnabled(False)
        self.jeu_prog.setValue(0)
        self.jeu_prog.show()
        self.jeu_msg.setText("Installation… (environ 1 Go à télécharger)")
        proc = QProcess(self)
        self._jeu_proc = proc

        def lire():
            for line in bytes(proc.readAllStandardOutput()).decode(errors="ignore").splitlines():
                parts = line.split(":")
                if line.startswith("dlstatus:") and len(parts) > 2:
                    self.jeu_prog.setValue(int(float(parts[2]) * 0.4))
                    self.jeu_msg.setText("Téléchargement…")
                elif line.startswith("pmstatus:") and len(parts) > 2:
                    self.jeu_prog.setValue(40 + int(float(parts[2]) * 0.6))
                    self.jeu_msg.setText("Installation de " + parts[1] + "…")

        def fini(code, _st):
            self.jeu_prog.hide()
            if code == 0:
                self.jeu_msg.setText("Mode jeu installé. Bon jeu !")
                self.open_page("jeu")
            else:
                self.jeu_btn.setEnabled(True)
                self.jeu_msg.setText("Installation annulée." if code in (126, 127) else
                                     "L'installation n'a pas abouti (journal : /var/log/nounoursos/mode-jeu.log).")
        proc.readyReadStandardOutput.connect(lire)
        proc.finished.connect(fini)
        proc.start("pkexec", [HELPER, "mode-jeu"])

    # Mode Console (ES-DE + émulateurs) ---------------------------------------------------------
    def page_console(self):
        from . import console as C
        pg = page("Mode Console", "Votre ordinateur devient une console de salon : vos jeux de console et vos jeux PC "
                                  "en plein écran, à la manette.")
        e = C.etat() if not DEMO else {"esde": True, "version": "3.5.0", "debian": True, "session": True,
                                       "flatpak": {a: i < 2 for i, (a, _n, _s) in enumerate(C.FLATPAKS)},
                                       "roms": C.ROMS, "jeux": {"snes": 12, "gba": 4, "steam": 9}}
        pret = e["esde"] and e["debian"]
        card = Card()
        card.add(SettingRow("Interface ES-DE", f"Version {e['version']}" if e["esde"] else "Pas encore installée",
                            marque_etat(e["esde"])))
        card.add(SettingRow("Émulateurs classiques", "NES, Super Nintendo, Game Boy, GBA, Mega Drive, DS (RetroArch)",
                            marque_etat(e["debian"])))
        card.add(SettingRow("Session à l'écran de connexion", "Choisissez « NounoursOS Console » avant le mot de passe",
                            marque_etat(e["session"])))
        pg.body.addWidget(card)
        row = QHBoxLayout()
        if not pret:
            self.cs_btn = button("Installer le mode Console", "primary", self._console_installer)
            row.addWidget(self.cs_btn)
        else:
            row.addWidget(button("Passer en mode Console", "primary",
                                 lambda: spawn(["nounoursos-console", "lancer"])))
        row.addWidget(button("Dossier des jeux", None, lambda: (os.makedirs(C.ROMS, exist_ok=True),
                                                                spawn(["xdg-open", C.ROMS]))))
        row.addStretch()
        w = QWidget()
        w.setLayout(row)
        pg.body.addWidget(w)
        self.cs_prog = QProgressBar()
        self.cs_prog.setRange(0, 100)
        self.cs_prog.hide()
        pg.body.addWidget(self.cs_prog)
        self.cs_msg = label("Un clic installe ES-DE et les émulateurs (environ 250 Mo). Mot de passe administrateur "
                            "demandé une fois." if not pret else
                            "À la manette : Start ouvre le menu d'ES-DE. Dans un jeu, Start + Select ouvre le menu "
                            "de l'émulateur (sauvegarder, quitter). Raccourci clavier : Meta+Alt+G.", "sub", wrap=True)
        pg.body.addWidget(self.cs_msg)
        if pret and not DEMO:
            self._console_maj_verifier()
        # Jeux trouvés
        pg.body.addWidget(label("Vos jeux", "section"))
        jc = Card()
        noms = {s: n for s, n, _d, _c in C.SYSTEMES}
        noms.update({"steam": "Steam", "lutris": "Lutris", "desktop": "Autres jeux PC"})
        if e["jeux"]:
            for s, n in sorted(e["jeux"].items(), key=lambda x: noms.get(x[0], x[0])):
                jc.add(SettingRow(noms.get(s, s), None, label(f"{n} jeu{'x' if n > 1 else ''}", "sub")))
        else:
            jc.add(SettingRow("Aucun jeu pour l'instant",
                              "Déposez vos jeux dans Jeux › Consoles › <console> ; Steam, Lutris et Heroic "
                              "s'ajoutent tout seuls.", None))
        pg.body.addWidget(jc)
        # Consoles récentes : émulateurs Flathub, pour ce compte
        pg.body.addWidget(label("Consoles plus récentes", "section"))
        fc = Card()
        self.cs_fp = {}
        for app, nom, systeme in C.FLATPAKS:
            if e["flatpak"].get(app):
                fc.add(SettingRow(systeme, nom, marque_etat(True)))
            else:
                b = button("Installer", None, lambda _=False, a=app: self._console_flatpak([a]))
                self.cs_fp[app] = b
                fc.add(SettingRow(systeme, nom, b))
        pg.body.addWidget(fc)
        pg.body.addWidget(label("Ces émulateurs viennent de Flathub et ne demandent pas de mot de passe. "
                                "Certaines consoles (PlayStation, PlayStation 2) demandent le BIOS de votre propre "
                                "console : copiez-le dans Jeux › BIOS.", "sub", wrap=True))
        return finish(pg)

    def _console_maj_verifier(self):
        from . import console as C
        page_ = self

        class Fil(QThread):
            fini = pyqtSignal(str)

            def run(self):
                self.fini.emit(C.mise_a_jour_disponible() or "")

        def resultat(v):
            if v and hasattr(page_, "cs_msg"):
                try:
                    page_.cs_msg.setText(f"ES-DE {v} est disponible.")
                    page_.cs_btn_maj = button(f"Mettre à jour ES-DE ({v})", None, page_._console_esde)
                    page_.cs_msg.parentWidget().layout().insertWidget(
                        page_.cs_msg.parentWidget().layout().indexOf(page_.cs_msg) + 1, page_.cs_btn_maj)
                except RuntimeError:
                    pass                     # page fermée entre-temps
        self._cs_maj = Fil()
        self._cs_maj.fini.connect(resultat)
        self._cs_maj.start()

    def _console_installer(self):
        """1) émulateurs de Debian et cage (helper, mot de passe) 2) ES-DE dans le dossier du compte."""
        from . import console as C
        if DEMO:
            return
        self.cs_btn.setEnabled(False)
        self.cs_prog.setValue(0)
        self.cs_prog.show()
        if C.emulateurs_debian() and shutil.which("cage"):
            return self._console_esde()
        self.cs_msg.setText("Installation des émulateurs…")
        proc = QProcess(self)
        self._cs_proc = proc

        def lire():
            for line in bytes(proc.readAllStandardOutput()).decode(errors="ignore").splitlines():
                parts = line.split(":")
                if line.startswith("dlstatus:") and len(parts) > 2:
                    self.cs_prog.setValue(int(float(parts[2]) * 0.3))
                    self.cs_msg.setText("Téléchargement des émulateurs…")
                elif line.startswith("pmstatus:") and len(parts) > 2:
                    self.cs_prog.setValue(30 + int(float(parts[2]) * 0.3))
                    self.cs_msg.setText("Installation de " + parts[1] + "…")

        def fini(code, _st):
            if code == 0:
                self._console_esde()
            else:
                self.cs_prog.hide()
                self.cs_btn.setEnabled(True)
                self.cs_msg.setText("Installation annulée." if code in (126, 127) else
                                    "L'installation n'a pas abouti (journal : /var/log/nounoursos/console.log).")
        proc.readyReadStandardOutput.connect(lire)
        proc.finished.connect(fini)
        proc.start("pkexec", [HELPER, "console"])

    def _console_esde(self):
        from . import console as C
        self.cs_prog.show()
        page_ = self

        class Fil(QThread):
            avance = pyqtSignal(int, str)
            fini = pyqtSignal(str)

            def run(self):
                try:
                    C.installer_esde(lambda t, f: self.avance.emit(60 + int(f * 40), t))
                    self.fini.emit("")
                except Exception as e:      # noqa: BLE001
                    self.fini.emit(f"ES-DE n'a pas pu être téléchargé : {e}")

        def fin(err):
            if err:
                page_.cs_prog.hide()
                page_.cs_msg.setText(err)
                if hasattr(page_, "cs_btn"):
                    page_.cs_btn.setEnabled(True)
            else:
                page_.open_page("console")
        self._cs_fil = Fil()
        self._cs_fil.avance.connect(lambda v, t: (self.cs_prog.setValue(v), self.cs_msg.setText(t)))
        self._cs_fil.fini.connect(fin)
        self._cs_fil.start()

    def _console_flatpak(self, apps):
        from . import console as C
        if DEMO:
            return
        for a in apps:
            if a in self.cs_fp:
                self.cs_fp[a].setEnabled(False)
                self.cs_fp[a].setText("Installation…")
        page_ = self

        class Fil(QThread):
            fini = pyqtSignal(int)

            def run(self):
                self.fini.emit(C.installer_flatpaks(apps))

        def fin(code):
            page_.open_page("console")
            if code:
                page_.cs_msg.setText("L'installation depuis Flathub n'a pas abouti (connexion Internet ?).")
        self._cs_fp_fil = Fil()
        self._cs_fp_fil.fini.connect(fin)
        self._cs_fp_fil.start()

    # Serveur Minecraft (Paper) -----------------------------------------------------------------
    def _mc(self):
        sys.path.insert(0, "/usr/lib/nounoursos/python")
        import nounours_minecraft as M
        return M

    def page_minecraft(self):
        try:
            M = self._mc()
        except ImportError:
            pg = page("Serveur Minecraft", "Cette fonction a été retirée.")
            r = SettingRow("Réactiver le serveur Minecraft", "Dans Paramètres › Fonctions.", None, chevron=True)
            r.clicked.connect(lambda: self.select("fonctions"))
            c = Card()
            c.add(r)
            pg.body.addWidget(c)
            return finish(pg)
        pg = page("Serveur Minecraft", "Votre propre serveur Paper pour jouer avec vos amis, en un clic. "
                                       "Il tourne sur cet ordinateur ; vos amis du même réseau le rejoignent "
                                       "avec l'adresse affichée.")
        self.mc_msg = label("", "sub", wrap=True)
        from PyQt6.QtWidgets import QComboBox, QLineEdit, QCheckBox, QProgressBar
        if not M.installe() and not (DEMO and os.environ.get("NOUNOURSOS_MC_DEMO") == "installe"):
            card = Card()
            self.mc_version = QComboBox()
            self.mc_version.addItem("Recherche des versions…")
            self.mc_version.setMinimumWidth(150)
            card.add(SettingRow("Version de Minecraft", "La plus récente est conseillée ; choisissez "
                                "celle de vos amis si besoin.", self.mc_version, real_icon("", 26, key="minecraft")))
            self.mc_mem = QComboBox()
            for g in (2, 3, 4, 6, 8, 12):
                self.mc_mem.addItem(f"{g} Go", g)
            self.mc_mem.setCurrentIndex(self.mc_mem.findData(M.memoire_conseillee()))
            card.add(SettingRow("Mémoire du serveur", "4 Go suffisent pour une dizaine de joueurs.", self.mc_mem))
            self.mc_nom = QLineEdit("Serveur de " + (os.environ.get("USER") or "NounoursOS"))
            self.mc_nom.setFixedWidth(230)
            card.add(SettingRow("Nom affiché", "Dans la liste des serveurs de Minecraft.", self.mc_nom))
            pg.body.addWidget(card)
            self.mc_cluf = QCheckBox("J'ai lu et j'accepte le contrat de licence (CLUF) de Minecraft")
            pg.body.addWidget(self.mc_cluf)
            lien = label(f'<a href="{M.CLUF}">Lire le CLUF de Minecraft</a>', "sub")
            lien.setOpenExternalLinks(True)
            pg.body.addWidget(lien)
            self.mc_btn = button("Créer le serveur", "primary", self._mc_creer)
            self.mc_btn.setEnabled(False)
            self.mc_cluf.toggled.connect(self.mc_btn.setEnabled)
            pg.body.addWidget(self.mc_btn, 0, Qt.AlignmentFlag.AlignLeft)
            self.mc_prog = QProgressBar()
            self.mc_prog.setRange(0, 100)
            self.mc_prog.hide()
            pg.body.addWidget(self.mc_prog)
            pg.body.addWidget(self.mc_msg)

            class Fil(QThread):
                fini = pyqtSignal(object)

                def run(self):
                    try:
                        self.fini.emit(M.versions()[:30])
                    except M.ErreurMinecraft as e:
                        self.fini.emit(str(e))

            def remplir(r):
                self.mc_version.clear()
                if isinstance(r, str):
                    self.mc_version.addItem("Hors ligne")
                    self.mc_msg.setText(r)
                    return
                self.mc_version.addItems(r)
            if DEMO:
                remplir(["26.3", "26.2", "26.1.2", "1.21.11", "1.21.10"])
            else:
                self._mc_fil = Fil()
                self._mc_fil.fini.connect(remplir)
                self._mc_fil.start()
            return finish(pg)

        c = M.lire() if not DEMO else {"version": "26.3", "build": 262, "memoire": 4}
        etat = M.etat() if not DEMO else "active"
        card = Card()
        self.mc_etat = SettingRow(f"Paper {c.get('version', '?')}", "…", None, real_icon("", 26, key="minecraft"))
        self.mc_bouton = button("Démarrer", "primary", self._mc_marche)
        self.mc_etat.layout().addWidget(self.mc_bouton)
        card.add(self.mc_etat)
        adr = ", ".join(M.adresses()) if not DEMO else "192.168.1.42"
        copier = button("Copier", "", lambda: QApplication.clipboard().setText(adr.split(",")[0]))
        card.add(SettingRow("Adresse à donner à vos amis", adr or "Pas de réseau", copier))
        auto = Toggle(M.au_demarrage_actif() if not DEMO else False)
        auto.toggled.connect(self._mc_auto)
        card.add(SettingRow("Démarrer avec l'ordinateur", "Même sans ouvrir de session.", auto))
        mem = QComboBox()
        for g in (2, 3, 4, 6, 8, 12):
            mem.addItem(f"{g} Go", g)
        mem.setCurrentIndex(max(0, mem.findData(int(c.get("memoire", 4)))))

        def changer_mem(_i):
            c2 = M.lire()
            c2["memoire"] = mem.currentData()
            M.ecrire(c2)
            M.ecrire_service()
            self.mc_msg.setText("Mémoire changée : redémarrez le serveur pour l'appliquer.")
        if not DEMO:
            mem.currentIndexChanged.connect(changer_mem)
        card.add(SettingRow("Mémoire du serveur", None, mem))
        pg.body.addWidget(card)

        pg.body.addWidget(label("CONSOLE", "section"))
        from PyQt6.QtWidgets import QPlainTextEdit
        self.mc_console = QPlainTextEdit()
        self.mc_console.setReadOnly(True)
        self.mc_console.setMinimumHeight(200)
        from PyQt6.QtGui import QFontDatabase
        self.mc_console.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        pg.body.addWidget(self.mc_console)
        self.mc_cmd = QLineEdit()
        self.mc_cmd.setPlaceholderText("Commande (ex. op MonPseudo, time set day, whitelist add Ami) puis Entrée")
        self.mc_cmd.returnPressed.connect(self._mc_commande)
        pg.body.addWidget(self.mc_cmd)

        pg.body.addWidget(label("MONDE", "section"))
        card2 = Card()
        der = M.sauvegardes()
        sous = "Aucune sauvegarde pour l'instant"
        if der:
            nom = os.path.basename(der[0])[6:-7]
            sous = "Dernière : " + self._date_fr(nom[:10] + " " + nom[11:].replace("h", ":") + ":00")
        card2.add(SettingRow("Sauvegarder le monde", sous + f" · les {M.GARDER} dernières sont gardées",
                             button("Sauvegarder", "", self._mc_sauver)))
        card2.add(SettingRow("Dossier du serveur", M.DOSSIER, button("Ouvrir", "", lambda: subprocess.Popen(
            ["xdg-open", M.DOSSIER]))))
        card2.add(SettingRow("Mettre à jour Paper", f"Version installée : n° {c.get('build', '?')}",
                             button("Rechercher", "", self._mc_maj)))
        card2.add(SettingRow("Supprimer le serveur", "Les sauvegardes du monde sont conservées.",
                             button("Supprimer", "", self._mc_supprimer)))
        pg.body.addWidget(card2)
        pg.body.addWidget(self.mc_msg)
        self.mc_pg = pg
        self._mc_rafraichir()
        self.mc_timer = QTimer(pg)
        self.mc_timer.timeout.connect(lambda: pg.isVisible() and self._mc_rafraichir())
        self.mc_timer.start(2500)
        return finish(pg)

    def _mc_rafraichir(self):
        M = self._mc()
        etat = M.etat() if not DEMO else "active"
        if etat == "active":
            j = M.joueurs() if not DEMO else (2, 20, ["Camille", "Léo"])
            txt = "En marche" + (f" · {j[0]}/{j[1]} joueurs" + (" : " + ", ".join(j[2]) if j[2] else "")
                                 if j else " · démarrage…")
            self.mc_bouton.setText("Arrêter")
        elif etat == "activating":
            txt, _ = "Démarrage…", self.mc_bouton.setText("Arrêter")
        elif etat == "failed":
            txt, _ = "Arrêté après une erreur (voir la console)", self.mc_bouton.setText("Démarrer")
        else:
            txt, _ = "Arrêté", self.mc_bouton.setText("Démarrer")
        self.mc_etat.sub.setText(txt)
        lignes = M.journal(150) if not DEMO else [
            "[18:30:02 INFO]: Done (12.4s)! For help, type \"help\"\n",
            "[18:31:15 INFO]: Camille joined the game\n", "[18:32:40 INFO]: Léo joined the game\n"]
        texte = "".join(lignes)
        if texte != self.mc_console.toPlainText():
            bas = self.mc_console.verticalScrollBar()
            au_bas = bas.value() >= bas.maximum() - 4
            self.mc_console.setPlainText(texte)
            if au_bas:
                bas.setValue(bas.maximum())

    def _mc_marche(self):
        M = self._mc()
        if DEMO:
            return
        try:
            if M.etat() in ("active", "activating"):
                M.arreter()
            else:
                M.demarrer()
        except M.ErreurMinecraft as e:
            self.mc_msg.setText(str(e))
        self._mc_rafraichir()

    def _mc_commande(self):
        M = self._mc()
        cmd = self.mc_cmd.text().strip().lstrip("/")
        if not cmd or DEMO:
            return
        try:
            r = M.rcon(cmd)
            self.mc_msg.setText(("› " + cmd + "  :  " + r) if r else "› " + cmd)
            self.mc_cmd.clear()
        except M.ErreurMinecraft as e:
            self.mc_msg.setText(str(e))

    def _mc_auto(self, on):
        M = self._mc()
        if DEMO:
            return
        M.au_demarrage(on)
        if on:
            QProcess.startDetached("pkexec", [HELPER, "minecraft-linger", "on"])

    def _mc_sauver(self):
        M = self._mc()
        if DEMO:
            return
        self.mc_msg.setText("Sauvegarde du monde…")

        class Fil(QThread):
            fini = pyqtSignal(str)

            def run(self):
                try:
                    self.fini.emit("Sauvegardé : " + os.path.basename(M.sauvegarder()))
                except (M.ErreurMinecraft, OSError) as e:
                    self.fini.emit(f"Échec de la sauvegarde : {e}")
        self._mc_s = Fil()
        self._mc_s.fini.connect(self.mc_msg.setText)
        self._mc_s.start()

    def _mc_installer(self, version, memoire=None, nom=None, accepte=True):
        """Récupère les infos, installe Java si besoin (pkexec), télécharge Paper."""
        M = self._mc()
        self.mc_msg.setText("Préparation…")

        class Fil(QThread):
            avance = pyqtSignal(int)
            etape = pyqtSignal(str)
            fini = pyqtSignal(str)
            java = pyqtSignal(int)

            def __init__(self):
                super().__init__()
                self.info = None

            def run(self):
                try:
                    if self.info is None:
                        self.info = M.infos_version(version)
                        if not M.java_pour(self.info["java"]):
                            self.java.emit(M.paquet_java(self.info["java"]))
                            return
                    redemarrer = M.etat() == "active"
                    if redemarrer:
                        self.etape.emit("Arrêt du serveur…")
                        M.arreter()
                    self.etape.emit(f"Téléchargement de Paper {version} (n° {self.info['build']})…")
                    M.installer(self.info, accepte, memoire, nom or "Serveur NounoursOS", self.avance.emit)
                    if redemarrer:
                        M.demarrer()
                    self.fini.emit("")
                except (M.ErreurMinecraft, OSError) as e:
                    self.fini.emit(str(e))
        fil = Fil()
        self._mc_inst = fil
        prog = getattr(self, "mc_prog", None)

        def java(n):
            self.mc_msg.setText(f"Installation de Java {n} (mot de passe administrateur)…")
            proc = QProcess(self)
            self._mc_java = proc

            def ok(code, _st):
                if code == 0 and M.java_pour(fil.info["java"]):
                    fil.start()
                else:
                    self.mc_msg.setText(f"Java {n} n'a pas pu être installé.")
                    if getattr(self, "mc_btn", None):
                        self.mc_btn.setEnabled(True)
            proc.finished.connect(ok)
            proc.start("pkexec", [HELPER, "minecraft-java", str(n)])

        def fini(err):
            if prog:
                prog.hide()
            if err:
                self.mc_msg.setText(err)
                if getattr(self, "mc_btn", None):
                    self.mc_btn.setEnabled(True)
                return
            self.open_page("minecraft")
            self.mc_msg.setText("Serveur prêt ! Cliquez sur Démarrer.")
        fil.java.connect(java)
        fil.etape.connect(self.mc_msg.setText)
        if prog:
            fil.avance.connect(lambda pc: (prog.show(), prog.setValue(pc)))
        fil.fini.connect(fini)
        fil.start()

    def _mc_creer(self):
        v = self.mc_version.currentText()
        if not v or not v[0].isdigit() or DEMO:
            return
        self.mc_btn.setEnabled(False)
        self._mc_installer(v, self.mc_mem.currentData(), self.mc_nom.text().strip(), self.mc_cluf.isChecked())

    def _mc_maj(self):
        M = self._mc()
        if DEMO:
            return
        c = M.lire()
        try:
            info = M.infos_version(c["version"])
        except (M.ErreurMinecraft, KeyError) as e:
            self.mc_msg.setText(str(e))
            return
        if info["build"] == c.get("build"):
            self.mc_msg.setText(f"Paper est à jour (n° {info['build']}).")
            return
        self._mc_installer(c["version"])

    def _mc_supprimer(self):
        M = self._mc()
        if QMessageBox.question(self, "Serveur Minecraft", "Supprimer le serveur et son monde ?\n\n"
                                "Les sauvegardes (dossier Minecraft/Sauvegardes) sont conservées.") \
                != QMessageBox.StandardButton.Yes or DEMO:
            return
        M.supprimer_serveur()
        self.open_page("minecraft")
        self.mc_msg.setText("Serveur supprimé.")

    # Kit streamer (OBS) -------------------------------------------------------------------
    def page_streamer(self):
        from . import streamer as ST
        from PyQt6.QtWidgets import QComboBox, QLineEdit
        pg = page("Kit streamer", "OBS Studio prêt à diffuser : scènes NounoursOS (bientôt, en direct, pause, "
                                  "fin), réglages 1080p et votre plateforme.")
        self.st_msg = label("", "sub", wrap=True)
        card = Card()
        obs = ST.obs_installe() or DEMO
        if not obs:
            card.add(SettingRow("OBS Studio", "Le logiciel de diffusion (environ 150 Mo).",
                                button("Installer", "primary", self._st_installer), real_icon("", 26, key="streamer")))
        else:
            pret = ST.kit_present() or DEMO
            b = button("Réinitialiser" if pret else "Préparer", "" if pret else "primary", self._st_preparer)
            card.add(SettingRow("Scènes et profil NounoursOS",
                                "Prêts dans OBS." if pret else "Écrans « Ça commence bientôt », « Pause » et "
                                "« Fin », capture de l'écran, caméra encadrée, micro.", b,
                                real_icon("", 26, key="streamer")))
            card.add(SettingRow("Ouvrir OBS Studio", None, button("Ouvrir", "", lambda: DEMO or ST.lancer())))
        pg.body.addWidget(card)

        if obs:
            pg.body.addWidget(label("PLATEFORME", "section"))
            c2 = Card()
            actuelle, a_cle = ST.plateforme() if not DEMO else ("twitch", True)
            self.st_plat = QComboBox()
            for k, p in ST.PLATEFORMES.items():
                self.st_plat.addItem(p["nom"], k)
            self.st_plat.setCurrentIndex(max(0, self.st_plat.findData(actuelle or "twitch")))
            c2.add(SettingRow("Diffuser sur", None, self.st_plat))
            self.st_cle = QLineEdit()
            self.st_cle.setEchoMode(QLineEdit.EchoMode.Password)
            self.st_cle.setPlaceholderText("Clé enregistrée" if a_cle else "Collez votre clé de stream")
            self.st_cle.setFixedWidth(260)
            self.st_lien = label("", "sub")
            self.st_lien.setOpenExternalLinks(True)
            ligne_cle = SettingRow("Clé de stream", None, self.st_cle)
            c2.add(ligne_cle)
            self.st_serveur = QLineEdit(ST.serveur_actuel() if not DEMO else "")
            self.st_serveur.setPlaceholderText("rtmp://…")
            self.st_serveur.setFixedWidth(260)
            self.st_ligne_serveur = SettingRow("Adresse du serveur", "Affichée dans le tableau de bord de "
                                               "la plateforme.", self.st_serveur)
            c2.add(self.st_ligne_serveur)
            sep = c2.lay.itemAt(c2.lay.count() - 2).widget()
            pg.body.addWidget(c2)
            h = QHBoxLayout()
            h.addWidget(button("Enregistrer", "primary", self._st_enregistrer))
            h.addWidget(self.st_lien)
            h.addStretch()
            pg.body.addLayout(h)

            def maj_plat(_i=0):
                p = ST.PLATEFORMES[self.st_plat.currentData()]
                self.st_lien.setText(f'<a href="{p["cle"]}">Où trouver ma clé {p["nom"]} ?</a>' if p["cle"] else "")
                self.st_ligne_serveur.setVisible(p["type"] == "rtmp_custom")
                sep.setVisible(p["type"] == "rtmp_custom")
                if p["serveur"] and self.st_plat.currentData() != actuelle:
                    self.st_serveur.setText(p["serveur"])
            self.st_plat.currentIndexChanged.connect(maj_plat)
            maj_plat()
            pg.body.addWidget(label("OBS diffuse vers une plateforme à la fois. Pour Twitch, YouTube et Kick en même "
                                    "temps, passez par un service de multidiffusion (Restream…) et choisissez "
                                    "« Autre ». La clé reste uniquement dans la configuration d'OBS.", "sub",
                                    wrap=True))
        pg.body.addWidget(label("PENDANT LE LIVE", "section"))
        c3 = Card()
        r = SettingRow("Mode Stream", "Ne pas déranger, OBS ouvert et fond d'écran au choix, à la main ou "
                       "à heures fixes.", None, real_icon("", 26, key="concentration"), chevron=True)
        r.clicked.connect(lambda: self.select("concentration"))
        c3.add(r)
        pg.body.addWidget(c3)
        pg.body.addWidget(self.st_msg)
        return finish(pg)

    def _st_installer(self):
        if DEMO:
            return
        self.st_msg.setText("Installation d'OBS Studio…")
        proc = QProcess(self)
        self._st_proc = proc

        def fini(code, _st):
            if code == 0:
                self.open_page("streamer")
                self.st_msg.setText("OBS Studio est installé. Cliquez sur « Préparer ».")
            else:
                self.st_msg.setText("L'installation d'OBS n'a pas abouti." if code not in (126, 127) else "Annulé.")
        proc.finished.connect(fini)
        proc.start("pkexec", [HELPER, "streamer-obs"])

    def _st_preparer(self):
        from . import streamer as ST
        if DEMO:
            return
        if ST.kit_present() and QMessageBox.question(
                self, "Kit streamer", "Remettre les scènes NounoursOS dans leur état d'origine ?\n\n"
                "Vos modifications de la collection « NounoursOS » seront perdues ; vos autres scènes ne "
                "changent pas.") != QMessageBox.StandardButton.Yes:
            return
        ST.preparer(ecraser=True)
        self.open_page("streamer")
        self.st_msg.setText("Scènes et profil NounoursOS prêts. Ouvrez OBS : au premier lancement, choisissez "
                            "l'écran à partager quand il le demande.")

    def _st_enregistrer(self):
        from . import streamer as ST
        if DEMO:
            return
        k = self.st_plat.currentData()
        cle = self.st_cle.text().strip()
        avant, a_cle = ST.plateforme()
        if not cle and (not a_cle or avant != k):
            self.st_msg.setText(f"Collez d'abord votre clé de stream {ST.PLATEFORMES[k]['nom']}.")
            return
        if not cle:            # garder la clé déjà enregistrée
            import json as _j
            try:
                with open(os.path.join(ST.OBS, "basic", "profiles", ST.NOM, "service.json")) as f:
                    cle = _j.load(f)["settings"].get("key", "")
            except (OSError, ValueError, KeyError):
                cle = ""
        serveur = self.st_serveur.text().strip() if ST.PLATEFORMES[k]["type"] == "rtmp_custom" else None
        if ST.PLATEFORMES[k]["type"] == "rtmp_custom" and not serveur:
            self.st_msg.setText("Indiquez l'adresse du serveur.")
            return
        if not ST.kit_present():
            ST.preparer()
        ST.regler_plateforme(k, cle, serveur)
        self.st_cle.clear()
        self.st_cle.setPlaceholderText("Clé enregistrée")
        self.st_msg.setText(f"Prêt à diffuser sur {ST.PLATEFORMES[k]['nom']}. Dans OBS : « Démarrer le streaming ».")

    # Nettoyage --------------------------------------------------------------------------
    GARDER_CACHE = ("nounoursos", "fontconfig", "ksycoca6", "plasmashell", "kwin", "plasma_theme")

    def _taille(self, chemin):
        total = 0
        for racine, _d, fichiers in os.walk(chemin):
            for f in fichiers:
                try:
                    total += os.lstat(os.path.join(racine, f)).st_size
                except OSError:
                    pass
        return total

    def page_nettoyage(self):
        pg = page("Nettoyage", "Libérez de la place sans toucher à vos documents.")
        home = os.path.expanduser("~")
        du = shutil.disk_usage(home)
        g = 2 ** 30
        card = Card(margins=(18, 14, 18, 16))
        barre = QWidget()
        v = QVBoxLayout(barre)
        v.setContentsMargins(0, 0, 0, 0)
        utilise = (du.total - du.free) / du.total if du.total else 0
        v.addWidget(label(f"{du.free / g:.0f} Go libres sur {du.total / g:.0f} Go", "h2"))
        from PyQt6.QtWidgets import QProgressBar
        b = QProgressBar()
        b.setRange(0, 1000)
        b.setValue(int(utilise * 1000))
        b.setTextVisible(False)
        v.addWidget(b)
        card.add(barre)
        pg.body.addWidget(card)

        cache = os.path.join(home, ".cache")
        corbeille = os.path.join(home, ".local/share/Trash")
        if DEMO:
            tailles = {"cache": 2.4 * g, "corbeille": 860 * 2 ** 20, "apt": 1.1 * g, "journal": 412 * 2 ** 20}
        else:
            tailles = {
                "cache": sum(self._taille(os.path.join(cache, n)) for n in os.listdir(cache)
                             if n not in self.GARDER_CACHE) if os.path.isdir(cache) else 0,
                "corbeille": self._taille(corbeille),
                "apt": self._taille("/var/cache/apt/archives"),
                "journal": 0,
            }
            m = re.search(r"take up ([\d.]+)([KMGT])", run(["journalctl", "--disk-usage"], timeout=10))
            if m:
                tailles["journal"] = float(m.group(1)) * {"K": 2 ** 10, "M": 2 ** 20, "G": g, "T": 2 ** 40}[m.group(2)]

        def taille_txt(n):
            return f"{n / g:.1f} Go".replace(".", ",") if n >= g / 2 else f"{n / 2 ** 20:.0f} Mo"

        pg.body.addWidget(label("CE QUI PEUT PARTIR", "section"))
        lst = Card()
        self.net_lignes = {}
        for cle, titre, detail in (
                ("corbeille", "Corbeille", "Les fichiers que vous avez supprimés"),
                ("cache", "Caches des applications", "Miniatures, caches du navigateur… recréés au besoin"),
                ("apt", "Paquets téléchargés", "Restes des mises à jour, plus utiles une fois installés"),
                ("journal", "Anciens journaux du système", "On garde les 200 Mo les plus récents")):
            bt = button(f"Libérer {taille_txt(tailles[cle])}", None, None)
            bt.setEnabled(tailles[cle] > 1024 * 1024)
            bt.clicked.connect(lambda _=False, c=cle, bt=bt: self._nettoyer(c, bt))
            self.net_lignes[cle] = bt
            lst.add(SettingRow(titre, detail, bt))
        pg.body.addWidget(lst)
        self.net_msg = label("Les paquets et les journaux demandent le mot de passe administrateur une fois.",
                             "sub", wrap=True)
        pg.body.addWidget(self.net_msg)
        gros = SettingRow("Voir ce qui prend de la place", "Explorer le disque dossier par dossier", None,
                          chevron=True)
        gros.clicked.connect(lambda: spawn(["filelight", home] if shutil.which("filelight")
                                           else ["dolphin", home]))
        c2 = Card()
        c2.add(gros)
        pg.body.addWidget(c2)
        return finish(pg)

    def _nettoyer(self, cle, bouton):
        home = os.path.expanduser("~")
        if DEMO:
            bouton.setText("Fait")
            bouton.setEnabled(False)
            return
        if cle == "corbeille":
            for sous in ("files", "info", "expunged"):
                d = os.path.join(home, ".local/share/Trash", sous)
                if os.path.isdir(d):
                    for n in os.listdir(d):
                        p = os.path.join(d, n)
                        shutil.rmtree(p, ignore_errors=True) if os.path.isdir(p) and not os.path.islink(p) \
                            else os.unlink(p)
        elif cle == "cache":
            cache = os.path.join(home, ".cache")
            for n in os.listdir(cache):
                if n in self.GARDER_CACHE:
                    continue
                p = os.path.join(cache, n)
                try:
                    shutil.rmtree(p) if os.path.isdir(p) and not os.path.islink(p) else os.unlink(p)
                except OSError:
                    pass
        else:
            if not root_helper("nettoyage-systeme"):
                self.net_msg.setText("Nettoyage annulé.")
                return
            for c in ("apt", "journal"):
                self.net_lignes[c].setText("Fait")
                self.net_lignes[c].setEnabled(False)
        bouton.setText("Fait")
        bouton.setEnabled(False)

    # Migration depuis Windows --------------------------------------------------------------
    def page_migration(self):
        from . import recuperation as Rc
        pg = page("Récupérer une installation",
                  "Reprenez vos fichiers, vos applications et leurs réglages depuis Windows ou depuis une autre "
                  "distribution Linux : sur un autre disque, une autre partition ou une sauvegarde. "
                  "L'ancien système n'est jamais modifié.")
        card = Card()
        trouves = [] if DEMO else Rc.partitions()
        detail = ("Trouvé sur cet ordinateur : " + ", ".join(
            {"windows": "Windows", "linux": "Linux", "chiffre": "un disque chiffré"}[t["type"]] for t in trouves)
            if trouves else "Choisissez un disque ou un dossier dans l'assistant.")
        r = SettingRow("Lancer l'assistant", detail, None, real_icon("", 26, key="migration"), chevron=True)
        r.clicked.connect(lambda: spawn(["nounoursos-recuperer"]))
        card.add(r)
        pg.body.addWidget(card)
        aide = Card()
        for titre, texte in (
                ("Fichiers", "Documents, images, musique, vidéos, bureau, téléchargements, OneDrive"),
                ("Applications", "Retrouvées dans le menu Démarrer de Windows, les paquets, Snap et Flatpak "
                                 "de Linux, puis installées ici, ou remplacées par un équivalent"),
                ("Réglages", "Profils Firefox et Thunderbird, scènes OBS, mondes Minecraft, jeux Steam, "
                             "Visual Studio Code, polices, fond d'écran, clés SSH")):
            aide.add(SettingRow(titre, texte))
        pg.body.addWidget(aide)
        return finish(pg)

    # Pare-feu ------------------------------------------------------------------------------
    PF_SERVICES = [("kdeconnect", "Téléphone (KDE Connect)"), ("localsend", "Partage de fichiers (LocalSend)"),
                   ("minecraft", "Serveur Minecraft"), ("bureau", "Bureau à distance"),
                   ("partage", "Dossiers partagés (Windows/Samba)"), ("ssh", "Connexion SSH"),
                   ("airplay", "Recopie d'écran (AirPlay)")]

    def page_parefeu(self):
        pg = page("Pare-feu", "Bloque les connexions qui arrivent de l'extérieur. Vos applis peuvent toujours "
                              "aller sur Internet.")
        self.pf_msg = label("", "sub", wrap=True)
        e = self._pf_etat()
        card = Card()
        t = Toggle(e.get("actif", False))
        t.toggled.connect(lambda on: self._pf(["activer" if on else "desactiver"]))
        card.add(SettingRow("Pare-feu", "Activé" if e.get("actif") else "Désactivé", t, real_icon("", 26, key="parefeu")))
        pg.body.addWidget(card)
        pg.body.addWidget(label("RÉSEAU", "section"))
        from PyQt6.QtWidgets import QRadioButton
        c2 = Card()
        grp = QButtonGroup(self)
        for cle, titre, sous in (("maison", "Maison ou travail", "Les appareils du réseau local peuvent utiliser les "
                                  "services autorisés ci-dessous."),
                                 ("public", "Public", "Café, gare, hôtel : rien ne peut entrer.")):
            rb = QRadioButton()
            rb.setChecked((e.get("profil") or "maison") == cle)
            rb.toggled.connect(lambda on, cle=cle: on and self._pf(["profil", cle]))
            grp.addButton(rb)
            c2.add(SettingRow(titre, sous, rb))
        pg.body.addWidget(c2)
        pg.body.addWidget(label("AUTORISÉ SUR LE RÉSEAU LOCAL", "section"))
        c3 = Card()
        actifs = set((e.get("services") or "").split())
        for cle, nom in self.PF_SERVICES:
            ts = Toggle(cle in actifs)
            ts.toggled.connect(lambda on, cle=cle: self._pf(["service", cle, "on" if on else "off"]))
            c3.add(SettingRow(nom, None, ts))
        pg.body.addWidget(c3)
        pg.body.addWidget(button("Voir les connexions bloquées (24 h)", "", self._pf_journal), 0,
                          Qt.AlignmentFlag.AlignLeft)
        pg.body.addWidget(self.pf_msg)
        return finish(pg)

    def _pf_etat(self):
        """État écrit par nounoursos-parefeu dans /etc/nounoursos/parefeu.conf (lisible sans mot de passe)."""
        if DEMO:
            return {"actif": True, "profil": "maison", "services": "kdeconnect localsend"}
        e = {"actif": False, "profil": "maison", "services": "kdeconnect localsend"}
        try:
            for l in open("/etc/nounoursos/parefeu.conf", encoding="utf-8"):
                if "=" in l:
                    k, v = (x.strip() for x in l.split("=", 1))
                    e[k] = (v == "true") if k == "actif" else v
        except OSError:
            pass
        return e

    def _pf(self, args):
        if DEMO:
            self.pf_msg.setText("[démo] " + " ".join(args))
            return
        r = subprocess.run(["pkexec", HELPER, "parefeu", *args], capture_output=True, text=True, timeout=120)
        self.pf_msg.setText("C'est fait." if r.returncode == 0 else "Annulé." if r.returncode in (126, 127)
                            else "Échec : " + (r.stderr.strip().splitlines() or ["?"])[-1])
        if args[0] in ("activer", "desactiver", "profil"):
            self.open_page("parefeu")

    def _pf_journal(self):
        if DEMO:
            lignes = ["2026-11-30T09:12:44 192.168.1.77 TCP 22", "2026-11-30T08:03:10 85.12.4.9 TCP 3389"]
        else:
            r = subprocess.run(["pkexec", HELPER, "parefeu", "journal"], capture_output=True, text=True, timeout=60)
            lignes = [l for l in r.stdout.splitlines() if l.strip()]
        if not lignes:
            self.pf_msg.setText("Aucune connexion bloquée ces dernières 24 heures.")
            return
        txt = "\n".join(f"{l.split()[0][11:16]}  {l.split()[1]} → port {l.split()[3]} ({l.split()[2]})"
                         for l in lignes[-15:] if len(l.split()) >= 4)
        QMessageBox.information(self, "Connexions bloquées", "Tentatives bloquées par le pare-feu :\n\n" + txt)

    # Bureau à distance --------------------------------------------------------------------
    def page_distance(self):
        from . import distance as BD
        from PyQt6.QtWidgets import QLineEdit
        pg = page("Bureau à distance", "Faites-vous aider (ou aidez quelqu'un) sans vous déplacer : l'autre personne "
                                       "voit votre écran et peut prendre la souris.")
        self.bd_msg = label("", "sub", wrap=True)
        card = Card()
        if not BD.disponible() and not DEMO:
            card.add(SettingRow("Partage indisponible", "Le paquet krdp est absent.", None))
        else:
            actif = BD.actif() if not DEMO else True
            t = Toggle(bool(actif))
            t.toggled.connect(self._bd_partager)
            card.add(SettingRow("Partager mon écran", "Une fenêtre vous demandera d'accepter.", t,
                                real_icon("", 26, key="distance")))
            if actif and getattr(self, "bd_code", None) or DEMO:
                adr = ", ".join(BD.adresses()) if not DEMO else "192.168.1.42"
                code = getattr(self, "bd_code", "482 915")
                card.add(SettingRow("À donner à l'autre personne", f"Adresse : {adr}  ·  Utilisateur : "
                                    f"{BD.UTILISATEUR}  ·  Code : {code}", None))
        pg.body.addWidget(card)
        pg.body.addWidget(label("AIDER QUELQU'UN", "section"))
        c2 = Card()
        self.bd_adr = QLineEdit()
        self.bd_adr.setPlaceholderText("Adresse de l'autre ordinateur (ex. 192.168.1.42)")
        self.bd_adr.setFixedWidth(280)
        self.bd_adr.returnPressed.connect(self._bd_aider)
        c2.add(SettingRow("Prendre la main", "Il vous faudra le code à 6 chiffres qu'il ou elle voit à l'écran.",
                          self.bd_adr))
        pg.body.addWidget(c2)
        pg.body.addWidget(button("Se connecter", "primary", self._bd_aider), 0, Qt.AlignmentFlag.AlignLeft)
        pg.body.addWidget(label("Fonctionne avec NounoursOS, Windows (Bureau à distance) et Mac (Windows App). "
                                "Arrêtez le partage dès que l'aide est terminée.", "sub", wrap=True))
        pg.body.addWidget(self.bd_msg)
        return finish(pg)

    def _bd_partager(self, on):
        from . import distance as BD
        if DEMO:
            return
        if not on:
            BD.arreter()
            self.bd_code = None
            self.open_page("distance")
            self.bd_msg.setText("Partage arrêté.")
            return
        self.bd_code = BD.partager()
        self.bd_code = self.bd_code[:3] + " " + self.bd_code[3:]
        try:                       # pare-feu actif : ouvrir le port au réseau local
            e = self._pf_etat()
            if e.get("actif") and "bureau" not in (e.get("services") or "").split():
                subprocess.run(["pkexec", HELPER, "parefeu", "service", "bureau", "on"], timeout=120)
        except (OSError, ValueError, subprocess.TimeoutExpired):
            pass
        self.open_page("distance")

    def _bd_aider(self):
        from . import distance as BD
        if DEMO:
            return
        if not BD.client_disponible():
            self.bd_msg.setText("KRDC n'est pas installé.")
            return
        if BD.prendre_la_main(self.bd_adr.text()):
            self.bd_msg.setText("Connexion… entrez le code à 6 chiffres quand KRDC le demande.")

    # Contrôle parental -------------------------------------------------------------------
    def _pa_comptes(self):
        import grp
        import pwd as _pwd
        if DEMO:
            return [("leo", "Léo"), ("ines", "Inès")]
        try:
            admins = set(grp.getgrnam("sudo").gr_mem)
        except KeyError:
            admins = set()
        moi = _pwd.getpwuid(os.getuid()).pw_name
        return [(u.pw_name, (u.pw_gecos or "").split(",")[0] or u.pw_name) for u in _pwd.getpwall()
                if 1000 <= u.pw_uid < 60000 and u.pw_name not in admins and u.pw_name != moi
                and not u.pw_shell.endswith(("nologin", "false"))]

    def page_parental(self):
        sys.path.insert(0, "/usr/lib/nounoursos/python")
        import nounours_parental as PR
        from PyQt6.QtWidgets import QSpinBox, QTimeEdit, QLineEdit
        from PyQt6.QtCore import QTime
        pg = page("Contrôle parental", "Pour les comptes des enfants : temps d'écran par jour, horaires, applis "
                                       "bloquées et filtrage des sites. Seul un administrateur peut changer ces règles.")
        self.pr_msg = label("", "sub", wrap=True)
        comptes = self._pa_comptes()
        regles = PR.lire_regles() if not DEMO else {"leo": {"actif": True, "semaine": 90, "weekend": 150, "debut": "08:00",
                                                             "fin": "20:30", "applis": ["discord"], "filtre_web": True}}
        self.pr_champs = {}
        if not comptes:
            c = Card()
            r = SettingRow("Aucun compte enfant", "Créez d'abord un compte « standard » (non administrateur) pour "
                           "votre enfant.", None, real_icon("", 26, key="parental"), chevron=True)
            r.clicked.connect(lambda: self.select("utilisateurs"))
            c.add(r)
            pg.body.addWidget(c)
            return finish(pg)
        for nom, nom_complet in comptes:
            r = regles.get(nom, {"actif": False, "semaine": 120, "weekend": 180, "debut": "08:00", "fin": "21:00",
                                 "applis": [], "filtre_web": True})
            pg.body.addWidget(label(nom_complet.upper(), "section"))
            c = Card()
            ch = {}
            ch["actif"] = Toggle(r.get("actif", False))
            c.add(SettingRow(f"Surveiller le compte de {nom_complet}", f"Identifiant : {nom}", ch["actif"],
                             real_icon("", 26, key="parental")))
            for cle, titre in (("semaine", "Temps par jour en semaine"), ("weekend", "Temps par jour le week-end")):
                sp = QSpinBox()
                sp.setRange(0, 720)
                sp.setSingleStep(15)
                sp.setSuffix(" min")
                sp.setSpecialValueText("Sans limite")
                sp.setValue(int(r.get(cle, 0)))
                ch[cle] = sp
                c.add(SettingRow(titre, None, sp))
            hw = QWidget()
            hh = QHBoxLayout(hw)
            hh.setContentsMargins(0, 0, 0, 0)
            for cle in ("debut", "fin"):
                te = QTimeEdit(QTime.fromString(r.get(cle, "08:00"), "HH:mm"))
                te.setDisplayFormat("HH:mm")
                te.setMinimumWidth(90)
                ch[cle] = te
                hh.addWidget(QLabel("de" if cle == "debut" else "à"))
                hh.addWidget(te)
            c.add(SettingRow("Horaires autorisés", None, hw))
            ch["applis"] = QLineEdit(", ".join(r.get("applis", [])))
            ch["applis"].setPlaceholderText("steam, discord…")
            ch["applis"].setFixedWidth(240)
            c.add(SettingRow("Applis bloquées", "Noms des programmes, séparés par des virgules.", ch["applis"]))
            ch["filtre_web"] = Toggle(r.get("filtre_web", False))
            c.add(SettingRow("Filtrer les sites pour adultes", "Filtrage familial CleanBrowsing pour tout l'ordinateur "
                             "tant qu'un compte surveillé l'active.", ch["filtre_web"]))
            jours = PR.semaine(nom) if not DEMO else [(None, m) for m in (45, 80, 95, 60, 120, 150, 30)]
            c.add(SettingRow("Ces 7 derniers jours", f"{sum(m for _d, m in jours) // 60} h {sum(m for _d, m in jours) % 60:02d} "
                             "au total", self._pr_barres([m for _d, m in jours])))
            pg.body.addWidget(c)
            self.pr_champs[nom] = ch
        pg.body.addWidget(button("Enregistrer les règles", "primary", self._pr_enregistrer), 0, Qt.AlignmentFlag.AlignLeft)
        pg.body.addWidget(label("Un message prévient l'enfant 10 puis 2 minutes avant la fin ; la session se ferme "
                                "ensuite. Le filtrage des sites passe par le DNS : un navigateur réglé sur un DNS "
                                "chiffré personnalisé peut le contourner.", "sub", wrap=True))
        pg.body.addWidget(self.pr_msg)
        return finish(pg)

    def _pr_barres(self, minutes):
        from PyQt6.QtGui import QPainter, QColor
        w, h = 180, 44
        pix = QPixmap(w, h)
        pix.fill(QColor(0, 0, 0, 0))
        p = QPainter(pix)
        m = max(minutes + [60])
        bw = w / 7
        for i, v in enumerate(minutes):
            bh = max(2, int((h - 4) * v / m))
            p.fillRect(int(i * bw + 4), h - bh, int(bw - 8), bh, QColor("#2E8B57" if i == 6 else "#9BC8AE"))
        p.end()
        l = QLabel()
        l.setPixmap(pix)
        return l

    def _pr_enregistrer(self):
        if DEMO:
            self.pr_msg.setText("[démo] règles enregistrées")
            return
        d = {"comptes": {}}
        for nom, ch in self.pr_champs.items():
            d["comptes"][nom] = {"actif": ch["actif"].isChecked(), "semaine": ch["semaine"].value(),
                                 "weekend": ch["weekend"].value(), "debut": ch["debut"].time().toString("HH:mm"),
                                 "fin": ch["fin"].time().toString("HH:mm"), "filtre_web": ch["filtre_web"].isChecked(),
                                 "applis": [a.strip() for a in ch["applis"].text().split(",") if a.strip()]}
        r = subprocess.run(["pkexec", HELPER, "parental-ecrire"], input=json.dumps(d), capture_output=True, text=True,
                           timeout=120)
        self.pr_msg.setText("Règles enregistrées et appliquées." if r.returncode == 0 else
                            "Annulé." if r.returncode in (126, 127) else "Échec : règles refusées.")

    # Coffre-fort (dossier chiffré) ----------------------------------------------------------
    def page_coffre(self):
        from . import coffre as CF
        from PyQt6.QtWidgets import QLineEdit, QComboBox
        pg = page("Coffre-fort", "Un dossier chiffré pour vos papiers, mots de passe et photos privées. Fermé, "
                                 "son contenu est illisible, même si quelqu'un emporte le disque.")
        self.cf_msg = label("", "sub", wrap=True)
        card = Card()
        if not CF.disponible() and not DEMO:
            card.add(SettingRow("Coffre-fort indisponible", "Le paquet gocryptfs est absent (Paramètres › Fonctions "
                                "ou sudo apt install gocryptfs).", None, real_icon("", 26, key="coffre")))
            pg.body.addWidget(card)
            return finish(pg)
        existe = CF.existe() or DEMO
        mdp = QLineEdit()
        mdp.setEchoMode(QLineEdit.EchoMode.Password)
        mdp.setFixedWidth(220)
        self.cf_mdp = mdp
        if not existe:
            mdp.setPlaceholderText("Mot de passe (8 caractères ou plus)")
            mdp2 = QLineEdit()
            mdp2.setEchoMode(QLineEdit.EchoMode.Password)
            mdp2.setPlaceholderText("Le même, encore une fois")
            mdp2.setFixedWidth(220)
            self.cf_mdp2 = mdp2
            card.add(SettingRow("Créer mon coffre-fort", "Choisissez un mot de passe que vous n'oublierez pas.",
                                mdp, real_icon("", 26, key="coffre")))
            card.add(SettingRow("Confirmer", None, mdp2))
            pg.body.addWidget(card)
            pg.body.addWidget(button("Créer le coffre-fort", "primary", self._cf_creer), 0, Qt.AlignmentFlag.AlignLeft)
        else:
            ouvert = CF.ouvert() if not DEMO else False
            if ouvert:
                b = button("Fermer à clé", "primary", self._cf_fermer)
                card.add(SettingRow("Coffre ouvert", f"Vos fichiers sont dans {CF.POINT}.", b,
                                    real_icon("", 26, key="coffre")))
                card.add(SettingRow("Ouvrir le dossier", None, button("Ouvrir", "", lambda: spawn(["xdg-open", CF.POINT]))))
            else:
                mdp.setPlaceholderText("Mot de passe")
                mdp.returnPressed.connect(self._cf_ouvrir)
                card.add(SettingRow("Coffre fermé à clé", "Entrez votre mot de passe pour l'ouvrir.", mdp,
                                    real_icon("", 26, key="coffre")))
                self.cf_delai = QComboBox()
                for lib, m in (("5 minutes", 5), ("15 minutes", 15), ("1 heure", 60), ("Jamais", 0)):
                    self.cf_delai.addItem(lib, m)
                self.cf_delai.setCurrentIndex(int(read_conf("coffre.conf", {"delai": "1"}).get("delai", "1")))
                self.cf_delai.currentIndexChanged.connect(lambda i: write_conf("coffre.conf", {"delai": i}))
                card.add(SettingRow("Refermer tout seul après", "Sans utilisation du coffre.", self.cf_delai))
            pg.body.addWidget(card)
            if not ouvert:
                pg.body.addWidget(button("Ouvrir le coffre-fort", "primary", self._cf_ouvrir), 0,
                                  Qt.AlignmentFlag.AlignLeft)
        pg.body.addWidget(label("Le mot de passe n'est enregistré nulle part : sans lui (ni la clé de secours donnée "
                                "à la création), personne ne peut rouvrir le coffre, pas même NounoursCorp.", "sub",
                                wrap=True))
        pg.body.addWidget(self.cf_msg)
        return finish(pg)

    def _cf_creer(self):
        from . import coffre as CF
        if self.cf_mdp.text() != self.cf_mdp2.text():
            self.cf_msg.setText("Les deux mots de passe sont différents.")
            return
        if DEMO:
            return
        try:
            cle = CF.creer(self.cf_mdp.text())
        except (CF.ErreurCoffre, OSError, subprocess.TimeoutExpired) as e:
            self.cf_msg.setText(str(e))
            return
        if cle:
            QMessageBox.information(self, "Clé de secours du coffre-fort",
                                    "Notez cette clé sur papier et rangez-la en lieu sûr. Elle permet d'ouvrir le "
                                    "coffre si vous oubliez le mot de passe :\n\n" + cle)
        self.open_page("coffre")
        self.cf_msg.setText("Coffre-fort créé. Entrez le mot de passe pour l'ouvrir.")

    def _cf_ouvrir(self):
        from . import coffre as CF
        if DEMO:
            return
        minutes = self.cf_delai.currentData() if hasattr(self, "cf_delai") else 15
        try:
            CF.ouvrir(self.cf_mdp.text(), minutes)
        except (CF.ErreurCoffre, OSError, subprocess.TimeoutExpired) as e:
            self.cf_mdp.clear()
            self.cf_msg.setText(str(e))
            return
        spawn(["xdg-open", CF.POINT])
        self.open_page("coffre")

    def _cf_fermer(self):
        from . import coffre as CF
        try:
            CF.fermer()
        except CF.ErreurCoffre as e:
            self.cf_msg.setText(str(e))
            return
        self.open_page("coffre")
        self.cf_msg.setText("Coffre fermé à clé.")

    # Point d'accès Wi-Fi ---------------------------------------------------------------------
    def page_wireguard(self):
        from . import wireguard as WG
        pg = page("VPN WireGuard", "Reliez cet ordinateur à votre box (Freebox, Livebox…) ou à votre serveur par un "
                                   "tunnel chiffré : il reste joignable à distance, où qu'il soit branché.")
        self.wg_msg = label("", "sub", wrap=True)
        if DEMO:
            liste = [{"nom": "maison", "uuid": "1", "actif": True, "auto": True, "adresse": "10.8.0.2",
                      "serveur": "box-de-camille.freeboxos.fr:51820"}]
        else:
            try:
                liste = WG.tunnels()
            except WG.ErreurWireGuard as e:
                liste = []
                self.wg_msg.setText(str(e))
        card = Card()
        if not liste:
            card.add(SettingRow("Aucun tunnel", "Importez le fichier .conf donné par votre box ou votre serveur "
                                "(Freebox : Paramètres de la Freebox › Serveur VPN › WireGuard › Utilisateurs).",
                                None, real_icon("network-vpn|preferences-system-network", 26, key="wireguard")))
        for t in liste:
            detail = "Allumé" if t["actif"] else "Éteint"
            if t["adresse"]:
                detail += f" · adresse dans le tunnel : {t['adresse']}"
            if t["serveur"]:
                detail += f" · serveur : {t['serveur']}"
            tg = Toggle(t["actif"])
            tg.toggled.connect(lambda on, n=t["uuid"], tg=tg: self._wg_action(
                lambda: (WG.allumer if on else WG.eteindre)(n), tg, not on))
            card.add(SettingRow(t["nom"], detail, tg, real_icon("network-vpn|preferences-system-network", 26, key="wireguard")))
            ta = Toggle(t["auto"])
            ta.toggled.connect(lambda on, n=t["uuid"], ta=ta: self._wg_action(lambda: WG.regler_auto(n, on), ta, not on))
            card.add(SettingRow("Toujours connecté", "Le tunnel revient seul au démarrage (avant même la connexion "
                                "d'un compte) et après une coupure : indispensable pour l'accès à distance.", ta))
            card.add(SettingRow("Retirer ce tunnel", None, button("Retirer", None, lambda _=False, n=t["uuid"], nom=t["nom"]:
                                                                   self._wg_retirer(n, nom))))
        pg.body.addWidget(card)
        pg.body.addWidget(button("Importer un fichier .conf…", "primary", self._wg_importer), 0, Qt.AlignmentFlag.AlignLeft)
        pg.body.addWidget(label("Pour prendre la main sur cet ordinateur à travers le tunnel, activez aussi le "
                                "Bureau à distance, puis connectez-vous à son adresse dans le tunnel.", "sub", wrap=True))
        pg.body.addWidget(self.wg_msg)
        return finish(pg)

    def _wg_action(self, faire, toggle, remettre):
        from . import wireguard as WG
        if DEMO:
            return
        try:
            faire()
        except WG.ErreurWireGuard as e:
            toggle.blockSignals(True)
            toggle.setChecked(remettre)
            toggle.blockSignals(False)
            self.wg_msg.setText(str(e))
            return
        QTimer.singleShot(400, lambda: self.open_page("wireguard"))

    def _wg_importer(self):
        from . import wireguard as WG
        from PyQt6.QtWidgets import QFileDialog
        chemin, _ = QFileDialog.getOpenFileName(self, "Configuration WireGuard", os.path.expanduser("~"),
                                                "Configuration WireGuard (*.conf);;Tous les fichiers (*)")
        if not chemin or DEMO:
            return
        try:
            nom = WG.importer(chemin)
        except WG.ErreurWireGuard as e:
            self.wg_msg.setText(str(e))
            return
        self.open_page("wireguard")
        self.wg_msg.setText(f"Tunnel « {nom} » ajouté et allumé. Vous pouvez supprimer le fichier .conf : "
                            "la clé est maintenant gardée par le système.")

    def _wg_retirer(self, uuid, nom):
        from . import wireguard as WG
        from PyQt6.QtWidgets import QMessageBox
        if QMessageBox.question(self, "VPN WireGuard", f"Retirer le tunnel « {nom} » ?") \
                != QMessageBox.StandardButton.Yes:
            return
        try:
            WG.supprimer(uuid)
        except WG.ErreurWireGuard as e:
            self.wg_msg.setText(str(e))
            return
        self.open_page("wireguard")

    def page_pointacces(self):
        from . import pointacces as PA
        from PyQt6.QtWidgets import QLineEdit
        pg = page("Point d'accès Wi-Fi", "Partagez la connexion de cet ordinateur (câble, clé 4G…) avec votre "
                                         "téléphone, une console ou un autre ordinateur.")
        self.pa_msg = label("", "sub", wrap=True)
        nom, mdp = PA.reglages() if not DEMO else ("NounoursOS de Camille", "k7pqz3mwa9")
        actif = PA.actif() if not DEMO else True
        card = Card()
        t = Toggle(actif)
        t.toggled.connect(self._pa_basculer)
        card.add(SettingRow("Point d'accès", "Allumé" if actif else "Éteint", t, real_icon("", 26, key="pointacces")))
        self.pa_nom = QLineEdit(nom)
        self.pa_nom.setFixedWidth(240)
        self.pa_mdp = QLineEdit(mdp)
        self.pa_mdp.setFixedWidth(240)
        card.add(SettingRow("Nom du réseau", None, self.pa_nom))
        card.add(SettingRow("Mot de passe", None, self.pa_mdp))
        pg.body.addWidget(card)
        pg.body.addWidget(button("Enregistrer", "", self._pa_enregistrer), 0, Qt.AlignmentFlag.AlignLeft)
        qr = self._pa_qr(PA.code_qr() if not DEMO else "WIFI:T:WPA;S:NounoursOS de Camille;P:k7pqz3mwa9;;")
        if qr:
            pg.body.addWidget(label("SE CONNECTER EN UN GESTE", "section"))
            c2 = Card()
            ql = QLabel()
            ql.setPixmap(qr)
            c2.add(SettingRow("Scannez avec l'appareil photo", "iPhone et Android se connectent tout seuls.", ql))
            pg.body.addWidget(c2)
        pg.body.addWidget(self.pa_msg)
        return finish(pg)

    @staticmethod
    def wifi_actuel_secret():
        """(nom, sécurité, mot de passe) du réseau Wi-Fi actuel, lus par NetworkManager."""
        if DEMO:
            return "Box de Didi", "WPA", "miel-et-myrtilles"
        try:
            out = subprocess.run(["nmcli", "device", "wifi", "show-password"], capture_output=True, text=True,
                                 timeout=10, env={**os.environ, "LC_ALL": "C"}).stdout
        except (OSError, subprocess.TimeoutExpired):
            return None
        d = {}
        for l in out.splitlines():
            if ":" in l and l.split(":", 1)[0].strip() in ("SSID", "Security", "Password"):
                d[l.split(":", 1)[0].strip()] = l.split(":", 1)[1].strip()
        return (d["SSID"], d.get("Security", ""), d.get("Password", "")) if d.get("SSID") else None

    def _wifi_partager(self):
        if self.wifi_partage_boite.isVisible():
            self.wifi_partage_boite.hide()
            self.wifi_qr.hide()
            self.wifi_mdp.hide()
            self.wifi_partage_bouton.setText("Afficher le code")
            return
        info = self.wifi_actuel_secret()
        if not info:
            self.wifi_mdp.setText("Mot de passe illisible : ouvrez les réglages réseau avancés.")
            self.wifi_mdp.show()
            self.wifi_partage_boite.show()
            return
        nom, securite, mdp = info

        def esc(t):
            return "".join("\\" + ch if ch in '\\;,:"' else ch for ch in t)
        genre = "nopass" if not mdp else ("WEP" if securite.upper() == "WEP" else "WPA")
        qr = self._pa_qr(f"WIFI:T:{genre};S:{esc(nom)};" + (f"P:{esc(mdp)};" if mdp else "") + ";", 190)
        if qr:
            self.wifi_qr.setPixmap(qr)
            self.wifi_qr.show()
        self.wifi_mdp.setText(f"{nom} · mot de passe : {mdp}" if mdp else f"{nom} · réseau ouvert")
        self.wifi_mdp.show()
        self.wifi_partage_boite.show()
        self.wifi_partage_bouton.setText("Masquer")

    def _pa_qr(self, texte, taille=150):
        try:
            import qrcode
        except ImportError:
            return None
        from PyQt6.QtGui import QPainter, QColor
        q = qrcode.QRCode(border=2, error_correction=qrcode.constants.ERROR_CORRECT_M)
        q.add_data(texte)
        q.make(fit=True)
        m = q.get_matrix()
        n = len(m)
        pix = QPixmap(taille, taille)
        pix.fill(QColor("white"))
        p = QPainter(pix)
        k = taille / n
        for y, ligne in enumerate(m):
            for x, v in enumerate(ligne):
                if v:
                    p.fillRect(int(x * k), int(y * k), int(k + 1), int(k + 1), QColor("#1B1329"))
        p.end()
        return pix

    def _pa_enregistrer(self):
        from . import pointacces as PA
        if DEMO:
            return
        try:
            PA.enregistrer(self.pa_nom.text(), self.pa_mdp.text())
        except PA.ErreurPointAcces as e:
            self.pa_msg.setText(str(e))
            return
        relance = PA.actif()
        if relance:
            PA.arreter()
            try:
                PA.demarrer()
            except PA.ErreurPointAcces as e:
                self.pa_msg.setText(str(e))
        self.open_page("pointacces")
        self.pa_msg.setText("Enregistré." + (" Le point d'accès a redémarré." if relance else ""))

    def _pa_basculer(self, on):
        from . import pointacces as PA
        if DEMO:
            return
        try:
            PA.demarrer() if on else PA.arreter()
        except (PA.ErreurPointAcces, OSError, subprocess.TimeoutExpired) as e:
            self.pa_msg.setText(str(e))
            return
        self.open_page("pointacces")

    # Automatisations ---------------------------------------------------------------------
    def page_automatisations(self):
        from . import automatisations as A
        from PyQt6.QtWidgets import QComboBox
        pg = page("Automatisations", "« Quand… alors… » : NounoursOS fait les choses à votre place, à heure fixe "
                                     "ou quand quelque chose change.")
        self.au_msg = label("", "sub", wrap=True)
        regles = A.lire() if not DEMO else [dict(m, id=str(i), actif=i != 2) for i, m in enumerate(A.MODELES[:3])]
        pg.body.addWidget(label("MES AUTOMATISATIONS", "section"))
        card = Card()
        if not regles:
            card.add(SettingRow("Aucune automatisation", "Partez d'une idée ci-dessous ou créez la vôtre.", None))
        for r in regles:
            t = Toggle(r.get("actif", True))
            t.toggled.connect(lambda on, rid=r["id"]: self._au_basculer(rid, on))
            suppr = button("Supprimer", "", lambda _=False, rid=r["id"]: self._au_supprimer(rid))
            w = QWidget()
            h = QHBoxLayout(w)
            h.setContentsMargins(0, 0, 0, 0)
            h.addWidget(suppr)
            h.addWidget(t)
            card.add(SettingRow(r["nom"], A.resume(r), w, real_icon("", 26, key="automatisations")))
        pg.body.addWidget(card)

        pg.body.addWidget(label("IDÉES", "section"))
        c2 = Card()
        noms = {r["nom"] for r in regles}
        for m in A.MODELES:
            if m["nom"] in noms:
                continue
            b = button("Ajouter", "", lambda _=False, m=m: self._au_ajouter(m["nom"], m["quand"], m["alors"]))
            c2.add(SettingRow(m["nom"], A.resume(dict(m, id="")), b))
        pg.body.addWidget(c2)

        pg.body.addWidget(label("CRÉER", "section"))
        c3 = Card()
        self.au_quand = QComboBox()
        for k, (lib, _d) in A.QUAND.items():
            self.au_quand.addItem(lib, k)
        self.au_qparams = QWidget()
        self.au_qparams_l = QHBoxLayout(self.au_qparams)
        self.au_qparams_l.setContentsMargins(0, 0, 0, 0)
        c3.add(SettingRow("Quand", None, self.au_quand))
        c3.add(SettingRow("", None, self.au_qparams))
        self.au_alors = QComboBox()
        for k, (lib, _d) in A.ALORS.items():
            self.au_alors.addItem(lib, k)
        self.au_aparams = QWidget()
        self.au_aparams_l = QHBoxLayout(self.au_aparams)
        self.au_aparams_l.setContentsMargins(0, 0, 0, 0)
        la = QWidget()
        va = QHBoxLayout(la)
        va.setContentsMargins(0, 0, 0, 0)
        va.addWidget(self.au_alors)
        va.addWidget(self.au_aparams)
        c3.add(SettingRow("Alors", None, la))
        self.au_quand.currentIndexChanged.connect(lambda _i: self._au_params_quand())
        self.au_alors.currentIndexChanged.connect(lambda _i: self._au_params_alors())
        self._au_params_quand()
        self._au_params_alors()
        pg.body.addWidget(c3)
        pg.body.addWidget(button("Créer l'automatisation", "primary", self._au_creer), 0, Qt.AlignmentFlag.AlignLeft)
        pg.body.addWidget(self.au_msg)
        return finish(pg)

    def _au_vider(self, lay):
        while lay.count():
            w = lay.takeAt(0).widget()
            if w:
                w.deleteLater()

    def _au_params_quand(self):
        from PyQt6.QtWidgets import QTimeEdit, QCheckBox, QSpinBox, QLineEdit
        from PyQt6.QtCore import QTime
        from . import automatisations as A
        self._au_vider(self.au_qparams_l)
        self.au_q = {}
        t = self.au_quand.currentData()
        if t == "heure":
            te = QTimeEdit(QTime(18, 30))
            te.setDisplayFormat("HH:mm")
            te.setMinimumWidth(90)
            self.au_qparams_l.addWidget(te)
            self.au_q["heure"] = te
            self.au_q["jours"] = []
            for i, j in enumerate(A.JOURS):
                c = QCheckBox(j)
                c.setChecked(i < 5)
                self.au_qparams_l.addWidget(c)
                self.au_q["jours"].append(c)
        elif t == "batterie_faible":
            sp = QSpinBox()
            sp.setRange(5, 90)
            sp.setValue(20)
            sp.setSuffix(" %")
            self.au_qparams_l.addWidget(sp)
            self.au_q["seuil"] = sp
        elif t == "wifi":
            e = QLineEdit((A.ssid() or "") if not DEMO else "MaBox")
            e.setPlaceholderText("Nom du réseau")
            self.au_qparams_l.addWidget(e)
            self.au_q["ssid"] = e
        elif t in ("appli", "appli_fermee"):
            e = QLineEdit("steam")
            e.setPlaceholderText("Nom du programme (steam, obs…)")
            self.au_qparams_l.addWidget(e)
            self.au_q["processus"] = e

    def _au_params_alors(self):
        from PyQt6.QtWidgets import QComboBox, QSpinBox, QLineEdit
        from . import automatisations as A
        self._au_vider(self.au_aparams_l)
        self.au_a = {}
        t = self.au_alors.currentData()
        choix = {"mode": A.MODES, "theme": {"clair": "Clair", "sombre": "Sombre"}, "energie": A.PROFILS,
                 "ndp": {True: "Activer", False: "Couper"}, "wifi": {True: "Activer", False: "Couper"}}
        if t in choix:
            cb = QComboBox()
            for k, v in choix[t].items():
                cb.addItem(v, k)
            self.au_aparams_l.addWidget(cb)
            self.au_a[{"mode": "mode", "theme": "mode", "energie": "profil"}.get(t, "actif")] = cb
        elif t in ("volume", "luminosite"):
            sp = QSpinBox()
            sp.setRange(0, 100)
            sp.setValue(30 if t == "volume" else 50)
            sp.setSuffix(" %")
            self.au_aparams_l.addWidget(sp)
            self.au_a["niveau"] = sp
        elif t == "lancer":
            cb = QComboBox()
            cb.setMinimumWidth(200)
            for nom, fichier in self._au_applis():
                cb.addItem(nom, fichier)
            self.au_aparams_l.addWidget(cb)
            self.au_a["appli"] = cb
        elif t == "notification":
            e = QLineEdit("C'est l'heure !")
            self.au_aparams_l.addWidget(e)
            self.au_a["texte"] = e

    def _au_applis(self):
        out = []
        for f in glob.glob("/usr/share/applications/*.desktop"):
            nom, cache = None, False
            try:
                for l in open(f, encoding="utf-8", errors="ignore"):
                    if l.startswith("Name=") and nom is None:
                        nom = l[5:].strip()
                    if l.strip() in ("NoDisplay=true", "Hidden=true"):
                        cache = True
            except OSError:
                continue
            if nom and not cache:
                out.append((nom, os.path.basename(f)))
        return sorted(out, key=lambda x: x[0].lower()) or [("Dolphin", "org.kde.dolphin.desktop")]

    def _au_valeur(self, w):
        from PyQt6.QtWidgets import QComboBox, QSpinBox, QLineEdit, QTimeEdit
        if isinstance(w, QComboBox):
            return w.currentData()
        if isinstance(w, QSpinBox):
            return w.value()
        if isinstance(w, QTimeEdit):
            return w.time().toString("HH:mm")
        if isinstance(w, QLineEdit):
            return w.text().strip()
        return None

    def _au_creer(self):
        from . import automatisations as A
        quand = {"type": self.au_quand.currentData()}
        for k, w in self.au_q.items():
            quand[k] = [i for i, c in enumerate(w) if c.isChecked()] if k == "jours" else self._au_valeur(w)
        if quand.get("type") == "heure" and not quand.get("jours"):
            self.au_msg.setText("Cochez au moins un jour.")
            return
        if quand.get("type") in ("wifi", "appli", "appli_fermee") and not (quand.get("ssid") or quand.get("processus")):
            self.au_msg.setText("Indiquez le nom du réseau ou du programme.")
            return
        action = {"type": self.au_alors.currentData()}
        for k, w in self.au_a.items():
            action[k] = self._au_valeur(w)
        brouillon = {"quand": quand, "alors": [action]}
        self._au_ajouter(A.resume(brouillon), quand, [action])

    def _au_ajouter(self, nom, quand, alors):
        from . import automatisations as A
        if DEMO:
            self.au_msg.setText("[démo] " + nom)
            return
        A.ajouter(nom, quand, alors)
        self.open_page("automatisations")
        self.au_msg.setText(f"Automatisation ajoutée : {nom}.")

    def _au_basculer(self, rid, on):
        from . import automatisations as A
        if DEMO:
            return
        r = A.lire()
        for x in r:
            if x["id"] == rid:
                x["actif"] = on
        A.ecrire(r)

    def _au_supprimer(self, rid):
        from . import automatisations as A
        if DEMO:
            return
        A.ecrire([x for x in A.lire() if x["id"] != rid])
        self.open_page("automatisations")

    # Fonctions (choisies à l'installation, modifiables ici) ----------------------------------------
    def _fonctions(self):
        try:
            with open(os.path.join(DATA, "fonctions.json"), encoding="utf-8") as f:
                liste = json.load(f)
        except (OSError, ValueError):
            liste = []
        conf = {}
        try:
            with open("/etc/nounoursos/fonctions.conf", encoding="utf-8") as f:
                for ligne in f:
                    if "=" in ligne and not ligne.lstrip().startswith("#"):
                        k, v = ligne.split("=", 1)
                        conf[k.strip()] = v.strip() == "true"
        except OSError:
            pass
        for x in liste:
            if x.get("paquets"):
                principal = x["paquets"][0]
                x["actif"] = DEMO or subprocess.run(
                    ["sh", "-c", f"dpkg-query -W -f='${{Status}}' {principal} 2>/dev/null | grep -q 'ok installed'"]
                ).returncode == 0
            else:
                x["actif"] = conf.get(x["cle"], True)
        return liste

    def page_fonctions(self):
        pg = page("Fonctions", "Ce qui a été choisi à l'installation. Activez ou retirez une fonction quand vous "
                               "voulez (une connexion à Internet est nécessaire pour réinstaller une application).")
        self.fn_msg = label("", "sub", wrap=True)
        liens = {"widgets": "bureau", "veille": "veille"}
        groupe, card = None, None
        for x in self._fonctions():
            if x["groupe"] != groupe:
                if card:
                    pg.body.addWidget(card)
                groupe = x["groupe"]
                pg.body.addWidget(label(groupe.upper(), "section"))
                card = Card()
            if x.get("portee") == "utilisateur":
                r = SettingRow(x["nom"], x["desc"] + " Réglage propre à chaque compte.", None, chevron=True)
                r.clicked.connect(lambda k=liens.get(x["cle"], "bureau"): self.select(k))
                card.add(r)
                continue
            t = Toggle(x["actif"])
            t.toggled.connect(lambda on, x=x, t=t: self._fn_changer(x, on, t))
            card.add(SettingRow(x["nom"], x["desc"], t))
        if card:
            pg.body.addWidget(card)
        pg.body.addWidget(self.fn_msg)
        return finish(pg)

    def _fn_changer(self, x, on, toggle):
        if DEMO:
            self.fn_msg.setText(f"[démo] {x['cle']} → {on}")
            return
        if x.get("paquets"):
            action = ["fonction-installer" if on else "fonction-retirer", x["cle"]]
            self.fn_msg.setText(("Installation de " if on else "Retrait de ") + x["nom"] + "…")
        else:
            action = ["fonction-regler", x["cle"], "on" if on else "off"]
            self.fn_msg.setText("Réglage…")
        proc = QProcess(self)
        self._fn_proc = proc

        def fini(code, _st):
            if code == 0:
                self.fn_msg.setText(f"{x['nom']} : {'activé' if on else 'retiré' if x.get('paquets') else 'désactivé'}.")
                return
            toggle.blockSignals(True)
            toggle.setChecked(not on)
            toggle.blockSignals(False)
            self.fn_msg.setText("Annulé." if code in (126, 127) else
                                "Échec" + (" : pas de connexion à Internet ?" if on and x.get("paquets") else "."))
        proc.finished.connect(fini)
        proc.start("pkexec", [HELPER] + action)

    # Retour en arrière (instantanés Btrfs + snapper) ------------------------------------------
    def _instantanes(self):
        """None si non configuré, sinon [{numero, type, pre, date, description, important}] du plus récent au plus ancien."""
        if DEMO:
            return [{"numero": 14, "type": "pre", "pre": None, "date": "2026-11-26 09:12:03",
                     "description": "apt", "important": False},
                    {"numero": 9, "type": "single", "pre": None, "date": "2026-11-20 18:30:44",
                     "description": "Avant d'essayer un pilote", "important": True},
                    {"numero": 1, "type": "single", "pre": None, "date": "2026-11-02 14:01:10",
                     "description": "Installation de NounoursOS", "important": True}]
        if not os.path.exists("/etc/snapper/configs/root"):
            return None
        try:
            out = subprocess.run(["snapper", "--jsonout", "-c", "root", "list"], capture_output=True,
                                 text=True, timeout=20).stdout
            liste = json.loads(out).get("root", [])
        except (OSError, ValueError, subprocess.TimeoutExpired):
            return []
        res = []
        for x in liste:
            if not x.get("number") or x.get("type") == "post":
                continue        # l'état « après » d'une mise à jour : on propose de revenir à l'état « avant »
            res.append({"numero": x["number"], "type": x.get("type"), "pre": x.get("pre-number"),
                        "date": x.get("date") or "", "description": x.get("description") or "",
                        "important": (x.get("userdata") or {}).get("important") == "yes"
                        or x.get("cleanup") == "important"})
        return sorted(res, key=lambda x: x["numero"], reverse=True)

    @staticmethod
    def _date_fr(d):
        import datetime
        try:
            t = datetime.datetime.strptime(d[:19], "%Y-%m-%d %H:%M:%S")
        except ValueError:
            return d
        mois = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
                "octobre", "novembre", "décembre"]
        return f"{t.day} {mois[t.month - 1]} {t.year} à {t.hour:02d} h {t.minute:02d}"

    def page_retour(self):
        pg = page("Retour en arrière", "Une mise à jour ou un réglage a cassé quelque chose ? Remettez le "
                                       "système dans l'état d'avant. Vos documents (dossier personnel) ne "
                                       "bougent jamais.")
        self.ret_msg = label("", "sub", wrap=True)
        # Démarré sur un état précédent depuis le menu de démarrage (overlay en mémoire)
        essai = os.environ.get("NOUNOURSOS_ESSAI_INSTANTANE") if DEMO else None
        try:
            with open("/run/nounoursos-instantane/numero") as f:
                essai = f.read().strip()
        except OSError:
            pass
        if essai:
            card = Card()
            card.add(SettingRow(f"Vous essayez l'état n° {essai}",
                                "NounoursOS a démarré sur un état précédent, sans rien modifier : tant que vous ne "
                                "le gardez pas, le prochain redémarrage revient à l'état actuel. Vos documents "
                                "sont ceux d'aujourd'hui.", None, real_icon("", 26, key="retour")))
            garder = button("Garder cet état", "primary", lambda: self._ret_action(
                ["instantane-garder"], "Copie de cet état en cours (quelques minutes)…",
                "C'est fait : redémarrez pour retrouver cet état pour de bon."))
            card.add(SettingRow("Ça fonctionne mieux ainsi ?", "« Garder cet état » le rend définitif (une copie de "
                                "l'état actuel est conservée par sécurité).", garder))
            card.add(SettingRow("Revenir à l'état actuel", None,
                                button("Redémarrer", None, lambda: spawn(["qdbus6", "org.kde.LogoutPrompt",
                                                                          "/LogoutPrompt", "promptReboot"]))))
            pg.body.addWidget(card)
            pg.body.addWidget(self.ret_msg)
            return finish(pg)
        liste = self._instantanes()
        if liste is None:
            try:
                fs = subprocess.run(["findmnt", "-no", "FSTYPE", "/"], capture_output=True, text=True,
                                    timeout=5).stdout.strip()
            except (OSError, subprocess.TimeoutExpired):
                fs = ""
            card = Card()
            if fs == "btrfs":
                b = button("Activer", "primary", lambda: self._ret_action(["instantane-preparer"],
                                                                         "Activation…", "Retour en arrière activé."))
                card.add(SettingRow("Activer le retour en arrière",
                                    "Un instantané est pris avant et après chaque mise à jour ; les plus anciens "
                                    "sont effacés tout seuls.", b, real_icon("", 26, key="retour")))
            else:
                card.add(SettingRow("Indisponible sur cette installation",
                                    f"Les instantanés demandent le système de fichiers Btrfs (celui-ci : "
                                    f"{fs or 'inconnu'}). Btrfs est choisi par défaut par l'installateur "
                                    "depuis NounoursOS 1.4.", None, real_icon("", 26, key="retour")))
            pg.body.addWidget(card)
            pg.body.addWidget(self.ret_msg)
            return finish(pg)

        card = Card()
        from PyQt6.QtWidgets import QLineEdit
        self.ret_nom = QLineEdit()
        self.ret_nom.setPlaceholderText("Nom (facultatif)")
        self.ret_nom.setFixedWidth(200)
        cr = QWidget()
        h = QHBoxLayout(cr)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(self.ret_nom)
        h.addWidget(button("Créer", "primary", lambda: self._ret_action(
            ["instantane-creer", self.ret_nom.text().strip() or "Point de restauration"],
            "Création…", "Point de restauration créé.")))
        card.add(SettingRow("Créer un point de restauration", "Avant d'installer un pilote ou de modifier "
                            "le système, par exemple.", cr, real_icon("", 26, key="retour")))
        pg.body.addWidget(card)
        pg.body.addWidget(label("ÉTATS ENREGISTRÉS", "section"))
        card2 = Card()
        if not liste:
            card2.add(SettingRow("Aucun instantané pour l'instant",
                                 "Le premier sera pris à la prochaine mise à jour.", None))
        for x in liste:
            desc = x["description"]
            if x["type"] == "pre" or desc in ("apt", "Avant mise à jour"):
                titre = "Avant une mise à jour du système"
            elif desc.startswith("Avant le retour"):
                titre = "Avant un retour en arrière"
            else:
                titre = desc or f"Instantané n° {x['numero']}"
            b = button("Revenir ici", "", None)
            b.clicked.connect(lambda _=False, x=x, t=titre: self._ret_restaurer(x, t))
            card2.add(SettingRow(titre, self._date_fr(x["date"]) + ("  ·  conservé" if x["important"] else ""), b))
        pg.body.addWidget(card2)
        pg.body.addWidget(label("NounoursOS ne démarre plus après une mise à jour ? Au démarrage, ouvrez « États "
                                "précédents de NounoursOS » dans le menu (il s'affiche tout seul après chaque mise à "
                                "jour) : le système démarre dans son état d'avant, et vous pourrez le garder ici.",
                                "sub", wrap=True))
        pg.body.addWidget(label("Les instantanés ne remplacent pas une sauvegarde : ils sont sur le même disque. "
                                "Pour vos documents, utilisez la Capsule temporelle.", "sub", wrap=True))
        pg.body.addWidget(self.ret_msg)
        return finish(pg)

    def _ret_restaurer(self, x, titre):
        r = QMessageBox.question(
            self, "Retour en arrière",
            f"Remettre le système dans l'état « {titre} » ({self._date_fr(x['date'])}) ?\n\n"
            "Les programmes et réglages du système reviendront à cet état. Vos documents ne changent pas. "
            "Un instantané de l'état actuel est pris avant, pour pouvoir annuler. "
            "Il faudra redémarrer ensuite.")
        if r != QMessageBox.StandardButton.Yes:
            return
        self._ret_action(["instantane-restaurer", str(x["numero"])], "Retour en arrière en cours…",
                         "C'est fait. Redémarrez pour terminer.", redemarrer=True)

    def _ret_action(self, args, pendant, apres, redemarrer=False):
        if DEMO:
            self.ret_msg.setText("[démo] " + " ".join(args))
            return
        self.ret_msg.setText(pendant)
        proc = QProcess(self)
        self._ret_proc = proc

        def fini(code, _st):
            if code == 0:
                self.open_page("retour")
                self.ret_msg.setText(apres)
                if redemarrer and QMessageBox.question(self, "Retour en arrière", "Redémarrer maintenant ?") \
                        == QMessageBox.StandardButton.Yes:
                    subprocess.Popen(["systemctl", "reboot"])
            elif code in (126, 127):
                self.ret_msg.setText("Annulé.")
            else:
                err = bytes(proc.readAllStandardError()).decode(errors="ignore").strip().splitlines()
                self.ret_msg.setText("Échec : " + (err[-1] if err else f"code {code}"))
        proc.finished.connect(fini)
        proc.start("pkexec", [HELPER] + args)

    # Capsule temporelle ----------------------------------------------------------------
    def page_capsule(self):
        from . import capsule as C
        from PyQt6.QtWidgets import QProgressBar, QFileDialog
        pg = page("Capsule temporelle",
                  "Une sauvegarde de vos fichiers toutes les heures. Un fichier supprimé ou abîmé ? "
                  "Retrouvez-le tel qu'il était hier, la semaine dernière ou le mois dernier.")
        conf = C.lire_conf()
        etat = C.lire_etat()
        dest = conf.get("destination", "")
        snaps = C.liste(dest) if not DEMO else [(time.time() - h * 3600, f"/media/demo/{h}")
                                                  for h in (0, 1, 2, 26, 50, 24 * 9)]

        # État
        card = Card()
        if DEMO:
            etat = {"derniere": time.time() - 1500, "ok": True}
            dest = dest or "/media/nounours/Sauvegardes"
        if etat.get("ok") is False and etat.get("message"):
            txt = etat["message"]
        elif etat.get("derniere"):
            txt = "Dernière sauvegarde : " + C.libelle(etat["derniere"])
        else:
            txt = "Aucune sauvegarde pour le moment."
        self.caps_etat = SettingRow("Sauvegarder automatiquement", txt,
                                    Toggle(conf.get("active") == "true" or DEMO), real_icon("", 30, key="capsule"))
        auto = self.caps_etat.findChild(Toggle)

        def basculer(on):
            if on and not (dest or C.lire_conf().get("destination")):
                auto.blockSignals(True)
                auto.setChecked(False)
                auto.blockSignals(False)
                self.caps_msg.setText("Choisissez d'abord un disque ci-dessous.")
                return
            C.ecrire_conf(active=str(on).lower())
            spawn(["systemctl", "--user", "enable" if on else "disable", "--now", "nounoursos-capsule.timer"])
        auto.toggled.connect(basculer)
        card.add(self.caps_etat)
        pg.body.addWidget(card)

        # Sauvegarder maintenant
        row = QHBoxLayout()
        self.caps_btn = button("Sauvegarder maintenant", "primary", None)
        self.caps_btn.setEnabled(bool(dest))
        row.addWidget(self.caps_btn)
        self.caps_prog = QProgressBar()
        self.caps_prog.setRange(0, 100)
        self.caps_prog.setMaximumWidth(260)
        self.caps_prog.hide()
        row.addWidget(self.caps_prog)
        self.caps_msg = label("", "sub")
        row.addWidget(self.caps_msg, 1)
        w = QWidget()
        w.setLayout(row)
        pg.body.addWidget(w)
        self.caps_btn.clicked.connect(self._capsule_maintenant)

        # Disque
        pg.body.addWidget(label("DISQUE DE SAUVEGARDE", "section"))
        dcard = Card()
        disques = C.disques_externes() if not DEMO else [("Sauvegardes", "/media/nounours/Sauvegardes",
                                                            412 * 2 ** 30, 1000 * 2 ** 30)]
        for nom, chemin, libre, total in disques:
            actuel = os.path.realpath(chemin) == os.path.realpath(dest) if dest else False
            choisir = label("Utilisé", "sub") if actuel else button("Utiliser", None, None)
            if not actuel:
                choisir.clicked.connect(lambda _=False, c=chemin: self._capsule_destination(c))
            dcard.add(SettingRow(nom, f"{libre / 2 ** 30:.0f} Go libres sur {total / 2 ** 30:.0f} Go",
                                 choisir, real_icon("", 26, key="disques")))
        if not disques:
            dcard.add(SettingRow("Aucun disque externe branché",
                                 "Branchez un disque USB, il apparaîtra ici. Vous pouvez aussi choisir un dossier.",
                                 None))
        autre = SettingRow("Choisir un dossier…", dest if dest and not any(
            os.path.realpath(c) == os.path.realpath(dest) for _, c, _, _ in disques) else
            "Un disque réseau, une deuxième partition…", None, chevron=True)
        autre.clicked.connect(lambda: (lambda d: d and self._capsule_destination(d))(
            QFileDialog.getExistingDirectory(self, "Dossier de sauvegarde", "/media")))
        dcard.add(autre)
        pg.body.addWidget(dcard)
        if dest and not DEMO and os.path.isdir(dest):
            home_dev = os.stat(os.path.expanduser("~")).st_dev
            if os.stat(dest).st_dev == home_dev:
                pg.body.addWidget(label("Attention : ce dossier est sur le même disque que vos fichiers : il protège des "
                                        "erreurs, mais pas d'une panne du disque. Un disque externe est conseillé.",
                                        "sub", wrap=True))
            elif not C.liens_durs_possibles(C.dossier_capsule(dest)) if os.path.isdir(C.dossier_capsule(dest)) \
                    else False:
                pg.body.addWidget(label("Attention : ce disque est formaté en FAT/exFAT : chaque sauvegarde sera "
                                        "complète et prendra beaucoup de place. Le format ext4 est conseillé.",
                                        "sub", wrap=True))

        # Instantanés
        if snaps:
            pg.body.addWidget(label("RETROUVER UN FICHIER", "section"))
            lcard = Card()
            for t, chemin in snaps[:30]:
                bx = QWidget()
                h = QHBoxLayout(bx)
                h.setContentsMargins(0, 0, 0, 0)
                h.addWidget(button("Parcourir", "link", lambda _=False, c=chemin: spawn(["xdg-open", c])))
                h.addWidget(button("Tout récupérer…", None, lambda _=False, c=chemin, t=t: self._capsule_restaurer(c, t)))
                lcard.add(SettingRow(C.libelle(t), None, bx))
            pg.body.addWidget(lcard)
            pg.body.addWidget(label("« Parcourir » ouvre la sauvegarde comme un dossier normal : copiez-en ce dont "
                                    "vous avez besoin. « Tout récupérer » la copie dans un nouveau dossier, sans "
                                    "toucher à vos fichiers actuels.", "sub", wrap=True))
        return finish(pg)

    def _capsule_destination(self, chemin):
        from . import capsule as C
        C.ecrire_conf(destination=chemin, active="true")
        spawn(["systemctl", "--user", "enable", "--now", "nounoursos-capsule.timer"])
        self.open_page("capsule")

    def _capsule_maintenant(self):
        from . import capsule as C

        class Fil(QThread):
            avance = pyqtSignal(int)
            fini = pyqtSignal(bool, str)

            def run(self):
                ok, msg = C.sauvegarder(progression=self.avance.emit, journal=lambda m: None)
                self.fini.emit(ok, msg)
        self.caps_btn.setEnabled(False)
        self.caps_prog.setValue(0)
        self.caps_prog.show()
        self.caps_msg.setText("Sauvegarde en cours… vous pouvez continuer à travailler.")
        self._caps_fil = Fil()
        self._caps_fil.avance.connect(self.caps_prog.setValue)
        self._caps_fil.fini.connect(lambda ok, msg: (self.caps_prog.hide(), self.caps_btn.setEnabled(True),
                                                      self.caps_msg.setText(msg), ok and self.open_page("capsule")))
        self._caps_fil.start()

    def _capsule_restaurer(self, chemin, t):
        from . import capsule as C
        cible = os.path.join(os.path.expanduser("~"), time.strftime("Récupéré du %d-%m-%Y à %Hh%M", time.localtime(t)))
        self.caps_msg.setText("Récupération en cours…")

        class Fil(QThread):
            fini = pyqtSignal(bool)

            def run(self):
                self.fini.emit(C.restaurer(chemin, cible))
        self._caps_rest = Fil()
        self._caps_rest.fini.connect(lambda ok: (self.caps_msg.setText(
            f"Fichiers récupérés dans « {os.path.basename(cible)} »." if ok else "La récupération a échoué."),
            ok and spawn(["xdg-open", cible])))
        self._caps_rest.start()

    def _synchro_maintenant(self):
        from . import synchro as SY

        class Fil(QThread):
            fini = pyqtSignal(str)

            def run(self):
                if DEMO:
                    return self.fini.emit("Tout est à jour.")
                try:
                    self.fini.emit(SY.synchroniser())
                except Exception as e:
                    self.fini.emit(str(e))
        self.sy_ligne.sub.setText("Synchronisation…")
        self._sy_fil = Fil()
        self._sy_fil.fini.connect(lambda m: self.sy_ligne.sub.setText(m))
        self._sy_fil.start()

    # Extinction programmée -------------------------------------------------------------------
    def page_extinction(self):
        from . import extinction as Ex
        from PyQt6.QtWidgets import QTimeEdit
        from PyQt6.QtCore import QTime
        import datetime as dt
        pg = page("Extinction programmée", "L'ordinateur s'éteint tout seul, par exemple après un long "
                                           "téléchargement ou en fin de soirée. Cinq minutes avant, une "
                                           "notification permet d'annuler. L'assistant comprend aussi "
                                           "« éteins l'ordinateur dans 1 heure ».")
        self.ext_etat = label("", "sub", wrap=True)
        card = Card()
        rapides = QWidget()
        rl = QHBoxLayout(rapides)
        rl.setContentsMargins(0, 0, 0, 0)
        for txt, minutes in (("30 min", 30), ("1 h", 60), ("2 h", 120), ("3 h", 180)):
            rl.addWidget(button(txt, None, lambda _=False, m=minutes: self._ext_programmer(
                dt.datetime.now() + dt.timedelta(minutes=m))))
        card.add(SettingRow("Dans", None, rapides, real_icon("", 30, key="extinction")))
        heure = QTimeEdit(QTime(23, 0))
        heure.setDisplayFormat("HH:mm")
        boite = QWidget()
        bl = QHBoxLayout(boite)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.addWidget(heure)

        def a_heure():
            t = heure.time()
            m = dt.datetime.now().replace(hour=t.hour(), minute=t.minute(), second=0, microsecond=0)
            if m <= dt.datetime.now():
                m += dt.timedelta(days=1)
            self._ext_programmer(m)
        bl.addWidget(button("Programmer", "primary", a_heure))
        card.add(SettingRow("À une heure précise", None, boite))
        pg.body.addWidget(card)
        pg.body.addWidget(self.ext_etat)
        row = QHBoxLayout()
        self.ext_annuler = button("Annuler l'extinction", None, lambda: (Ex.annuler(), self._ext_maj()))
        row.addWidget(self.ext_annuler)
        row.addStretch()
        rw = QWidget()
        rw.setLayout(row)
        pg.body.addWidget(rw)
        self._ext_maj()
        return finish(pg)

    def _ext_programmer(self, moment):
        from . import extinction as Ex
        if DEMO:
            self.ext_etat.setText("L'ordinateur s'éteindra " + Ex.libelle(moment) + ".")
            self.ext_annuler.setVisible(True)
            return
        ok, msg = Ex.programmer(moment)
        self.ext_etat.setText(msg)
        self._ext_maj(garder_message=True)

    def _ext_maj(self, garder_message=False):
        from . import extinction as Ex
        m = None if DEMO else Ex.etat()
        if not garder_message:
            self.ext_etat.setText(("Extinction prévue " + Ex.libelle(m) + ".") if m else "Aucune extinction prévue.")
        self.ext_annuler.setVisible(bool(m))

    # Mode présentation -------------------------------------------------------------------------
    def page_presentation(self):
        from . import presentation as Pr
        pg = page("Mode présentation", "Pour présenter sur un projecteur, regarder un film à plusieurs ou faire "
                                       "un live : aucune notification ne s'affiche, l'écran de veille et la mise "
                                       "en veille attendent. Raccourci : Meta+Maj+P.")
        card = Card()
        actif = Toggle(False if DEMO else Pr.actif())

        def basculer(on):
            if DEMO:
                return
            Pr.activer() if on else Pr.desactiver()
        actif.toggled.connect(basculer)
        card.add(SettingRow("Mode présentation", "Se désactive aussi en fermant la session.", actif,
                            real_icon("", 30, key="presentation")))
        pg.body.addWidget(card)
        return finish(pg)

    # Rappels -------------------------------------------------------------------------------
    def page_rappels(self):
        from . import rappels as Rp
        from PyQt6.QtWidgets import QLineEdit
        pg = page("Rappels", "Écrivez comme vous parlez : « demain à 9 h appeler Paul », « vendredi à 14 h 30 "
                             "réunion », « dans 20 minutes sortir le gâteau ». L'assistant (Meta+N) comprend aussi "
                             "« rappelle-moi… ».")
        ajout = Card()
        champ = QLineEdit()
        champ.setPlaceholderText("Demain à 9 h appeler Paul")
        champ.setMinimumWidth(320)
        self.rap_msg = label("", "sub", wrap=True)
        ajout.add(SettingRow("Nouveau rappel", None, champ, tile_icon("appointment-soon", "#E5484D", 30, "R")))
        pg.body.addWidget(ajout)
        pg.body.addWidget(self.rap_msg)
        pg.body.addWidget(label("À venir", "section"))
        self.rap_liste = QVBoxLayout()
        pg.body.addLayout(self.rap_liste)

        def valider():
            res = Rp.comprendre(champ.text())
            if not champ.text().strip():
                return
            if not res:
                self.rap_msg.setText("Je n'ai pas compris quand. Ajoutez un jour ou une heure : "
                                     "« demain », « vendredi à 14 h », « le 12 décembre », « dans 1 heure ».")
                return
            r = Rp.ajouter(res[0], res[1].timestamp())
            self.rap_msg.setText(f"Noté : « {r['texte']} », {Rp.libelle(r['quand'])}.")
            champ.clear()
            self._rappels_afficher()
        champ.returnPressed.connect(valider)
        self._rappels_afficher()
        return finish(pg)

    def _rappels_afficher(self):
        from . import rappels as Rp
        while self.rap_liste.count():
            w = self.rap_liste.takeAt(0).widget()
            if w:
                w.deleteLater()
        liste = Rp.a_venir()
        card = Card()
        if not liste:
            card.add(SettingRow("Aucun rappel", "Ils apparaîtront ici, avec une notification le moment venu.", None))
        for r in liste:
            b = button("Supprimer", None, lambda _=False, i=r["id"]: (Rp.supprimer(i), self._rappels_afficher()))
            card.add(SettingRow(r["texte"], Rp.libelle(r["quand"]), b))
        self.rap_liste.addWidget(card)

    # Rangement des téléchargements ---------------------------------------------------------
    def page_rangement(self):
        from . import rangement as Rg
        pg = page("Rangement des téléchargements",
                  "Chaque jour, les fichiers du dossier Téléchargements qui n'ont pas servi depuis un moment "
                  "partent à la Corbeille, où vous pouvez encore les récupérer. Les téléchargements en cours "
                  "ne sont jamais touchés.")
        conf = Rg.lire_conf()
        card = Card()
        actif = Toggle(conf.get("active") == "true")
        card.add(SettingRow("Ranger automatiquement", None, actif, real_icon("", 30, key="rangement")))
        jours = QSlider(Qt.Orientation.Horizontal)
        jours.setRange(7, 120)
        jours.setSingleStep(7)
        jours.setValue(int(conf.get("jours", "30") or 30))
        jours.setFixedWidth(220)
        val = label(f"{jours.value()} jours", "sub")
        box = QWidget()
        bl = QHBoxLayout(box)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.addWidget(jours)
        bl.addWidget(val)
        card.add(SettingRow("Après", "Sans avoir été ouvert ni modifié", box))
        trier = Toggle(conf.get("trier") == "true")
        card.add(SettingRow("Trier par type", "Images, Documents, Vidéos, Musique, Archives, Programmes : "
                            "dans des sous-dossiers des Téléchargements.", trier))
        pg.body.addWidget(card)
        self.rg_etat = label("", "sub", wrap=True)
        pg.body.addWidget(self.rg_etat)

        def apercu():
            if DEMO:
                n, t = 14, 2.3 * 1024 ** 3
            else:
                a = Rg.anciens(jours.value())
                n, t = len(a), sum(x[1] for x in a)
            taille = f"{t / 1024 ** 3:.1f} Go" if t >= 1024 ** 3 else f"{t / 1024 ** 2:.0f} Mo"
            self.rg_etat.setText(f"Aujourd'hui : {n} élément{'s' if n > 1 else ''} de plus de {jours.value()} jours "
                                 f"({taille.replace('.', ',')})." if n else
                                 f"Rien de plus de {jours.value()} jours pour le moment.")

        def enregistrer():
            Rg.ecrire_conf({"active": "true" if actif.isChecked() else "false", "jours": jours.value(),
                            "trier": "true" if trier.isChecked() else "false"})
            apercu()
        actif.toggled.connect(lambda _: enregistrer())
        trier.toggled.connect(lambda _: enregistrer())
        jours.valueChanged.connect(lambda v: val.setText(f"{v} jours"))
        jours.sliderReleased.connect(enregistrer)
        row = QHBoxLayout()
        row.addWidget(button("Ranger maintenant", "primary",
                             lambda: (enregistrer(), spawn(["nounoursos-rangement", "--maintenant"]),
                                      self.rg_etat.setText("Rangement lancé : une notification indiquera le "
                                                           "résultat."))))
        row.addWidget(button("Ouvrir la Corbeille", None, lambda: spawn(["dolphin", "trash:/"])))
        row.addStretch()
        rw = QWidget()
        rw.setLayout(row)
        pg.body.addWidget(rw)
        apercu()
        return finish(pg)




    # Temps d'écran -------------------------------------------------------------------------
    def page_tempsecran(self):
        from . import tempsecran as Te
        pg = page("Temps d'écran", "Le temps passé dans chaque application, quand elle est au premier plan. "
                                   "Rien ne compte quand l'écran est verrouillé ou que personne n'utilise "
                                   "l'ordinateur. Ces chiffres restent sur cet ordinateur.")
        if DEMO:
            aujourdhui = [("firefox-esr", 7900), ("org.kde.dolphin", 2400), ("obs", 3600), ("org.kde.konsole", 900)]
            import datetime as dt
            semaine = [(dt.date.today() - dt.timedelta(days=6 - i), s) for i, s in
                       enumerate([14000, 9000, 16000, 5000, 11000, 19000, 14800])]
        else:
            c = Te.connexion()
            aujourdhui, semaine = Te.jour(c), Te.semaine(c)
        total = sum(sec for _a, sec in aujourdhui)
        t = label(Te.duree(total) if total else "Rien encore aujourd'hui")
        t.setStyleSheet("font-size: 22pt; font-weight: 600;")
        pg.body.addWidget(label("Aujourd'hui", "section"))
        pg.body.addWidget(t)
        pg.body.addWidget(GraphiqueSemaine(semaine))
        if aujourdhui:
            card = Card()
            haut = max(sec for _a, sec in aujourdhui)
            for appli, sec in aujourdhui[:12]:
                barre = QProgressBar()
                barre.setRange(0, 1000)
                barre.setValue(int(sec * 1000 / max(1, haut)))
                barre.setTextVisible(False)
                barre.setFixedWidth(180)
                barre.setFixedHeight(8)
                boite = QWidget()
                bl = QHBoxLayout(boite)
                bl.setContentsMargins(0, 0, 0, 0)
                bl.addWidget(barre)
                d = label(Te.duree(sec), "sub")
                d.setFixedWidth(110)
                bl.addWidget(d)
                card.add(SettingRow(Te.nom_appli(appli), None, boite))
            pg.body.addWidget(card)
        reg = Card()
        actif = Toggle(read_conf("tempsecran.conf", {"actif": "true"}).get("actif") == "true")

        def basculer(on):
            write_conf("tempsecran.conf", {"actif": str(on).lower()})
            spawn(["kwriteconfig6", "--file", "kwinrc", "--group", "Plugins", "--key", "nounoursos-tempsecranEnabled",
                   "true" if on else "false"])
            spawn(["qdbus6", "org.kde.KWin", "/KWin", "reconfigure"])
        actif.toggled.connect(basculer)
        reg.add(SettingRow("Mesurer le temps d'écran", None, actif))
        reg.add(SettingRow("Effacer l'historique", "Les 90 derniers jours sont gardés.", button(
            "Effacer", None, lambda: (Te.effacer(Te.connexion()) if not DEMO else None, self.select("tempsecran")))))
        pg.body.addWidget(reg)
        return finish(pg)

    # Verrouillage dynamique ----------------------------------------------------------------
    def page_verroudyn(self):
        from . import verrou as Vr
        pg = page("Verrouillage dynamique", "L'ordinateur se verrouille tout seul quand votre téléphone s'éloigne "
                                            "(environ 30 secondes après la perte de la connexion Bluetooth). Le "
                                            "téléphone doit être appairé et connecté à l'ordinateur.")
        conf = read_conf("verrou.conf", {"actif": "false", "appareil": ""})
        card = Card()
        appareils = [("AA:BB:CC:DD:EE:FF", "iPhone de Paul")] if DEMO else Vr.appareils()
        choix = QComboBox()
        for adr, nom in appareils:
            choix.addItem(nom, adr)
        if not appareils:
            choix.addItem("Aucun appareil appairé", "")
        i = choix.findData(conf.get("appareil"))
        if i >= 0:
            choix.setCurrentIndex(i)
        actif = Toggle(conf.get("actif") == "true" and bool(appareils))
        actif.setEnabled(bool(appareils))

        def enregistrer(*_):
            write_conf("verrou.conf", {"actif": str(actif.isChecked()).lower(), "appareil": choix.currentData() or ""})
            spawn(["systemctl", "--user", ("enable" if actif.isChecked() else "disable"), "--now",
                   "nounoursos-verrou-dynamique.service"])
            if actif.isChecked():
                spawn(["systemctl", "--user", "restart", "nounoursos-verrou-dynamique.service"])
        actif.toggled.connect(enregistrer)
        choix.currentIndexChanged.connect(enregistrer)
        card.add(SettingRow("Verrouiller quand mon téléphone s'éloigne", None, actif,
                            real_icon("", 30, key="verroudyn")))
        card.add(SettingRow("Téléphone", "Appairez-le d'abord dans Bluetooth.", choix))
        pg.body.addWidget(card)
        b = button("Ouvrir les réglages Bluetooth", None, lambda: self.select("bluetooth"))
        pg.body.addWidget(b, 0, Qt.AlignmentFlag.AlignLeft)
        return finish(pg)

    # Économiseur de batterie ---------------------------------------------------------------
    def page_economie(self):
        from . import economie as Ec
        pg = page("Économiseur de batterie", "Sous le seuil choisi, et seulement sur batterie, NounoursOS passe en "
                                             "mode économie d'énergie : le processeur ralentit un peu et l'écran "
                                             "baisse. Dès que l'ordinateur est branché, tout redevient comme avant.")
        conf = read_conf("economie.conf", {"actif": "true", "seuil": "20"})
        b = (35, True) if DEMO else Ec.batterie()
        card = Card()
        actif = Toggle(conf.get("actif") == "true")
        seuil = QComboBox()
        for v in (10, 15, 20, 25, 30, 40, 50):
            seuil.addItem(f"{v} %", v)
        seuil.setCurrentIndex(max(0, seuil.findData(int(conf.get("seuil", "20")) if str(conf.get("seuil", "20")).isdigit() else 20)))

        def enregistrer(*_):
            write_conf("economie.conf", {"actif": str(actif.isChecked()).lower(), "seuil": str(seuil.currentData())})
        actif.toggled.connect(enregistrer)
        seuil.currentIndexChanged.connect(enregistrer)
        card.add(SettingRow("Activer automatiquement", None, actif, real_icon("", 30, key="economie")))
        card.add(SettingRow("Quand la batterie descend à", None, seuil))
        if b:
            card.add(SettingRow("Batterie maintenant", f"{b[0]} %, " + ("sur batterie" if b[1] else "branché"), None))
        else:
            card.add(SettingRow("Pas de batterie détectée", "Cet ordinateur fonctionne sur secteur.", None))
        pg.body.addWidget(card)
        return finish(pg)

    # Bloqueur de publicités ----------------------------------------------------------------
    def page_bloqueur(self):
        from . import bloqueur as Bl
        pg = page("Bloqueur de publicités", "Les publicités, les traqueurs et les sites malveillants connus sont "
                                            "bloqués pour tout l'ordinateur : navigateurs, applications et jeux. "
                                            "La liste (StevenBlack, environ 80 000 adresses) se met à jour chaque "
                                            "semaine. Si un site ne marche plus, autorisez-le ci-dessous.")
        est_actif, n = (True, 81234) if DEMO else (Bl.actif(), Bl.nombre())
        card = Card()
        actif = Toggle(est_actif)
        self.blq_etat = label(f"{n:,} adresses bloquées".replace(",", " ") if est_actif else "Désactivé", "sub")

        def basculer(on):
            self.blq_etat.setText("Téléchargement de la liste…" if on else "Désactivation…")
            if DEMO:
                return
            proc = QProcess(self)
            proc.finished.connect(lambda *_: self.select("bloqueur"))
            proc.start("pkexec", [HELPER, "bloqueur", "activer" if on else "desactiver"])
            self._blq_proc = proc
        actif.toggled.connect(basculer)
        card.add(SettingRow("Bloquer publicités et traqueurs", None, actif, real_icon("", 30, key="bloqueur")))
        card.add(SettingRow("État", None, self.blq_etat))
        pg.body.addWidget(card)
        pg.body.addWidget(label("Sites autorisés", "section"))
        aut = Card()
        champ = QLineEdit()
        champ.setPlaceholderText("exemple.com")

        def autoriser():
            d = champ.text().strip()
            if d and not DEMO:
                proc = QProcess(self)
                proc.finished.connect(lambda *_: self.select("bloqueur"))
                proc.start("pkexec", [HELPER, "bloqueur", "autoriser", d])
                self._blq_proc = proc
        boite = QWidget()
        bl = QHBoxLayout(boite)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.addWidget(champ)
        bl.addWidget(button("Autoriser", None, autoriser))
        aut.add(SettingRow("Ne jamais bloquer", None, boite))
        for d in sorted(Bl.autorises()) if not DEMO else ["exemple-boutique.fr"]:
            aut.add(SettingRow(d, None, button("Retirer", None, lambda _=False, d=d: QProcess.startDetached(
                "pkexec", [HELPER, "bloqueur", "interdire", d]))))
        pg.body.addWidget(aut)
        return finish(pg)

    # Pilotes ------------------------------------------------------------------------
    def page_pilotes(self):
        from . import pilotes as Pi
        pg = page("Pilotes", "Tout le matériel de l'ordinateur et ses pilotes : ce qui manque, ce qui peut être mis "
                             "à jour, en un clic. Carte graphique, Wi-Fi, Bluetooth, son, webcam, firmwares, "
                             "microcode du processeur et micrologiciels (BIOS, SSD).")
        d = self._pil_demo() if DEMO else getattr(self, "_pil_donnees", None)
        self.pil_boutons = []
        self.pil_etat = label(getattr(self, "_pil_message", ""), "sub", wrap=True)
        if d is None:
            pg.body.addWidget(self.pil_etat)
            c = Card()
            c.add(SettingRow("Analyse du matériel…", "Quelques secondes : cartes, pilotes, firmwares et mises à jour.",
                             None, real_icon("", 30, key="pilotes")))
            pg.body.insertWidget(pg.body.count() - 1, c)
            QTimer.singleShot(0, self._pil_analyser)
            return finish(pg)
        live = not DEMO and Pi.session_live()

        def bouton(texte, role, slot):
            b = button(texte, role, slot)
            self.pil_boutons.append(b)
            return b

        # Résumé
        a_faire = [c for c, (code, _) in d["cartes"] if code == "a_installer"]
        nb = len(a_faire) + len(d["firmwares"]) + (1 if d["maj"] else 0) + len(d["micrologiciels"] or []) + \
            (1 if d["microcode"]["paquet"] and not d["microcode"]["installe"] else 0) + \
            sum(1 for _, (code, _) in d["appareils"] if code in ("sans_pilote", "non_charge"))
        resume = Card()
        resume.add(SettingRow("Tout est en ordre" if not nb else
                              f"{nb} point{'s' if nb > 1 else ''} à regarder",
                              "Chaque appareil a son pilote et rien n'attend de mise à jour." if not nb else
                              "Les détails et les boutons sont juste en dessous.",
                              bouton("Vérifier les mises à jour", None, self._pil_verifier),
                              real_icon("", 30, key="pilotes")))
        pg.body.addWidget(resume)
        pg.body.addWidget(self.pil_etat)

        # Mises à jour de pilotes (APT) et micrologiciels (fwupd)
        groupes = Pi.groupes_maj(d["maj"])
        micro = d["micrologiciels"]
        if groupes or micro:
            pg.body.addWidget(label("Mises à jour disponibles", "section"))
            mc = Card()
            for titre, desc, paquets, version in groupes:
                mc.add(SettingRow(titre, f"Version {version} : {desc}.", None,
                                  real_icon("system-software-update|update-none", 26)))
            if groupes:
                redem = any(p.startswith(("linux-", "nvidia", "intel-microcode", "amd64-microcode", "firmware-"))
                            for _, _, ps, _ in groupes for p in ps)
                mc.add(SettingRow("Mettre à jour les pilotes", "Seulement les pilotes : le reste attend la Mise à "
                                  "jour habituelle." + (" Un redémarrage sera nécessaire." if redem else ""),
                                  bouton("Mettre à jour", "primary", lambda: self._pil_executer(
                                      Pi.commande_helper("mettre-a-jour"), "Pilotes mis à jour." +
                                      (" Redémarrez pour utiliser les nouvelles versions." if redem else "")))))
            for m in micro or []:
                mc.add(SettingRow(f"Micrologiciel : {m['nom']}", f"{m['fabricant']} · version {m['version']} → "
                                  f"{m['nouvelle']}" + (f" · {m['resume']}" if m["resume"] else ""), None,
                                  real_icon("cpu|computer", 26)))
            if micro:
                mc.add(SettingRow("Mettre à jour les micrologiciels", "Branchez l'ordinateur sur secteur. La plupart "
                                  "s'installent au redémarrage : ne l'éteignez pas pendant l'opération.",
                                  bouton("Mettre à jour", "primary", self._pil_micrologiciels)))
            pg.body.addWidget(mc)

        # Cartes graphiques
        pg.body.addWidget(label("Carte graphique", "section"))
        card = Card()
        if not d["cartes"]:
            card.add(SettingRow("Aucune carte graphique détectée", "Rien à installer.", None,
                                real_icon("", 30, key="pilotes")))
        for c, (code, phrase) in d["cartes"]:
            if code == "a_installer":
                droite = bouton("Installer", "primary", lambda _=False, f=c["famille"]: self._pil_installer(f))
            elif code == "redemarrer":
                droite = button("Redémarrer", None, lambda: spawn(["qdbus6", "org.kde.Shutdown", "/Shutdown",
                                                                   "org.kde.Shutdown.logoutAndReboot"]))
            else:
                droite = marque_etat(True) if code == "ok" else None
            card.add(SettingRow(c["nom"], phrase, droite, real_icon("video-display|preferences-desktop-display", 30)))
        pg.body.addWidget(card)

        # Firmwares manquants
        if d["firmwares"]:
            pg.body.addWidget(label("Firmwares manquants", "section"))
            fc = Card()
            for f in d["firmwares"]:
                qui = ", ".join(f["appareils"]) or "Un appareil"
                fc.add(SettingRow(qui, f"Il lui manque son firmware (paquet {f['paquet']}) : sans lui il peut ne pas "
                                  "fonctionner du tout, ou moins bien.",
                                  bouton("Installer", "primary", lambda _=False, p=f["paquet"]: self._pil_executer(
                                      Pi.commande_helper("firmware", p), "Firmware installé. Redémarrez pour "
                                      "l'utiliser.")), real_icon("dialog-warning", 26)))
            pg.body.addWidget(fc)

        # Processeur
        mcode = d["microcode"]
        pg.body.addWidget(label("Processeur", "section"))
        pc = Card()
        if mcode["paquet"] and not mcode["installe"]:
            droite = bouton("Installer", "primary", lambda: self._pil_executer(
                Pi.commande_helper("firmware", mcode["paquet"]), "Microcode installé. Il sera chargé au prochain "
                "démarrage."))
            sous = "Le microcode corrige des failles de sécurité et des erreurs du processeur : il est recommandé."
        else:
            droite = marque_etat(True) if mcode["paquet"] else None
            sous = (f"Microcode à jour chargé (révision {mcode['revision']})." if mcode["paquet"] else
                    "Pas de microcode à installer pour ce processeur.") if mcode["revision"] or not mcode["paquet"] \
                else "Microcode installé."
        pc.add(SettingRow(mcode["nom"], sous, droite, real_icon("cpu|computer", 26)))
        if d.get("bios"):
            if micro is None:
                droite = bouton("Installer fwupd", None, lambda: self._pil_executer(
                    Pi.commande_helper("firmware", "fwupd"), "La vérification des micrologiciels est installée."))
                sous = (f"Version {d['bios']}. Installez fwupd pour être prévenu des mises à jour du BIOS et des "
                        "SSD (quand le fabricant les publie sur LVFS).")
            else:
                droite = marque_etat(True) if not micro else None
                sous = f"Version {d['bios']}." + (" Aucune mise à jour publiée par le fabricant." if not micro else
                                                  " Une mise à jour est disponible (voir plus haut).")
            pc.add(SettingRow("BIOS / UEFI", sous, droite, real_icon("computer|cpu", 26)))
        pg.body.addWidget(pc)

        # Tout le reste du matériel
        pg.body.addWidget(label("Tous les appareils", "section"))
        ac = Card()
        icones = {"wifi": "network-wireless", "ethernet": "network-wired", "bluetooth": "bluetooth",
                  "son": "audio-card|audio-speakers", "webcam": "camera-web|camera-photo",
                  "stockage": "drive-harddisk-solidstate|drive-harddisk", "usb": "drive-removable-media-usb",
                  "multimedia": "multimedia-player", "interne": "cpu|computer"}
        for a, (code, phrase) in d["appareils"]:
            mark = {"ok": marque_etat(True), "sans_pilote": marque_etat(False), "non_charge": marque_etat(False)}.get(
                code)
            ac.add(SettingRow(a["nom"], f"{a['categorie']} · {phrase}", mark,
                              real_icon(icones.get(a["cle"], "computer"), 26)))
        pg.body.addWidget(ac)

        prop = Card()
        t = Toggle(read_conf("pilotes.conf", {"proposer": "true"}).get("proposer") == "true")
        t.toggled.connect(lambda on: write_conf("pilotes.conf", {"proposer": str(on).lower()}))
        prop.add(SettingRow("Prévenir à l'ouverture de session", "Une notification s'il manque un pilote ou un "
                            "firmware, ou si une nouvelle version d'un pilote est disponible.", t))
        pg.body.addWidget(prop)
        if live:
            self.pil_etat.setText("Session d'essai : installez NounoursOS d'abord, les pilotes s'installeront ensuite.")
            for b in self.pil_boutons:
                b.setEnabled(False)
        return finish(pg)

    @staticmethod
    def _pil_demo():
        return {"cartes": [({"nom": "NVIDIA GeForce RTX 3060", "famille": "nvidia", "pilote": "nouveau"},
                            ("a_installer", "Pilote libre « nouveau » utilisé : moins rapide, pas de CUDA ni de DLSS. "
                                            "Le pilote NVIDIA est recommandé.")),
                           ({"nom": "Intel Iris Xe Graphics", "famille": "intel", "pilote": "i915"},
                            ("ok", "Pilote i915 actif, accélération vidéo et Vulkan présentes."))],
                "appareils": [({"cle": "wifi", "categorie": "Wi-Fi", "nom": "Realtek RTL8852BE"},
                               ("non_charge", "Le pilote rtw89_8852be existe mais ne s'est pas chargé : souvent un "
                                              "firmware manquant (voir plus haut), ou l'appareil est désactivé.")),
                              ({"cle": "bluetooth", "categorie": "Bluetooth", "nom": "Adaptateur Bluetooth"},
                               ("ok", "Pilote btusb")),
                              ({"cle": "son", "categorie": "Son", "nom": "Intel Alder Lake cAVS"},
                               ("ok", "Pilote sof-audio-pci-intel-tgl")),
                              ({"cle": "webcam", "categorie": "Webcam", "nom": "Integrated Camera"},
                               ("ok", "Pilote uvcvideo"))],
                "firmwares": [{"paquet": "firmware-realtek", "appareils": ["Realtek RTL8852BE"],
                               "fichiers": ["rtw89/rtw8852b_fw.bin"], "installe": False}],
                "microcode": {"nom": "13th Gen Intel Core i7-13620H", "paquet": "intel-microcode", "installe": True,
                              "revision": "0x6134"},
                "maj": [{"paquet": "linux-image-amd64", "avant": "7.3.4", "apres": "7.3.5"},
                        {"paquet": "firmware-iwlwifi", "avant": "20250410-2", "apres": "20250410-3"}],
                "micrologiciels": [{"nom": "System Firmware", "fabricant": "Micro-Star International", "version": "276",
                                    "nouvelle": "280", "resume": "Corrige la gestion de la batterie"}],
                "bios": "E15K1IMS.114 du 09/10/2024"}

    def _pil_analyser(self):
        from . import pilotes as Pi

        class Fil(QThread):
            fini = pyqtSignal(object)

            def run(self):
                try:
                    self.fini.emit(Pi.analyse())
                except Exception as e:
                    self.fini.emit({"erreur": str(e)})
        if getattr(self, "_pil_fil", None) is not None and self._pil_fil.isRunning():
            return
        self._pil_fil = Fil()

        def fini(d):
            if "erreur" in d:
                d = {"cartes": [], "appareils": [], "firmwares": [], "maj": [], "micrologiciels": [],
                     "microcode": {"nom": "Processeur", "paquet": None, "installe": False, "revision": ""},
                     "bios": "", "erreur": d["erreur"]}
            self._pil_donnees = d
            courant = self.pages.get("pilotes")
            if courant is not None and self.stack.currentWidget() is courant:
                self.open_page("pilotes")
                if d.get("erreur"):
                    self.pil_etat.setText("Analyse incomplète : " + d["erreur"])
            elif courant is not None:
                self.stack.removeWidget(self.pages.pop("pilotes"))
                courant.deleteLater()
        self._pil_fil.fini.connect(fini)
        self._pil_fil.start()

    def _pil_reanalyser(self, message=""):
        self._pil_donnees = None
        if DEMO:
            return self.pil_etat.setText(message)
        self._pil_message = message
        self.open_page("pilotes")

    def _pil_verifier(self):
        """Rafraîchit les listes APT (sans mot de passe, comme Mise à jour), puis refait l'analyse."""
        if DEMO:
            return self.pil_etat.setText("Vos pilotes sont à jour.")

        class Fil(QThread):
            fini = pyqtSignal(bool, str)

            def run(self):
                ok, err, _ = U.refresh()
                self.fini.emit(ok, err)
        for b in self.pil_boutons:
            b.setEnabled(False)
        self._pil_message = ""
        self.pil_etat.setText("Recherche des nouvelles versions…")
        self._pil_fil_maj = Fil()

        def fini(ok, err):
            if ok:
                return self._pil_reanalyser()
            self.pil_etat.setText(err or "La recherche a échoué.")
            for b in self.pil_boutons:
                b.setEnabled(True)
        self._pil_fil_maj.fini.connect(fini)
        self._pil_fil_maj.start()

    def _pil_micrologiciels(self):
        from . import pilotes as Pi
        if QMessageBox.question(self, "Micrologiciels", "Les micrologiciels (BIOS, SSD…) viennent du fabricant de "
                                "l'ordinateur, par le service LVFS. Branchez l'ordinateur sur secteur ; la plupart "
                                "s'installent au redémarrage, qui peut être plus long et afficher l'écran du "
                                "fabricant. Ne l'éteignez pas pendant ce temps.\n\nMettre à jour maintenant ?") \
                != QMessageBox.StandardButton.Yes:
            return
        self._pil_executer(Pi.commande_helper("micrologiciels"), "Micrologiciels prêts : ils s'installeront au "
                           "prochain redémarrage.")

    def _pil_installer(self, famille):
        from . import pilotes as Pi
        if QMessageBox.question(self, "Pilotes graphiques", Pi.description(famille) + "\n\nInstaller maintenant ?") \
                != QMessageBox.StandardButton.Yes:
            return
        self._pil_executer(Pi.commande(famille), "Pilote installé." + (" Redémarrez pour l'utiliser."
                                                                        if famille == "nvidia" else ""))

    def _pil_executer(self, cmd, texte_ok):
        """Lance une action du helper root et suit ses lignes ETAPE / MOK / AUCUN."""
        for b in self.pil_boutons:
            b.setEnabled(False)
        if DEMO:
            return self.pil_etat.setText(texte_ok)
        self._pil_message = ""
        self.pil_etat.setText("Préparation…")
        proc = QProcess(self)
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self._pil_proc, self._pil_mok, self._pil_msg = proc, None, ""

        def lire():
            for l in bytes(proc.readAllStandardOutput()).decode(errors="replace").splitlines():
                if l.startswith("ETAPE "):
                    self.pil_etat.setText(l[6:])
                elif l.startswith("MOK "):
                    self._pil_mok = l[4:].strip()
                elif l.startswith("AUCUN "):
                    self._pil_msg = l[6:]

        def fini(code, _statut):
            if code == 0:
                t = self._pil_msg or texte_ok
                if self._pil_mok:
                    t += (f" Au redémarrage, un écran bleu « MOK management » s'affiche : choisissez « Enroll MOK », "
                          f"« Continue », « Yes », puis tapez ce mot de passe : {self._pil_mok} (notez-le).")
                self._pil_reanalyser(t)
            elif code in (126, 127):
                self.pil_etat.setText("Opération annulée.")
                for b in self.pil_boutons:
                    b.setEnabled(True)
            elif self._pil_msg:
                # Ex. : pilote NVIDIA qui ne se compile pas pour ce noyau (le helper a tout remis en état)
                self._pil_reanalyser(self._pil_msg)
            else:
                self.pil_etat.setText("L'opération a échoué : vérifiez la connexion à Internet, puis réessayez.")
                for b in self.pil_boutons:
                    b.setEnabled(True)
        proc.readyReadStandardOutput.connect(lire)
        proc.finished.connect(fini)
        proc.start(cmd[0], cmd[1:])


    # Tester mon matériel ----------------------------------------------------------------
    def page_materiel(self):
        pg = page("Tester mon matériel", "Écran (pixels morts), clavier touche par touche, haut-parleurs gauche "
                                         "et droite, micro et webcam. Utile après un achat d'occasion ou quand "
                                         "quelque chose ne marche pas. Rien n'est enregistré.")
        card = Card()
        card.add(SettingRow("Lancer les tests", None, button("Ouvrir", "primary", lambda: spawn(["nounoursos-materiel"])),
                            real_icon("", 30, key="materiel")))
        pg.body.addWidget(card)
        return finish(pg)

    # Sites en applications ---------------------------------------------------------------
    def page_webapps(self):
        from . import webapps as Wa
        from PyQt6.QtWidgets import QLineEdit
        pg = page("Sites en applications", "Un site dans sa propre fenêtre, sans barre d'adresse, avec son icône "
                                           "dans le menu et la barre des tâches : YouTube, Deezer, ChatGPT, la "
                                           "messagerie de votre travail…")
        card = Card()
        self.wa_url = QLineEdit()
        self.wa_url.setPlaceholderText("youtube.com")
        self.wa_url.setMinimumWidth(260)
        self.wa_nom = QLineEdit()
        self.wa_nom.setPlaceholderText("Nom (facultatif)")
        boite = QWidget()
        bl = QHBoxLayout(boite)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.addWidget(self.wa_url)
        bl.addWidget(self.wa_nom)
        bl.addWidget(button("Ajouter", "primary", self._wa_ajouter))
        card.add(SettingRow("Adresse du site", None, boite, real_icon("", 30, key="webapps")))
        pg.body.addWidget(card)
        self.wa_etat = label("", "sub", wrap=True)
        pg.body.addWidget(self.wa_etat)
        if not DEMO and not Wa.navigateur():
            self.wa_etat.setText("Il faut un navigateur : Chromium donne les meilleures fenêtres d'application.")
        sug = QHBoxLayout()
        sug.addWidget(label("Idées :", "sub"))
        for nom, url in Wa.SUGGESTIONS[:6]:
            sug.addWidget(button(nom, None, lambda _=False, n=nom, u=url: (self.wa_url.setText(u),
                                                                          self.wa_nom.setText(n), self._wa_ajouter())))
        sug.addStretch()
        sw = QWidget()
        sw.setLayout(sug)
        pg.body.addWidget(sw)
        pg.body.addWidget(label("Vos sites", "section"))
        self.wa_liste = QVBoxLayout()
        pg.body.addLayout(self.wa_liste)
        self._wa_afficher()
        self.wa_url.returnPressed.connect(self._wa_ajouter)
        return finish(pg)

    def _wa_ajouter(self):
        from . import webapps as Wa
        url = self.wa_url.text()
        try:
            Wa.normaliser_url(url)
        except ValueError as e:
            return self.wa_etat.setText(str(e))
        self.wa_etat.setText("Création…")
        nom = self.wa_nom.text()

        class Fil(QThread):
            fini = pyqtSignal(str)

            def run(self):
                if DEMO:
                    return self.fini.emit(f"« {nom or Wa.nom_par_defaut(Wa.normaliser_url(url))} » est dans le menu.")
                try:
                    a = Wa.creer(url, nom)
                    self.fini.emit(f"« {a['nom']} » est dans le menu et dans le Lanceur (Meta+A).")
                except Exception as e:
                    self.fini.emit(str(e))
        self._wa_fil = Fil()
        self._wa_fil.fini.connect(lambda m: (self.wa_etat.setText(m), self.wa_url.clear(), self.wa_nom.clear(),
                                             self._wa_afficher()))
        self._wa_fil.start()

    def _wa_afficher(self):
        from . import webapps as Wa
        while self.wa_liste.count():
            w = self.wa_liste.takeAt(0).widget()
            if w:
                w.deleteLater()
        sites = [{"nom": "YouTube", "url": "https://www.youtube.com/", "fichier": "", "icone": ""}] if DEMO \
            else Wa.liste()
        card = Card()
        if not sites:
            card.add(SettingRow("Aucun site pour le moment", "Ajoutez-en un ci-dessus.", None))
        for a in sites:
            ouvrir = button("Ouvrir", None, lambda _=False, f=a["fichier"]: spawn(["gtk-launch", os.path.basename(f)])
                            if f else None)
            retirer = button("Retirer", None, lambda _=False, f=a["fichier"]: (Wa.supprimer(f) if f else None,
                                                                             self._wa_afficher()))
            boite = QWidget()
            bl = QHBoxLayout(boite)
            bl.setContentsMargins(0, 0, 0, 0)
            bl.addWidget(ouvrir)
            bl.addWidget(retirer)
            # SettingRow attend une QPixmap (pas un QLabel : Paramètres plantait dès qu'un site existait)
            icone = QPixmap(a["icone"]) if a["icone"] and os.path.isfile(a["icone"]) else QPixmap()
            if icone.isNull():
                icone = real_icon("", 30, key="webapps")
            else:
                icone = icone.scaled(30, 30, Qt.AspectRatioMode.KeepAspectRatio,
                                     Qt.TransformationMode.SmoothTransformation)
            card.add(SettingRow(a["nom"], a["url"], boite, icone))
        self.wa_liste.addWidget(card)

    # Clé d'installation ------------------------------------------------------------------
    def page_cleusb(self):
        from . import cleusb as Cu
        pg = page("Clé d'installation", "Crée une clé USB pour installer NounoursOS sur un autre ordinateur, ou "
                                        "pour réparer celui-ci. La dernière version est téléchargée depuis "
                                        "NounoursCorp et vérifiée. Tout le contenu de la clé sera effacé.")
        card = Card()
        self.cu_edition = QComboBox()
        for ed, nom in Cu.EDITIONS:
            self.cu_edition.addItem(nom, ed)
        self.cu_edition.addItem("Un fichier ISO de l'ordinateur…", "fichier")
        card.add(SettingRow("Édition", None, self.cu_edition, real_icon("", 30, key="cleusb")))
        self.cu_cle = QComboBox()
        self.cu_cle.setMinimumWidth(260)
        boite = QWidget()
        bl = QHBoxLayout(boite)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.addWidget(self.cu_cle)
        bl.addWidget(button("Actualiser", None, self._cu_cles))
        card.add(SettingRow("Clé USB", "4 Go au moins", boite))
        pg.body.addWidget(card)
        self.cu_barre = QProgressBar()
        self.cu_barre.setVisible(False)
        pg.body.addWidget(self.cu_barre)
        self.cu_etat = label("", "sub", wrap=True)
        pg.body.addWidget(self.cu_etat)
        row = QHBoxLayout()
        self.cu_go = button("Créer la clé", "primary", self._cu_creer)
        row.addWidget(self.cu_go)
        self.cu_stop = button("Annuler", None, lambda: setattr(self, "_cu_arret", True))
        self.cu_stop.setVisible(False)
        row.addWidget(self.cu_stop)
        row.addStretch()
        rw = QWidget()
        rw.setLayout(row)
        pg.body.addWidget(rw)
        self._cu_cles()
        return finish(pg)

    def _cu_cles(self):
        from . import cleusb as Cu
        self.cu_cle.clear()
        cles = [{"chemin": "/dev/sdb", "nom": "SanDisk Ultra", "taille": 32 * 10 ** 9, "montee": []}] if DEMO \
            else Cu.cles()
        for c in cles:
            self.cu_cle.addItem(f"{c['nom']} ({Cu.taille_lisible(c['taille'])})", c)
        if not cles:
            self.cu_cle.addItem("Branchez une clé USB…", None)
        self.cu_go.setEnabled(bool(cles))

    def _cu_creer(self):
        from . import cleusb as Cu
        from PyQt6.QtWidgets import QMessageBox, QFileDialog
        cle = self.cu_cle.currentData()
        if not cle:
            return
        ed = self.cu_edition.currentData()
        iso = None
        if ed == "fichier":
            iso, _ = QFileDialog.getOpenFileName(self, "Choisir une ISO", os.path.expanduser("~"), "Image ISO (*.iso)")
            if not iso:
                return
        q = QMessageBox(QMessageBox.Icon.Warning, "Clé d'installation",
                        f"Tout le contenu de « {cle['nom']} » ({Cu.taille_lisible(cle['taille'])}) sera effacé.",
                        QMessageBox.StandardButton.Cancel, self)
        q.setInformativeText("Les fichiers de la clé ne pourront pas être récupérés. Continuer ?")
        q.addButton("Effacer et créer la clé", QMessageBox.ButtonRole.AcceptRole)
        if q.exec() == QMessageBox.StandardButton.Cancel:
            return
        self._cu_arret = False
        self.cu_go.setEnabled(False)
        self.cu_stop.setVisible(True)
        self.cu_barre.setVisible(True)
        self.cu_barre.setRange(0, 1000)
        self.cu_barre.setValue(0)
        page_ = self

        class Fil(QThread):
            avance = pyqtSignal(int, str)
            fini = pyqtSignal(str, str)

            def run(self):
                if iso:
                    return self.fini.emit(iso, "")
                if DEMO:
                    return self.fini.emit("", "Démonstration : rien n'est téléchargé.")
                try:
                    info = Cu.editions().get(ed)
                    if not info:
                        return self.fini.emit("", "Cette édition n'est pas encore publiée.")
                    taille = Cu.taille_lisible(info["taille"])

                    def prog(fait, total, msg):
                        self.avance.emit(int(fait * 1000 / max(1, total)),
                                         f"{msg} {Cu.taille_lisible(fait)} sur {taille}" if fait else msg)
                    self.fini.emit(Cu.telecharger(info, prog, lambda: page_._cu_arret), "")
                except Cu.ErreurCle as e:
                    self.fini.emit("", str(e))
                except Exception as e:
                    self.fini.emit("", f"Le téléchargement a échoué : {e}")
        self._cu_fil = Fil()
        self._cu_fil.avance.connect(lambda v, m: (self.cu_barre.setValue(v), self.cu_etat.setText(m)))
        self._cu_fil.fini.connect(lambda chemin, err: self._cu_ecrire(cle, chemin) if chemin else self._cu_fin(err))
        self._cu_fil.start()

    def _cu_fin(self, message):
        self.cu_etat.setText(message)
        self.cu_go.setEnabled(True)
        self.cu_stop.setVisible(False)
        self.cu_barre.setVisible(False)

    def _cu_ecrire(self, cle, iso):
        from . import cleusb as Cu
        if self._cu_arret:
            return self._cu_fin("Annulé.")
        self.cu_stop.setVisible(False)
        self.cu_etat.setText("Écriture sur la clé (mot de passe administrateur)…")
        self.cu_barre.setVisible(True)
        self.cu_barre.setRange(0, 1000)
        self.cu_barre.setValue(0)
        proc = QProcess(self)
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self._cu_proc, self._cu_taille, self._cu_err = proc, os.path.getsize(iso), ""

        def lire():
            texte = bytes(proc.readAllStandardOutput()).decode(errors="replace")
            for morceau in re.split(r"[\r\n]+", texte):
                if morceau.startswith("ETAPE "):
                    self.cu_etat.setText(morceau[6:])
                elif morceau.startswith("TAILLE "):
                    self._cu_taille = int(morceau.split()[1] or 1)
                m = re.match(r"^(\d+) (bytes|octets)", morceau)
                if m:
                    fait = int(m.group(1))
                    self.cu_barre.setValue(int(fait * 1000 / max(1, self._cu_taille)))
                    self.cu_etat.setText(f"Écriture sur la clé : {Cu.taille_lisible(fait)} sur "
                                         f"{Cu.taille_lisible(self._cu_taille)}")
                elif morceau and not morceau.startswith(("ETAPE", "TAILLE")) and not re.match(r"^\d+\+\d+ ", morceau):
                    self._cu_err = morceau

        def fini(code, _statut):
            if code == 0:
                self.cu_barre.setValue(1000)
                self._cu_fin("La clé est prête. Branchez-la sur l'ordinateur à installer et démarrez dessus "
                             "(touche F12, F8 ou Échap au démarrage selon la marque).")
            elif code in (126, 127):
                self._cu_fin("Écriture annulée.")
            else:
                self._cu_fin("L'écriture a échoué. " + self._cu_err)
        proc.readyReadStandardOutput.connect(lire)
        proc.finished.connect(fini)
        cmd = Cu.commande_ecriture(cle["chemin"], iso)
        proc.start(cmd[0], cmd[1:])

    # Fichiers en double --------------------------------------------------------------------
    def page_doublons(self):
        from . import doublons as Db
        pg = page("Fichiers en double", "Les fichiers identiques au fichier près (même contenu, pas seulement le "
                                        "même nom). Pour chaque groupe, un exemplaire est gardé — de préférence "
                                        "celui qui n'est pas dans Téléchargements — et les copies partent à la "
                                        "Corbeille, où vous pouvez encore les récupérer.")
        self.dbl_dossier = os.path.expanduser("~")
        card = Card()
        self.dbl_lieu = label(self.dbl_dossier, "sub")
        choisir = button("Changer…", None, self._dbl_choisir)
        boite = QWidget()
        bl = QHBoxLayout(boite)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.addWidget(self.dbl_lieu)
        bl.addWidget(choisir)
        card.add(SettingRow("Où chercher", "Dossiers cachés, caches et sauvegardes exclus ; fichiers de plus de 1 Mo.",
                            boite, real_icon("", 30, key="doublons")))
        pg.body.addWidget(card)
        self.dbl_etat = label("", "sub", wrap=True)
        pg.body.addWidget(self.dbl_etat)
        row = QHBoxLayout()
        self.dbl_go = button("Chercher", "primary", self._dbl_lancer)
        row.addWidget(self.dbl_go)
        self.dbl_tout = button("Envoyer toutes les copies à la Corbeille", None, self._dbl_tout)
        self.dbl_tout.setVisible(False)
        row.addWidget(self.dbl_tout)
        row.addStretch()
        rw = QWidget()
        rw.setLayout(row)
        pg.body.addWidget(rw)
        self.dbl_zone = QVBoxLayout()
        pg.body.addLayout(self.dbl_zone)
        self.dbl_groupes = []
        return finish(pg)

    def _dbl_choisir(self):
        from PyQt6.QtWidgets import QFileDialog
        d = QFileDialog.getExistingDirectory(self, "Où chercher les doubles", self.dbl_dossier)
        if d:
            self.dbl_dossier = d
            self.dbl_lieu.setText(d)

    def _dbl_lancer(self):
        from . import doublons as Db
        self.dbl_go.setEnabled(False)
        self.dbl_etat.setText("Recherche en cours…")
        dossier = self.dbl_dossier

        class Fil(QThread):
            avance = pyqtSignal(str)
            fini = pyqtSignal(list)

            def run(self):
                if DEMO:
                    m = os.path.expanduser("~")
                    return self.fini.emit([
                        {"taille": 412 * 1024 ** 2, "perdu": 412 * 1024 ** 2, "fichiers": [
                            {"chemin": m + "/Vidéos/Vacances 2025.mp4", "date": 1.7e9, "garder": True},
                            {"chemin": m + "/Téléchargements/Vacances 2025.mp4", "date": 1.75e9, "garder": False}]},
                        {"taille": 6 * 1024 ** 2, "perdu": 12 * 1024 ** 2, "fichiers": [
                            {"chemin": m + "/Documents/Contrat.pdf", "date": 1.6e9, "garder": True},
                            {"chemin": m + "/Documents/Contrat (1).pdf", "date": 1.7e9, "garder": False},
                            {"chemin": m + "/Téléchargements/Contrat.pdf", "date": 1.7e9, "garder": False}]}])
                self.fini.emit(Db.chercher([dossier], progression=self.avance.emit))
        self._dbl_fil = Fil()
        self._dbl_fil.avance.connect(self.dbl_etat.setText)
        self._dbl_fil.fini.connect(self._dbl_afficher)
        self._dbl_fil.start()

    def _dbl_afficher(self, groupes):
        from . import doublons as Db
        self.dbl_go.setEnabled(True)
        self.dbl_groupes = groupes
        while self.dbl_zone.count():
            w = self.dbl_zone.takeAt(0).widget()
            if w:
                w.deleteLater()
        perdu = sum(g["perdu"] for g in groupes)
        self.dbl_tout.setVisible(bool(groupes))
        if not groupes:
            self.dbl_etat.setText("Aucun fichier en double.")
            return
        self.dbl_etat.setText(f"{len(groupes)} groupe{'s' if len(groupes) > 1 else ''} de fichiers identiques : "
                              f"{Db.taille_lisible(perdu)} à récupérer.")
        maison = os.path.expanduser("~")
        for g in groupes[:60]:
            card = Card()
            copies = [f["chemin"] for f in g["fichiers"] if not f["garder"]]
            jeter = button("Jeter les copies", None, lambda _=False, c=copies, carte=card: self._dbl_jeter(c, carte))
            garde = next(f for f in g["fichiers"] if f["garder"])
            card.add(SettingRow(os.path.basename(garde["chemin"]),
                                f"{len(g['fichiers'])} exemplaires de {Db.taille_lisible(g['taille'])}", jeter))
            for f in g["fichiers"]:
                court = f["chemin"].replace(maison, "~", 1)
                ouvrir = button("Afficher", None, lambda _=False, c=f["chemin"]: spawn(
                    ["dolphin", "--select", c]))
                card.add(SettingRow(("Gardé : " if f["garder"] else "Copie : ") + court, None, ouvrir))
            self.dbl_zone.addWidget(card)
        if len(groupes) > 60:
            self.dbl_zone.addWidget(label(f"Et {len(groupes) - 60} autres groupes plus petits.", "sub"))

    def _dbl_jeter(self, chemins, carte=None):
        from . import doublons as Db
        ok, echecs = (len(chemins), []) if DEMO else Db.corbeille(chemins)
        if carte is not None:
            carte.setVisible(False)
        self.dbl_etat.setText(f"{ok} copie{'s' if ok > 1 else ''} à la Corbeille."
                              + (f" {len(echecs)} n'ont pas pu être déplacées." if echecs else ""))

    def _dbl_tout(self):
        copies = [f["chemin"] for g in self.dbl_groupes for f in g["fichiers"] if not f["garder"]]
        self._dbl_jeter(copies)
        self._dbl_afficher([])
        self.dbl_tout.setVisible(False)

    # Exporter / importer mon NounoursOS ----------------------------------------------------
    def page_emporter(self):
        fichier = getattr(self, "fichier_ouvert", None)
        pg = page("Exporter mon NounoursOS", "Tout votre bureau dans un seul fichier « .nounours » : thème, barre "
                                             "et widgets, raccourcis, applications par défaut, réglages NounoursOS, "
                                             "fond d'écran et liste des applications. Sur un autre ordinateur (ou "
                                             "après une réinstallation), importez-le pour tout retrouver. Aucun "
                                             "mot de passe ni compte n'est enregistré dedans.")
        card = Card()
        self.emp_applis = Toggle(True)
        card.add(SettingRow("Liste des applications", "Pour les réinstaller en un clic à l'import.", self.emp_applis,
                            real_icon("", 30, key="emporter")))
        self.emp_fond = Toggle(True)
        card.add(SettingRow("Fond d'écran", "Si c'est une image à vous.", self.emp_fond))
        pg.body.addWidget(card)
        self.emp_etat = label("", "sub", wrap=True)
        row = QHBoxLayout()
        row.addWidget(button("Exporter…", "primary", self._emp_exporter))
        row.addWidget(button("Importer un fichier…", None, lambda: self._emp_importer()))
        row.addStretch()
        rw = QWidget()
        rw.setLayout(row)
        pg.body.addWidget(rw)
        pg.body.addWidget(self.emp_etat)
        self.emp_zone = QVBoxLayout()
        pg.body.addLayout(self.emp_zone)
        if fichier:
            QTimer.singleShot(300, lambda: self._emp_importer(fichier))
        return finish(pg)

    def _emp_exporter(self):
        from PyQt6.QtWidgets import QFileDialog
        from . import emporter as Em
        f, _ = QFileDialog.getSaveFileName(self, "Exporter mon NounoursOS",
                                           os.path.join(os.path.expanduser("~"), Em.nom_par_defaut()),
                                           "Export NounoursOS (*.nounours)")
        if not f:
            return
        if DEMO:
            return self.emp_etat.setText(f"Exporté : 214 réglages et 37 applications dans {f}.")
        try:
            m = Em.exporter(f, self.emp_applis.isChecked(), self.emp_fond.isChecked())
        except OSError as e:
            return self.emp_etat.setText(f"L'export a échoué : {e.strerror or e}.")
        self.emp_etat.setText(f"Exporté : {m['fichiers']} réglages et {len(m['applications'])} applications dans "
                              f"{m['chemin']}. Copiez ce fichier sur une clé USB ou dans le cloud.")

    def _emp_importer(self, f=None):
        from PyQt6.QtWidgets import QFileDialog, QMessageBox
        from . import emporter as Em
        if not f:
            f, _ = QFileDialog.getOpenFileName(self, "Importer un NounoursOS", os.path.expanduser("~"),
                                               "Export NounoursOS (*.nounours)")
        if not f:
            return
        try:
            m = Em.lire(f)
        except Em.ErreurEmport as e:
            return self.emp_etat.setText(str(e))
        q = QMessageBox(QMessageBox.Icon.Question, "Importer",
                        f"Remplacer vos réglages par ceux de « {m.get('machine', '?')} » ({m.get('systeme', '')}) ?",
                        QMessageBox.StandardButton.Cancel, self)
        q.setInformativeText("Vos réglages actuels sont gardés de côté : vous pourrez y revenir en important "
                             "la copie de sécurité.")
        q.addButton("Importer", QMessageBox.ButtonRole.AcceptRole)
        if q.exec() == QMessageBox.StandardButton.Cancel:
            return
        if DEMO:
            manque, sauvegarde = [{"nom": "GIMP", "flatpak": "org.gimp.GIMP"}, {"nom": "VLC", "apt": "vlc"}], "~/…"
        else:
            try:
                m, sauvegarde, manque = Em.importer(f)
            except (Em.ErreurEmport, OSError) as e:
                return self.emp_etat.setText(f"L'import a échoué : {e}")
            Em.recharger_bureau()
        self.emp_etat.setText("Réglages importés. Certains changements (barre, widgets) s'appliquent à la "
                              "prochaine connexion. Copie de vos anciens réglages : "
                              + sauvegarde.replace(os.path.expanduser("~"), "~", 1))
        while self.emp_zone.count():
            w = self.emp_zone.takeAt(0).widget()
            if w:
                w.deleteLater()
        if manque:
            card = Card()
            noms = ", ".join(a["nom"] for a in manque[:12]) + ("…" if len(manque) > 12 else "")
            card.add(SettingRow(f"{len(manque)} application{'s' if len(manque) > 1 else ''} à installer", noms,
                                button("Installer", "primary", lambda: self._emp_installer(manque))))
            self.emp_zone.addWidget(card)
        reponse = QMessageBox.question(self, "Importer", "Fermer la session maintenant pour tout appliquer ?")
        if reponse == QMessageBox.StandardButton.Yes and not DEMO:
            spawn(["qdbus6", "org.kde.Shutdown", "/Shutdown", "org.kde.Shutdown.logout"])

    def _emp_installer(self, applis):
        from . import recuperation as R
        helper = "/usr/libexec/nounoursos/nounoursos-root-helper"
        for _nom, cmd in R.commandes_installation(applis, helper):
            if not DEMO:
                spawn(cmd)
        self.emp_etat.setText("Installation lancée : les applications apparaîtront dans le menu au fur et à mesure.")

    # Télécommande --------------------------------------------------------------------------
    def page_telecommande(self):
        pg = page("Télécommande", "Le téléphone devient une télécommande : lecture et pause, morceau suivant, "
                                  "volume, luminosité, mode présentation et verrouillage. Visez un code QR, une page "
                                  "s'ouvre : aucune application à installer, iPhone comme Android. Fonctionne sur "
                                  "le réseau local uniquement, tant que la fenêtre reste ouverte.")
        card = Card()
        card.add(SettingRow("Ouvrir la télécommande", "Affiche le code QR à viser avec l'appareil photo.",
                            button("Ouvrir", "primary", lambda: spawn(["nounoursos-telecommande"])),
                            real_icon("", 30, key="telecommande")))
        pg.body.addWidget(card)
        return finish(pg)

    # Santé du système --------------------------------------------------------------------
    def page_sante(self):
        from . import sante as S
        pg = page("Santé du système", "Un coup d'œil sur ce qui pourrait poser problème : disques, température, "
                                      "mémoire, services, démarrage. Rien n'est modifié.")
        self.sante_titre = label("Vérification en cours…", "sub")
        pg.body.addWidget(self.sante_titre)
        self.sante_zone = QVBoxLayout()
        pg.body.addLayout(self.sante_zone)
        bas = QHBoxLayout()
        bas.addStretch()
        bas.addWidget(button("Vérifier à nouveau", slot=lambda: self._sante_lancer(S)))
        pg.body.addLayout(bas)
        alertes = Card()
        t = Toggle(read_conf("sante-alertes.conf", {"active": "true"}).get("active") == "true")
        t.toggled.connect(lambda on: write_conf("sante-alertes.conf", {"active": str(on).lower()}))
        alertes.add(SettingRow("Me prévenir", "Une notification si un disque montre des signes de panne, s'il est "
                               "presque plein, si le processeur chauffe trop ou si la batterie est très usée "
                               "(vérifié chaque heure, une fois par jour au plus).", t))
        pg.body.addWidget(alertes)
        self._sante_lancer(S)
        return finish(pg)

    def _sante_lancer(self, S):
        self.sante_titre.setText("Vérification en cours…")
        nombre = U.load_state().count

        class Fil(QThread):
            fini = pyqtSignal(list)

            def run(self):
                self.fini.emit(S.verifications(nombre))
        self._sante_fil = Fil()
        self._sante_fil.fini.connect(self._sante_afficher)
        self._sante_fil.start()

    def _sante_afficher(self, liste):
        while self.sante_zone.count():
            w = self.sante_zone.takeAt(0).widget()
            if w:
                w.deleteLater()
        a_voir = [v for v in liste if v["etat"] == "attention"]
        self.sante_titre.setText("Tout va bien." if not a_voir else
                                 f"{len(a_voir)} point{'s' if len(a_voir) > 1 else ''} à regarder.")
        self.sante_titre.setProperty("role", None)
        self.sante_titre.setStyleSheet("font-size: 13pt; font-weight: 600;")
        card = Card()
        for v in sorted(liste, key=lambda v: v["etat"] != "attention"):
            droite = marque_etat(v["etat"] != "attention")
            r = SettingRow(v["titre"], v["detail"], droite, chevron=bool(v["action"]))
            if v["action"]:
                r.clicked.connect(lambda k=v["action"]: self.select(k))
            card.add(r)
        self.sante_zone.addWidget(card)

    # Recopie d'écran AirPlay ------------------------------------------------------------
    def page_airplay(self):
        from PyQt6.QtWidgets import QLineEdit
        pg = page("Recopie d'écran (AirPlay)", "Affichez l'écran d'un iPhone, d'un iPad ou d'un Mac sur cet ordinateur, "
                                               "sans câble ni application à installer. Pratique pour montrer des "
                                               "photos, ou pour mettre son téléphone dans OBS pendant un live.")
        conf_f = os.path.join(CONFIG_DIR, "airplay.conf")
        conf = {}
        try:
            with open(conf_f) as f:
                conf = dict(l.rstrip("\n").split("=", 1) for l in f if "=" in l)
        except OSError:
            pass
        installe = DEMO or shutil.which("uxplay") is not None
        self.ap_msg = label("", "sub", wrap=True)
        card = Card()
        if not installe:
            card.add(SettingRow("Récepteur AirPlay absent", "Installez-le : sudo apt install uxplay", marque_etat(None),
                                real_icon("", 26, key="airplay")))
            pg.body.addWidget(card)
            return finish(pg)
        actif = DEMO or subprocess.run(["systemctl", "--user", "is-enabled", "nounoursos-airplay.service"],
                                       capture_output=True, text=True).stdout.strip() == "enabled"
        nom = QLineEdit(conf.get("nom") or f"NounoursOS de {socket.gethostname()}")
        nom.setFixedWidth(260)
        plein = Toggle(conf.get("plein_ecran") == "true")
        code = Toggle(conf.get("code", "true") == "true")

        def enregistrer():
            if DEMO:
                return
            os.makedirs(CONFIG_DIR, exist_ok=True)
            with open(conf_f, "w") as f:
                f.write(f"nom={nom.text().strip()}\nplein_ecran={'true' if plein.isChecked() else 'false'}\n"
                        f"code={'true' if code.isChecked() else 'false'}\n")
            if tog.isChecked():
                spawn(["systemctl", "--user", "restart", "nounoursos-airplay.service"])

        def basculer(oui):
            enregistrer()
            if DEMO:
                return self.ap_msg.setText("Recopie d'écran " + ("activée." if oui else "désactivée."))
            spawn(["systemctl", "--user", "enable" if oui else "disable", "--now", "nounoursos-airplay.service"])
            # Pare-feu : ouvrir (ou refermer) les ports AirPlay au réseau local seulement
            r = subprocess.run(["pkexec", HELPER, "parefeu", "service", "airplay", "on" if oui else "off"],
                               capture_output=True, text=True)
            ok = r.returncode == 0
            self.ap_msg.setText(("Prêt : sur l'iPhone, ouvrez le Centre de contrôle › Recopie de l'écran › "
                                 f"« {nom.text().strip()} »." if oui else "Recopie d'écran désactivée.")
                                + ("" if ok or not oui else " (Le pare-feu n'a pas été ouvert : l'appareil "
                                                            "risque de ne pas voir l'ordinateur.)"))
        tog = Toggle(actif)
        tog.toggled.connect(basculer)
        card.add(SettingRow("Recevoir la recopie d'écran", "L'ordinateur apparaît dans « Recopie de l'écran » des "
                            "appareils Apple du même réseau Wi-Fi.", tog, real_icon("", 26, key="airplay")))
        card.add(SettingRow("Nom affiché sur l'iPhone", None, nom))
        card.add(SettingRow("Code de sécurité", "La première fois, l'appareil doit saisir un code à 4 chiffres affiché "
                            "ici (conseillé dans un lieu public).", code))
        card.add(SettingRow("Plein écran", "Sinon, une fenêtre « UxPlay » : à choisir comme source « Capture de "
                            "fenêtre » dans OBS.", plein))
        nom.editingFinished.connect(enregistrer)
        plein.toggled.connect(lambda _: enregistrer())
        code.toggled.connect(lambda _: enregistrer())
        pg.body.addWidget(card)
        pg.body.addWidget(self.ap_msg)
        return finish(pg)

    # Recherche dans les fichiers -------------------------------------------------------
    def page_recherchefichiers(self):
        from . import indexfichiers as X
        pg = page("Recherche dans les fichiers", "Alt+Espace trouve aussi un mot à l'intérieur de vos documents, PDF, "
                                                 "fichiers Office et même de vos photos de documents et captures "
                                                 "(le texte des images est lu sur l'ordinateur, sans Internet).")
        drapeau = os.path.join(CONFIG_DIR, "index-fichiers.desactive")
        self.rf_msg = label("", "sub", wrap=True)
        card = Card()
        tog = Toggle(DEMO or not os.path.exists(drapeau))

        def basculer(oui):
            if DEMO:
                return
            if oui:
                try:
                    os.remove(drapeau)
                except OSError:
                    pass
                spawn(["systemctl", "--user", "enable", "--now", "nounoursos-index.timer"])
                spawn(["systemctl", "--user", "start", "nounoursos-index.service"])
                self.rf_msg.setText("La lecture de vos fichiers commence ; elle se fait en arrière-plan.")
            else:
                os.makedirs(CONFIG_DIR, exist_ok=True)
                open(drapeau, "w").close()
                spawn(["systemctl", "--user", "disable", "--now", "nounoursos-index.timer"])
                X.effacer()
                self.rf_msg.setText("Recherche dans les fichiers désactivée ; l'index a été effacé.")
        tog.toggled.connect(basculer)
        card.add(SettingRow("Chercher dans le contenu des fichiers", None, tog, real_icon("", 26, key="recherchefichiers")))
        st = X.statistiques() if not DEMO else {"total": 1843, "images": 212, "taille": 18_400_000}
        card.add(SettingRow("Fichiers lus", f"{st['total']} fichiers, dont {st['images']} images "
                            f"· index de {st['taille'] / 1e6:.1f} Mo, rangé sur cet ordinateur", None))
        maison = os.path.expanduser("~")
        suivis = [d.replace(maison, "~", 1) for d in X.dossiers_suivis()] if not DEMO else \
            ["~/Documents", "~/Bureau", "~/Téléchargements", "~/Images"]
        card.add(SettingRow("Dossiers lus", ", ".join(suivis) or "aucun", None))
        pg.body.addWidget(card)
        boutons = QHBoxLayout()
        maj = button("Mettre à jour maintenant", "primary", lambda: (
            spawn(["systemctl", "--user", "start", "--no-block", "nounoursos-index.service"]),
            self.rf_msg.setText("Mise à jour de l'index lancée.")))
        boutons.addWidget(maj)
        boutons.addWidget(button("Effacer l'index", None, lambda: (X.effacer() if not DEMO else None,
                                                                   self.rf_msg.setText("Index effacé."))))
        boutons.addStretch(1)
        pg.body.addLayout(boutons)
        pg.body.addWidget(self.rf_msg)
        return finish(pg)

    # Santé de la batterie ---------------------------------------------------------------
    def page_batterie(self):
        from PyQt6.QtWidgets import QRadioButton
        pg = page("Santé de la batterie", "Une batterie gardée entre 20 et 80 % s'use beaucoup moins vite. Si "
                                          "l'ordinateur reste souvent branché, limitez la charge.")
        try:
            etat = json.loads(subprocess.run(["/usr/libexec/nounoursos/nounoursos-batterie", "etat"],
                                             capture_output=True, text=True, timeout=5).stdout or "{}")
        except (OSError, ValueError, subprocess.TimeoutExpired):
            etat = {}
        if DEMO:
            etat = {"possible": True, "seuil": 80, "batteries": ["BAT0"]}
        card = Card()
        if not etat.get("possible"):
            card.add(SettingRow("Limite de charge indisponible", "Cet ordinateur (ou son micrologiciel) ne permet pas "
                                "de régler la charge depuis le système.", marque_etat(None),
                                real_icon("", 26, key="batterie")))
            pg.body.addWidget(card)
            return finish(pg)
        seuil = int(etat.get("seuil") or 100)
        self.bat_msg = label("", "sub", wrap=True)
        self.bat_choix = {}
        for valeur, titre, detail in ((80, "Protéger la batterie", "Charge jusqu'à 80 %. Idéal si l'ordinateur reste "
                                       "branché la plupart du temps."),
                                      (90, "Équilibré", "Charge jusqu'à 90 %."),
                                      (100, "Charge complète", "Jusqu'à 100 %, pour une journée loin d'une prise.")):
            b = QRadioButton()
            b.setChecked(seuil == valeur or (valeur == 100 and seuil not in (80, 90)))
            b.toggled.connect(lambda oui, v=valeur: oui and self._bat_regler(v))
            self.bat_choix[valeur] = b
            card.add(SettingRow(titre, detail, b))
        pg.body.addWidget(card)
        pg.body.addWidget(self.bat_msg)
        return finish(pg)

    def _bat_regler(self, v):
        if DEMO:
            return self.bat_msg.setText(f"Charge limitée à {v} %.")
        r = subprocess.run(["pkexec", HELPER, "batterie", str(v)], capture_output=True, text=True)
        if r.returncode == 0:
            self.bat_msg.setText(f"Charge limitée à {v} %." if v < 100 else "Charge complète rétablie.")
        elif r.returncode in (126, 127):
            self.bat_msg.setText("Modification annulée.")
        else:
            self.bat_msg.setText((r.stderr.strip().splitlines() or ["Échec"])[-1])

    # Session invité ---------------------------------------------------------------------
    def page_invite(self):
        pg = page("Session invité", "Prêtez l'ordinateur sans partager vos fichiers : l'invité se connecte sans mot de "
                                    "passe, n'a pas les droits d'administration, et tout ce qu'il a fait est effacé "
                                    "quand il se déconnecte.")
        actif = DEMO or os.path.exists("/etc/nounoursos/invite")
        self.inv_msg = label("", "sub", wrap=True)
        card = Card()
        tog = Toggle(actif)
        tog.toggled.connect(self._inv_basculer)
        self.inv_tog = tog
        card.add(SettingRow("Proposer une session invité", "Un compte « Invité » apparaît sur l'écran de connexion.",
                            tog, real_icon("", 26, key="invite")))
        pg.body.addWidget(card)
        pg.body.addWidget(label("L'invité peut naviguer sur Internet, utiliser les applications et brancher une clé "
                                "USB. Ses téléchargements disparaissent à la déconnexion : pensez à les copier sur "
                                "une clé avant.", "sub", wrap=True))
        pg.body.addWidget(self.inv_msg)
        return finish(pg)

    def _inv_basculer(self, oui):
        if DEMO:
            return self.inv_msg.setText("Session invité " + ("activée." if oui else "désactivée."))
        self.inv_msg.setText("Préparation…" if oui else "Suppression du compte invité…")
        r = subprocess.run(["pkexec", HELPER, "invite", "activer" if oui else "desactiver"], capture_output=True,
                           text=True)
        if r.returncode == 0:
            self.inv_msg.setText("Session invité " + ("activée : déconnectez-vous pour la voir." if oui
                                                       else "désactivée."))
        else:
            self.inv_tog.blockSignals(True)
            self.inv_tog.setChecked(not oui)
            self.inv_tog.blockSignals(False)
            self.inv_msg.setText("Modification annulée." if r.returncode in (126, 127)
                                 else (r.stderr.strip().splitlines() or ["Échec"])[-1])

    # Assistant Nounours ------------------------------------------------------------------
    def page_assistant(self):
        from . import intentions as I
        from PyQt6.QtWidgets import QComboBox, QProgressBar
        pg = page("Assistant Nounours", "Appuyez sur Meta+N et demandez en français : « mets le son à 30 % », "
                                        "« installe Discord », « minuteur de 10 minutes »… Tout se passe sur cet "
                                        "ordinateur.")
        self.as_msg = label("", "sub", wrap=True)
        r = I.reglages()
        card = Card()
        card.add(SettingRow("Ouvrir l'assistant", "Raccourci : Meta+N (touche Windows + N).",
                            button("Ouvrir", "", lambda: spawn(["nounoursos-assistant"])),
                            real_icon("", 26, key="assistant")))
        pg.body.addWidget(card)

        pg.body.addWidget(label("IA locale (facultative)", "section"))
        ia = Card()
        modeles = I.modeles_ia() if not DEMO else ["llama3.2:3b"]
        tog = Toggle(r.get("ia", True))
        tog.toggled.connect(lambda v: I.ecrire_reglages(dict(I.reglages(), ia=v)))
        ia.add(SettingRow("Répondre aux autres questions avec l'IA locale",
                          "Pour tout ce que l'assistant ne sait pas faire seul. Le modèle tourne sur cet ordinateur "
                          "(Ollama) : aucune phrase n'est envoyée sur Internet.", tog))
        if modeles:
            choix = QComboBox()
            for m in modeles:
                choix.addItem(m, m)
            choix.setCurrentIndex(max(0, choix.findData(r.get("modele") or modeles[0])))
            choix.currentIndexChanged.connect(lambda _: I.ecrire_reglages(dict(I.reglages(), modele=choix.currentData())))
            ia.add(SettingRow("Modèle utilisé", "IA locale installée et en marche.", choix))
        else:
            self.as_modele = QComboBox()
            for m, lib in I.MODELES:
                self.as_modele.addItem(lib, m)
            ia.add(SettingRow("Modèle à installer", "Ollama et le modèle choisi seront téléchargés (2 à 4 Go). "
                              "Mot de passe administrateur demandé.", self.as_modele))
            self.as_btn = button("Installer l'IA locale", "primary", self._as_installer)
            ia.add(SettingRow("Installer", None, self.as_btn))
        pg.body.addWidget(ia)
        self.as_prog = QProgressBar()
        self.as_prog.setRange(0, 0)
        self.as_prog.hide()
        pg.body.addWidget(self.as_prog)
        pg.body.addWidget(self.as_msg)
        return finish(pg)

    def _as_installer(self):
        modele = self.as_modele.currentData()
        self.as_btn.setEnabled(False)
        self.as_prog.show()
        self.as_msg.setText("Installation de l'IA locale… le téléchargement peut prendre un moment.")
        p = QProcess(self)
        p.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)

        def fin(code, _s):
            self.as_prog.hide()
            self.as_btn.setEnabled(True)
            if code == 0:
                from . import intentions as I
                I.ecrire_reglages(dict(I.reglages(), ia=True, modele=modele))
                self.as_msg.setText("L'IA locale est prête : posez-lui vos questions avec Meta+N.")
                self.open_page("assistant")
            elif code in (126, 127):
                self.as_msg.setText("Installation annulée.")
            else:
                sortie = bytes(p.readAll()).decode(errors="replace").strip().splitlines()
                self.as_msg.setText("L'installation a échoué : " + (sortie[-1] if sortie else f"code {code}"))
        p.finished.connect(fin)
        self._as_proc = p
        p.start("pkexec", [HELPER, "assistant-ia", modele])

    # Sauvegarde (restic) ---------------------------------------------------------------
    def page_sauvegarde(self):
        from . import sauvegarde as SV
        from PyQt6.QtWidgets import QLineEdit, QComboBox, QCheckBox, QProgressBar
        pg = page("Sauvegarde", "Une copie chiffrée de vos dossiers, ailleurs que sur cet ordinateur : disque externe, "
                                "serveur SSH ou NounoursOS Server. Elle part chaque jour, toute seule.")
        self.sv_msg = label("", "sub", wrap=True)
        if not SV.disponible() and not DEMO:
            card = Card()
            card.add(SettingRow("Sauvegarde indisponible", "Le paquet restic est absent (sudo apt install restic).",
                                None, real_icon("", 26, key="sauvegarde")))
            pg.body.addWidget(card)
            return finish(pg)
        conf = SV.lire()
        self.sv_conf = conf

        pg.body.addWidget(label("Destination", "section"))
        dest = Card()
        self.sv_type = QComboBox()
        for k, lib in SV.DESTINATIONS.items():
            self.sv_type.addItem(lib, k)
        self.sv_type.setCurrentIndex(max(0, self.sv_type.findData(conf["destination"] or "dossier")))
        dest.add(SettingRow("Où envoyer les sauvegardes", None, self.sv_type, real_icon("", 26, key="sauvegarde")))
        self.sv_chemin = QLineEdit(conf.get("chemin", ""))
        self.sv_chemin.setMinimumWidth(300)
        self.sv_choisir = button("Choisir…", "", self._sv_choisir_dossier)
        ligne = QWidget()
        hl = QHBoxLayout(ligne)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.addWidget(self.sv_chemin)
        hl.addWidget(self.sv_choisir)
        self.sv_ligne_chemin = SettingRow("Dossier", None, ligne)
        dest.add(self.sv_ligne_chemin)
        self.sv_compte = QLineEdit(conf.get("utilisateur", ""))
        self.sv_compte.setFixedWidth(220)
        self.sv_ligne_compte = SettingRow("Compte de sauvegarde", "Créé dans Cockpit › NounoursOS › Sauvegardes.",
                                          self.sv_compte)
        # Lignes propres à NounoursOS Server : un bloc à part (avec ses filets) qu'on masque d'un coup
        self.sv_bloc_serveur = QWidget()
        bs = QVBoxLayout(self.sv_bloc_serveur)
        bs.setContentsMargins(0, 0, 0, 0)
        bs.setSpacing(0)
        for ligne_s in (self.sv_ligne_compte,):
            filet = QFrame()
            filet.setFixedHeight(1)
            filet.setStyleSheet(f"background: {colors()['border']}; margin: 0 14px;")
            bs.addWidget(filet)
            bs.addWidget(ligne_s)
        self.sv_mdp = QLineEdit()
        self.sv_mdp.setEchoMode(QLineEdit.EchoMode.Password)
        self.sv_mdp.setFixedWidth(220)
        self.sv_mdp.setPlaceholderText("inchangé" if os.path.exists(SV.CLE_SERVEUR) else "mot de passe du compte")
        self.sv_ligne_mdp = SettingRow("Mot de passe du compte", None, self.sv_mdp)
        filet = QFrame()
        filet.setFixedHeight(1)
        filet.setStyleSheet(f"background: {colors()['border']}; margin: 0 14px;")
        bs.addWidget(filet)
        bs.addWidget(self.sv_ligne_mdp)
        dest.lay.addWidget(self.sv_bloc_serveur)
        pg.body.addWidget(dest)
        self.sv_type.currentIndexChanged.connect(self._sv_type_change)
        self._sv_type_change()

        pg.body.addWidget(label("Dossiers sauvegardés", "section"))
        dos = Card()
        maison = os.path.expanduser("~")
        candidats = [d for d in sorted(os.listdir(maison)) if not d.startswith(".")
                     and os.path.isdir(os.path.join(maison, d))] if not DEMO else ["Bureau", "Documents", "Images",
                                                                                  "Musique", "Téléchargements", "Vidéos"]
        self.sv_cases = []
        grille = QWidget()
        gl = QGridLayout(grille)
        gl.setContentsMargins(16, 10, 16, 10)
        for i, d in enumerate(candidats[:24]):
            c = QCheckBox(d)
            c.setChecked(d in (SV.DOSSIERS_DEFAUT if DEMO else conf["dossiers"]))
            self.sv_cases.append(c)
            gl.addWidget(c, i // 3, i % 3)
        dos.add(grille)
        pg.body.addWidget(dos)

        pg.body.addWidget(label("Chiffrement", "section"))
        chi = Card()
        self.sv_cle = QLineEdit("•" * 35)
        self.sv_cle.setReadOnly(True)
        self.sv_cle.setFixedWidth(300)
        voir = button("Afficher", "", lambda: (self.sv_cle.setText(SV.cle() if not DEMO else
                                                                   "abcde-fghij-kmnpq-rstuv-wxyz2-34567")))
        lc = QWidget()
        h2 = QHBoxLayout(lc)
        h2.setContentsMargins(0, 0, 0, 0)
        h2.addWidget(self.sv_cle)
        h2.addWidget(voir)
        chi.add(SettingRow("Clé de chiffrement", "Notez-la sur papier : sans elle, impossible de restaurer sur un "
                           "autre ordinateur (si celui-ci est perdu ou réinstallé).", lc,
                           real_icon("", 26, key="coffre")))
        pg.body.addWidget(chi)

        pg.body.addWidget(label("Automatique", "section"))
        auto = Card()
        self.sv_auto = Toggle(conf.get("auto", False))
        auto.add(SettingRow("Sauvegarder chaque jour", "Vers midi, ou au démarrage si l'ordinateur était éteint. Un "
                            "disque externe débranché est simplement attendu.", self.sv_auto))
        if conf.get("derniere"):
            quand = time.strftime("%d/%m/%Y à %H:%M", time.localtime(conf["derniere"]))
            ok = str(conf.get("resultat", "")).startswith("ok")
            auto.add(SettingRow("Dernière sauvegarde", f"{quand} — " + ("réussie" if ok else conf.get("resultat", "")),
                                None))
        pg.body.addWidget(auto)
        self.sv_auto.toggled.connect(lambda v: self._sv_enregistrer())

        boutons = QHBoxLayout()
        self.sv_btn = button("Sauvegarder maintenant", "primary", self._sv_maintenant)
        boutons.addWidget(self.sv_btn)
        boutons.addWidget(button("Enregistrer", "", lambda: (self._sv_enregistrer() and
                                                             self.sv_msg.setText("Réglages enregistrés."))))
        boutons.addWidget(button("Voir les sauvegardes", "", self._sv_liste))
        boutons.addStretch(1)
        pg.body.addLayout(boutons)
        self.sv_prog = QProgressBar()
        self.sv_prog.setRange(0, 0)
        self.sv_prog.hide()
        pg.body.addWidget(self.sv_prog)
        pg.body.addWidget(self.sv_msg)
        self.sv_liste_card = Card()
        self.sv_liste_card.hide()
        pg.body.addWidget(self.sv_liste_card)
        return finish(pg)

    def _sv_type_change(self):
        t = self.sv_type.currentData()
        self.sv_bloc_serveur.setVisible(t == "serveur")
        self.sv_choisir.setVisible(t == "dossier")
        titre = {"dossier": "Dossier (sur le disque externe)", "sftp": "Adresse SSH",
                 "serveur": "Adresse du serveur"}[t]
        aide = {"dossier": "/media/moi/MonDisque", "sftp": "moi@serveur.fr:/sauvegardes  (connexion par clé SSH)",
                "serveur": "192.168.1.20  (adresse de NounoursOS Server)"}[t]
        self.sv_ligne_chemin.findChild(QLabel).setText(titre)
        self.sv_chemin.setPlaceholderText(aide)

    def _sv_choisir_dossier(self):
        from PyQt6.QtWidgets import QFileDialog
        d = QFileDialog.getExistingDirectory(self, "Dossier de sauvegarde", "/media")
        if d:
            self.sv_chemin.setText(d)

    def _sv_enregistrer(self):
        from . import sauvegarde as SV
        conf = SV.lire()
        conf.update(destination=self.sv_type.currentData(), chemin=self.sv_chemin.text().strip(),
                    utilisateur=self.sv_compte.text().strip(), auto=self.sv_auto.isChecked(),
                    dossiers=[c.text() for c in self.sv_cases if c.isChecked()])
        if not conf["chemin"]:
            self.sv_msg.setText("Indiquez d'abord la destination.")
            return False
        if DEMO:
            return True
        SV.ecrire(conf)
        if self.sv_mdp.text():
            SV._ecrire_secret(SV.CLE_SERVEUR, self.sv_mdp.text())
            self.sv_mdp.clear()
            self.sv_mdp.setPlaceholderText("inchangé")
        spawn(["systemctl", "--user", "enable", "--now", "nounoursos-sauvegarde.timer"])
        return True

    def _sv_maintenant(self):
        from . import sauvegarde as SV
        if not self._sv_enregistrer():
            return

        class Fil(QThread):
            fini = pyqtSignal(bool, str)

            def run(self):
                if DEMO:
                    time.sleep(1)
                    return self.fini.emit(True, "ok")
                try:
                    self.fini.emit(True, SV.sauvegarder())
                except SV.ErreurSauvegarde as e:
                    self.fini.emit(False, str(e))
        self.sv_btn.setEnabled(False)
        self.sv_prog.show()
        self.sv_msg.setText("Sauvegarde en cours… la première peut être longue, vous pouvez continuer à travailler.")
        self._sv_fil = Fil()
        self._sv_fil.fini.connect(lambda ok, msg: (self.sv_prog.hide(), self.sv_btn.setEnabled(True),
                                                   self.sv_msg.setText("Sauvegarde terminée." if ok else
                                                                       "La sauvegarde a échoué : " + msg)))
        self._sv_fil.start()

    def _sv_liste(self):
        from . import sauvegarde as SV

        class Fil(QThread):
            fini = pyqtSignal(object)

            def run(self):
                if DEMO:
                    return self.fini.emit([{"id": "52488a05", "date": "2026-11-30 12:41", "machine": "nounours"},
                                           {"id": "0df35a28", "date": "2026-11-29 12:37", "machine": "nounours"}])
                try:
                    self.fini.emit(SV.instantanes())
                except SV.ErreurSauvegarde as e:
                    self.fini.emit(str(e))
        self.sv_msg.setText("Lecture des sauvegardes…")
        self._sv_lf = Fil()
        self._sv_lf.fini.connect(self._sv_afficher_liste)
        self._sv_lf.start()

    def _sv_afficher_liste(self, res):
        if isinstance(res, str):
            self.sv_msg.setText(res)
            return
        self.sv_msg.setText(f"{len(res)} sauvegarde(s)." if res else "Aucune sauvegarde pour l'instant.")
        ancienne = self.sv_liste_card
        card = Card()
        ancienne.parentWidget().layout().replaceWidget(ancienne, card)
        ancienne.deleteLater()
        self.sv_liste_card = card
        for s in res[:30]:
            jour = time.strftime("%d/%m/%Y à %H:%M", time.strptime(s["date"], "%Y-%m-%d %H:%M"))
            card.add(SettingRow(f"Sauvegarde du {jour}", f"{s['machine']} · {s['id']}",
                                button("Restaurer", "", lambda _=False, i=s["id"]: self._sv_restaurer(i))))
        card.setVisible(bool(res))

    def _sv_restaurer(self, ident):
        from . import sauvegarde as SV

        class Fil(QThread):
            fini = pyqtSignal(bool, str)

            def run(self):
                try:
                    self.fini.emit(True, SV.restaurer(ident) if not DEMO else "/tmp")
                except SV.ErreurSauvegarde as e:
                    self.fini.emit(False, str(e))
        self.sv_msg.setText("Restauration en cours… (les fichiers actuels ne sont pas touchés)")
        self._sv_rf = Fil()
        self._sv_rf.fini.connect(lambda ok, r: (self.sv_msg.setText(
            f"Fichiers restaurés dans « {os.path.basename(r)} »." if ok else "Échec : " + r), ok and spawn(["xdg-open", r])))
        self._sv_rf.start()

    # Empreinte et visage ------------------------------------------------------------
    DOIGTS = [("right-index-finger", "Index droit"), ("right-middle-finger", "Majeur droit"),
              ("right-thumb", "Pouce droit"), ("left-index-finger", "Index gauche"),
              ("left-middle-finger", "Majeur gauche"), ("left-thumb", "Pouce gauche")]

    def page_empreinte(self):
        from PyQt6.QtWidgets import QComboBox
        pg = page("Empreinte et visage",
                  "Déverrouillez l'ordinateur et validez les demandes de mot de passe d'un simple doigt.")
        login, _ = user_info()
        info = "Lecteur détecté\n- #1 : Index droit" if DEMO else run(["fprintd-list", login], timeout=8)
        lecteur = bool(info) and "No devices" not in info and "Impossible" not in info
        enregistres = [nom for code, nom in self.DOIGTS if code in info]

        card = Card()
        etat = ("Aucun lecteur d'empreinte détecté sur cet ordinateur." if not lecteur else
                ("Empreintes enregistrées : " + ", ".join(enregistres)) if enregistres else
                "Lecteur prêt, aucune empreinte enregistrée.")
        card.add(SettingRow("Empreinte digitale", etat, None, real_icon("", 30, key="empreinte")))
        pg.body.addWidget(card)

        if lecteur:
            pg.body.addWidget(label("AJOUTER UNE EMPREINTE", "section"))
            enr = Card(margins=(16, 14, 16, 14))
            box = QWidget()
            v = QVBoxLayout(box)
            v.setContentsMargins(0, 0, 0, 0)
            row = QHBoxLayout()
            choix = QComboBox()
            for code, nom in self.DOIGTS:
                choix.addItem(nom, code)
            row.addWidget(choix)
            go = button("Enregistrer", "primary", None)
            row.addWidget(go)
            row.addStretch()
            v.addLayout(row)
            self.emp_msg = label("Posez puis levez le doigt plusieurs fois sur le lecteur quand c'est demandé.",
                                 "sub", wrap=True)
            v.addWidget(self.emp_msg)
            from PyQt6.QtWidgets import QProgressBar
            self.emp_prog = QProgressBar()
            self.emp_prog.setRange(0, 100)
            self.emp_prog.hide()
            v.addWidget(self.emp_prog)
            enr.add(box)
            pg.body.addWidget(enr)
            go.clicked.connect(lambda: self._enroler(choix.currentData(), go))
            if enregistres:
                pg.body.addWidget(button("Supprimer toutes mes empreintes", None,
                                         lambda: (spawn(["fprintd-delete", login]),
                                                  self.emp_msg.setText("Empreintes supprimées."))),
                                  0, Qt.AlignmentFlag.AlignLeft)

        pg.body.addWidget(label("UTILISER L'EMPREINTE POUR", "section"))
        usage = Card()
        pam_on = DEMO or "pam_fprintd" in open("/etc/pam.d/common-auth").read() \
            if os.path.exists("/etc/pam.d/common-auth") else False
        t = Toggle(pam_on)

        def set_pam(on):
            if not root_helper("empreinte-pam", "on" if on else "off"):
                t.blockSignals(True)
                t.setChecked(not on)
                t.blockSignals(False)
        t.toggled.connect(set_pam)
        usage.add(SettingRow("Ouverture de session et demandes de mot de passe",
                             "Connexion, sudo, installations… Le mot de passe reste toujours possible.", t))
        lock = SettingRow("Écran de verrouillage", "Réglé dans « Écran de verrouillage ».", None, chevron=True)
        lock.clicked.connect(lambda: self.select("verrouillage"))
        usage.add(lock)
        pg.body.addWidget(usage)

        pg.body.addWidget(label("RECONNAISSANCE DU VISAGE", "section"))
        face = Card()
        ft = Toggle(False)
        ft.setEnabled(False)
        face.add(SettingRow("Déverrouiller avec le visage",
                            "Nécessite une webcam infrarouge (type Windows Hello). Arrive dans une "
                            "prochaine version de NounoursOS.", ft))
        pg.body.addWidget(face)
        return finish(pg)

    def _enroler(self, doigt, bouton):
        login, _ = user_info()
        from PyQt6.QtCore import QProcess
        self.emp_prog.setValue(0)
        self.emp_prog.show()
        bouton.setEnabled(False)
        self.emp_msg.setText("Posez le doigt sur le lecteur…")
        proc = QProcess(self)
        self._emp_proc = proc
        etapes = {"n": 0}
        messages = {
            "enroll-stage-passed": "Bien ! Levez le doigt puis reposez-le.",
            "enroll-retry-scan": "Encore une fois, s'il vous plaît.",
            "enroll-swipe-too-short": "Glissez le doigt plus lentement.",
            "enroll-finger-not-centered": "Centrez le doigt sur le lecteur.",
            "enroll-remove-and-retry": "Levez le doigt et réessayez.",
            "enroll-duplicate": "Cette empreinte est déjà enregistrée.",
            "enroll-completed": "Empreinte enregistrée.",
            "enroll-failed": "L'enregistrement a échoué. Réessayez.",
        }

        def lire():
            for line in bytes(proc.readAllStandardOutput()).decode(errors="ignore").splitlines():
                for code, msg in messages.items():
                    if code in line:
                        self.emp_msg.setText(msg)
                        if code == "enroll-stage-passed":
                            etapes["n"] += 1
                            self.emp_prog.setValue(min(95, etapes["n"] * 12))
                        if code == "enroll-completed":
                            self.emp_prog.setValue(100)

        def fini(code, _st):
            bouton.setEnabled(True)
            if code != 0 and self.emp_prog.value() < 100:
                self.emp_msg.setText(messages["enroll-failed"])
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        proc.readyReadStandardOutput.connect(lire)
        proc.finished.connect(fini)
        proc.start("fprintd-enroll", ["-f", doigt, login])

    # Écran de veille --------------------------------------------------------------
    def page_veille(self):
        from PyQt6.QtWidgets import QFileDialog, QComboBox
        pg = page("Écran de veille",
                  "Après quelques minutes sans activité : vos photos ou les fonds NounoursOS en fondu lent, "
                  "ou simplement l'heure. Il ne se lance pas pendant une vidéo ou un jeu.")
        conf = read_conf("veille.conf", {"active": "true", "delai": "5", "style": "photos", "source": "fonds",
                                         "dossier": "", "heure": "true"})
        card = Card()
        actif = Toggle(conf.get("active") == "true")
        card.add(SettingRow("Activer l'écran de veille", None, actif, real_icon("", 30, key="veille")))
        delai = QSlider(Qt.Orientation.Horizontal)
        delai.setRange(1, 60)
        delai.setValue(int(conf.get("delai", "5") or 5))
        delai.setFixedWidth(220)
        val = label(f"{delai.value()} min", "sub")
        box = QWidget()
        bl = QHBoxLayout(box)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.addWidget(delai)
        bl.addWidget(val)
        card.add(SettingRow("Démarrer après", None, box))
        pg.body.addWidget(card)

        apparence = Card()
        styles = [("photos", "Photos"), ("horloge", "Horloge"), ("noir", "Écran noir")]
        style = QComboBox()
        for cle, nom in styles:
            style.addItem(nom, cle)
        style.setCurrentIndex(max(0, [c for c, _ in styles].index(conf.get("style"))
                                  if conf.get("style") in [c for c, _ in styles] else 0))
        style.setFixedWidth(220)
        apparence.add(SettingRow("Style", "Photos : fondu lent avec un léger zoom. Horloge : l'heure en grand, "
                                          "qui se déplace doucement pour ne pas marquer l'écran.", style))
        sources = [("fonds", "Fonds d'écran NounoursOS"), ("images", "Mes photos (dossier Images)"),
                   ("dossier", "Un autre dossier…")]
        source = QComboBox()
        for cle, nom in sources:
            source.addItem(nom, cle)
        source.setCurrentIndex([c for c, _ in sources].index(conf.get("source"))
                               if conf.get("source") in [c for c, _ in sources] else 0)
        source.setFixedWidth(220)
        self.veille_dossier = conf.get("dossier", "")
        ligne_source = SettingRow("Images", " ", source)
        apparence.add(ligne_source)
        heure = Toggle(conf.get("heure", "true") == "true")
        ligne_heure = SettingRow("Afficher l'heure", None, heure)
        apparence.add(ligne_heure)
        pg.body.addWidget(apparence)

        def maj_visibilite():
            photos = style.currentData() == "photos"
            ligne_source.setVisible(photos)
            ligne_heure.setVisible(photos)
            d = self.veille_dossier
            ligne_source.sub.setText(d if source.currentData() == "dossier" and d else
                                     "Vos photos ne s'affichent que si vous le choisissez."
                                     if source.currentData() == "fonds" else "")
            ligne_source.sub.setVisible(bool(ligne_source.sub.text()))

        def enregistrer():
            write_conf("veille.conf", {"active": "true" if actif.isChecked() else "false",
                                       "delai": delai.value(), "style": style.currentData(),
                                       "source": source.currentData(), "dossier": self.veille_dossier,
                                       "heure": "true" if heure.isChecked() else "false"})
            maj_visibilite()

        def relancer():
            enregistrer()
            # Relance du service d'inactivité avec les nouveaux réglages
            spawn(["sh", "-c", "pkill -u \"$(id -u)\" -f 'swayidle -w timeout [0-9]+ nounoursos-veille'; "
                               "nounoursos-veille-service"])

        def choisir_source(_i):
            if source.currentData() == "dossier":
                d = QFileDialog.getExistingDirectory(self, "Dossier de photos",
                                                     self.veille_dossier or os.path.expanduser("~"))
                if d:
                    self.veille_dossier = d
                elif not self.veille_dossier:
                    source.setCurrentIndex(0)
            enregistrer()
        actif.toggled.connect(lambda _: relancer())
        delai.valueChanged.connect(lambda v: val.setText(f"{v} min"))
        delai.sliderReleased.connect(relancer)
        style.currentIndexChanged.connect(lambda _: enregistrer())
        source.currentIndexChanged.connect(choisir_source)
        heure.toggled.connect(lambda _: enregistrer())
        maj_visibilite()

        row = QHBoxLayout()
        row.addWidget(button("Aperçu", "primary", lambda: spawn(["nounoursos-veille"])))
        row.addWidget(label("Bougez la souris ou appuyez sur une touche pour quitter.", "sub"))
        row.addStretch()
        rw = QWidget()
        rw.setLayout(row)
        pg.body.addWidget(rw)
        pg.body.addWidget(label("Le verrouillage de la session (mot de passe) se règle dans "
                                "« Écran de verrouillage ».", "sub", wrap=True))
        return finish(pg)

    # Applications Windows (WinBoat) ---------------------------------------------------
    def page_windows(self):
        pg = page("Applications Windows",
                  "Plusieurs façons de lancer vos logiciels Windows : directement avec la couche NT (Wine), "
                  "dans LiberNT, un système NT libre, ou dans un vrai Windows avec WinBoat.")
        self._section_nt(pg)
        self._section_libernt(pg)
        pg.body.addWidget(label("WINBOAT : UN VRAI WINDOWS", "section"))
        pg.body.addWidget(label("WinBoat fait tourner Windows en arrière-plan et affiche ses logiciels "
                                "dans des fenêtres NounoursOS, comme des applications normales.", "sub", wrap=True))
        checks = self._winboat_checks()
        card = Card()
        for title, ok, detail in checks:
            card.add(SettingRow(title, detail, marque_etat(bool(ok))))
        pg.body.addWidget(card)

        row = QHBoxLayout()
        in_group = next((ok for t, ok, _ in checks if t == "Accès à Docker"), True)
        if not in_group:
            fix = button("Autoriser WinBoat…", None, None)

            def do_fix():
                if root_helper("groupe-docker"):
                    fix.setEnabled(False)
                    fix.setText("Fait : déconnectez-vous puis reconnectez-vous")
            fix.clicked.connect(do_fix)
            row.addWidget(fix)
        launch = button("Ouvrir WinBoat", "primary", lambda: spawn([self._winboat_bin()]))
        launch.setEnabled(bool(self._winboat_bin()))
        row.addWidget(launch)
        row.addStretch()
        w = QWidget()
        w.setLayout(row)
        pg.body.addWidget(w)
        pg.body.addWidget(label("Au premier lancement, WinBoat télécharge et installe Windows "
                                "(environ 30 minutes). Prévoyez au moins 32 Go libres.",
                                "sub", wrap=True))
        return finish(pg)

    def _wine(self):
        if DEMO:
            return "wine"
        for c in ("/opt/wine-stable/bin/wine", "/opt/wine-staging/bin/wine", "wine"):
            if shutil.which(c):
                return c
        return ""

    def _section_nt(self, pg):
        wine = self._wine()
        noyau = "7.3.4" if DEMO else os.uname().release.split("-")[0]
        ntsync = DEMO or os.path.exists("/dev/ntsync")
        version = "wine-11.0" if DEMO else (run([wine, "--version"], timeout=10).strip() if wine else "")
        pg.body.addWidget(label("COUCHE NT (WINE)", "section"))
        card = Card()

        card.add(SettingRow("Programmes Windows",
                            ("Les .exe et .msi s'ouvrent d'un double-clic (" + version + ")") if wine else
                            "Non installé : inclus dans l'édition NounoursOS NT.",
                            marque_etat(bool(wine)), real_icon("", 30, key="windows")))
        card.add(SettingRow("Synchronisation NT (ntsync)",
                            ("Active : les jeux et logiciels Windows tournent plus vite (noyau %s)" % noyau)
                            if ntsync else "Indisponible avec le noyau %s (6.14 ou plus récent requis)" % noyau,
                            marque_etat(True if ntsync else None)))
        pg.body.addWidget(card)
        if not wine:
            return
        row = QHBoxLayout()
        row.addWidget(button("Ouvrir un programme Windows…", "primary", self._ouvrir_exe))
        row.addWidget(button("Lecteur C:", None, lambda: spawn(
            ["xdg-open", os.path.join(os.environ.get("WINEPREFIX", os.path.expanduser("~/.wine")), "drive_c")])))
        row.addWidget(button("Réglages Wine", None, lambda: spawn([wine.replace("/wine", "/winecfg")
                                                                  if wine.startswith("/") else "winecfg"])))
        row.addStretch()
        w = QWidget()
        w.setLayout(row)
        pg.body.addWidget(w)

    # LiberNT : système NT libre (image officielle, dans une fenêtre) -------------------
    def _section_libernt(self, pg):
        outil = shutil.which("nounoursos-libernt")
        if not (outil or DEMO):
            return
        from PyQt6.QtWidgets import QProgressBar
        info = {"pret": True, "version": "nt10.0-043", "taille": 2_900_000_000, "qemu": True, "kvm": True} \
            if DEMO else {}
        if not DEMO:
            try:
                info = json.loads(run([outil, "etat"], timeout=10) or "{}")
            except ValueError:
                info = {}
        pg.body.addWidget(label("LIBERNT : UN SYSTÈME NT LIBRE", "section"))
        pg.body.addWidget(label("LiberNT est un système d'exploitation libre compatible avec Windows, développé "
                                "par un projet indépendant à partir de ReactOS. Il s'ouvre ici dans une fenêtre, "
                                "sans licence Windows. Encore en développement : idéal pour essayer, pas pour "
                                "vos logiciels importants. S'il s'arrête sur un écran bleu au démarrage, il "
                                "redémarre tout seul : le deuxième essai passe souvent.", "sub", wrap=True))
        card = Card()
        if info.get("pret"):
            detail = f"Version {info.get('version') or 'inconnue'} · {info.get('taille', 0) / 2 ** 30:.1f} Go"
            if not info.get("kvm"):
                detail += " · sans accélération (lent)"
            etat = "Prêt à démarrer"
        else:
            detail = "Environ 1 Go à télécharger depuis les versions publiées par le projet LiberNT."
            etat = "Pas encore téléchargé"
        self.lnt_ligne = SettingRow(etat, detail, None, real_icon("", 30, key="windows"))
        card.add(self.lnt_ligne)
        pg.body.addWidget(card)
        row = QHBoxLayout()
        if info.get("pret"):
            row.addWidget(button("Démarrer LiberNT", "primary", lambda: spawn([outil or "true", "demarrer"])))
            row.addWidget(button("Mettre à jour l'image", None, lambda: self._libernt_telecharger(outil)))
            row.addWidget(button("Supprimer", None, lambda: (run([outil, "supprimer"]) if outil else None,
                                                             self.open_page("windows"))))
        else:
            self.lnt_btn = button("Télécharger LiberNT", "primary", lambda: self._libernt_telecharger(outil))
            row.addWidget(self.lnt_btn)
        row.addStretch()
        w = QWidget()
        w.setLayout(row)
        pg.body.addWidget(w)
        self.lnt_prog = QProgressBar()
        self.lnt_prog.setRange(0, 100)
        self.lnt_prog.hide()
        pg.body.addWidget(self.lnt_prog)
        self.lnt_msg = label("", "sub", wrap=True)
        pg.body.addWidget(self.lnt_msg)

    def _libernt_telecharger(self, outil):
        from PyQt6.QtCore import QProcess
        if DEMO or not outil:
            self.lnt_msg.setText("[démo] téléchargement")
            return
        self.lnt_prog.setValue(0)
        self.lnt_prog.show()
        self.lnt_msg.setText("Recherche de la dernière version de LiberNT…")
        proc = QProcess(self)
        self._lnt_proc = proc
        erreur = {"txt": ""}

        def lire():
            for line in bytes(proc.readAllStandardOutput()).decode(errors="ignore").splitlines():
                if line.startswith("progression:"):
                    self.lnt_prog.setValue(int(line.split(":")[1]))
                    self.lnt_msg.setText("Téléchargement de LiberNT…")
                elif line.startswith("etape:"):
                    self.lnt_prog.setRange(0, 0)
                    self.lnt_msg.setText(line.split(":", 1)[1])
                elif line.startswith("version:"):
                    self.lnt_msg.setText("Téléchargement de LiberNT " + line.split(":", 1)[1] + "…")
                elif line.startswith("erreur:"):
                    erreur["txt"] = line.split(":", 1)[1]

        def fini(code, _st):
            self.lnt_prog.hide()
            self.lnt_prog.setRange(0, 100)
            if code == 0:
                self.open_page("windows")
            else:
                self.lnt_msg.setText("Le téléchargement a échoué" + (f" : {erreur['txt']}" if erreur["txt"] else
                                                                      ". Vérifiez votre connexion."))
        proc.readyReadStandardOutput.connect(lire)
        proc.finished.connect(fini)
        proc.start(outil, ["telecharger"])

    def _ouvrir_exe(self):
        from PyQt6.QtWidgets import QFileDialog
        f, _ = QFileDialog.getOpenFileName(self, "Programme Windows", os.path.expanduser("~/Téléchargements"),
                                           "Programmes Windows (*.exe *.msi *.bat *.lnk)")
        if f:
            spawn(["nounoursos-exe", f])

    def _winboat_bin(self):
        if DEMO:
            return "winboat"
        for c in ("winboat", "/opt/WinBoat/winboat", "/opt/winboat/winboat"):
            if shutil.which(c) or os.path.exists(c):
                return c
        return ""

    def _winboat_checks(self):
        if DEMO:
            return [("WinBoat", True, "Installé"), ("Virtualisation (KVM)", True, "Activée"),
                    ("Mémoire", True, "16 Go (4 Go minimum)"), ("Espace libre", True, "87 Go (32 Go minimum)"),
                    ("Docker", True, "Installé"), ("Accès à Docker", False, "Votre compte doit être autorisé"),
                    ("FreeRDP 3", True, "Installé")]
        import grp
        try:
            with open("/proc/meminfo") as f:
                mem = int(f.readline().split()[1]) / 1024 / 1024
        except Exception:
            mem = 0
        free = shutil.disk_usage(os.path.expanduser("~")).free / 1024 ** 3
        try:
            names = {grp.getgrgid(g).gr_name for g in os.getgroups()}
            in_docker = "docker" in names
        except Exception:
            in_docker = False
        return [
            ("WinBoat", bool(self._winboat_bin()), "Installé" if self._winboat_bin() else "Non installé"),
            ("Virtualisation (KVM)", os.path.exists("/dev/kvm"),
             "Activée" if os.path.exists("/dev/kvm") else "À activer dans le BIOS/UEFI (VT-x / AMD-V)"),
            ("Mémoire", mem >= 3.6, f"{mem:.0f} Go (4 Go minimum)"),
            ("Espace libre", free >= 32, f"{free:.0f} Go (32 Go minimum)"),
            ("Docker", has("docker"), "Installé" if has("docker") else "Non installé"),
            ("Accès à Docker", in_docker,
             "Autorisé" if in_docker else "Votre compte doit être autorisé"),
            ("FreeRDP 3", has("xfreerdp3"), "Installé" if has("xfreerdp3") else "Non installé"),
        ]

    # À propos ---------------------------------------------------------------------
    def page_apropos(self):
        pg = page("À propos")
        rel = os_release()
        top = QVBoxLayout()
        top.setSpacing(4)
        lg = QLabel()
        ban = os.path.join(DATA, "banniere.png")
        if os.path.exists(ban):
            pm = QPixmap(ban)
            dpr = self.devicePixelRatioF() or 1
            pm = pm.scaledToWidth(int(600 * dpr), Qt.TransformationMode.SmoothTransformation)
            pm.setDevicePixelRatio(dpr)
            lg.setPixmap(pm)
        else:
            lg.setPixmap(logo_pixmap(120))
        top.addWidget(lg, 0, Qt.AlignmentFlag.AlignHCenter)
        top.addSpacing(8)
        edition = {"nt": "NounoursOS NT", "server": "NounoursOS Server"}.get(
            rel.get("NOUNOURSOS_EDITION", ""), "NounoursOS")
        top.addWidget(label(f"{nom_version(rel.get('VERSION_ID', ''), edition)} « {rel.get('NOUNOURSOS_CODENAME', '')} »",
                            "h1", align=Qt.AlignmentFlag.AlignCenter))
        top.addWidget(label(f"Basé sur Debian {rel.get('DEBIAN_CODENAME', 'trixie').capitalize()} · "
                            f"noyau Linux {os.uname().release.split('-')[0]}",
                            "sub", align=Qt.AlignmentFlag.AlignCenter))
        w = QWidget()
        w.setLayout(top)
        pg.body.addWidget(w)
        info = Card()
        for k, v in self._hardware():
            info.add(SettingRow(k, None, label(v, "sub")))
        pg.body.addWidget(info)
        row = QHBoxLayout()
        infos = [m for m in K.liste() if m.get("categorie") == "infos"]
        row.addWidget(button("nounourscorp.fr", "link", lambda: spawn(["xdg-open", "https://nounourscorp.fr"])))
        row.addStretch()
        rw = QWidget()
        rw.setLayout(row)
        pg.body.addWidget(rw)
        if infos:
            pg.body.addWidget(label("INFORMATIONS DÉTAILLÉES", "section"))
            ic = Card()
            for m in sorted(infos, key=lambda m: m["nom"].lower()):
                r = SettingRow(m["nom"], None, None, real_icon(m.get("icone"), 24, GREY, "i"), chevron=True)
                r.clicked.connect(lambda m=m: self.open_inline(m["id"], m["nom"], m.get("icone") or ""))
                ic.add(r)
            pg.body.addWidget(ic)
        pg.body.addWidget(label("NounoursOS est basé sur Debian GNU/Linux. © NounoursCorp.", "sub",
                                align=Qt.AlignmentFlag.AlignCenter))
        return finish(pg)

    def _hardware(self):
        if DEMO:
            return [("Nom", "nounoursos"), ("Processeur", "AMD Ryzen 5 5600X (12 cœurs)"),
                    ("Mémoire", "16 Go"), ("Graphisme", "AMD Radeon RX 6600"),
                    ("Stockage", "38 Go disponibles sur 128 Go"), ("Bureau", "KDE Plasma 6")]
        cpu, cores = "Inconnu", 0
        try:
            with open("/proc/cpuinfo") as f:
                for line in f:
                    if line.startswith("model name") and cpu == "Inconnu":
                        cpu = re.sub(r"\s+", " ", line.split(":", 1)[1].strip())
                    if line.startswith("processor"):
                        cores += 1
        except OSError:
            pass
        mem = "?"
        try:
            with open("/proc/meminfo") as f:
                kb = int(f.readline().split()[1])
                mem = f"{round(kb / 1024 / 1024)} Go"
        except Exception:
            pass
        gpu = "Inconnu"
        for line in run("lspci").splitlines():
            if "VGA" in line or "3D controller" in line or "Display controller" in line:
                gpu = line.split(": ", 1)[-1]
                gpu = re.sub(r"\s*\(rev .*\)$", "", gpu)
                break
        du = shutil.disk_usage("/")
        disk = f"{du.free // 1024 ** 3} Go disponibles sur {du.total // 1024 ** 3} Go"
        plasma = run("plasmashell --version").strip().replace("plasmashell", "KDE Plasma") or "KDE Plasma"
        return [("Nom", socket.gethostname()), ("Processeur", f"{cpu} ({cores} cœurs)"),
                ("Mémoire", mem), ("Graphisme", gpu), ("Stockage", disk), ("Bureau", plasma)]


def _auto_security_enabled():
    if DEMO:
        return True
    try:
        with open("/etc/apt/apt.conf.d/20auto-upgrades") as f:
            return 'Unattended-Upgrade "1"' in f.read()
    except OSError:
        return False


def _strip_accents(s):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    app = QApplication(sys.argv)
    app.setApplicationName("nounoursos-parametres")
    app.setApplicationDisplayName("Paramètres")
    app.setDesktopFileName("nounoursos-parametres")
    app.setStyleSheet(stylesheet(scoped=True))
    start = argv[0] if argv and (argv[0] in ITEMS or argv[0] in CATS) else None
    if start == "emporter" and len(argv) > 1 and os.path.isfile(argv[1]):
        Settings.fichier_ouvert = os.path.abspath(argv[1])     # double-clic sur un fichier .nounours
    w = Settings(start)
    w.show()
    return app.exec()
