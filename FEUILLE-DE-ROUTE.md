# 🐻 Feuille de route NounoursOS

Légende : ✅ fait · 🔜 prochaine version · 💡 idée à creuser

## 1.0 « Guimauve » ✅

- ISO bureau (KDE Plasma 6, dispositions Classique / Mac) et ISO Server
- Paramètres simplifiés, assistant de bienvenue, Mise à jour de NounoursOS
- Dépôt APT signé sur GitHub Pages, ISO construites par GitHub Actions
- **WinBoat préinstallé** : applications Windows dans des fenêtres NounoursOS
  (Docker, FreeRDP 3, groupe `docker`, page *Paramètres › Applications Windows*)

## 1.1 « Calinou » ✅

- NounoursLauncher et NounoursBrowser préinstallés (NounoursBrowser par défaut), mis à jour par le dépôt
- Logithèque : Flatpak + Flathub dans Discover, sélection NounoursCorp dans l'assistant
- Menu de démarrage (ISO et système installé) et écran de verrouillage NounoursOS
- Thème de sons NounoursOS
- *Reporté : curseur NounoursOS (à dessiner) ; ISO bureau sous 2 Go (2,8 Go avec WinBoat, Docker et les applis NounoursCorp : il faudrait retirer des firmwares ou des applis)*

## 1.2 « Doudou » ✅

- **Édition NounoursOS NT** : noyau trixie-backports (ntsync), Wine (WineHQ stable), `.exe`/`.msi` en double-clic, paquet `nounoursos-nt`
- Écran de veille animé (`nounoursos-veille`, swayidle), widgets Horloge et Moniteur
- Empreinte digitale (fprintd + PAM) ; *visage reporté : Howdy n'est pas empaqueté pour Debian 13*
- 6 teintes (schémas KDE clair/sombre + fonds assortis), fond d'écran animé QML
- Paramètres tout-en-un (pont KCM), icônes NounoursOS, mises à jour par APT (pkexec)

## 1.3 « Origami » ✅

- Nouvelle identité : ourson origami, fonds à facettes, police Inter, écran de connexion SDDM, écran de chargement, Plymouth, GRUB, installateur
- Mises à jour : recherche via `nounoursos-maj-recherche` (pkexec sans mot de passe), bornée et expliquée
- Capsule temporelle (rsync + liens durs, rétention façon Time Machine), recherche `Alt+Espace` avec réglages et actions, Mode jeu, Téléphone (KDE Connect), Nettoyage

## 1.4 « Miel » ✅

