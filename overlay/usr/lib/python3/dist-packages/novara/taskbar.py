"""Barre des tâches Novara (style Windows 11, identité Novara) : génération du script de disposition Plasma."""

from __future__ import annotations

import json
import os
import shutil
import re

from . import settings
from .runner import Result, run

LAYOUT_TEMPLATE = "/usr/share/novara/layout/novara-layout.js"
LAUNCHER_APPLET = "org.novara.launcher"


def desktop_exists(name: str, apps_dir: str | None = "/usr/share/applications") -> bool:
    """Une application épinglée absente (ex. Firefox non installé) donnerait une icône vide : on l'ignore."""
    return apps_dir is None or os.path.exists(os.path.join(apps_dir, name))


def render(template: str, tb: dict, location: str | None = None, apps_dir: str | None = None) -> str:
    """Remplace les marqueurs @…@ du modèle par les réglages validés."""
    tb = settings.validate({"taskbar": tb})["taskbar"]
    launchers = [f"applications:{d}" for d in tb["pinned"] if desktop_exists(d, apps_dir)]
    rep = {
        "@LOCATION@": location if location in ("bottom", "top") else tb["position"],
        "@HEIGHT@": str(tb["height"]),
        "@HIDING@": "autohide" if tb["hiding"] == "autohide" else "none",
        "@ALIGN@": tb["align"],
        "@LAYOUT@": tb["layout"],
        "@SLOTS@": str(tb["slots"]),
        "@SEARCH@": "true" if tb["search_label"] else "false",
        "@DATE@": "true" if tb["show_date"] else "false",
        "@OPACITY@": tb["opacity"],
        "@LAUNCHERS@": json.dumps(launchers),
    }
    for k, v in rep.items():
        template = template.replace(k, v)
    return template


def panel_ids(appletsrc_text: str) -> list[int]:
    """Identifiants des conteneurs « panneau » d'un fichier plasma-org.kde.plasma.desktop-appletsrc."""
    ids, cur = [], None
    for line in appletsrc_text.splitlines():
        m = re.match(r"^\[Containments\]\[(\d+)\]$", line.strip())
        if m:
            cur = int(m.group(1))
        elif line.startswith("["):
            cur = None
        elif cur is not None and line.strip() == "plugin=org.kde.panel" and cur not in ids:
            ids.append(cur)
    return ids


def pinned_from_appletsrc(text: str) -> list[str] | None:
    """Applications épinglées dans le gestionnaire de tâches de Plasma (clic droit « Épingler »), dans l'ordre affiché.
    None si aucun gestionnaire de tâches n'est trouvé (rien n'est alors modifié)."""
    kinds: dict[str, str] = {}
    found: list[str] | None = None
    sec = ""
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("["):
            sec = line
            continue
        if line.startswith("plugin=") and re.match(r"^\[Containments\]\[\d+\]\[Applets\]\[\d+\]$", sec):
            kinds[sec] = line[7:]
        m = re.match(r"^(\[Containments\]\[\d+\]\[Applets\]\[\d+\])\[Configuration\]\[General\]$", sec)
        if m and line.startswith("launchers="):
            if kinds.get(m.group(1)) == "org.kde.plasma.icontasks" or m.group(1) not in kinds:
                found = [x.split(":", 1)[1] for x in line[10:].split(",") if x.startswith("applications:") and x.endswith(".desktop")]
    return found


def floating_commands(ids: list[int]) -> list[list[str]]:
    """Commandes kwriteconfig5 activant le mode flottant natif de Plasma 5.27 (plasmashellrc, [PlasmaViews][Panel <id>] floating=1)."""
    return [["kwriteconfig5", "--file", "plasmashellrc", "--group", "PlasmaViews", "--group", f"Panel {i}", "--key", "floating", "1"] for i in ids]


