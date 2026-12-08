#!/usr/bin/env bash
# =============================================================================
#  NounoursOS — script de construction des ISO
#  Usage : sudo ./build.sh [desktop|server|nt|pos|pos-server]
#          nt = NounoursOS NT : bureau + noyau récent (ntsync) + Wine, .exe en double-clic
#          sudo CLEAN=1 ./build.sh desktop    (repart de zéro, vide aussi le cache)
#  À lancer sur une machine/VM Debian 13 (Trixie).
# =============================================================================
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
EDITION="${1:-desktop}"
# shellcheck source=VERSION
. "$ROOT/VERSION"

case "$EDITION" in
  desktop) PRETTY="NounoursOS" ;;
  server)  PRETTY="NounoursOS Server" ;;
  nt)      PRETTY="NounoursOS NT" ;;
  pos)     PRETTY="NounoursOS for POS" ;;
  pos-server) PRETTY="NounoursOS for POS Server" ;;
  *) echo "Usage : sudo $0 [desktop|server|nt|pos|pos-server]" >&2; exit 1 ;;
esac
# Nom affiché : « NounoursOS 3 » pour une version X.0, « NounoursOS 3.1 » sinon (… Server, … NT)
case "$VERSION" in *.0) NOMVER="${VERSION%%.*}" ;; *) NOMVER="$VERSION" ;; esac
NOM=$(printf '%s' "$PRETTY" | sed "s/^NounoursOS/NounoursOS ${NOMVER}/")
# L'édition NT est le bureau complet + une couche par-dessus (dossier nt/)
BASE_EDITION="$EDITION"; [ "$EDITION" = nt ] && BASE_EDITION=desktop
# POS Server = Server + une couche magasin (dossier pos-server/) ; POS est une base à part (pas de KDE)
[ "$EDITION" = pos-server ] && BASE_EDITION=server

log() { printf '\n\033[1;33m🐻 %s\033[0m\n' "$*"; }

# --- Vérifications ------------------------------------------------------------
[ "$(id -u)" -eq 0 ] || { echo "Ce script doit être lancé avec sudo." >&2; exit 1; }

if ! grep -q 'VERSION_CODENAME=trixie' /etc/os-release 2>/dev/null; then
  echo "⚠  L'hôte n'est pas une Debian 13 (Trixie). Le build peut échouer." >&2
  read -r -p "Continuer quand même ? [o/N] " r; [ "$r" = "o" ] || exit 1
fi

# "su" sans tiret ne met pas /usr/sbin dans le PATH (chroot, debootstrap…)
export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"

# Debian installée depuis un DVD : APT pointe encore vers le cédérom
if grep -rqs '^[[:space:]]*deb[[:space:]]\+cdrom:' /etc/apt/sources.list /etc/apt/sources.list.d/; then
  echo "❌ APT utilise encore le DVD d'installation (lignes 'deb cdrom:')." >&2
  echo "   Corrige les sources APT (voir README, section 1), puis relance." >&2
  exit 1
fi

if ! command -v lb >/dev/null; then
  log "Installation de live-build"
  apt-get update
  apt-get install -y live-build
fi
command -v lb >/dev/null || { echo "❌ live-build n'a pas pu être installé." >&2; exit 1; }

FREE_GB=$(df -BG --output=avail "$ROOT" | tail -1 | tr -dc '0-9')
[ "$FREE_GB" -ge 20 ] || echo "⚠  Seulement ${FREE_GB} Go libres, 20 Go recommandés." >&2

# --- Préparation du dossier de build --------------------------------------------
BUILD="$ROOT/build/$EDITION"
mkdir -p "$BUILD" "$ROOT/out"
cd "$BUILD"

if [ "${CLEAN:-0}" = "1" ]; then
  log "Nettoyage complet (cache compris)"
  lb clean --purge || true
else
  lb clean || true          # garde le cache des paquets => builds suivants bien plus rapides
fi
rm -rf config

# --- Configuration live-build ------------------------------------------------------
log "Configuration de $PRETTY $VERSION ($EDITION)"