- Centre de contrôle (plasmoïde), modes Concentration (Ne pas déranger, applis, fond, horaires)
- Venir de Windows (fichiers + favoris), Retour en arrière (Btrfs + Snapper, installateur en Btrfs par défaut)
- Aperçu rapide (clic droit dans Dolphin), partage LocalSend, widgets Météo (Open-Meteo) et Agenda (.ics)
- NounoursAccount (assistant + Paramètres), serveur Minecraft Paper en 1 clic, kit streamer OBS
- Curseur NounoursOS et nouveaux sons
- Server : Cockpit aux couleurs NounoursOS, rôles Web (PHP/MariaDB), Jellyfin, Minecraft
- *Reporté : démarrer sur un instantané depuis le menu de démarrage (grub-btrfs n'est pas dans Debian 13), aperçu avec la barre d'espace dans Dolphin, synchronisation des préférences NounoursAccount, multidiffusion sans service tiers*

## 1.5 « Câlin » ✅

- Pack de 7 thèmes complets (Origami, Verre, Néon, Rétro, Papier, Forêt, Contraste élevé), clair/sombre automatique
- Fonctions à cocher dans l'installateur (Calamares) et dans Paramètres › Fonctions
- Automatisations, Coffre-fort (gocryptfs), Point d'accès Wi-Fi avec QR code

## 2.0 « Tanière » ✅

- Nouveau look (thème Plasma, décoration « feux tricolores », Kvantum, menu de l'ourson, Papirus), lanceur et dock
- Magasin NounoursOS, Assistant Nounours (IA locale facultative), Studio créateur, Centre de jeux
- Sauvegarde chiffrée (restic) + rôle Sauvegardes du Server, contrôle parental, pare-feu simple, bureau à distance
- Démarrer sur un état précédent depuis le menu de démarrage (overlay en mémoire) et le garder
- Préférences synchronisées avec NounoursAccount
- Éditions NounoursOS for POS et NounoursOS for POS Server

## 2.1 ✅

- Fenêtres déplaçables, barre des tâches propre, menu Démarrer façon Windows 7 (au choix, déplaçable)
- Thème Verre façon Liquid Glass, interface sans emoji

## 3.6 ✅
- Installateur NounoursOS sur mesure : remplacer Windows en gardant fichiers et applications, à côté de Windows, effacer ; sans Internet ; entrée de démarrage « NounoursOS »
- Dernières traces de Debian retirées (motd, Firefox, EFI)
- Temps d'écran, verrouillage dynamique, économiseur de batterie, bloqueur de publicités

## 4.0 « Noisette » ✅
- Thème Mac complet : barre de menus et dock en verre, feux tricolores, fenêtres unifiées, effet génie,
  icônes en squircle, pointeur et roue d'attente, fond clair/sombre automatique, disposition mise en place toute seule
- Mode Console (ES-DE + émulateurs, jeux PC, session « NounoursOS Console »)
- Huit packs d'icônes et de pointeurs dessinés pour chaque thème

## 3.5 ✅
- Pilotes graphiques détectés et installés (NVIDIA, AMD, Intel, machine virtuelle)
- Tester mon matériel, sites en applications, clé d'installation USB

## 3.4 ✅
- Applications KDE en version NounoursOS (noms, icônes, thèmes), fastfetch avec l'ourson
- Alertes de santé, télécommande depuis le téléphone, fenêtre incrustée, exporter / importer mon NounoursOS, fichiers en double

## 3.3 ✅
- Étape « Windows » dans l'installateur : applications gardées dans WinBoat (winget) ou installées pour Linux
- Envoyer vers un téléphone, extinction programmée, mode présentation

## 3.2 ✅
- Nouvel écran de veille (photos, horloge, noir), rappels, lire un QR code, partager le Wi-Fi, rangement des téléchargements

## 3.1 ✅
- Récupérer une installation (Windows ou Linux : fichiers, applications, réglages)
- Convertir depuis le clic droit, Santé du système

## 3.0 « Myrtille » (NounoursOS 3) ✅
- Numéro de version dans le nom, démarrage sans caractères bizarres
- Recherche dans le contenu des fichiers, recopie d'écran AirPlay, versions précédentes d'un fichier

## 2.2 ✅

- Texte de l'écran (OCR hors ligne), session invité, santé de la batterie, notes adhésives
- Widgets Horloge et Ressources redessinés, ombres corrigées

## 2.3 🔜

| Fonction | Détail |
|---|---|
| **Aperçu à la barre d'espace** | Raccourci dans Dolphin |
| **NounoursPOS natif** | Quand l'application existera : paquet `nounourspos`, choisi tout seul par l'édition POS |
| **POS Server** | Tableau de bord des caisses du magasin (ventes, état des imprimantes) dans Cockpit |

## LiberNT et NounoursNT ✅ (aperçu)

- NounoursOS NT démarre LiberNT (système NT libre, projet indépendant) dans une fenêtre, en un clic
- NounoursNT : système NT de NounoursCorp basé sur les sources de LiberNT, aux couleurs NounoursOS, publié
  en aperçu de développement (Releases `nounoursnt-…`)

## NounoursOS NT 💡

| Fonction | Détail |
|---|---|
| **Wine avec ntsync** | Wine compilé avec ntsync (le Wine de WineHQ ne l'utilise pas encore ; Proton-GE si) |
| **Bouteilles par logiciel** | Un préfixe Wine par programme, géré depuis Paramètres (façon Bottles) |
| **Raccourcis automatiques** | Les programmes installés apparaissent dans le menu et le dock avec leur icône |
| **Visage** | Déverrouillage par webcam infrarouge (Howdy ou équivalent quand il sera empaqueté) |

## NounoursOS Server 💡

| Fonction | Détail |
|---|---|
| **Installation automatique** | Installation sans questions (preseed) pour les machines virtuelles Proxmox |
| **Mises à jour sans surprise** | Rapport hebdomadaire et redémarrage programmé après les mises à jour du noyau |

## Plus tard 💡

- Passage à Debian 14 « Forky » avec assistant de mise à niveau (quand Forky sera la version stable de Debian)
- Version ARM (Raspberry Pi 5)
