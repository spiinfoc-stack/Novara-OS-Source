"""Novara Update (OTA) : mises à jour du système Novara sans réinstallation.

Principe : chaque version validée par la CI publie, sur GitHub Releases, une archive des fichiers Novara
(`novara-update-b<N>.tar.gz`), un manifeste (`novara-update-b<N>.manifest.json`) et sa signature Ed25519
(`.manifest.json.sig`). Le client compare son numéro de build (/usr/share/novara/build-info.json) à celui des
publications ; l'application est faite par un helper root qui VÉRIFIE la signature (clé publique livrée dans l'ISO),
le SHA-256 de l'archive et de chaque fichier, n'accepte que des chemins Novara autorisés, sauvegarde ce qu'il remplace
et permet le retour arrière. Aucune mise à jour non signée n'est appliquée.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
import time
import urllib.request

BUILD_INFO = "/usr/share/novara/build-info.json"
PUBKEY = "/usr/share/novara/update-pubkey.pem"
ENC_KEY = "/usr/share/novara/update-enc.key"      # clé AES-256 (64 caractères hexa), lisible par root seul ; absente du dépôt
ENC_MAGIC = b"NOVARAENC1"
ENC_AAD = b"novara-ota-payload"
STATE_DIR = "/var/lib/novara/ota"
REPO = "spiinfoc-stack/novara-os-source"
API_RELEASES = f"https://api.github.com/repos/{REPO}/releases?per_page=30"
ALLOWED_HOSTS = ("api.github.com", "github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com")
MAX_BYTES = 200 * 1024 * 1024

# Seuls ces chemins (relatifs à /) peuvent être modifiés par une mise à jour.
ALLOWED_PREFIXES = (
    "usr/lib/python3/dist-packages/novara/",
    "usr/share/novara/",
    "usr/bin/novara-",
    "usr/libexec/novara-",
    "usr/share/applications/novara-",
    "usr/share/plasma/plasmoids/org.novara.",
    "usr/share/sddm/themes/novara/",
    "usr/share/icons/hicolor/",
    "usr/share/polkit-1/actions/org.novara.",
    "usr/share/color-schemes/Novara",
    "usr/share/plymouth/themes/novara/",
    "usr/share/plasma/desktoptheme/novara/",
    "etc/novara/",
    "etc/xdg/autostart/novara-",
)
FORBIDDEN = {"usr/share/novara/update-pubkey.pem", "usr/share/novara/update-enc.key", "etc/novara/debug-pin", "etc/novara/edition"}   # clé de confiance : jamais remplaçable par OTA
CHANNELS = ("beta", "stable", "security")
EDITIONS = ("desktop", "server")
EDITION_FILE = "/etc/novara/edition"
SECURITY_TAG_PREFIX = "novara-security-"
ASSET_RE = re.compile(r"^novara-update-b(\d+)\.(tar\.gz|manifest\.json|manifest\.json\.sig)$")


# ------------------------------------------------------------------------------------------------ état local
def local_info(path: str = BUILD_INFO) -> dict:
    try:
        return json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        return {"build": 0, "channel": "beta", "commit": "", "date": ""}


def local_build(path: str = BUILD_INFO) -> int:
    try:
        return int(local_info(path).get("build", 0))
    except (TypeError, ValueError):
        return 0


# ------------------------------------------------------------------------------------------------ choix de la version
def find_latest(releases: list[dict], channel: str = "beta", current: int = 0) -> dict | None:
    """Plus récent jeu d'assets OTA complet (archive + manifeste + signature) strictement plus récent que `current`.
    Canal « beta » : toutes les publications ; « stable » : publications non marquées pré-version (security incluses) ;
    « security » : uniquement les publications de sécurité (étiquette `novara-security-…`)."""
    best: dict | None = None
    for rel in releases:
        if rel.get("draft"):
            continue
        is_sec = str(rel.get("tag_name", "")).startswith(SECURITY_TAG_PREFIX)
        if channel in ("stable", "security") and rel.get("prerelease"):
            continue
        if channel == "security" and not is_sec:
            continue
        builds: dict[int, dict[str, str]] = {}
        for a in rel.get("assets", []):
            m = ASSET_RE.match(a.get("name", ""))
            if m:
                builds.setdefault(int(m.group(1)), {})[m.group(2)] = a.get("browser_download_url", "")
        for n, kinds in builds.items():
            if len(kinds) == 3 and n > current and (best is None or n > best["build"]):
                best = {"build": n, "tag": rel.get("tag_name", ""), "name": rel.get("name", ""), "notes": rel.get("body", ""),
                        "security": is_sec, "archive": kinds["tar.gz"], "manifest": kinds["manifest.json"], "signature": kinds["manifest.json.sig"]}
    return best


def check_url_ok(url: str) -> bool:
    from urllib.parse import urlparse
    u = urlparse(url)
    return u.scheme == "https" and (u.hostname or "") in ALLOWED_HOSTS


def fetch(url: str, limit: int = MAX_BYTES, timeout: int = 30) -> bytes:
    if not check_url_ok(url):
        raise ValueError(f"URL refusée : {url}")
    req = urllib.request.Request(url, headers={"User-Agent": "NovaraUpdate/1.0", "Accept": "application/vnd.github+json, */*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ValueError("fichier trop volumineux")
    return data


def check(channel: str = "beta", current: int | None = None) -> dict | None:
    """Interroge GitHub (HTTPS, requête GET standard sans donnée envoyée) ; None si à jour."""
    releases = json.loads(fetch(API_RELEASES, limit=5 * 1024 * 1024))
    return find_latest(releases, channel, local_build() if current is None else current)


def download_bundle(found: dict) -> bytes:
    """Télécharge manifeste + signature + archive et les assemble en un seul tar (envoyé au helper root sur stdin)."""
    manifest, sig, payload = fetch(found["manifest"], 1 << 20), fetch(found["signature"], 1 << 16), fetch(found["archive"])
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w") as t:
        for name, data in (("manifest.json", manifest), ("manifest.json.sig", sig), ("payload.tar.gz", payload)):
            ti = tarfile.TarInfo(name)
            ti.size = len(data)
            t.addfile(ti, io.BytesIO(data))
    return out.getvalue()


# ------------------------------------------------------------------------------------------------ vérification
def verify_signature(data: bytes, sig: bytes, pubkey: str = PUBKEY) -> bool:
    """Ed25519 via OpenSSL (toujours présent). Retourne False si la clé est absente ou la signature invalide."""
    if not os.path.exists(pubkey):
        return False
    with tempfile.TemporaryDirectory() as d:
        open(os.path.join(d, "m"), "wb").write(data)
        open(os.path.join(d, "s"), "wb").write(sig)
        try:
            p = subprocess.run(["openssl", "pkeyutl", "-verify", "-pubin", "-inkey", pubkey, "-rawin",
                                "-in", os.path.join(d, "m"), "-sigfile", os.path.join(d, "s")],
                               capture_output=True, timeout=30, check=False)
        except (OSError, subprocess.TimeoutExpired):
            return False
    return p.returncode == 0


def load_enc_key(path: str = ENC_KEY) -> bytes | None:
    """Clé de chiffrement des mises à jour (32 octets) ou None si l'installation n'en possède pas."""
    try:
        raw = bytes.fromhex(open(path, encoding="ascii").read().strip())
    except (OSError, ValueError):
        return None
    return raw if len(raw) == 32 else None


def encrypt_payload(data: bytes, key: bytes) -> bytes:
    """AES-256-GCM : MAGIC + nonce (12 octets) + texte chiffré avec étiquette d'authentification."""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    nonce = os.urandom(12)
    return ENC_MAGIC + nonce + AESGCM(key).encrypt(nonce, data, ENC_AAD)