COMMON_OPTS=(
  --mode debian
  --debootstrap-options "--include=ca-certificates"
  --distribution "$DEBIAN_BASE"
  --architectures amd64
  --archive-areas "main contrib non-free non-free-firmware"
  --mirror-bootstrap "http://deb.debian.org/debian/"
  --mirror-binary    "http://deb.debian.org/debian/"
  --security true
  --updates true
  --firmware-chroot true
  --apt-recommends true
  # Le dépôt NounoursOS est republié à chaque push : pendant un build, un paquet peut y être
  # reconstruit avec la même version mais d'autres octets, et APT y voit un « retour en arrière »
  # (échec des ISO 3.4 desktop et nt). Sans danger : on l'autorise.
  --apt-options "--yes -o Acquire::Retries=5 -o APT::Get::allow-downgrades=true"
  --binary-images iso-hybrid
  --chroot-squashfs-compression-type xz
  --memtest none
  --iso-application "$NOM"
  --iso-publisher   "NounoursCorp - https://nounourscorp.fr"
  --iso-volume      "NounoursOS ${NOMVER}"
  --image-name      "NounoursOS-${EDITION}-${VERSION}"
)

NT_OPTS=()
case "$EDITION" in pos) HOTE=nounoursos-caisse ;; pos-server) HOTE=nounoursos-magasin ;; *) HOTE=nounoursos-server ;; esac
# NT : dépôt backports activé pour le noyau récent (pilote ntsync), voir nt/archives/
[ "$EDITION" = nt ] && NT_OPTS=(--backports true)

if [ "$BASE_EDITION" = "desktop" ]; then
  # Pas de copie supplémentaire des firmwares sur l'ISO : Calamares installe le
  # système live (qui les contient déjà). Gain : plusieurs centaines de Mo.
  lb config "${COMMON_OPTS[@]}" "${NT_OPTS[@]}" \
    --firmware-binary false \
    --debian-installer none \
    --bootappend-live "boot=live components quiet splash locales=fr_FR.UTF-8 keyboard-layouts=fr username=nounours user-fullname=Nounours hostname=nounoursos user-default-groups=audio,cdrom,dip,floppy,video,plugdev,netdev,powerdev,scanner,bluetooth,docker"
else
  lb config "${COMMON_OPTS[@]}" \
    --firmware-binary true \
    --debian-installer live \
    --debian-installer-gui false \
    --bootappend-live "boot=live components locales=fr_FR.UTF-8 keyboard-layouts=fr username=nounours user-fullname=Nounours hostname=$HOTE"
fi

