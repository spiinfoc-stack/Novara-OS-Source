"""Novara Update Publisher : publication signée des mises à jour (édition Novara OS Server uniquement).

Ce module ne contient AUCUN secret. La clé privée Ed25519 de publication est créée sur la machine Server, chiffrée
(PKCS#8, AES-256) par une phrase secrète saisie par l'administrateur, et n'est jamais présente dans une ISO Desktop.

Pipeline de publication (tout ou rien) :
 1 vérifier les fichiers · 2 vérifier la compatibilité · 3 tests · 4 construire l'archive · 5 manifeste · 6 SHA-256 ·
 7 chiffrer (selon la politique) · 8 signer (Ed25519) · 9 vérification finale (signature + application à blanc avec le code
 client) · 10 confirmation explicite · 11 envoi (brouillon puis publication) · 12 notes de version · 13 historique.
Une étape qui échoue arrête tout : rien n'est publié, le brouillon éventuel est supprimé, l'échec est journalisé.
"""

from __future__ import annotations

import gzip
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
from dataclasses import dataclass, field
from typing import Callable, Protocol

from . import ota_core

SERVER_DIR = "/var/lib/novara-server"
KEY_DIR = "/var/lib/novara-server/keys"
REPO = ota_core.REPO
STEPS = (
    "Vérification des fichiers", "Vérification de la compatibilité", "Tests", "Construction de l'archive", "Génération du manifeste",
    "Calcul des sommes SHA-256", "Chiffrement", "Signature Ed25519", "Vérification finale de la signature", "Confirmation explicite",
    "Envoi sur GitHub", "Publication des informations de version", "Enregistrement dans l'historique",
)
VERSION_RE = re.compile(r"^\d{1,3}\.\d{1,3}\.\d{1,3}(-[A-Za-z0-9.]{1,20})?$")
SEVERITIES = ("low", "moderate", "high", "critical")
MAX_FILES = 5000
MAX_PAYLOAD = ota_core.MAX_BYTES


class PublishError(Exception):
    def __init__(self, step: int, message: str):
        super().__init__(f"étape {step} ({STEPS[step - 1]}) : {message}")
        self.step, self.message = step, message


