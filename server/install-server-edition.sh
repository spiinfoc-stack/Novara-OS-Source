#!/bin/bash
# Installe l'édition « Novara OS Server » par-dessus un Novara OS Desktop déjà installé.
# À exécuter UNE FOIS, en root, sur l'ordinateur officiel de publication :  sudo ./install-server-edition.sh <compte-administrateur>
# Ce script ne crée aucune clé et ne contient aucun secret : la clé de signature est créée ensuite par l'administrateur
# (novara-publisher-cli keygen), chiffrée par sa phrase secrète, et reste sur cette machine.
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo "À lancer avec sudo." >&2; exit 1; }
ADMIN="${1:-}"
[[ "$ADMIN" =~ ^[a-z_][a-z0-9_-]{0,31}$ ]] || { echo "usage : $0 <compte-administrateur>" >&2; exit 1; }
id "$ADMIN" >/dev/null 2>&1 || { echo "compte introuvable : $ADMIN" >&2; exit 1; }
id -nG "$ADMIN" | tr ' ' '\n' | grep -qx sudo || { echo "$ADMIN doit être administrateur (groupe sudo)." >&2; exit 1; }
[[ -f /usr/share/novara/build-info.json ]] || { echo "Ce système n'est pas un Novara OS." >&2; exit 1; }
HERE="$(dirname "$(readlink -f "$0")")"
for d in usr etc; do cp -a "$HERE/$d/." "/$d/"; done
chmod 0755 /usr/bin/novara-publisher /usr/bin/novara-publisher-cli
install -d -m 0700 -o "$ADMIN" -g "$ADMIN" /var/lib/novara-server /var/lib/novara-server/keys
chmod 0644 /etc/novara/edition
logger -t novara-server "édition Server installée pour $ADMIN"
echo "Édition Novara OS Server installée. Étape suivante : novara-publisher-cli keygen (en tant que $ADMIN)."