def enable_floating(expected: int = 4, appletsrc: str | None = None, wait_s: float = 25.0) -> list[int]:
    """Attend que plasmashell ait écrit les panneaux, puis les passe en flottant et relance le shell pour qu'il les relise."""
    import time
    from . import tint
    appletsrc = appletsrc or os.path.expanduser("~/.config/plasma-org.kde.plasma.desktop-appletsrc")
    ids: list[int] = []
    end = time.time() + wait_s
    while time.time() < end:
        try:
            ids = panel_ids(open(appletsrc, encoding="utf-8").read())
        except OSError:
            ids = []
        if len(ids) >= expected:
            break
        time.sleep(1)
    ids = sorted(ids)[-expected:]
    for cmd in floating_commands(ids):
        run(cmd)
    if ids:
        tint._reload_shell()
        time.sleep(3)
        shell_ready(wait_s=90.0)      # rend la main seulement quand le shell est revenu (ou après 90 s)
    return ids


MAX_STARTS = 5          # relances automatiques tolérées ...
START_WINDOW = 600      # ... par fenêtre de 10 minutes : au-delà on n'insiste pas (pas de boucle de redémarrage)


def shell_env() -> dict:
    """Environnement d'un plasmashell relancé : jamais celui d'un outil hors écran (QT_QPA_PLATFORM=offscreen donnerait un shell vivant mais invisible)."""
    ensure_session_env()
    env = dict(os.environ)
    if env.get("QT_QPA_PLATFORM", "") in ("offscreen", "minimal", "vnc"):
        env.pop("QT_QPA_PLATFORM", None)
    return env


def start_shell_once() -> str:
    """Lance plasmashell SEULEMENT si aucun n'existe, sous verrou (le garde, apply() et tint._reload_shell ne peuvent pas en lancer deux).
    Retourne « started », « running », « limit » (trop de relances récentes : problème persistant) ou « error »."""
    import fcntl, subprocess, time
    uid = str(os.getuid())
    try:
        os.makedirs(STATE_DIR, exist_ok=True)
        lock = open(os.path.join(STATE_DIR, "shell.lock"), "w")
        fcntl.flock(lock, fcntl.LOCK_EX)
    except OSError:
        return "error"
    try:
        if subprocess.run(["pgrep", "-u", uid, "-x", "plasmashell"], capture_output=True).returncode == 0:
            return "running"
        now = time.time()
        hist = (_read_state("shell-starts.json") or {}).get("t", [])
        hist = [t for t in hist if now - t < START_WINDOW]
        if len(hist) >= MAX_STARTS:
            _log(f"plasmashell absent mais {len(hist)} relances en {START_WINDOW // 60} min : abandon (problème persistant)")
            return "limit"
        _write_state("shell-starts.json", {"t": hist + [now]})
        try:
            shell_log = os.path.expanduser("~/.cache/novara-plasmashell.log")
            os.makedirs(os.path.dirname(shell_log), exist_ok=True)
            out = open(shell_log, "ab")      # sortie du shell relancé
            subprocess.Popen(["plasmashell"], stdin=subprocess.DEVNULL, stdout=out, stderr=out, start_new_session=True, env=shell_env())
        except OSError as exc:
            _log(f"relance de plasmashell impossible : {exc}")
            return "error"
        _log("plasmashell relancé")
        time.sleep(2)                       # laisse le processus apparaître avant de libérer le verrou
        return "started"
    finally:
        lock.close()


def ensure_session_env() -> None:
    """Complète l'environnement graphique manquant (appelé depuis un outil lancé hors de la session : garde, test, terminal distant)."""
    import glob
    uid = os.getuid()
    if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        socks = sorted(glob.glob("/tmp/.X11-unix/X*"))
        if socks:
            os.environ["DISPLAY"] = ":" + socks[0].rsplit("X", 1)[1]
    os.environ.setdefault("XDG_RUNTIME_DIR", f"/run/user/{uid}")
    os.environ.setdefault("DBUS_SESSION_BUS_ADDRESS", f"unix:path=/run/user/{uid}/bus")


def shell_process() -> bool:
    import subprocess
    return subprocess.run(["pgrep", "-u", str(os.getuid()), "-x", "plasmashell"], capture_output=True).returncode == 0


def shell_name_owned() -> bool:
    """Le nom D-Bus du shell est-il détenu ? Lecture de la liste des noms : contrairement à un appel de méthode, elle ne PROVOQUE JAMAIS
    l'activation automatique de plasmashell par le bus (lancé alors avec un environnement incomplet, hors de notre contrôle)."""
    from .controls import resolve
    r = run(resolve(["qdbus"]))
    return r.ok and any(line.strip() == "org.kde.plasmashell" for line in r.stdout.splitlines())