# ------------------------------------------------------------------------------------------------ clés
class KeyStore:
    """Clé de signature chiffrée sur disque (0600 root). « Non exportable » n'est pas garanti sans matériel dédié :
    la protection est le chiffrement par phrase secrète + les droits root ; l'idéal reste une clé hors ligne ou un jeton matériel."""

    def __init__(self, directory: str = KEY_DIR):
        self.dir = directory
        self.priv = os.path.join(directory, "signing-key.enc.pem")
        self.pub = os.path.join(directory, "signing-pub.pem")

    def exists(self) -> bool:
        return os.path.isfile(self.priv) and os.path.isfile(self.pub)

    def _run(self, cmd: list[str], passphrase: str, data: bytes | None = None) -> bytes:
        p = subprocess.run(cmd, input=(passphrase + "\n").encode() if data is None else None, capture_output=True, timeout=60, check=False)
        if p.returncode != 0:
            raise ValueError("opération de clé refusée (phrase secrète incorrecte ou clé illisible)")
        return p.stdout

    def generate(self, passphrase: str) -> str:
        if len(passphrase) < 12:
            raise ValueError("phrase secrète trop courte (12 caractères minimum)")
        if self.exists():
            raise ValueError("une clé de signature existe déjà : elle n'est jamais écrasée")
        os.makedirs(self.dir, mode=0o700, exist_ok=True)
        tmp = self.priv + ".new"
        try:
            self._run(["openssl", "genpkey", "-algorithm", "ed25519", "-aes-256-cbc", "-pass", "stdin", "-out", tmp], passphrase)
            os.chmod(tmp, 0o600)
            pub = self._run(["openssl", "pkey", "-in", tmp, "-passin", "stdin", "-pubout"], passphrase)
            open(self.pub, "wb").write(pub)
            os.replace(tmp, self.priv)
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
        return self.key_id()

    def key_id(self) -> str:
        return ota_core.key_id(open(self.pub, encoding="ascii").read())

    def public_pem(self) -> str:
        return open(self.pub, encoding="ascii").read()

    def sign(self, data: bytes, passphrase: str) -> bytes:
        with tempfile.TemporaryDirectory() as d:
            m, s = os.path.join(d, "m"), os.path.join(d, "s")
            open(m, "wb").write(data)
            self._run(["openssl", "pkeyutl", "-sign", "-inkey", self.priv, "-passin", "stdin", "-rawin", "-in", m, "-out", s], passphrase)
            return open(s, "rb").read()

    def backup(self, dest: str) -> dict:
        """Copie CHIFFRÉE de la clé (jamais en clair) + clé publique + somme de contrôle, vers un support que l'administrateur choisit."""
        os.makedirs(dest, exist_ok=True)
        out = {}
        for src in (self.priv, self.pub):
            t = os.path.join(dest, os.path.basename(src))
            shutil.copy2(src, t)
            os.chmod(t, 0o600)
            out[os.path.basename(src)] = hashlib.sha256(open(t, "rb").read()).hexdigest()
        open(os.path.join(dest, "SHA256SUMS"), "w", encoding="ascii").write("".join(f"{h}  {n}\n" for n, h in out.items()))
        return out

    def restore(self, src: str) -> str:
        """Restaure la clé depuis une sauvegarde : somme de contrôle vérifiée, clé chiffrée exigée, jamais d'écrasement d'une clé existante."""
        if self.exists():
            raise ValueError("une clé de signature existe déjà : elle n'est jamais écrasée")
        sums = {}
        try:
            for l in open(os.path.join(src, "SHA256SUMS"), encoding="ascii"):
                h, n = l.split()
                sums[n] = h
        except (OSError, ValueError):
            raise ValueError("sauvegarde illisible (SHA256SUMS manquant)") from None
        names = (os.path.basename(self.priv), os.path.basename(self.pub))
        for n in names:
            p = os.path.join(src, n)
            if n not in sums or not os.path.isfile(p) or hashlib.sha256(open(p, "rb").read()).hexdigest() != sums[n]:
                raise ValueError(f"sauvegarde corrompue ou incomplète : {n}")
        if "ENCRYPTED" not in open(os.path.join(src, names[0]), encoding="ascii", errors="replace").read(64):
            raise ValueError("la sauvegarde n'est pas chiffrée : refusée")
        os.makedirs(self.dir, mode=0o700, exist_ok=True)
        for n in names:
            shutil.copy2(os.path.join(src, n), os.path.join(self.dir, n))
            os.chmod(os.path.join(self.dir, n), 0o600)
        return self.key_id()

    def status(self, shipped_pubkey: str | None = None) -> dict:
        if not self.exists():
            return {"present": False, "encrypted": False, "key_id": "", "matches_shipped": False}
        head = open(self.priv, encoding="ascii", errors="replace").read(64)
        shipped = ""
        if shipped_pubkey and os.path.exists(shipped_pubkey):
            shipped = ota_core.key_id(open(shipped_pubkey, encoding="ascii").read())
        kid = self.key_id()
        return {"present": True, "encrypted": "ENCRYPTED" in head, "key_id": kid, "matches_shipped": bool(shipped) and shipped == kid,
                "mode": oct(os.stat(self.priv).st_mode & 0o777)}


# ------------------------------------------------------------------------------------------------ historique
class History:
    def __init__(self, directory: str = SERVER_DIR):
        os.makedirs(directory, exist_ok=True)
        self.path = os.path.join(directory, "history.jsonl")

    def entries(self) -> list[dict]:
        try:
            return [json.loads(l) for l in open(self.path, encoding="utf-8") if l.strip()]
        except OSError:
            return []

    def add(self, entry: dict) -> None:
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, sort_keys=True) + "\n")

    def published(self) -> list[dict]:
        return [e for e in self.entries() if e.get("status") == "published"]

    def last_build(self) -> int:
        return max([int(e.get("build", 0)) for e in self.published()] or [0])

    def summary(self) -> dict:
        pub = self.published()
        return {"count": len(pub), "failed": len(self.entries()) - len(pub), "last_build": self.last_build(),
                "last_version": pub[-1].get("version", "") if pub else "", "last_channel": pub[-1].get("channel", "") if pub else ""}