def decrypt_payload(data: bytes, key: bytes) -> bytes:
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    if not data.startswith(ENC_MAGIC) or len(data) < len(ENC_MAGIC) + 12 + 16:
        raise ValueError("archive non chiffrée ou corrompue")
    n = len(ENC_MAGIC)
    try:
        return AESGCM(key).decrypt(data[n:n + 12], data[n + 12:], ENC_AAD)
    except InvalidTag:
        raise ValueError("déchiffrement impossible : clé incorrecte ou archive modifiée") from None


# ------------------------------------------------------------------------------------------------ édition, canaux, clés
def edition(path: str = EDITION_FILE) -> str:
    """Édition installée : « desktop » (défaut) ou « server » (machine officielle de publication)."""
    try:
        v = open(path, encoding="utf-8").read().strip().lower()
    except OSError:
        return "desktop"
    return v if v in EDITIONS else "desktop"


def channel_accepts(client: str, published: str) -> bool:
    """Règles de compatibilité : beta reçoit tout ; stable reçoit stable + security ; security ne reçoit que security."""
    if client not in CHANNELS or published not in CHANNELS:
        return False
    return {"beta": True, "stable": published in ("stable", "security"), "security": published == "security"}[client]


def key_id(pem: str | bytes) -> str:
    """Identifiant d'une clé publique : 16 premiers caractères hexa du SHA-256 du PEM normalisé."""
    text = pem.decode("utf-8", "replace") if isinstance(pem, bytes) else pem
    body = "".join(l.strip() for l in text.strip().splitlines())
    return hashlib.sha256(body.encode()).hexdigest()[:16]