# --- Copie de nos fichiers : commun puis édition --------------------------------------
log "Copie des fichiers NounoursOS"
cp -a "$ROOT/common/." config/
cp -a "$ROOT/$BASE_EDITION/." config/
[ "$EDITION" = nt ] && cp -a "$ROOT/nt/." config/
[ "$EDITION" = pos-server ] && cp -a "$ROOT/pos-server/." config/
chmod +x config/hooks/live/*.hook.chroot 2>/dev/null || true
find config/includes.chroot/usr/bin config/includes.chroot/usr/local/bin -type f -exec chmod +x {} + 2>/dev/null || true

# Dépôt NounoursOS (GitHub Pages) : s'il est en ligne, on télécharge les paquets
# NounoursOS et on les met dans config/packages.chroot/ : live-build les installe
# directement (pas besoin que le dépôt soit configuré pendant le build).
# Le paquet nounoursos-archive-keyring ajoute ensuite le dépôt + sa clé au système
# installé -> les machines recevront les mises à jour.
if [ -f "$ROOT/../depot.conf" ]; then
  # shellcheck source=/dev/null
  . "$ROOT/../depot.conf"
  WANT="nounoursos-archive-keyring nounoursos-release"
  OPTIONAL=""
  if [ "$BASE_EDITION" = "desktop" ]; then WANT="$WANT nounoursos-minecraft nounoursos-desktop"; OPTIONAL="winboat nounours-launcher nounours-browser localsend"; fi
  if [ "$BASE_EDITION" = "server" ]; then OPTIONAL="nounoursos-minecraft nounoursos-server"; fi
  if [ "$EDITION" = "nt" ]; then OPTIONAL="nounoursos-nt $OPTIONAL"; fi
  if [ "$EDITION" = "pos" ]; then WANT="$WANT nounoursos-pos"; fi
  IDX=$(curl -fsSL --max-time 30 "$URL/dists/$SUITE/$COMPONENT/binary-amd64/Packages" || true)
  mkdir -p config/packages.chroot
  ok=1
  for pkg in $WANT; do
    # Fichier + empreinte SHA-256 du paquet, lus dans l'index du dépôt
    file=""; sum=""
    read -r file sum < <(printf '%s\n' "$IDX" | awk -v p="$pkg" '
      /^Package: / {cur=$2} cur==p && /^Filename: / {f=$2} cur==p && /^SHA256: / {s=$2}
      /^$/ {if (f!="") {print f, s; exit}} END {if (f!="") print f, s}' | head -1) || true
    if [ -z "${file:-}" ] || ! curl -fsSL --max-time 120 "$URL/$file" -o "config/packages.chroot/$(basename "$file")" \
       || ! echo "$sum  config/packages.chroot/$(basename "$file")" | sha256sum -c --quiet -; then
      ok=0; break
    fi
  done
  if [ "$ok" = 1 ]; then
    log "Dépôt NounoursOS : paquets intégrés ($WANT)"
    # Paquets facultatifs : intégrés s'ils sont dans le dépôt, sinon on continue
    for pkg in $OPTIONAL; do
      file=""; sum=""
      read -r file sum < <(printf '%s\n' "$IDX" | awk -v p="$pkg" '
        /^Package: / {cur=$2} cur==p && /^Filename: / {f=$2} cur==p && /^SHA256: / {s=$2}
        /^$/ {if (f!="") {print f, s; exit}} END {if (f!="") print f, s}' | head -1) || true
      if [ -n "$file" ] && curl -fsSL --max-time 300 "$URL/$file" -o "config/packages.chroot/$(basename "$file")" \
         && echo "$sum  config/packages.chroot/$(basename "$file")" | sha256sum -c --quiet -; then
        log "  + $pkg"
      else
        rm -f "config/packages.chroot/$(basename "${file:-none}")"
        echo "⚠  $pkg absent du dépôt : ISO construite sans lui." >&2
      fi
    done
  else
    rm -rf config/packages.chroot
    echo "⚠  Dépôt NounoursOS injoignable ou incomplet ($URL) : ISO construite sans ses paquets." >&2
  fi
fi

# Menu de démarrage de l'ISO aux couleurs NounoursOS (rendu par live-build)
mkdir -p config/bootloaders
sed "s/@VERSION_NOUNOURSOS@/version ${VERSION} « ${CODENAME} »/" "$ROOT/bootloaders/splash.svg" > config/bootloaders/splash.svg

# Version dans l'installateur Calamares
B=config/includes.chroot/etc/calamares/branding/nounoursos/branding.desc
[ -f "$B" ] && sed -i -e "s/@VERSION@/${VERSION}/g" -e "s/@CODENAME@/${CODENAME}/g" "$B"

# Fichiers de version générés (une seule source de vérité : VERSION)
mkdir -p config/includes.chroot/usr/share/nounoursos
cat > config/includes.chroot/usr/share/nounoursos/os-release <<EOF
PRETTY_NAME="${NOM} (${CODENAME})"
NAME="NounoursOS"
VERSION_ID="${VERSION}"
VERSION="${VERSION} (${CODENAME})"
VERSION_CODENAME=${DEBIAN_BASE}
DEBIAN_CODENAME=${DEBIAN_BASE}
NOUNOURSOS_CODENAME="${CODENAME}"
NOUNOURSOS_EDITION=${EDITION}
ID=nounoursos
ID_LIKE=debian
HOME_URL="https://nounourscorp.fr/"
SUPPORT_URL="https://nounourscorp.fr/"
BUG_REPORT_URL="https://nounourscorp.fr/"
LOGO=nounoursos
EOF
printf '%s %s (%s) \\n \\l\n\n' "$PRETTY" "$VERSION" "$CODENAME" > config/includes.chroot/usr/share/nounoursos/issue
printf '%s %s (%s)\n' "$PRETTY" "$VERSION" "$CODENAME" > config/includes.chroot/usr/share/nounoursos/issue.net

# --- Build --------------------------------------------------------------------------
log "Construction de l'ISO (30 à 60 min la première fois)"
START=$(date +%s)
lb build 2>&1 | tee "$BUILD/build.log"

ISO=$(ls -t "$BUILD"/*.iso 2>/dev/null | head -1 || true)
[ -n "$ISO" ] || { echo "❌ Pas d'ISO produite, regarde $BUILD/build.log" >&2; exit 1; }

DEST="$ROOT/out/NounoursOS-${EDITION}-${VERSION}-amd64.iso"
mv "$ISO" "$DEST"
( cd "$ROOT/out" && sha256sum "$(basename "$DEST")" > "$(basename "$DEST").sha256" )

log "Terminé en $(( ($(date +%s) - START) / 60 )) min : $DEST ($(du -h "$DEST" | cut -f1))"
