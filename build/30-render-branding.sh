#!/usr/bin/env bash
# Génère les PNG (logo, fonds d'écran, assets Plymouth, icône) à partir des SVG du dépôt.
# Sortie : work/branding-out/ (copié ensuite dans le rootfs par 40-customize.sh).
source "$(dirname "$0")/lib/common.sh"
need_cmd rsvg-convert convert

SRC="${REPO_ROOT}/overlay/usr/share/novara/branding"
OUT="${WORK}/branding-out"
safe_rm_work "${OUT}"
mkdir -p "${OUT}/wallpapers" "${OUT}/plymouth" "${OUT}/sddm" "${OUT}/icons" "${OUT}/installer"

log "Logo et icônes"
for s in 16 22 32 48 64 128 256 512; do
  rsvg-convert -w "${s}" -h "${s}" "${SRC}/novara-logo.svg" -o "${OUT}/icons/novara-${s}.png"
done
rsvg-convert -w 420 "${SRC}/novara-wordmark.svg" -o "${OUT}/plymouth/logo.png"
rsvg-convert -w 128 "${SRC}/novara-wordmark.svg" -o "${OUT}/plymouth/watermark.png"

log "Fonds d'écran par thème (9 thèmes, générés depuis la palette)"
mkdir -p "${OUT}/themes"
python3 "${REPO_ROOT}/tools/gen_wallpapers.py" "${OUT}/themes-svg"
for f in "${OUT}"/themes-svg/*.svg; do rsvg-convert -w 1920 -h 1080 "$f" -o "${OUT}/themes/$(basename "${f%.svg}").png"; done

log "Fonds d'écran"
rsvg-convert -w 1920 -h 1080 "${SRC}/wallpaper-burgundy.svg" -o "${OUT}/wallpapers/novara-1920x1080.png"
rsvg-convert -w 3840 -h 2160 "${SRC}/wallpaper-burgundy.svg" -o "${OUT}/wallpapers/novara-3840x2160.png"
cp "${OUT}/wallpapers/novara-1920x1080.png" "${OUT}/sddm/background.png"

log "Images de l'installateur (logo, icône, accueil, diaporama)"
rsvg-convert -w 256 -h 256 "${SRC}/novara-logo.svg" -o "${OUT}/installer/logo.png"
rsvg-convert -w 64 -h 64 "${SRC}/novara-logo.svg" -o "${OUT}/installer/icon.png"
rsvg-convert -w 240 -h 240 "${SRC}/novara-logo.svg" -o "${OUT}/installer/welcome.png"
for n in 1 2 3 4; do rsvg-convert -w 1280 -h 720 "${SRC}/installer/slide${n}.svg" -o "${OUT}/installer/slide${n}.png"; done

log "Indicateur de chargement : arc qui tourne (style Windows 11), plus de petits points"
python3 "${REPO_ROOT}/tools/gen_spinner.py" "${OUT}/plymouth/arc.svg" 96
rsvg-convert -w 96 -h 96 "${OUT}/plymouth/arc.svg" -o "${OUT}/plymouth/arc.png"
log "Branding généré dans ${OUT}"
