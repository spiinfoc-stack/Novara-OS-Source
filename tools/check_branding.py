#!/usr/bin/env python3
"""Détecte les références visuelles d'origine (Kubuntu, KDE, Plasma, Ubuntu, Breeze, Calamares) dans les textes VISIBLES des sources Novara.

Textes visibles examinés : Name/Comment/GenericName/Keywords des .desktop, textes des .qml (text:, title:, placeholderText:), <text> des .svg,
métadonnées de plasmoïdes/thèmes (Name, Comment), branding de l'installateur (strings, slides), chaînes _() des applications Novara.
Ne sont PAS examinés (composants techniques ou mentions légales) : noms de paquets, identifiants org.kde.*, chemins, commandes Exec, licences.
Les exceptions justifiées sont dans tools/branding-allow.txt (une par ligne : <fichier-ou-motif>|<extrait>|<raison>).

Sortie : liste des violations ; code de retour 1 s'il y en a."""
import glob
import json
import os
import re
import sys

REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
WORDS = re.compile(r"\b(kubuntu|kde|plasma|ubuntu|breeze|calamares|canonical)\b", re.I)
KEYS = re.compile(r"^(Name|GenericName|Comment|Keywords)(\[[^\]]+\])?\s*=\s*(.*)$")


def allowed() -> list[tuple[str, str]]:
    out = []
    p = os.path.join(REPO, "tools/branding-allow.txt")
    if os.path.exists(p):
        for l in open(p, encoding="utf-8"):
            if l.strip() and not l.startswith("#"):
                parts = l.rstrip("\n").split("|")
                out.append((parts[0], parts[1]))
    return out


def visible_texts(path: str):
    rel = os.path.relpath(path, REPO)
    try:
        text = open(path, encoding="utf-8").read()
    except (OSError, UnicodeDecodeError):
        return
    if path.endswith(".desktop"):
        for l in text.splitlines():
            m = KEYS.match(l)
            if m:
                yield rel, m.group(3)
    elif path.endswith(".qml"):
        for m in re.finditer(r'(?:text|title|placeholderText|toolTip|Text)\s*:\s*(?:i18n\w*\()?"([^"]*)"', text):
            yield rel, m.group(1)
    elif path.endswith(".svg"):
        for m in re.finditer(r"<text[^>]*>([^<]*)</text>", text):
            yield rel, m.group(1)
    elif os.path.basename(path) in ("metadata.json", "metadata.desktop"):
        try:
            d = json.loads(text)
            kp = d.get("KPlugin", {})
            for k in ("Name", "Description"):
                if kp.get(k):
                    yield rel, kp[k]
        except ValueError:
            for l in text.splitlines():
                m = KEYS.match(l)
                if m:
                    yield rel, m.group(3)
    elif path.endswith(".desc") or path.endswith("branding.desc"):
        for m in re.finditer(r'^\s*(?:productName|shortProductName|version|shortVersion|versionedName|shortVersionedName|bootloaderEntryName|productUrl|supportUrl|releaseNotesUrl|knownIssuesUrl|donateUrl|welcomeStyleCalamares)\s*:\s*(.*)$', text, re.M):
            yield rel, m.group(1)
        for m in re.finditer(r'^\s*(?:welcome|installationCompleted|\w+Title)\s*:\s*"?(.*?)"?$', text, re.M):
            yield rel, m.group(1)


def violations() -> list[str]:
    allow = allowed()
    found: list[str] = []
    sys.path.insert(0, os.path.join(REPO, "tools"))
    import extract_strings
    for s in extract_strings.extract():
        if WORDS.search(s):
            found.append(f"chaîne _() : {s}")
    roots = ["overlay", "installer", "server"]
    for r in roots:
        for d, _dn, fs in os.walk(os.path.join(REPO, r)):
            for f in fs:
                for rel, txt in visible_texts(os.path.join(d, f)) or ():
                    if WORDS.search(txt):
                        found.append(f"{rel} : {txt}")
    out = []
    for v in found:
        if any(pat in v.split(" : ")[0] and frag in v for pat, frag in allow):
            continue
        out.append(v)
    return sorted(set(out))


if __name__ == "__main__":
    v = violations()
    for l in v:
        print(l)
    print(f"{len(v)} référence(s) d'origine visible(s)")
    sys.exit(1 if v else 0)
