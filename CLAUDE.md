# CLAUDE.md — NounoursOS

Distribution Linux de **NounoursCorp** basée sur **Debian 13 « Trixie »**.
Cinq éditions : **NounoursOS** (`desktop`, KDE Plasma 6), **NounoursOS NT** (`nt`, bureau + couche Windows),
**NounoursOS Server** (`server`), **NounoursOS for POS** (`pos`, poste de caisse en kiosque) et
**NounoursOS for POS Server** (`pos-server`, serveur de magasin). À côté : **NounoursNT**, un système NT à part entière construit à partir des
sources de LiberNT (dossier `nounoursnt/`). Version actuelle : voir `iso/VERSION` (4.1, nom de code « Noisette »).
Nom affiché : une version X.0 s'appelle « NounoursOS X » (ex. NounoursOS 3), les autres « NounoursOS X.Y »
(`nom_version()` dans `nounoursui/__init__.py`, `build.sh`, `iso.yml`, logos via `identite.py` qui lit `iso/VERSION`).

Tout est en **français** : interface, commentaires, messages de commit, notes de version.

## Règles

- **sudo** : c'est toujours l'utilisateur qui tape son mot de passe dans un terminal. Ne jamais le saisir soi-même.
- **Jamais de secret dans le dépôt** : la clé GPG privée (`cle-privee-*.asc`, ignorée par git) vit uniquement dans
  le secret GitHub `GPG_PRIVATE_KEY` ; le jeton du dépôt privé NounoursBrowser dans `NOUNOURS_BROWSER_TOKEN`.
- Commits : auteur `DidiKaria`, e-mail `74068022+AngelGitHub17@users.noreply.github.com`.
- Tester ce qui peut l'être avant de pousser (voir « Tester »). Une ISO ratée coûte 1 h de CI.
- Hooks live-build : `#!/bin/sh` compatible **dash**, `set -e`, `DEBIAN_FRONTEND=noninteractive`.
- Paquets dans `config/packages.chroot` : nommés `nom_version_arch.deb`, sinon live-build les ignore.

## LiberNT et NounoursNT (marque : à respecter strictement)