def shell_ready(wait_s: float = 60.0, start_if_missing: bool = True) -> bool:
    """Prêt = un processus plasmashell existe ET son nom D-Bus est détenu ET la méthode de script répond.
    Sans processus depuis plus de 5 s (hors redémarrage voulu, qui relance lui-même plus vite), une relance contrôlée est faite."""
    import time
    from .controls import resolve
    ensure_session_env()
    if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        _log("shell_ready : aucun affichage graphique, vérification ignorée")
        return True
    end, gone_since, last = time.time() + wait_s, None, None
    while time.time() < end:
        alive, owned = shell_process(), shell_name_owned()
        state = (alive, owned)
        if state != last:
            last = state
            _log(f"shell_ready : processus={alive} nom-dbus={owned} DISPLAY={os.environ.get('DISPLAY')}")
        if alive and owned and run(resolve(["qdbus", "org.kde.plasmashell", "/PlasmaShell", "evaluateScript", "var novaraPing = 1;"])).ok:
            return True
        if alive:
            gone_since = None
        else:
            gone_since = gone_since or time.time()
            if start_if_missing and time.time() - gone_since > 5:
                if start_shell_once() == "limit":
                    return False
                gone_since = None
        time.sleep(1)
    _log(f"shell_ready : abandon après {wait_s:.0f} s")
    return False


STATE_DIR = os.path.expanduser("~/.config/novara")
LASTGOOD = "taskbar-lastgood.json"      # dernière disposition dont le résultat a été VÉRIFIÉ (nombre de panneaux présents dans plasmashell)
PENDING = "taskbar-pending.json"        # présent pendant un changement : s'il reste après un plantage, la session suivante restaure
LOG = os.path.join(os.path.expanduser("~/.cache"), "novara-shell.log")


def _log(msg: str) -> None:
    """Journal du shell et des changements de disposition (fourni dans les rapports)."""
    import time
    try:
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}\n")
    except OSError:
        pass


def _state(name: str) -> str:
    return os.path.join(STATE_DIR, name)


def _write_state(name: str, data: dict) -> None:
    try:
        os.makedirs(STATE_DIR, exist_ok=True)
        tmp = _state(name) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(tmp, _state(name))
    except OSError:
        pass