# ------------------------------------------------------------------------------------------------ envoi
class Uploader(Protocol):
    def publish(self, tag: str, name: str, notes: str, prerelease: bool, assets: dict[str, str]) -> str: ...


class DirUploader:
    """Dépôt local (tests, essai à blanc) : publication atomique par renommage d'un dossier de travail."""

    def __init__(self, root: str):
        self.root = root

    def publish(self, tag: str, name: str, notes: str, prerelease: bool, assets: dict[str, str]) -> str:
        os.makedirs(self.root, exist_ok=True)
        final = os.path.join(self.root, tag)
        if os.path.exists(final):
            raise ValueError(f"la publication {tag} existe déjà")
        tmp = tempfile.mkdtemp(dir=self.root, prefix=".draft-")
        try:
            for n, p in assets.items():
                shutil.copy2(p, os.path.join(tmp, n))
            json.dump({"tag_name": tag, "name": name, "body": notes, "prerelease": prerelease}, open(os.path.join(tmp, "release.json"), "w"))
            os.rename(tmp, final)
        finally:
            if os.path.exists(tmp):
                shutil.rmtree(tmp, ignore_errors=True)
        return "file://" + final


class GhUploader:
    """GitHub via la CLI `gh` (authentifiée par l'administrateur sur la machine Server) : brouillon → vérification → publication."""

    def __init__(self, repo: str = REPO):
        self.repo = repo

    def _gh(self, *args: str, timeout: int = 600) -> str:
        p = subprocess.run(["gh", *args], capture_output=True, text=True, timeout=timeout, check=False)
        if p.returncode != 0:
            raise ValueError((p.stderr or p.stdout).strip()[:300] or "échec de gh")
        return p.stdout

    def status(self) -> dict:
        try:
            out = self._gh("auth", "status", timeout=30)
            return {"connected": True, "detail": out.strip().splitlines()[0] if out.strip() else ""}
        except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
            return {"connected": False, "detail": str(exc)}

    def publish(self, tag: str, name: str, notes: str, prerelease: bool, assets: dict[str, str]) -> str:
        r = self.repo
        self._gh("release", "create", tag, "--repo", r, "--draft", "--title", name, "--notes", notes, *(["--prerelease"] if prerelease else []))
        try:
            self._gh("release", "upload", tag, "--repo", r, *assets.values())
            seen = json.loads(self._gh("release", "view", tag, "--repo", r, "--json", "assets"))["assets"]
            if {a["name"] for a in seen} != set(assets):
                raise ValueError("les fichiers envoyés ne correspondent pas à ce qui était prévu")
            self._gh("release", "edit", tag, "--repo", r, "--draft=false")
        except Exception:
            try:
                self._gh("release", "delete", tag, "--repo", r, "--yes", "--cleanup-tag")
            except (ValueError, OSError, subprocess.TimeoutExpired):
                pass
            raise
        return f"https://github.com/{r}/releases/tag/{tag}"


# ------------------------------------------------------------------------------------------------ publication
@dataclass
class ReleaseSpec:
    source_dir: str
    version: str
    build: int
    channel: str
    title: str
    description: str = ""
    news: list[str] = field(default_factory=list)
    fixes: list[str] = field(default_factory=list)
    known: list[str] = field(default_factory=list)
    instructions: str = ""
    severity: str = ""
    min_base_build: int = 0
    editions: list[str] = field(default_factory=lambda: ["desktop", "server"])
    encrypt_key_file: str = ""            # vide = non chiffré
    expires_days: int = 0
    test_cmd: list[str] = field(default_factory=list)
    revoke_keys: list[str] = field(default_factory=list)
    revoke_builds: list[int] = field(default_factory=list)
    new_trusted_keys: dict[str, str] = field(default_factory=dict)


