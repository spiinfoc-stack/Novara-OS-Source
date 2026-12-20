#!/usr/bin/env bash
# Télécharge l'ISO Kubuntu officielle et vérifie signature GPG + SHA-256.
source "$(dirname "$0")/lib/common.sh"
need_cmd curl gpg sha256sum

DL="${WORK}/download"
mkdir -p "${DL}"
cd "${DL}"

log "Téléchargement de SHA256SUMS et de sa signature"
curl -fL --retry 3 -o SHA256SUMS      "${BASE_RELEASE_URL}/SHA256SUMS"
curl -fL --retry 3 -o SHA256SUMS.gpg  "${BASE_RELEASE_URL}/SHA256SUMS.gpg"

log "Import de la clé de signature Ubuntu et contrôle de l'empreinte"
export GNUPGHOME="${WORK}/gnupg"
mkdir -p "${GNUPGHOME}"; chmod 700 "${GNUPGHOME}"
gpg --batch --keyserver "${KEYSERVER}" --recv-keys "${UBUNTU_CDIMAGE_KEY_FPR}" \
  || die "impossible de récupérer la clé ${UBUNTU_CDIMAGE_KEY_FPR}"
got="$(gpg --batch --with-colons --fingerprint "${UBUNTU_CDIMAGE_KEY_FPR}" | awk -F: '/^fpr/ {print $10; exit}')"
[[ "${got}" == "${UBUNTU_CDIMAGE_KEY_FPR}" ]] || die "empreinte inattendue : ${got}"

log "Vérification de la signature de SHA256SUMS"
gpg --batch --verify SHA256SUMS.gpg SHA256SUMS || die "signature SHA256SUMS INVALIDE : arrêt"

# Choix de l'ISO : la plus récente correspondant au motif.
# shellcheck disable=SC2086
line="$(awk '{print $2}' SHA256SUMS | sed 's/^\*//' | grep -E "^$(echo "${BASE_ISO_GLOB}" | sed 's/\./\\./g; s/\*/.*/g')\$" | sort -V | tail -1)"
[[ -n "${line}" ]] || die "aucune ISO correspondant à ${BASE_ISO_GLOB} dans SHA256SUMS"
BASE_ISO="${line}"
log "ISO de base choisie : ${BASE_ISO}"

if [[ ! -f "${BASE_ISO}" ]]; then
  log "Téléchargement (environ 4 Go, reprise possible)"
  curl -fL -C - --retry 3 -o "${BASE_ISO}" "${BASE_RELEASE_URL}/${BASE_ISO}"
fi

log "Vérification SHA-256"
grep -E " \*?${BASE_ISO}\$" SHA256SUMS | sed 's/ \*/  /' | sha256sum -c - || die "SHA-256 de l'ISO INVALIDE : arrêt"

echo "${BASE_ISO}" > "${WORK}/base-iso-name.txt"
log "Base vérifiée : ${DL}/${BASE_ISO}"
