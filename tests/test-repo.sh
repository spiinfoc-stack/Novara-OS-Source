#!/usr/bin/env bash
# Tests statiques du dépôt (sans root, sans ISO) : syntaxe des scripts, fichiers requis, cohérence des listes.
set -uo pipefail
cd "$(dirname "$0")/.."
fails=0
ok()   { echo "OK    $1"; }
ko()   { echo "ECHEC $1"; fails=$((fails+1)); }

for f in build/*.sh build/lib/*.sh tests/*.sh tests/vm/*.sh overlay/usr/bin/novara-first-login overlay/usr/bin/novara-terminal overlay/usr/libexec/start-kubuntu-live-env; do
  if bash -n "$f" 2>/dev/null; then ok "syntaxe bash $f"; else ko "syntaxe bash $f"; fi
done

for f in overlay/usr/bin/novara-sysinfo overlay/usr/bin/novara-updater overlay/usr/bin/novara-store \
         overlay/usr/bin/novara-control-center overlay/usr/bin/novara-welcome \
         overlay/usr/lib/python3/dist-packages/novara/*.py tests/vm/install_test.py; do
  if python3 -I -c "import ast,sys; ast.parse(open(sys.argv[1]).read())" "$f"; then ok "syntaxe python $f"; else ko "syntaxe python $f"; fi
done

for f in overlay/usr/share/novara/branding/*.svg; do
  if python3 -I -c "import sys,xml.dom.minidom as m; m.parse(sys.argv[1])" "$f"; then ok "XML valide $f"; else ko "XML valide $f"; fi
done

required=(
  overlay/usr/share/plymouth/themes/novara/novara.plymouth
  overlay/usr/share/plymouth/themes/novara/novara.script
  overlay/usr/share/sddm/themes/novara/Main.qml
  overlay/usr/share/sddm/themes/novara/metadata.desktop
  overlay/usr/share/color-schemes/Novara.colors
  installer/calamares/branding/novara/branding.desc
  docs/PROJECT_AUDIT.md docs/ARCHITECTURE.md docs/IMPLEMENTATION_PLAN.md docs/FEATURE_STATUS.md
)
for f in "${required[@]}"; do [[ -s "$f" ]] && ok "présent $f" || ko "présent $f"; done

# Les .desktop doivent pointer vers des exécutables qui existent dans l'overlay.
for d in overlay/usr/share/applications/novara-*.desktop; do
  exe="$(awk -F= '/^Exec=/{print $2; exit}' "$d" | awk '{print $1}')"
  [[ -f "overlay/usr/bin/${exe}" ]] && ok "$d -> $exe" || ko "$d -> $exe introuvable"
done

# Aucun secret ni mot de passe codé en dur.
if grep -rniE "(password|passwd)\s*[:=]\s*['\"][^'\"]+['\"]" --include='*.sh' --include='*.py' --include='*.conf' build overlay installer 2>/dev/null | grep -v 'placeholderText'; then
  ko "mot de passe en clair détecté"; else ok "aucun mot de passe en clair"; fi

# Aucune télémétrie.
if grep -rniE "(telemetry|analytics|google-analytics|sentry)" build overlay installer 2>/dev/null | grep -viE "aucune télémétrie|no hidden|no telemetry"; then
  ko "référence de télémétrie"; else ok "aucune télémétrie"; fi

# Diaporama et branding de l'installateur : aucune mention visible de KDE / Kubuntu / Ubuntu / Plasma.
if grep -rniE "kde|kubuntu|ubuntu|plasma" overlay/usr/share/novara/branding/installer installer/calamares/branding/novara 2>/dev/null; then
  ko "mention KDE/Ubuntu dans le diaporama ou le branding de l'installateur"; else ok "diaporama sans mention KDE/Ubuntu"; fi

echo; (( fails == 0 )) && echo "Tous les contrôles passent." || { echo "${fails} échec(s)."; exit 1; }