def tag_for(channel: str, build: int) -> str:
    return {"beta": f"belgrade-beta-b{build}", "stable": f"belgrade-b{build}", "security": f"{ota_core.SECURITY_TAG_PREFIX}b{build}"}[channel]


def release_notes(spec: ReleaseSpec, manifest: dict) -> str:
    def block(title: str, items: list[str]) -> str:
        return f"\n### {title}\n" + "".join(f"- {i}\n" for i in items) if items else ""
    head = f"{spec.description}\n" if spec.description else ""
    sev = f"\n**Gravité : {spec.severity}**\n" if spec.channel == "security" else ""
    return (f"{head}{sev}{block('Nouveautés', spec.news)}{block('Corrections', spec.fixes)}{block('Problèmes connus', spec.known)}"
            + (f"\n### Instructions\n{spec.instructions}\n" if spec.instructions else "")
            + f"\n---\nVersion {spec.version} · build {spec.build} · canal {spec.channel}\n"
              f"Clé de signature : `{manifest['key_id']}` (Ed25519)\nSHA-256 de l'archive : `{manifest['archive_sha256']}`\n")


def collect_files(src: str) -> tuple[dict[str, bytes], dict[str, int]]:
    files: dict[str, bytes] = {}
    modes: dict[str, int] = {}
    if not os.path.isdir(src):
        raise ValueError("dossier source introuvable")
    for d, _dn, fs in os.walk(src):
        for f in fs:
            full = os.path.join(d, f)
            rel = os.path.relpath(full, src)
            if os.path.islink(full):
                raise ValueError(f"lien symbolique interdit : {rel}")
            if not ota_core.safe_path(rel):
                raise ValueError(f"chemin non autorisé : {rel}")
            data = open(full, "rb").read()
            if b"-----BEGIN " + b"PRIVATE KEY-----" in data or b"-----BEGIN ENCRYPTED " + b"PRIVATE KEY-----" in data:
                raise ValueError(f"clé privée détectée dans {rel} : publication refusée")
            files[rel] = data
            modes[rel] = 0o755 if os.stat(full).st_mode & 0o111 else 0o644
            if len(files) > MAX_FILES:
                raise ValueError("trop de fichiers")
    if not files:
        raise ValueError("aucun fichier à publier")
    return files, modes


def build_payload(files: dict[str, bytes], modes: dict[str, int]) -> bytes:
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as gz, tarfile.open(fileobj=gz, mode="w") as t:
        for name in sorted(files):
            ti = tarfile.TarInfo(name)
            ti.size, ti.mode, ti.mtime, ti.uid, ti.gid, ti.uname, ti.gname = len(files[name]), modes[name], 0, 0, 0, "root", "root"
            t.addfile(ti, io.BytesIO(files[name]))
    return buf.getvalue()


def _tree(root: str) -> dict[str, str]:
    out = {}
    for d, _dn, fs in os.walk(root):
        for f in fs:
            p = os.path.join(d, f)
            out[os.path.relpath(p, root)] = hashlib.sha256(open(p, "rb").read()).hexdigest()
    return out


def check_spec(spec: ReleaseSpec, history: History) -> None:
    if not VERSION_RE.match(spec.version):
        raise ValueError("numéro de version invalide (attendu : 1.1.0 ou 1.1.0-beta)")
    if spec.channel not in ota_core.CHANNELS:
        raise ValueError("canal inconnu")
    if not isinstance(spec.build, int) or spec.build <= 0:
        raise ValueError("numéro de build invalide")
    if spec.build <= history.last_build():
        raise ValueError(f"le build {spec.build} n'est pas supérieur au dernier build publié ({history.last_build()}) : rétrogradation refusée")
    if not spec.title.strip():
        raise ValueError("titre obligatoire")
    if spec.channel == "security" and spec.severity not in SEVERITIES:
        raise ValueError("canal security : la gravité (low, moderate, high, critical) est obligatoire")
    if spec.min_base_build >= spec.build or spec.min_base_build < 0:
        raise ValueError("build minimal de base incohérent")
    if not spec.editions or any(e not in ota_core.EDITIONS for e in spec.editions):
        raise ValueError("édition cible inconnue")
    if any(not re.fullmatch(r"[0-9a-f]{16}", k) for k in spec.revoke_keys):
        raise ValueError("identifiant de clé à révoquer invalide")


