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
rsvg-convert -w 512 "${SRC}/novara-logo-white.svg" -o "${OUT}/plymouth/logo.png"

log "Fonds d'écran"
rsvg-convert -w 1920 -h 1080 "${SRC}/wallpaper-burgundy.svg" -o "${OUT}/wallpapers/novara-1920x1080.png"
rsvg-convert -w 3840 -h 2160 "${SRC}/wallpaper-burgundy.svg" -o "${OUT}/wallpapers/novara-3840x2160.png"
cp "${OUT}/wallpapers/novara-1920x1080.png" "${OUT}/sddm/background.png"

log "Images de l'installateur (logo, icône, accueil, diaporama)"
rsvg-convert -w 256 -h 256 "${SRC}/novara-logo.svg" -o "${OUT}/installer/logo.png"
rsvg-convert -w 64 -h 64 "${SRC}/novara-logo.svg" -o "${OUT}/installer/icon.png"
rsvg-convert -w 420 -h 420 "${SRC}/novara-logo.svg" -o "${OUT}/installer/welcome.png"
for n in 1 2 3; do rsvg-convert -w 1280 -h 720 "${SRC}/installer/slide${n}.svg" -o "${OUT}/installer/slide${n}.png"; done

log "Indicateur de chargement Plymouth (points animés)"
convert -size 24x24 xc:none -fill "rgba(255,255,255,0.25)" -draw "circle 12,12 12,4" "${OUT}/plymouth/dot-off.png"
convert -size 24x24 xc:none -fill "#e0245e" -draw "circle 12,12 12,4" "${OUT}/plymouth/dot-on.png"
log "Branding généré dans ${OUT}"