def _trust_path(state_dir: str) -> str:
    return os.path.join(state_dir, "trust.json")


def trust_state(state_dir: str = STATE_DIR) -> dict:
    """État de confiance persistant : clés révoquées, builds retirés, dernière date d'émission acceptée, clés ajoutées."""
    try:
        d = json.load(open(_trust_path(state_dir), encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    return {"revoked_keys": list(d.get("revoked_keys", [])), "revoked_builds": [int(b) for b in d.get("revoked_builds", [])],
            "last_issued": int(d.get("last_issued", 0)), "extra_keys": dict(d.get("extra_keys", {}))}


def _save_trust(state_dir: str, st: dict) -> None:
    os.makedirs(state_dir, exist_ok=True)
    tmp = _trust_path(state_dir) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(st, fh, indent=1, sort_keys=True)
    os.replace(tmp, _trust_path(state_dir))


def trusted_keys(pubkey: str = PUBKEY, state_dir: str = STATE_DIR) -> dict[str, str]:
    """{identifiant: PEM} des clés de confiance non révoquées : la clé livrée dans l'ISO + les clés de rotation acceptées."""
    st = trust_state(state_dir)
    out: dict[str, str] = {}
    try:
        pem = open(pubkey, encoding="ascii").read()
        out[key_id(pem)] = pem
    except OSError:
        pass
    for kid, pem in st["extra_keys"].items():
        if key_id(pem) == kid:
            out[kid] = pem
    return {k: v for k, v in out.items() if k not in st["revoked_keys"]}


def verify_with_trusted(data: bytes, sig: bytes, pubkey: str = PUBKEY, state_dir: str = STATE_DIR) -> str | None:
    """Identifiant de la clé de confiance qui valide la signature, ou None."""
    for kid, pem in trusted_keys(pubkey, state_dir).items():
        with tempfile.TemporaryDirectory() as d:
            kp = os.path.join(d, "k.pem")
            open(kp, "w", encoding="ascii").write(pem)
            if verify_signature(data, sig, kp):
                return kid
    return None


def safe_path(name: str) -> bool:
    if not name or name.startswith("/") or "\x00" in name or "\\" in name:
        return False
    parts = name.split("/")
    if any(p in ("", ".", "..") for p in parts):
        return False
    if name in FORBIDDEN:
        return False
    return name.startswith(ALLOWED_PREFIXES)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_bundle(raw: bytes) -> tuple[bytes, bytes, bytes]:
    out: dict[str, bytes] = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as t:
        for m in t.getmembers():
            if m.name in ("manifest.json", "manifest.json.sig", "payload.tar.gz") and m.isfile() and m.size <= MAX_BYTES:
                out[m.name] = t.extractfile(m).read()  # type: ignore[union-attr]
    if len(out) != 3:
        raise ValueError("lot de mise à jour incomplet")
    return out["manifest.json"], out["manifest.json.sig"], out["payload.tar.gz"]


def validate(manifest_b: bytes, sig: bytes, payload: bytes, pubkey: str = PUBKEY, current: int | None = None,
             state_dir: str = STATE_DIR, channel: str | None = None, edition_name: str | None = None, now: float | None = None) -> dict:
    """Toutes les vérifications avant toute écriture. Lève ValueError avec la raison."""
    signer = verify_with_trusted(manifest_b, sig, pubkey, state_dir)
    if signer is None:
        raise ValueError("signature invalide ou clé absente : mise à jour refusée")
    man = json.loads(manifest_b)
    if man.get("key_id") and man["key_id"] != signer:
        raise ValueError("l'identifiant de clé du manifeste ne correspond pas à la clé qui a signé")
    published = man.get("channel", "beta")
    if published not in CHANNELS:
        raise ValueError("canal de publication inconnu")
    if channel is not None and not channel_accepts(channel, published):
        raise ValueError(f"cette mise à jour est publiée sur le canal « {published} » : non autorisée pour le canal « {channel} »")
    eds = man.get("editions", list(EDITIONS))
    if edition_name is not None and edition_name not in eds:
        raise ValueError("cette mise à jour n'est pas destinée à cette édition de Novara")
    st = trust_state(state_dir)
    if int(man["build"]) in st["revoked_builds"]:
        raise ValueError("cette version a été retirée par l'éditeur (révoquée)")
    t = time.time() if now is None else now
    if man.get("expires_at") is not None and t > float(man["expires_at"]):
        raise ValueError("ce lot de mise à jour a expiré")
    if man.get("issued_at") is not None:
        if float(man["issued_at"]) < st["last_issued"]:
            raise ValueError("rejeu refusé : ce lot est plus ancien que la dernière mise à jour acceptée")
        if float(man["issued_at"]) > t + 86400:
            raise ValueError("date d'émission dans le futur : lot refusé")
    cur = local_build() if current is None else current
    if int(man["build"]) <= cur:
        raise ValueError("cette version n'est pas plus récente que la version installée")
    if int(man.get("min_base_build", 0)) > cur:
        raise ValueError("version trop ancienne pour cette mise à jour : réinstallez avec l'ISO récente")
    if sha256(payload) != man["archive_sha256"]:
        raise ValueError("somme de contrôle de l'archive incorrecte")
    for f in man["files"]:
        if not safe_path(f):
            raise ValueError(f"chemin non autorisé : {f}")
    for f in man.get("removed", []):
        if not safe_path(f):
            raise ValueError(f"chemin non autorisé : {f}")
    for kid, pem in man.get("new_trusted_keys", {}).items():
        if not isinstance(pem, str) or "BEGIN PUBLIC KEY" not in pem or key_id(pem) != kid:
            raise ValueError("clé de rotation invalide dans le manifeste")
    for kid in man.get("revoke_keys", []):
        if not isinstance(kid, str) or not re.fullmatch(r"[0-9a-f]{16}", kid):
            raise ValueError("identifiant de clé à révoquer invalide")
    man["_signer"] = signer
    return man


def apply_bundle(raw: bytes, root: str = "/", pubkey: str = PUBKEY, state_dir: str = STATE_DIR, current: int | None = None,
                 enc_key_path: str = ENC_KEY, channel: str | None = None, edition_name: str | None = None) -> dict:
    """Vérifie puis applique (écritures atomiques, sauvegarde des fichiers remplacés). Retourne un résumé."""
    manifest_b, sig, payload = parse_bundle(raw)
    man = validate(manifest_b, sig, payload, pubkey, current, state_dir, channel, edition() if edition_name is None and root == "/" else edition_name)
    key = load_enc_key(enc_key_path)
    if man.get("encrypted"):
        if key is None:
            raise ValueError("mise à jour chiffrée mais clé de déchiffrement absente de ce système")
        payload = decrypt_payload(payload, key)
    elif key is not None:
        raise ValueError("mise à jour non chiffrée refusée : ce système exige des mises à jour chiffrées")
    cur = local_build() if current is None else current
    backup = os.path.join(state_dir, f"backup-b{cur}-to-b{man['build']}")
    os.makedirs(backup, exist_ok=True)
    wanted = dict(man["files"])
    written: list[str] = []
    with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as t:
        members = {m.name: m for m in t.getmembers()}
        for name in wanted:                       # tout doit exister et correspondre AVANT d'écrire quoi que ce soit
            m = members.get(name)
            if m is None or not m.isfile():
                raise ValueError(f"fichier absent ou invalide dans l'archive : {name}")
            if sha256(t.extractfile(m).read()) != wanted[name]:  # type: ignore[union-attr]
                raise ValueError(f"somme de contrôle incorrecte : {name}")
        replaced: list[str] = []
        added = [n for n in wanted if not os.path.lexists(os.path.join(root, n))]
        for name in wanted:
            dest = os.path.join(root, name)
            if os.path.lexists(dest):
                if os.path.islink(dest):
                    raise ValueError(f"lien symbolique à la destination : {name}")
                b = os.path.join(backup, name)
                os.makedirs(os.path.dirname(b), exist_ok=True)
                shutil.copy2(dest, b)
                replaced.append(name)
        for name in man.get("removed", []):
            dest = os.path.join(root, name)
            if os.path.isfile(dest) and not os.path.islink(dest):
                b = os.path.join(backup, name)
                os.makedirs(os.path.dirname(b), exist_ok=True)
                shutil.copy2(dest, b)
                os.remove(dest)
        for name, m in members.items():
            if name not in wanted:
                continue
            dest = os.path.join(root, name)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            data = t.extractfile(m).read()  # type: ignore[union-attr]
            mode = 0o755 if (m.mode & 0o111) else 0o644      # jamais de setuid/setgid/écriture groupe
            fd, tmp = tempfile.mkstemp(dir=os.path.dirname(dest), prefix=".novara-ota-")
            with os.fdopen(fd, "wb") as fh:
                fh.write(data)
            os.chmod(tmp, mode)
            try:
                os.chown(tmp, 0, 0)
            except PermissionError:
                pass
            os.replace(tmp, dest)
            written.append(name)
    _update_trust(state_dir, man)
    state = {"build": man["build"], "previous_build": cur, "channel": man.get("channel", "beta"), "version": man.get("version", ""), "date": time.strftime("%Y-%m-%d %H:%M:%S"), "files": len(written),
             "replaced": replaced, "added": added, "backup": backup}
    os.makedirs(state_dir, exist_ok=True)
    hist = os.path.join(state_dir, "history.jsonl")
    with open(hist, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(state) + "\n")
    return state


def read_history(state_dir: str = STATE_DIR) -> list[dict]:
    """Mises à jour appliquées sur ce système (la plus récente en dernier)."""
    try:
        return [json.loads(l) for l in open(os.path.join(state_dir, "history.jsonl"), encoding="utf-8") if l.strip()]
    except (OSError, ValueError):
        return []


def _update_trust(state_dir: str, man: dict) -> None:
    """Après une application réussie : mémorise date d'émission, clés de rotation, révocations (collantes : jamais annulées par un retour arrière)."""
    st = trust_state(state_dir)
    if man.get("issued_at") is not None:
        st["last_issued"] = max(st["last_issued"], int(man["issued_at"]))
    for kid, pem in man.get("new_trusted_keys", {}).items():
        st["extra_keys"][kid] = pem
    for kid in man.get("revoke_keys", []):
        if kid not in st["revoked_keys"]:
            st["revoked_keys"].append(kid)
    for b in man.get("revoke_builds", []):
        if int(b) not in st["revoked_builds"]:
            st["revoked_builds"].append(int(b))
    _save_trust(state_dir, st)


def rollback(root: str = "/", state_dir: str = STATE_DIR) -> dict:
    """Restaure les fichiers sauvegardés par la dernière mise à jour appliquée."""
    hist = os.path.join(state_dir, "history.jsonl")
    try:
        lines = [json.loads(l) for l in open(hist, encoding="utf-8") if l.strip()]
    except OSError:
        raise ValueError("aucune mise à jour à annuler")
    if not lines:
        raise ValueError("aucune mise à jour à annuler")
    last = lines[-1]
    b = last["backup"]
    if not os.path.isdir(b) or os.path.realpath(b).startswith(os.path.realpath(state_dir) + os.sep) is False:
        raise ValueError("sauvegarde introuvable")
    restored = 0
    for base, _d, files in os.walk(b):
        for f in files:
            src = os.path.join(base, f)
            rel = os.path.relpath(src, b)
            if not safe_path(rel):
                continue
            dest = os.path.join(root, rel)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            shutil.copy2(src, dest)
            restored += 1
    removed_added = 0
    for name in last.get("added", []):                      # fichiers créés par la mise à jour : retirés
        dest = os.path.join(root, name)
        if safe_path(name) and os.path.isfile(dest) and not os.path.islink(dest):
            os.remove(dest)
            removed_added += 1
    with open(hist, "w", encoding="utf-8") as fh:
        for l in lines[:-1]:
            fh.write(json.dumps(l) + "\n")
    return {"restored": restored, "removed": removed_added, "from_build": last["build"], "to_build": last["previous_build"]}