- LiberNT (https://github.com/LiberNT/LiberNT) est un **système d'exploitation complet** (branche de ReactOS),
  pas un noyau Linux : il ne peut pas servir de noyau à NounoursOS.
- **Dans NounoursOS NT** : `nounoursos-libernt` télécharge l'image **officielle, non modifiée** et la démarre
  dans QEMU (q35 + UEFI/OVMF + xHCI ; IDE ou USB 2 font planter les versions Debug). Autorisé par la politique
  de marque (redistribution inchangée + usage référentiel du nom). Ne pas utiliser ni redessiner leur logo.
- **NounoursNT** : version modifiée, donc **jamais appelée LiberNT et sans son logo** (le logo n'est pas sous
  GPL). `nounoursnt/rebaptiser.py` renomme seulement les textes affichés (jamais les commentaires/copyrights,
  ni les chemins internes comme `EFI\LiberNT\Boot`), régénère les images de marque (même taille, format,
  palette, masque) et ajoute l'attribution « basé sur les sources de LiberNT ». Si le script signale des
  « Introuvables », le code de LiberNT a changé : mettre à jour `EXPLICITES`.
- Construction : workflow `nounoursnt.yml` (RosBE, Clang amd64 Debug, test QEMU, Release `nounoursnt-…`).
  Test de LiberNT officiel : `tester-libernt.yml` (captures d'écran par profil QEMU).

## Organisation

```
iso/
  VERSION                 VERSION, CODENAME, DEBIAN_BASE (source unique)
  build.sh                sudo ./build.sh desktop|server|nt|pos|pos-server
  common/ desktop/ server/ Couches live-build (package-lists, hooks/live, includes.chroot)
  nt/                     Posée par-dessus desktop/ : pin noyau backports, Wine, nounoursos-exe
  pos/                    Base à part (sans KDE) : kiosque cage + Chromium/NounoursPOS, réglages, pont ESC/POS
  pos-server/             Posée par-dessus server/ : rôles web + sauvegardes préparés au premier démarrage
  assets/                 Générateurs : identite.py (logo, fonds, GRUB, Plymouth, SDDM, installateur, ISO),
                          icones.py (icônes Paramètres), make-themes.py (teintes + fonds assortis),
                          curseur.py (8 pointeurs), icones_packs.py (8 packs d'icônes), sons.py, streamer.py (écrans OBS), cockpit.py (Cockpit Server),
                          themes.py (pack de thèmes : couleurs, fonds, aperçus, themes.json),
                          plasma_theme.py (styles Plasma « nounoursos », « -verre », « -mac » : dock, panneau, bulles),
                          kvantum.py (style d'applications Kvantum par schéma, base KvGnome GPL-3.0+)
  bootloaders/splash.svg  Menu de démarrage de l'ISO
  outils/                 fusionner-iso.bat / .sh (ISO > 2 Gio découpée)
scripts/
  construire-paquets.sh   .deb : nounoursos-release, -desktop, -nt, -minecraft, -server, -archive-keyring (+ miroirs)
  miroir-github.py        Copie les .deb des Releases (winboat, nounours-launcher, nounours-browser)
src/kcm-pont/             Pont C++ : modules KDE (KCM) affichés DANS Paramètres
nouveautes/X.Y.md         Notes de version (affichées dans Mise à jour et la Release)
.github/workflows/        publier.yml (dépôt APT → GitHub Pages), iso.yml (ISO → Releases)
```

Applications PyQt6 : `iso/desktop/includes.chroot/usr/lib/nounoursos/python/nounoursui/`
(`parametres`, `bienvenue`, `maj`, `veille`, `kcm`, `updates`, `capsule`, `compte`, `concentration`,
`apercu`, `migration`, `streamer`, `themes`, `automatisations`, `coffre`, `pointacces`, `distance`,
`lanceur`, `jeux`, `console`, `espace` (services NounoursAccount), `magasin`, `sauvegarde`, `assistant` + `intentions`, `studio` + `studio_ui`, `synchro`, `telecommande`, `emporter`, `doublons`, `pilotes`, `materiel`, `webapps`, `cleusb`, `installateur` + `installation` (ISO seulement), `tempsecran`, `verrou`, `economie`, `bloqueur`, `applis` (liste sans Qt), `barre` (reconstruction de la barre, choix du menu)). Moteur Minecraft sans Qt : `iso/common/…/python/nounours_minecraft.py`.

## Identité

- Ourson **origami** (facettes), miel `#D98A3F` / `#F5B862` sur prune nuit `#1B1329`, police **Inter**,
  signature « Doux dehors, solide dedans. ». Tout est généré par `iso/assets/identite.py` : ne jamais
  retoucher les PNG à la main, modifier le générateur puis le relancer. Helper root :
`usr/libexec/nounoursos/nounoursos-root-helper` via pkexec (action polkit `fr.nounourscorp.nounoursos.root-helper`).

## Mises à jour

- Recherche : `nounoursos-maj-recherche` via pkexec, **sans mot de passe** (action polkit
  `maj-rechercher`, programme dédié : pkexec choisit l'action par le chemin du programme).
  Pas de PackageKit pour rafraîchir (il pouvait attendre sans fin derrière un autre outil APT).
- Dépôt APT signé sur GitHub Pages (`AngelGitHub17/nounoursos-apt`), reconstruit à chaque push et chaque nuit.
- `nounoursos-release` (version = `iso/VERSION`) = nouvelle version du système ; il garde l'édition installée.
- `nounoursos-desktop` / `nounoursos-nt` : version `VERSION+git<nb de commits>`, change à chaque commit.
- Un fichier ajouté dans `includes.chroot` doit aussi être ajouté à la liste `take` du bon paquet
  dans `construire-paquets.sh`, sinon les machines installées ne le reçoivent jamais.

## Tester

- Paramètres hors machine : `QT_QPA_PLATFORM=offscreen NOUNOURSOS_DEMO=1 NOUNOURSOS_ROOT=<racine copiée>`.
- Écran de veille : `QT_QUICK_BACKEND=software nounoursos-veille --fenetre --style photos|horloge|noir`
  sous Xvfb (`NOUNOURSOS_ROOT=<racine copiée>` pour trouver les fonds) ; arrêter par son PID, pas `pkill -f`.
- Plasmoïdes : `plasmoidviewer -a org.nounoursos.horloge` (conteneur debian:trixie + plasma-sdk + Xvfb).
- Fond animé : charger `contents/ui/Fond.qml` dans un QQuickView (il n'a pas besoin de Plasma).
- Paquets : `SANS_MIROIRS=1 bash scripts/construire-paquets.sh` puis `dpkg-deb -c dist/…`.
- JS des dispositions : `node --check …/desktop-layout.js`.
- Recherche : lancer `nounoursos-recherche` dans `dbus-run-session`, puis
  `gdbus call --session -d fr.nounourscorp.Recherche -o /recherche -m org.kde.krunner1.Match wifi`.
- Écran de connexion : `sddm-greeter-qt6 --test-mode --theme …/sddm/themes/nounoursos` sous Xvfb.
- Capsule : `HOME=<faux dossier> python3` + `nounoursui.capsule.sauvegarder()`, vérifier les liens durs.
- Cockpit (Server) : `cockpit-ws --no-tls --port 9090 --local-session=cockpit-bridge` dans un conteneur,
  puis Chromium headless sur `http://127.0.0.1:9090/cockpit/@localhost/nounoursos/index.html`
  (attendre ~10 s : la page interroge `nounoursos-roles etat`).
- Thèmes : `nounoursos-theme appliquer neon` dans `dbus-run-session` (HOME jetable), puis lire kdeglobals/kwinrc ;
  rendu : `systemsettings` sous Xvfb avec `QT_QPA_PLATFORMTHEME=kde XDG_CURRENT_DESKTOP=KDE`.
- Installateur : `calamares -d -c <dossier>` (settings.conf réduit à netinstall + nounoursos-fonctions,
  lien `qml` vers /usr/share/calamares/qml) sous Xvfb ; le module Python se teste avec un faux `libcalamares`.
- Minecraft : `NOUNOURSOS_MINECRAFT=<dossier> nounoursos-minecraft installer 1.21.11 --accepter-cluf`.
- Notes adhésives : ne jamais mettre de « \\n » dans un script envoyé par `gdbus … evaluateScript` (gdbus les
  transforme en vrais retours à la ligne) : utiliser `String.fromCharCode(10)`.
- Caisse (POS) : pont d'impression avec `NOUNOURSOS_CAISSE_CONF=<fichier>` + fausse imprimante réseau (socket) ;
  kiosque : `WLR_BACKENDS=headless WLR_RENDERER=pixman cage -- nounoursos-caisse-session` en utilisateur caisse,
  captures avec `grim`. Dans un conteneur, Chromium ne peut pas créer ses processus de rendu (page blanche) :
  le rendu de la caisse web se vérifie en VM.

## Tâches

### Fait (1.2 « Doudou »)
- [x] Écran de veille animé (`nounoursos-veille` + swayidle, page Paramètres)
- [x] Widgets bureau Horloge + Moniteur (ksystemstats), placés par les dispositions, interrupteurs dans Bureau et Dock
- [x] Empreinte digitale (fprintd, `pam-auth-update`, enregistrement dans Paramètres)
- [x] 6 teintes (schémas KDE clair/sombre + fonds assortis) et fond d'écran animé `org.nounoursos.fond`
- [x] Édition NounoursOS NT : noyau backports (ntsync), WineHQ stable, `.exe`/`.msi` en double-clic
- [x] Paramètres tout-en-un (pont KCM), icônes NounoursOS, mises à jour par APT

### Fait (1.3 « Origami »)
- [x] Nouvelle identité (ourson origami, Inter, SDDM, ksplash, Plymouth, GRUB, Calamares, ISO)
- [x] Mises à jour : recherche fiable (pkexec sans mot de passe, délais bornés, erreurs expliquées)
- [x] Capsule temporelle, recherche Alt+Espace (module KRunner D-Bus), Mode jeu, Téléphone, Nettoyage

### Fait (1.4 « Miel »)
- [x] Centre de contrôle, Concentration, Venir de Windows, Retour en arrière (Btrfs + Snapper), Aperçu rapide
- [x] LocalSend, widgets Météo/Agenda, NounoursAccount, Minecraft en 1 clic, kit streamer OBS, curseur et sons
- [x] Server : Cockpit NounoursOS + rôles (paquets `nounoursos-server`, `nounoursos-minecraft`)

### Fait (1.5 « Câlin »)
- [x] Pack de thèmes (`iso/assets/themes.py` → themes.json, `nounoursos-theme`), clair/sombre au soleil
- [x] Fonctions à cocher : `usr/share/nounoursos/fonctions.json` = source unique (étape netinstall de
      Calamares générée par le hook, module `/usr/lib/calamares/modules/nounoursos-fonctions`,
      `/etc/nounoursos/fonctions.conf`, `nounoursos-fonction actif <clé>`, Paramètres › Fonctions)
- [x] Automatisations (`nounoursos-automatisations`), Coffre-fort (gocryptfs), Point d'accès Wi-Fi

### Fait (2.0 « Tanière »)
- [x] Nouveau look : thème Plasma `nounoursos` (`iso/assets/plasma_theme.py`), décoration QML « feux tricolores »
      (`kwin4_decoration_qml_nounoursos`), Kvantum par schéma (`iso/assets/kvantum.py`), menu de l'ourson
      (`org.nounoursos.menu`), Papirus ; migration « 2.0-nouveau-look » des sessions existantes
- [x] Lanceur (Meta+A), Centre de jeux, Magasin (`magasin.json` + AppStream + Flathub), Assistant (Meta+N,
      `intentions.py`, Ollama facultatif), Studio créateur (ffmpeg), contrôle parental, pare-feu, bureau à distance
- [x] Sauvegarde restic (`nounoursos-sauvegarde`) + rôle Sauvegardes du Server (restic-rest-server)
- [x] Démarrer sur un instantané : `/etc/grub.d/42_nounoursos_instantanes`, initramfs `nounoursos-instantane`
      (overlay), `instantane-garder` dans le helper root, menu visible après une mise à jour
- [x] Préférences synchronisées (`synchro.py`, API `launcher/api.php?r=prefs/get|put`, PR dkparkofwebOVH n° 2)
- [x] Éditions `pos` (cage + Chromium/NounoursPOS, `nounours_caisse.py` : pont ESC/POS 127.0.0.1:8765) et `pos-server`

### Fait (2.1)
- [x] Décoration : zone de barre de titre alignée (déplacer ≠ redimensionner), vérifié sous kwin_x11 avec xdotool
- [x] Barre recréée dans l'ordre (`barre.py`, migration « 2.1-barre »), menu Démarrer Windows 7 (`org.nounoursos.menu7`)
      au choix, emplacement gauche/centre/droite
- [x] Thème Plasma `nounoursos-verre` (Liquid Glass) pour le thème Verre
- [x] Plus d'emoji dans l'interface : symboles `usr/share/nounoursos/symboles` (générés par `icones.py`),
      icônes météo du thème, `marque_etat()` dans Paramètres

### Fait (2.2)
- [x] Ombres du style Plasma refaites (`plasma_theme.py`) : morceaux qui chevauchent le cadre
      (`shadow-hint-*-inset` = rayon), dégradé qui part du bord arrondi, transparent sous le cadre
- [x] Widgets Horloge (date + heure, Inter à chiffres fixes) et Ressources (jauges en anneau) redessinés ; orbe sobre
- [x] Texte de l'écran (`nounoursos-texte-ecran`, Tesseract fra+eng, Meta+Maj+T), notes adhésives
      (`org.nounoursos.notes`, `nounoursos-note`), session invité (`nounoursos-invite` : tmpfs + nettoyage par
      `user@.service`), santé de la batterie (`nounoursos-batterie`, charge_control_end_threshold)
- Style à éviter (« fait IA ») : emoji, petits titres en capitales espacées colorées, barres d'accent décoratives,
  reflets brillants ; préférer les icônes du thème, des titres simples, des formes sobres

### Fait (3.0 « Myrtille » = NounoursOS 3)
- [x] Numéro de version dans le nom (logos, os-release, GRUB_DISTRIBUTOR, ISO, Release)
- [x] Plymouth sans carrés : polices copiées dans l'initramfs (`initramfs-tools/hooks/nounoursos-polices`) ;
      le postinst reconstruit toute image sans Inter (`lsinitramfs`), le hook ISO échoue si elles manquent.
      Les carrés = label-pango sans aucune police ; test : plymouthd dans un chroot de l'initramfs extraite
      (renderer x11 copié), `--kernel-command-line="… plymouth.ignore-serial-consoles"` dans un conteneur
- [x] Paramètres : barre latérale en 14 entrées (`BARRE` = catégories → sections, `RESUMES`, fil d'Ariane
      « ‹ Catégorie ») ; la recherche affiche les réglages à plat ; `nounoursos-parametres <section|cat-…>`
- [x] Recherche dans le contenu des fichiers (`indexfichiers.py`, SQLite FTS5, `nounoursos-index` + minuteur
      utilisateur, résultats « Dans vos fichiers » dans KRunner, page Paramètres, intention de l'assistant)
- [x] Recopie d'écran AirPlay (UxPlay, `nounoursos-airplay` + service utilisateur, service `airplay` du pare-feu)
- [x] Versions précédentes (`versions.py` : Capsule + Snapper ; menu de service Dolphin `nounoursos-versions`)

### Fait (3.1)
- [x] Récupérer une installation (`recuperation.py` sans Qt + `recuperer_ui.py`, `nounoursos-recuperer`) :
      partitions Windows/Linux (Btrfs `@`/`@home`, `root`/`home`) ou dossier, montage lecture seule (udisksctl),
      fichiers XDG, applis (menu Démarrer + registre via python3-hivex ; dpkg manuels + .desktop, Snap, Flatpak ;
      table `WINDOWS`/`SNAPS` → `C` = apt ou Flathub ; AppStream pour les autres distributions), réglages
      `REGLAGES` (profils Mozilla ajoutés à côté, Default=1 ; Steam : common + manifestes). Helper root
      `magasin installer-plusieurs`. Étape dans Bienvenue, page Paramètres « migration », intention de l'assistant.
      Test : `/tmp/faux.sh` (faux Windows + faux Ubuntu Btrfs) puis analyser/fichiers/reglages/applications/copier
- [x] Convertir (clic droit Dolphin : `nounoursos-convertir`, menus `nounoursos-convertir-*.desktop`, ffmpeg,
      soffice, pdfunite ; jamais d'écrasement)
- [x] Santé du système (`sante.py` : statvfs, `udisksctl dump` SMART Ata/NVMe en kelvins, hwmon, meminfo,
      systemctl --failed, systemd-analyze, batterie ; page « sante » dans Système)

### Fait (3.2)
- [x] Écran de veille refait en Qt Quick (`veille.py` + `veille.qml`) : styles photos (fondu + zoom lent, heure en bas à
      gauche), horloge (dérive chaque minute), noir ; `veille.conf` : style, source (fonds|images|dossier), heure
- [x] Rappels (`rappels.py` : dates en français, `nounoursos-rappels`, minuteur utilisateur chaque minute,
      notification « C'est fait / Dans 10 minutes », page Paramètres, intention de l'assistant avant le minuteur)
- [x] Lire un QR code à l'écran (`nounoursos-qr-ecran`, zbarimg, Meta+Maj+Q), partager le Wi-Fi (QR dans page_wifi)
- [x] Rangement des téléchargements (`rangement.py`, minuteur quotidien, corbeille via gio, tri par type)
- [x] Titres de section en minuscules (`titre_section()` dans `label(…, "section")`)

### Fait (3.3)
- [x] Applis Windows → WinBoat : `recuperation.applis_windows()` (table `WINGET`, `PAS_DANS_WINBOAT` : jeux et outils
      de matériel restent sous Linux, `utile_dans_winboat()`), `winboat_transfert.py` (plan
      `~/.config/nounoursos/winboat-applis.json`, script winget dans `~/WinBoat` = `\\host.lan\Data\WinBoat`,
      lancement FreeRDP RemoteApp avec les identifiants du docker-compose de WinBoat, port 47273, santé
      http://127.0.0.1:47271/health), `nounoursos-winboat-transfert` + minuteur (notification quand Windows est prêt).
      WinBoat n'a pas d'API pour exécuter une commande : le script passe par RDP.
- [x] Installateur : `nounoursos-installer` lance en root `nounoursos-installateur-windows` (détection, génère
      `netinstall-windows.conf` et l'instance `netinstall@windows` dans settings.conf, ou la retire) ; module job
      `nounoursos-windows` (avant nounoursos-fonctions : repères `@winboat-app:n`, `@linux-app:n`, `@win-recuperer`,
      ajoute `@winboat` si besoin) → `/etc/nounoursos/installation-windows.json` + plan WinBoat du compte ;
      premier démarrage : Bienvenue › `nounoursos-recuperer --installation` (partition retrouvée par UUID).
      nounoursos-fonctions ignore les repères sans « @toujours ». Tests : `NOUNOURSOS_WINDOWS_RACINE=/tmp/fw`,
      `NOUNOURSOS_CALAMARES=<copie>`, faux `libcalamares` ; rendu : `calamares -d -c` + lien branding /etc
- [x] Envoyer vers un téléphone (`envoi.py`, serveur temporaire port 47380 + jeton, service pare-feu `envoi`),
      extinction programmée (`extinction.py`, shutdown +N via logind, alerte 5 min avant), mode présentation
      (`presentation.py`, kde-inhibit dans une unité utilisateur + Ne pas déranger de Concentration)

### Fait (3.4)
- [x] fastfetch : `iso/assets/fastfetch.py` → `/usr/share/nounoursos/fastfetch/logo.txt` (demi-blocs, couleurs 24 bits)
      + `/etc/xdg/fastfetch/config.jsonc` (libellés en français ; couleurs en ANSI `38;2;r;g;b`, pas en #hex)
- [x] Applications KDE : `nounoursos-applis-kde` génère des surcharges dans `/usr/local/share/applications`
      (prioritaire dans XDG_DATA_DIRS ; nom français, icône `nounoursos-app-*` d'`icones.py`, ancien nom en GenericName
      et Keywords ; marqueur `X-NounoursOS-Applis-KDE`), relancé par le déclencheur dpkg sur /usr/share/applications ;
      Konsole (`NounoursOS.profile`/`.colorscheme`), thèmes KSyntaxHighlighting `nounoursos-clair|sombre` posés par
      `themes._applis_kde()` (le choix automatique de KTextEditor ne connaît que Breeze)
- [x] Alertes de santé (`nounoursos-sante-alertes` + minuteur horaire, `sante-alertes.conf`), télécommande
      (`telecommande.py`, port 47381 + jeton, service pare-feu `telecommande`, playerctl/wpctl/brightnessctl),
      fenêtre incrustée (script KWin `nounoursos-incrustation`, Meta+Alt+P ; test : kglobalacceld + kwin_x11 +
      `invokeShortcut`), exporter/importer (`emporter.py`, `.nounours` = tar.gz + manifeste, type MIME, jamais
      compte/jetons, copie de sécurité avant import, membres filtrés), fichiers en double (`doublons.py` : taille →
      64 Kio → SHA-256, liens durs ignorés, `gio trash`)

### Fait (3.5)
- [x] Pilotes graphiques (`pilotes.py` sans Qt : cartes = sysfs classe 0x03xx + noms lspci ; familles par fabricant PCI ;
      helper `pilotes installer nvidia|amd|intel|virtuelle|vmware`, liste fermée ; NVIDIA = paquet donné par
      `nvidia-detect` (nvidia-driver ou nvidia-tesla-N-driver, sinon « nouveau » reste), en-têtes du noyau,
      `/etc/modprobe.d/nounoursos-nvidia.conf` (modeset=1 fbdev=1), Secure Boot : `mokutil --import` de
      `/var/lib/dkms/mok.pub` avec un code affiché (ligne `MOK <code>`) ; minuteur utilisateur `nounoursos-pilotes`
      2 min après la connexion (`--verifier`, jamais en session live, `pilotes.conf` proposer=false)
- [x] Tester mon matériel (`materiel.py`, `nounoursos-materiel` : plein écran couleurs, clavier AZERTY dessiné,
      WAV stéréo généré + pw-play, QAudioSource pour le niveau du micro + pw-record, QCamera)
- [x] Sites en applications (`webapps.py` : `nounoursos-web-<nom>.desktop` dans ~/.local/share/applications,
      `--app=` de Chromium (StartupWMClass `chrome-<hôte>_<chemin>-Default`), Firefox en fenêtre à part,
      icône apple-touch-icon > icon > /favicon.ico en PNG 256, marqueur `X-NounoursOS-Web`)
- [x] Corrigé : avec un Windows sur le disque, l'installateur ne s'ouvrait plus depuis la 3.3 : le bloc
      `instances:` était inséré AVANT `---` dans settings.conf (deux documents YAML → « FATAL: no sequence set »).
      Il va maintenant après `---`, l'écriture est atomique et vérifiée (`_valide()`, repli sans python3-yaml,
      absent de l'ISO). Les tests de la 3.3 utilisaient un settings.conf réduit qui avait déjà `instances:` :
      tester avec le settings.conf de l'ISO (`unsquashfs -o <lba×2048> iso.iso etc/calamares`, l'ISO ne se monte pas ici)
- [x] Release : la reconstruction d'une version retire les anciens morceaux `.partN` qui n'existent plus
- [x] Clé d'installation (`cleusb.py` : dernière Release `vX.Y` via l'API GitHub, morceaux `.partN` recollés,
      SHA-256 vérifié, cache ~/.cache/nounoursos/iso ; helper `cle-usb ecrire /dev/sdX <iso>` : disque entier, TRAN
      usb, jamais celui de / /boot /home, ISO sous /home|/root|/media|/mnt, dd oflag=direct ; progression `N bytes`)

### Fait (3.6)
- [x] Installateur NounoursOS (remplace Calamares, gardé pour « Partitionnement avancé… » = `nounoursos-installer --avance`) :
      interface `installateur.py` (PyQt6, utilisateur live) + moteur `installation.py` / `nounoursos-installateur-moteur`
      (root via sudo -n, lignes JSON : `analyser`, `installer <plan.json>`, `nommer-efi`). Modes `effacer` (GPT : EFI
      512 Mo ou BIOS boot + Btrfs), `cote` (ntfsresize + sfdisk -N : même début, même GUID), `remplacer-windows`
      (Windows réduit au minimum, Btrfs temporaire, fichiers + réglages copiés dans `@home/.recuperation-windows`,
      Windows + WinRE supprimés, `btrfs device add` sur sa place puis `device remove` de la temporaire, partition
      agrandie, `resize <devid>:max`, EFI/Microsoft retiré). Sous-volumes `@ @home @log @cache @swap`, swapfile,
      fstab par UUID, locale/clavier/fuseau, compte (groupes de users.conf), retrait des paquets live et de
      l'installateur, fonctions, plan Windows (`fichiers_copies`), GRUB sans Internet (paquets `grub-efi-amd64` /
      `grub-pc` téléchargés par le hook dans `/usr/share/nounoursos/installateur/paquets`, binaires dans l'image),
      `--bootloader-id=debian --no-nvram` (le GRUB signé cherche \EFI\debian) + entrée NVRAM « NounoursOS » par
      efibootmgr, `--removable` si EFI neuve. update-grub exige `root=UUID=` (lien by-uuid créé si udev absent).
      L'installateur n'est dans AUCUN paquet (retiré de nounoursos-desktop) : sinon il reviendrait dans le menu.
      Tests : conteneur `--privileged -v /dev:/dev` + images disque en boucle + mini squashfs mmdebstrap
      (`NOUNOURSOS_INSTALL_TEST=1` : jamais la NVRAM ; `_UEFI`, `_DISQUES`, `_SOURCE`, `_JOURNAL`) ; faux Windows
      (mkntfs + /tmp/fw, sommes SHA-256) ; démarrage QEMU/OVMF sans KVM, console série (GRUB_TERMINAL serial dans
      le mini système), connexion par socket. Le noyau de la machine d'essai n'a ni FAT ni NTFS : fusefat
      (`fsname=` pour grub-probe) et ntfs-3g ; sans udev, sonde `blkid -p` ; BLKPG si resizepart manque
- [x] Traces de Debian : `/etc/update-motd.d/10-uname` détourné (10-nounoursos), `/etc/motd`, moteur Firefox
      « Debian packages » retiré (policies.json), `sources-final` de Calamares retiré (il ôtait contrib/non-free).
      Reste : l'édition Server utilise encore debian-installer ; « GNU/Linux » dans les entrées GRUB
- [x] Temps d'écran (script KWin `nounoursos-tempsecran` → D-Bus `fr.nounourscorp.TempsEcran`, service activé à la
      demande, SQLite ~/.local/share/nounoursos/tempsecran.db, pause si verrouillé ou 5 min d'inactivité), verrouillage
      dynamique (`verrou.py`, bluetoothctl info Connected, 3 absences de 10 s), économiseur de batterie
      (`economie.py`, powerprofilesctl, minuteur 2 min), bloqueur de publicités (`bloqueur.py`, liste StevenBlack
      entre repères dans /etc/hosts, helper `bloqueur`, minuteur système hebdomadaire, `bloqueur-autorises.conf`)

### Corrigé sur un vrai PC (3.6, portable Intel + RTX 4050, édition NT, « Remplacer Windows »)
- [x] Plus rien ne s'installait (OBS, Steam, fonctions, mode jeu) : le pilote NVIDIA 550 de Debian (trixie et backports)
      ne compile pas pour le noyau 7.x de backports de l'édition NT (`__vm_flags`), `nvidia-kernel-dkms` restait « iF »
      et dpkg le recompilait à chaque installation. Helper : `apt_reparer` avant toute action APT (retire tout le
      pilote NVIDIA, firmwares gardés, sinon `nouveau` reste en liste noire), `pilotes installer nvidia` revient en
      arrière si `dkms status -k` n'est pas « installed », repère `/var/lib/nounoursos/pilote-nvidia-incompatible`
      (= `uname -r`) → `etat()` « non_pris_en_charge ». Le mode jeu n'installe plus le pilote NVIDIA
- [x] OBS copié de Windows plantait (segfault) : `Renderer=Direct3D 11`, `[Locations]` en `C:\Users`, réglages d'OBS 31
      dans user.ini (Debian a OBS 30 : tout dans global.ini). `recuperation.adapter_obs()` (copie « .windows » gardée) :
      fusion user.ini → global.ini, chemins → dossiers XDG, sources wasapi/text_gdiplus/captures → pulse/ft2/pipewire.
      Pas de browser_source dans l'OBS de Debian (pas d'obs-browser)
- [x] Bureau/Images/Modèles/Public sur `$HOME/` : l'installateur écrivait user-dirs.dirs sans créer les dossiers, et
      xdg-user-dirs-update remet sur $HOME ceux qui manquent. Migration de session « 3.6-corrections »
- [x] WinBoat 0.9 : machine dans `~/.winboat` et ports pris dans une plage (`docker port WinBoat 3389/tcp` = 47300,
      santé 7148 → 47280) ; RemoteApp plante avec FreeRDP 3.15 de Debian sous Wayland (BadMatch X_CopyArea),
      pas avec celui de Flathub (3.34) : `/usr/lib/nounoursos/winboat/{winboat,xfreerdp3}` + surcharge du
      raccourci par `nounoursos-applis-kde` (`LANCEURS`), FreeRDP Flathub installé par la migration
- [x] VPN WireGuard (`wireguard.py`, page Paramètres « wireguard » : import .conf dans NetworkManager, toujours connecté)
- [x] Applis NounoursOS claires en thème sombre : sans `ColorScheme=` dans kdeglobals (Plasma ne l'écrit pas pour le
      schéma par défaut du thème global), `is_dark()` lit la luminance de `[Colors:Window] BackgroundNormal`.
      La migration réapplique le mode (`themes.changer_mode`) : icônes Papirus-Dark
- [x] OBS de Flathub (com.obsproject.Studio : obs-browser, NVENC) pour le kit streamer, le Magasin et la récupération
      (config dans `~/.var/app/com.obsproject.Studio/config/obs-studio`)
- [x] Transparence des fenêtres (`transparence.py`, Paramètres › Apparence) : variante Kvantum
      `~/.config/Kvantum/<Style>Transparent` (translucent_windows, blurring, reduce_window_opacity 12/28, svg en lien),
      réappliquée par themes.py ; fond des applis NounoursOS en rgba (`_translucide()`)
- [x] Carrés pendant « Redémarrer et mettre à jour » : Plymouth charge sa police au premier texte ; sans texte avant
      `plymouth --newroot`, il n'en retrouve plus après (même avec Inter dans le système). Le message est affiché
      depuis l'initramfs (`scripts/local-bottom/nounoursos-maj`, si `maj-au-demarrage` existe). Test : plymouthd
      (renderer x11, `--tty=/dev/ptmx`) dans un chroot de l'initramfs extraite, conteneur `--privileged`, `/` en
      `--rbind` sur `<chroot>/root`, puis `plymouth --newroot=/root` et `display-message` depuis le conteneur
- [x] Paramètres plantait dès qu'un site en application existait (QLabel passé à SettingRow au lieu d'une QPixmap ;
      le mode démo n'a pas d'icône de site, il ne le voyait pas)
- Steam « SSL certificate problem » = réseau filtré par un pare-feu Fortinet (inspection TLS), pas un bug
- [x] Heure jamais synchronisée : aucun client NTP dans l'ISO (debian-installer l'ajoutait, pas live-build) ;
      `systemd-timesyncd` dans la liste commune + `Depends: systemd-timesyncd | time-daemon` de nounoursos-desktop
- [x] Autostart « état précédent » : `Exec=sh -c '…$(…)…'` refusé par la syntaxe Exec des .desktop (systemd :
      « Syntax error: ( unexpected ») → script `nounoursos-essai-instantane`. Toujours un script pour du shell
- [x] krdp s'active pour toutes les sessions (`app-org.kde.krdpserver.service` dans plasma-workspace.target.wants) et
      plante sans compte configuré : `systemctl --global disable` (postinst + hook) ; `distance.py` le lance à la demande
- [x] Reste du pilote NVIDIA (persistenced, alternative GLX…) après le retrait du module : `apt_reparer` élargi

### Fait (3.6, après la sortie)
- [x] Mode Console (`console.py` sans Qt, `nounoursos-console`, page Paramètres « console », bouton du Centre de jeux,
      Meta+Alt+G) : AppImage officielle d'ES-DE dans `~/.local/share/nounoursos/console` (flux
      `latest_release.json` de GitLab, MD5 vérifié, jamais exécutée pendant les tests), RetroArch + cœurs libretro de
      Debian par le helper `console` (liste fermée = `console.PAQUETS`), émulateurs Flathub `--user` (FLATPAKS).
      ES-DE choisit par défaut des cœurs absents de Debian (Mesen…) : `SYSTEMES` écrit `alternativeEmulator` dans
      `~/ES-DE/gamelists/<sys>/gamelist.xml` (repère `<!-- nounoursos -->`, un choix fait dans ES-DE est gardé).
      Libellés = attribut `label` des `<command>` de `resources/systems/linux/es_systems.xml` (extraire l'AppImage :
      squashfs à la fin de l'ELF, `7z x`). Jeux PC = lanceurs `.sh` marqués `# NounoursOS Console` dans
      `~/Jeux/Consoles/{steam,lutris,desktop}` + jaquette dans `downloaded_media/<sys>/covers`. Session
      `wayland-sessions/nounoursos-console.desktop` → `cage -d -s -m last` (repli sur Plasma sans cage ou ES-DE)
- [x] Packs : `curseur.py` (7 pointeurs, `PACKS` : forme de flèche, animation d'attente, filtre ; Rétro = rendu à
      demi-taille seuillé puis ×2 sans lissage) et `icones_packs.py` (7 × 227 icônes : applis, réglages
      `nounoursos-reglage-<clé>` que Paramètres préfère, catégories, appareils, dossiers, types de fichiers ;
      `NounoursOS-Icones-<Pack>` + `-Sombre` qui pointe sur les mêmes SVG et hérite de Papirus-Dark).
      **Pas de filtre SVG dans les icônes** (Qt SVG les ignore) ; vérifier le rendu avec `QImage(<svg>)` de PyQt6.
      Rendu des générateurs : conteneur `debian:trixie` + librsvg2-bin + python3-pil (rsvg absent de la machine).
      Migration « 3.6-packs » : passe au pack du thème si l'utilisateur gardait Papirus/Breeze/Oxygen

### Fait (4.0 « Noisette » = NounoursOS 4, toujours sur Debian 13 Trixie)
- [x] Thème Mac (`themes.py` id `mac`) : schémas `NounoursOSMac{Clair,Sombre}` (entête ≈ fenêtre = fenêtre unifiée),
      Kvantum + réglages Mac dans `kvantum.py` (menus floutés, `dialog_button_layout=1`, défilement transitoire),
      style Plasma `nounoursos-mac` (barre du haut non flottante = plate, dock arrondi en verre), décoration
      `kwin4_decoration_qml_nounoursos_mac` (feux 12 px, titre 28 px demi-gras centré sur la fenêtre, grande ombre),
      pointeur `NounoursOS-Mac` (roue de couleurs), pack d'icônes `NounoursOS-Icones-Mac` (squircle = superellipse
      n=5, ombre par forme décalée), fond `NounoursOS-Theme-Mac` avec `contents/images_dark` (Plasma le choisit
      quand le schéma est sombre ; `fond_sombre` dans themes.py), effet `magiclamp` (clé `effets.lampe`)
- [x] Un thème peut porter sa disposition (`disposition`, `boutons` dans themes.json) : `themes._disposition()`
      la met en place par `barre.reconstruire()` (pas le thème global, qui remet couleurs et fond par défaut) et
      garde `disposition_avant` dans apparence.conf pour la remettre au thème suivant ; un choix fait à la main
      (`nounoursos-disposition`) l'efface. `barre.CLASSIQUE` retire la barre du haut qui a un `appmenu`.
      `nounoursos-disposition` réapplique le thème après le thème global (`appliquer(…, disposition=False)`)
- [x] Intention de l'assistant « thème <nom> », « comme un Mac »

### Fait (LiberNT / NounoursNT)
- [x] LiberNT dans NounoursOS NT (image officielle dans QEMU, section Paramètres, entrée de menu)
- [x] NounoursNT : rebaptême (textes + images), workflow de construction et de publication

### Fait (4.1)
- [x] NounoursAccount (`espace.py` sans Qt, `nounoursos-compte`, minuteur utilisateur `nounoursos-compte.timer` 5 min) :
      espace du compte par `?r=me/hub` (cache `~/.cache/nounoursos/compte-hub.json`, `me/read`), notifications du compte
      sur le bureau (`compte-vus.json`, rien à la première relève), documents `prefs/get|put` (tout nom
      `^[a-z0-9_-]{2,32}$`, 64 Kio, 409 « autre appareil » → `_modifier()` relit et recommence) :
      `nounoursos-appareils` (id = SHA-256 du machine-id, jamais le machine-id), `nounoursos-envoi` (boîte par appareil,
      retirée à la relève, gardée dans `~/.local/share/nounoursos/recus.json`), `nounoursos-applis` (Magasin + Flatpak,
      noms revalidés avant `magasin installer-plusieurs`). Notifications à réponse lancées par `systemd-run --user`
      (le service oneshot tue son cgroup). Photo de session : `~/.face.icon` + AccountsService `SetIconFile`.
      Options dans `compte-services.json`. Test : faux serveur HTTP local + `NOUNOURSOS_ACCOUNT_API`
- [x] Page Pilotes (tout le matériel) : `pilotes.analyse()` (dans un QThread) = cartes, appareils PCI par classe
      + `class/bluetooth` + `class/video4linux`, module trouvé par `modprobe -R <modalias>` (/usr/sbin hors PATH),
      firmwares manquants = module dont AUCUN fichier de `modinfo -F firmware` n'existe (+ journal du noyau si lisible),
      fichier → paquet par `PAQUETS_FIRMWARE`, microcode, `apt-get -s dist-upgrade` filtré par `MOTIF_MAJ`,
      `fwupdmgr get-updates --json` (fwupd ajouté à l'ISO). Helper : `pilotes firmware <paquet>` (motif fermé),
      `pilotes mettre-a-jour` (même motif, `--only-upgrade`, retour arrière NVIDIA), `pilotes micrologiciels`.
      Les pièces internes sans pilote (SPI, GNA…) ne sont pas signalées. Test : `NOUNOURSOS_FIRMWARE=<dossier vide>`
- [x] Bulles de notification NounoursOS : `usr/share/nounoursos/notifications/delegates/DelegatePopup.qml` (d'après
      Plasma 6.3, GPL). `nounoursos-notifications` copie le plasmoïde `org.kde.plasma.notifications` de Plasma dans
      `/usr/local/share/plasma/plasmoids` (prioritaire dans XDG_DATA_DIRS), y met notre bulle et retire la marge
      négative de l'en-tête dans NotificationPopup.qml. Repère `.nounoursos`. Copie retirée si Plasma ≠ 6.3 ou si le
      fichier a changé. Relancé par le déclencheur dpkg sur le dossier du plasmoïde. Test : conteneur + Xvfb +
      kwin_x11 + plasmashell + notify-send, capture xwd
- [x] Bulles figées (plasmashell bloqué) : Plasma met `timeout` à 0 pendant le survol ; la ligne du temps restant
      disparaissait, la bulle rétrécissait, la souris en sortait, etc. → fenêtre redimensionnée en boucle. La hauteur
      ne dépend plus jamais du survol (place de la ligne toujours réservée, dernière durée gardée). Plus de rail
      clair sous la ligne ; largeur préférée = pied + tuile (boutons qui dépassaient à droite). Banc d'essai sans
      Plasma : PyQt6 QQuickView + objet de contexte i18nd…, bouchons de `org.kde.plasma.private.notifications`
      et de `global/Globals.qml`, compter les changements de hauteur pendant un survol simulé.
      « Body: Binding loop … width » existe aussi dans la bulle d'origine de Plasma 6.3.
      Pire cas (skill break-ui, 8 thèmes × clair/sombre) : texte limité à 8 lignes ENTIÈRES (FontMetrics.lineSpacing,
      pas gridUnit), image donnée par un chemin = `Image` PreserveAspectCrop (paintedWidth de Kirigami.Icon = taille de
      la boîte, inutilisable) arrondie par masque MultiEffect (plasma-desktop dépend de qml6-module-qtquick-effects),
      sauf en rendu logiciel (`GraphicsInfo.Software` : shaders absents → coins carrés) ; nom de l'appli à 0,85 × la
      police normale. Rendu GPU hors écran : `QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=rhi QSG_RHI_BACKEND=opengl`
      (sans ça, offscreen = rendu logiciel). Couleurs d'un thème sans session : kdeglobals = `.colors` du schéma +
      `[Icons] Theme`, plasmarc `[Theme] name`, `QT_QUICK_CONTROLS_STYLE=org.kde.desktop`, fond `KSvg.FrameSvgItem
      dialogs/background`. `nounoursos-theme appliquer` bloque hors d'une vraie session Plasma

- [x] Thème Galet (esprit One UI, `themes.py` id `galet`) : schémas `NounoursOSGalet{Clair,Sombre}`, fond en ruban lavande
      (`fond_galet`, `images_dark`), style Plasma `nounoursos-galet` (`ELEMENTS_GALET` : rayons 24–28, presque opaque),
      Kvantum (branche « Galet » de `kvantum.py`), décoration `kwin4_decoration_qml_nounoursos_galet` (rayon 18, titre gras
      à gauche, boutons ronds 28 px, fermer rouge au survol ; testée sous kwin_x11), pack d'icônes `NounoursOS-Icones-Galet`
      (squircle n=3,6, dégradé diagonal), intention « thème galet », « comme un Samsung », « façon One UI »
- [x] Galet partout : disposition `galet` (`barre.GALET` : pilule flottante pleine largeur, horloge date dessous ;
      `disposition` dans themes.json, `BOUTONS`, `nounoursos-disposition galet` = thème global classique puis
      barre.py, migration « 4.1-galet »). Style Plasma `nounoursos-galet` complété par `plasma_theme.widgets_galet()` :
      viewitem, tasks (trait sur le bord tourné vers l'écran, 4 orientations), plasmoidheading à plat, lineedit, button ;
      `hint-stretch-borders` obligatoire (sinon bords répétés : trait en pointillé). Centre de contrôle : `pack` dans
      `nounoursos-controle etat` → `Rond` / `Pilule` dans Controle.qml. Applis : `nounoursui.GALET` (`pack_actif()`,
      `NOUNOURSOS_PACK` pour tester), palettes lues dans themes.json (`palettes`), HONEY = accent du thème (fixé à
      l'import : relancer l'appli après un changement de thème), `_galet()` après la feuille de base, `RAYON_CARTE`,
      `carte_principale()`, `mettre_en_avant()`. Qt ignore un border-radius > demi-hauteur (coins carrés) : min-height.
      Test : conteneur `nounoursos-notifs` + plasma-desktop, python3-pyqt6, libglib2.0-bin ; barre posée par
      `barre.executer(barre.script("galet"))`, clics xdotool sur le Centre de contrôle et la zone de notification.
      Vu dans ce conteneur (aussi sans nos fichiers) : titre de l'en-tête des panneaux sombre en mode sombre
- [x] Galet en blanc One UI : palettes `#F6F6F8`/cartes blanches/bleu `#2D7FF9`, sombre = page noire et cartes `#17171A`
      (`nounoursui` : la plus sombre des deux couleurs fait la page), fond `fond_galet` en formes douces sur blanc
- [x] Mac refait façon macOS : barre du haut transparente = préfixe `north-` de panel-background (`NORD_MAC`, opacité 0 ;
      `solid/` teinté quand une fenêtre la touche). **Tout style Plasma doit avoir `solid/`** (opacité adaptative : sinon
      Plasma prend celui de Breeze). Plasmoïdes `org.nounoursos.appli` (nom de l'appli active, TaskManager.TasksModel),
      `recherche` (KRunner toggleDisplay), `separateur`, `calendrier`, `cadran` (parties visibles testables seules,
      QQuickView). Un plasmoïde sans `fullRepresentation` ne s'affiche pas dans une barre : toujours la définir.
      Dock : lanceur dans les lanceurs des tâches (`LANCEUR_TACHE`, retiré par les autres dispositions), pile
      `org.kde.plasma.folder` sur Téléchargements (xdg-user-dir), widgets du bureau marqués `poseParMac` (retirés en
      quittant la disposition). Point sous les tâches = `widgets_mac()` : KSvg ne réduit pas des coins plus larges
      que la tâche (ils se chevauchent), d'où des coins de 25 px pour une tâche d'environ 58 px. Horloge :
      `customDateFormat` + `autoFontAndSize=false`. Applis : palette Mac dans `nounoursui` (accent bleu). Fond
      `fond_mac` = baie au coucher du soleil / nuit. Migration « 4.1-mac-galet ».
      Test : conteneur `nounoursos-galet` + Xvfb + kwin_x11 lancé avec `KWIN_SCREENSHOT_NO_PERMISSION_CHECKS=1`,
      capture par D-Bus `org.kde.KWin.ScreenShot2.CaptureWorkspace` (PyQt6 QtDBus, pipe lu par un `cat` à part, fermer
      le QDBusUnixFileDescriptor sinon pas de fin de fichier) : `xwd` ne voit pas la composition (barres en noir).
      Une barre créée par script reste sous le bureau dans ce conteneur : relancer plasmashell avant la capture
- [x] Paramètres › Wi-Fi : barres de signal dessinées (`_icone_signal`, cadenas), réseau connecté en tête, plus de ligne
      « Réseau actuel » ni de bande vide sous « Partager ce réseau »

### À faire
- [ ] NounoursNT : publier dès qu'un commit de LiberNT démarre. Au 24/11/2026, `master` (853cdc5a42b) plante
      au démarrage dans QEMU, **avec ou sans rebaptême** (journal série : KiInitializeXStateConfiguration pour
      LiberNT, storport pour NounoursNT) ; le commit de la dernière version publiée ne se compile plus (Mesa).
      Relancer `nounoursnt.yml` avec `comparer` coché et lire `serie.log` + captures avant de cocher `publier`.
- [ ] Supprimer la Release `nounoursnt-20261124-853cdc5a42b` (publiée avant le test, ne démarre pas)
- [ ] Tester les ISO 1.4 en VM : installation Btrfs + Retour en arrière, Centre de contrôle, Venir de Windows,
      Cockpit (https://<ip>:9090) et ses rôles, NT (`/dev/ntsync`, un `.exe`)
- [ ] Reconnaissance du visage (attendre un Howdy empaqueté pour Debian 13)
- [ ] NT : Wine avec ntsync, un préfixe par programme, raccourcis automatiques dans le menu
- [ ] Fond animé : se mettre en pause quand une fenêtre couvre tout l'écran
- [ ] Aperçu à la barre d'espace dans Dolphin
- [ ] Tester en VM : démarrage sur un instantané + « Garder cet état », édition POS (rendu de la caisse web,
      ticket sur une vraie imprimante ESC/POS, tiroir), POS Server (rôles préparés au premier démarrage)
- [ ] Fusionner la PR dkparkofwebOVH n° 2 (API prefs) pour que la synchronisation fonctionne
- [ ] Tester en VM l'étape « Fonctions » de l'installateur (décocher WinBoat, widgets…) et les 8 thèmes
- [ ] Server : preseed Proxmox, rapport hebdomadaire des mises à jour
- [ ] NounoursPOS natif : quand le paquet `nounourspos` existera, l'édition POS le lance (mode « app »).
      Noms d'ISO attendus par nounourscorp.fr (dépôt dkparkofwebOVH, `www4/nounoursos/`) :
      `NounoursOS-pos-<version>-amd64.iso` / `NounoursOS-pos-server-<version>-amd64.iso` : garder ces noms dans iso.yml
- [ ] Debian 14 « Forky » avec assistant de mise à niveau, quand Forky sera stable (prévu en 2027)
- [ ] Thème Mac : loupe du dock au survol (le gestionnaire de tâches de Plasma 6.3 ne l'a pas : il faudrait un
      plasmoïde de dock à nous) ; tester en VM le passage Classique ↔ Mac par le thème