def _read_state(name: str) -> dict | None:
    try:
        with open(_state(name), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


def _drop_state(name: str) -> None:
    try:
        os.remove(_state(name))
    except OSError:
        pass


def expected_panels(tb: dict) -> int:
    return 1 if tb.get("layout") in ("single", "bar") else 4


def panel_windows(tree: str) -> int:
    """Compte les fenêtres de panneau de plasmashell dans la sortie de `xwininfo -root -tree` (barre : 30 à 100 px de haut, au moins 100 px de large)."""
    seen = set()
    for line in tree.splitlines():
        if '"plasmashell"' not in line:
            continue
        m = re.search(r"(\d+)x(\d+)\+(-?\d+)\+(-?\d+)\s+\+(-?\d+)\+(-?\d+)\s*$", line)
        if m:
            w, h = int(m.group(1)), int(m.group(2))
            if 30 <= h <= 100 and w >= 100:
                seen.add((m.group(1), m.group(2), m.group(5), m.group(6)))
    return len(seen)


def panel_count() -> int | None:
    """Nombre de panneaux VISIBLES (fenêtres X11 de plasmashell) ; à défaut D-Bus ; None si inconnu.
    Un shell vivant mais sans fenêtre de panneau (ex. lancé hors écran) compte donc 0 et déclenche la restauration."""
    from .controls import resolve
    if shutil.which("xwininfo") and os.environ.get("DISPLAY"):
        x = run(["xwininfo", "-root", "-tree"])
        if x.ok:
            return panel_windows(x.stdout)
    if not shell_name_owned():
        return None
    r = run(resolve(["qdbus", "org.kde.plasmashell", "/PlasmaShell", "evaluateScript", "var n = panels().length; print(n); n"]))
    if r.ok:
        m = re.search(r"\b(\d+)\b", r.stdout or "")
        if m:
            return int(m.group(1))
    return None


def verified(tb: dict) -> bool:
    """La disposition est bien en place : le shell répond ET (quand le comptage est possible) le bon nombre de panneaux existe, stable sur deux lectures.
    Un comptage impossible n'est jamais un échec : on se contente alors d'un shell vivant et réactif (consigné dans le journal)."""
    import time
    if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        return True
    want = expected_panels(tb)
    if not shell_ready(wait_s=90.0):
        return False
    stable, end, unknown = 0, time.time() + 60, 0
    while time.time() < end:
        n = panel_count()
        if n is None:
            unknown += 1
            if unknown >= 3:
                _log("comptage des panneaux indisponible : shell vivant et réactif accepté")
                return True
        else:
            stable = stable + 1 if n == want else 0
            if stable >= 2:
                return True
        time.sleep(2)
    _log(f"panneaux attendus : {want}, vus : {panel_count()}")
    return False


CONF_FILES = ("plasma-org.kde.plasma.desktop-appletsrc", "plasmashellrc")


def backup_config() -> None:
    """Copie la configuration du bureau d'une disposition VÉRIFIÉE : base de la récupération complète si le shell ne repart plus."""
    import shutil as sh
    try:
        dst = os.path.join(STATE_DIR, "lastgood")
        os.makedirs(dst, exist_ok=True)
        for name in CONF_FILES:
            src = os.path.expanduser("~/.config/" + name)
            if os.path.exists(src):
                sh.copy2(src, os.path.join(dst, name))
    except OSError as exc:
        _log(f"sauvegarde de la configuration impossible : {exc}")


def config_sane(path: str | None = None) -> bool:
    """Le fichier de configuration des panneaux est-il lisible ? (octets nuls, lignes qui ne sont ni section, ni clé=valeur, ni commentaire : refusé)
    Plasma regénère alors une configuration PAR DÉFAUT (fond d'écran compris) : on restaure la sauvegarde AVANT de lancer le shell."""
    path = path or os.path.expanduser("~/.config/plasma-org.kde.plasma.desktop-appletsrc")
    try:
        raw = open(path, "rb").read()
    except OSError:
        return False
    if b"\0" in raw or not raw.strip():
        return False
    text = raw.decode("utf-8", "replace")
    if "[Containments]" not in text:
        return False
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith(("#", ";")) and not (line.startswith("[") and line.endswith("]")) and "=" not in line:
            return False
    return True


def restore_config_if_broken() -> bool:
    """Avant tout lancement du shell : configuration illisible -> retour à la dernière configuration vérifiée (jamais de suppression des préférences)."""
    import shutil as sh
    if config_sane():
        return False
    bak = os.path.join(STATE_DIR, "lastgood", "plasma-org.kde.plasma.desktop-appletsrc")
    dst = os.path.expanduser("~/.config/plasma-org.kde.plasma.desktop-appletsrc")
    if not os.path.exists(bak):
        _log("configuration des panneaux illisible et aucune sauvegarde : Plasma reconstruira une configuration par défaut")
        return False
    try:
        if os.path.exists(dst):
            sh.copy2(dst, dst + ".broken")
        sh.copy2(bak, dst)
        _log("configuration des panneaux illisible : dernière configuration vérifiée restaurée avant le lancement du shell")
        return True
    except OSError as exc:
        _log(f"restauration de la configuration impossible : {exc}")
        return False


def hard_recover() -> bool:
    """Le shell ne repart pas (configuration corrompue par un arrêt brutal ?) : arrêt complet, retour à la dernière configuration vérifiée
    (à défaut, la configuration des panneaux est écartée pour que Plasma reconstruise une disposition par défaut), puis relance contrôlée."""
    import shutil as sh
    import subprocess
    import time
    _log("récupération complète : arrêt du shell et retour à la dernière configuration vérifiée")
    subprocess.run(["pkill", "-9", "-u", str(os.getuid()), "-x", "plasmashell"], capture_output=True)
    time.sleep(2)
    for name in CONF_FILES:
        dst = os.path.expanduser("~/.config/" + name)
        bak = os.path.join(STATE_DIR, "lastgood", name)
        try:
            if os.path.exists(bak):
                sh.copy2(bak, dst)
                _log(f"configuration restaurée : {name}")
            elif name.endswith("appletsrc") and os.path.exists(dst):
                os.replace(dst, dst + ".broken")
                _log(f"configuration écartée : {name} (sauvegardée en .broken)")
        except OSError as exc:
            _log(f"récupération : {name} : {exc}")
    _drop_state("shell-starts.json")
    start_shell_once()
    return shell_ready(wait_s=90.0, start_if_missing=False)


def _apply_raw(tb: dict, template_path: str) -> Result:
    from .controls import resolve
    try:
        script = render(open(template_path, encoding="utf-8").read(), tb, apps_dir="/usr/share/applications")
    except OSError as exc:
        return Result(False, 1, "", str(exc))
    shell_ready()      # le shell peut être en cours de redémarrage (changement précédent) : on attend qu'il réponde
    res = run(resolve(["qdbus", "org.kde.plasmashell", "/PlasmaShell", "evaluateScript", script]))
    for _retry in range(3):          # shell encore en initialisation : méthode pas encore exportée
        if res.ok or "Cannot find" not in res.stderr:
            break
        import time
        time.sleep(4)
        res = run(resolve(["qdbus", "org.kde.plasmashell", "/PlasmaShell", "evaluateScript", script]))
    if not res.ok:
        _log(f"evaluateScript : code {res.returncode} stderr={res.stderr.strip()[:300]!r} stdout={res.stdout.strip()[:300]!r}")
    if res.ok and (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        enable_floating(expected=expected_panels(tb))
    return res


def _restore(failed: str, template_path: str = LAYOUT_TEMPLATE) -> str:
    """Remet la dernière disposition fonctionnelle (puis, à défaut, la barre alignée à droite, la plus simple : un seul panneau). Les épinglages actuels sont conservés."""
    conf = settings.load()
    pins = list(conf["taskbar"].get("pinned", []))
    cands = []
    good = _read_state(LASTGOOD)
    if good:
        cands.append(("dernière disposition fonctionnelle", good))
    fallback = dict(conf["taskbar"])
    fallback["style"] = "bar"
    cands.append(("barre alignée à droite de secours", fallback))
    for label, tb in cands:
        tb = dict(tb)
        tb["pinned"] = pins
        try:
            tb = settings.validate({"taskbar": tb})["taskbar"]
        except Exception:        # noqa: BLE001 - un état illisible ne doit pas empêcher la restauration suivante
            continue
        _log(f"restauration ({label}) après l'échec de {failed} : style={tb.get('style')} layout={tb.get('layout')}")
        _apply_raw(tb, LAYOUT_TEMPLATE)
        if verified(tb):
            conf = settings.load()
            conf["taskbar"] = tb
            try:
                settings.save(conf)
            except OSError:
                pass
            _write_state(LASTGOOD, tb)
            return label
    return ""


def apply(tb: dict | None = None, template_path: str = LAYOUT_TEMPLATE) -> Result:
    """Applique la disposition à plasmashell, VÉRIFIE le résultat et restaure automatiquement la dernière disposition fonctionnelle en cas d'échec."""
    tb = dict(tb or settings.load()["taskbar"])
    # conserve les applications épinglées/désépinglées directement dans la barre (clic droit) : elles ne sont jamais perdues au changement de disposition
    try:
        live = pinned_from_appletsrc(open(os.path.expanduser("~/.config/plasma-org.kde.plasma.desktop-appletsrc"), encoding="utf-8").read())
    except OSError:
        live = None
    if live is not None:
        live = live + [p for p in tb.get("pinned", []) if p not in live and not desktop_exists(p)]   # garde les épinglages d'applications non installées
        tb["pinned"] = live
    try:       # les épinglages demandés sont enregistrés AVANT tout changement : une restauration ne les perd jamais
        conf = settings.load()
        conf["taskbar"]["pinned"] = list(tb.get("pinned", []))
        settings.save(conf)
    except OSError:
        pass
    _write_state(PENDING, {"target": tb.get("style"), "layout": tb.get("layout")})
    _log(f"application : style={tb.get('style')} layout={tb.get('layout')}")
    res = _apply_raw(tb, template_path)
    if res.ok and verified(tb):
        _write_state(LASTGOOD, tb)
        backup_config()
        _drop_state(PENDING)
        _log("application vérifiée : " + str(expected_panels(tb)) + " panneau(x)")
        return res
    reason = res.error or "le nombre de panneaux attendu n'est pas atteint"
    _log(f"ÉCHEC de la disposition {tb.get('style')} : {reason}")
    back = _restore(str(tb.get("style")))
    if not back and hard_recover():
        back = _restore(str(tb.get("style")))
    _drop_state(PENDING)
    if back:
        return Result(False, 3, "", f"{reason} — {back} restaurée")
    return Result(False, 4, "", f"{reason} — restauration impossible")


def _layout_matches_last_good() -> bool:
    """La disposition affichée correspond-elle à la dernière disposition vérifiée ? On attend que les panneaux aient fini de se construire
    (jusqu'à 60 s) avant de conclure à une différence : un comptage pris trop tôt ne doit jamais déclencher une restauration inutile.
    Aucun historique, ou comptage impossible = on ne touche à rien."""
    good = _read_state(LASTGOOD)
    if not good:
        return True
    if panel_count() is None:
        return True
    return verified(good)


def heal(reason: str = "arrêt du shell") -> str:
    """Remet un bureau fonctionnel : relance contrôlée, récupération complète si le shell ne repart pas, puis retour à la dernière disposition vérifiée
    si le shell est revenu avec une autre disposition (configuration abîmée par l'arrêt brutal) ou si un changement avait été interrompu."""
    _log(f"remise en état ({reason})")
    restore_config_if_broken()
    start_shell_once()
    if not shell_ready(wait_s=90.0):
        _log("le shell ne répond pas après la relance : récupération complète")
        if not hard_recover():
            _log("récupération complète sans effet")
            return "shell-absent"
    if _read_state(PENDING):
        _log("changement de disposition interrompu détecté : restauration")
        back = _restore("changement interrompu")
        _drop_state(PENDING)
        return "restaure" if back else "echec"
    if not _layout_matches_last_good():
        _log("la disposition affichée ne correspond pas à la dernière disposition vérifiée : restauration")
        back = _restore("disposition différente après " + reason)
        return "restaure" if back else "echec"
    return "ok"


def recover_if_needed() -> str:
    """Appelé à chaque ouverture de session : relance plasmashell s'il a disparu et termine un changement interrompu par un plantage."""
    ensure_session_env()
    if not shell_process():
        return heal("shell absent à l'ouverture de session")
    if not shell_ready(wait_s=60.0):
        return heal("shell présent mais sans réponse")
    if _read_state(PENDING):
        _log("changement de disposition interrompu détecté : restauration")
        back = _restore("changement interrompu")
        _drop_state(PENDING)
        return "restaure" if back else "echec"
    return "ok"


def watch(poll: float = 3.0, missing_polls: int = 2, stop=None, sleep=None) -> None:
    """Surveillance de session : si plasmashell reste absent plus de poll x missing_polls secondes (un redémarrage voulu est plus court), remise en état.
    Un seul lanceur existe (verrou + limite de relances) : plusieurs gardes ne peuvent pas créer de doublon."""
    import time
    sleep = sleep or time.sleep
    missing, since_backup = 0, 0.0
    while not (stop and stop()):
        if shell_process():
            missing = 0
            since_backup += poll
            if since_backup >= 300 and config_sane() and not _read_state(PENDING):      # sauvegarde régulière d'une configuration saine (fond d'écran, épinglages…)
                since_backup = 0.0
                backup_config()
        else:
            missing += 1
            if missing >= missing_polls:
                missing = 0
                try:
                    heal("plasmashell absent")
                except Exception as exc:        # noqa: BLE001 - la surveillance ne doit jamais s'arrêter
                    _log(f"surveillance : {exc}")
        sleep(poll)


def installed_apps(app_dir: str = "/usr/share/applications") -> list[str]:
    """Identifiants .desktop proposés à l'épinglage (entrées visibles uniquement)."""
    out = []
    try:
        for name in sorted(os.listdir(app_dir)):
            if not name.endswith(".desktop"):
                continue
            try:
                txt = open(os.path.join(app_dir, name), encoding="utf-8", errors="replace").read()
            except OSError:
                continue
            if "NoDisplay=true" in txt or "Hidden=true" in txt or "Type=Application" not in txt:
                continue
            out.append(name)
    except OSError:
        pass
    return out