def publish(spec: ReleaseSpec, keys: KeyStore, passphrase: str, uploader: Uploader, history: History,
            confirm: Callable[[dict], bool], progress: Callable[[int, str, str], None] | None = None,
            edition_name: str | None = None, now: float | None = None, dry_run: bool = False) -> dict:
    """Exécute le pipeline ; retourne le résumé publié. Lève PublishError : dans ce cas RIEN n'est publié.
    `dry_run` : s'arrête après la vérification finale (étape 9), n'envoie rien et n'écrit pas l'historique."""
    prog = progress or (lambda i, n, s: None)
    t0 = time.time() if now is None else now
    step = 0

    def begin(i: int):
        nonlocal step
        step = i
        prog(i, STEPS[i - 1], "running")

    def done(i: int, detail: str = ""):
        prog(i, STEPS[i - 1], "ok" + (f": {detail}" if detail else ""))

    work = tempfile.mkdtemp(prefix="novara-publish-")
    try:
        if (ota_core.edition() if edition_name is None else edition_name) != "server":
            raise PublishError(1, "Novara Update Publisher n'est utilisable que sur l'édition Novara OS Server")
        if not keys.exists():
            raise PublishError(1, "aucune clé de signature : créez-la d'abord")
        begin(1)
        try:
            files, modes = collect_files(spec.source_dir)
        except ValueError as exc:
            raise PublishError(1, str(exc)) from None
        done(1, f"{len(files)} fichiers")
        begin(2)
        try:
            check_spec(spec, history)
        except ValueError as exc:
            raise PublishError(2, str(exc)) from None
        done(2)
        begin(3)
        if spec.test_cmd:
            try:
                p = subprocess.run(spec.test_cmd, cwd=spec.source_dir, capture_output=True, text=True, timeout=900, check=False)
            except (OSError, subprocess.TimeoutExpired) as exc:
                raise PublishError(3, f"tests impossibles : {exc}") from None
            if p.returncode != 0:
                raise PublishError(3, "tests en échec : " + (p.stdout + p.stderr)[-300:])
        done(3, "commande de test réussie" if spec.test_cmd else "application à blanc (étape 9)")
        begin(4)
        payload = build_payload(files, modes)
        if len(payload) > MAX_PAYLOAD:
            raise PublishError(4, "archive trop volumineuse")
        done(4, f"{len(payload)} octets")
        begin(5)
        manifest = {"build": spec.build, "version": spec.version, "channel": spec.channel, "title": spec.title,
                    "severity": spec.severity if spec.channel == "security" else "", "editions": sorted(spec.editions),
                    "min_base_build": spec.min_base_build, "commit": "", "date": time.strftime("%Y-%m-%d", time.gmtime(t0)),
                    "issued_at": int(t0), "key_id": keys.key_id(), "removed": [], "revoke_keys": sorted(spec.revoke_keys),
                    "revoke_builds": sorted(spec.revoke_builds), "new_trusted_keys": dict(spec.new_trusted_keys)}
        if spec.expires_days:
            manifest["expires_at"] = int(t0 + spec.expires_days * 86400)
        done(5)
        begin(6)
        manifest["files"] = {n: ota_core.sha256(d) for n, d in sorted(files.items())}
        done(6)
        begin(7)
        manifest["encrypted"] = bool(spec.encrypt_key_file)
        if spec.encrypt_key_file:
            k = ota_core.load_enc_key(spec.encrypt_key_file)
            if k is None:
                raise PublishError(7, "clé de chiffrement illisible")
            payload = ota_core.encrypt_payload(payload, k)
        manifest["archive_sha256"] = ota_core.sha256(payload)
        done(7, "AES-256-GCM" if spec.encrypt_key_file else "non chiffré (politique du canal)")
        begin(8)
        mb = json.dumps(manifest, indent=1, sort_keys=True).encode()
        try:
            sig = keys.sign(mb, passphrase)
        except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
            raise PublishError(8, str(exc)) from None
        done(8, manifest["key_id"])
        begin(9)
        pub_path = os.path.join(work, "pub.pem")
        open(pub_path, "w", encoding="ascii").write(keys.public_pem())
        if not ota_core.verify_signature(mb, sig, pub_path):
            raise PublishError(9, "la signature ne se vérifie pas avec la clé publique")
        raw = io.BytesIO()
        with tarfile.open(fileobj=raw, mode="w") as t:
            for name, data in (("manifest.json", mb), ("manifest.json.sig", sig), ("payload.tar.gz", payload)):
                ti = tarfile.TarInfo(name)
                ti.size = len(data)
                t.addfile(ti, io.BytesIO(data))
        sandbox, state = os.path.join(work, "root"), os.path.join(work, "state")
        os.makedirs(sandbox)
        try:                                                  # application à blanc avec le MÊME code que les clients
            for ed in spec.editions:
                shutil.rmtree(state, ignore_errors=True)
                ota_core.apply_bundle(raw.getvalue(), sandbox, pub_path, state, spec.build - 1, spec.encrypt_key_file or os.path.join(work, "none"),
                                      channel=spec.channel, edition_name=ed)
                if _tree(sandbox) != {n: ota_core.sha256(d) for n, d in files.items()}:
                    raise ValueError("l'arbre appliqué diffère des fichiers sélectionnés")
                ota_core.rollback(sandbox, state)
                if _tree(sandbox):
                    raise ValueError("le retour arrière ne restitue pas l'état initial")
        except (ValueError, OSError, KeyError) as exc:
            raise PublishError(9, f"application à blanc refusée : {exc}") from None
        done(9, "signature valide, application et retour arrière à blanc réussis")
        summary = {"version": spec.version, "build": spec.build, "channel": spec.channel, "title": spec.title, "files": len(files),
                   "bytes": len(payload), "encrypted": bool(spec.encrypt_key_file), "key_id": manifest["key_id"],
                   "archive_sha256": manifest["archive_sha256"], "severity": spec.severity}
        if dry_run:
            return dict(summary, status="dry-run")
        begin(10)
        if not confirm(summary):
            raise PublishError(10, "publication annulée par l'administrateur : rien n'a été envoyé")
        done(10)
        begin(11)
        outdir = os.path.join(work, "out")
        os.makedirs(outdir)
        assets = {}
        for suffix, data in (("tar.gz", payload), ("manifest.json", mb), ("manifest.json.sig", sig)):
            n = f"novara-update-b{spec.build}.{suffix}"
            open(os.path.join(outdir, n), "wb").write(data)
            assets[n] = os.path.join(outdir, n)
        notes = release_notes(spec, manifest)
        try:
            url = uploader.publish(tag_for(spec.channel, spec.build), f"{spec.title}", notes, spec.channel == "beta", assets)
        except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
            raise PublishError(11, f"envoi impossible, aucune publication valide : {exc}") from None
        done(11, url)
        begin(12)
        done(12, "notes de version publiées")
        begin(13)
        entry = dict(summary, status="published", url=url, date=time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(t0)))
        history.add(entry)
        done(13)
        return entry
    except PublishError as exc:
        prog(exc.step, STEPS[exc.step - 1], "failed: " + exc.message)
        history.add({"status": "failed", "build": spec.build, "version": spec.version, "channel": spec.channel, "step": exc.step,
                     "error": exc.message, "date": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(t0))})
        raise
    finally:
        shutil.rmtree(work, ignore_errors=True)
