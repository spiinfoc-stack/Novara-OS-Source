#!/bin/bash
# Test fonctionnel EXÉCUTÉ DANS LA VM, sur le système installé, après la première connexion de l'utilisateur de test.
# Injecté par tests/vm/install_test.py (uniquement sur le disque de test jetable). Sortie : port série /dev/ttyS0 -> journal CI.
# Les lignes « CHECK <nom> PASS|FAIL|SKIP » sont exploitées par l'hôte ; « NOVARA-SHOT <nom> » demande une capture d'écran.
exec > /dev/ttyS0 2>&1
USER_NAME="${1:-testnovara}"
UIDN="$(id -u "$USER_NAME")"
echo "=====NOVARA-VMTEST-BEGIN====="
[ -f /var/lib/novara-vmtest/stage2 ] && echo "NOVARA-STAGE2-START"
date -u

PF=0; FF=0
chk() { # chk <nom> <commande...> : PASS si la commande réussit
  local name="$1"; shift
  if out="$("$@" 2>&1)"; then echo "CHECK $name PASS"; PF=$((PF+1)); else echo "CHECK $name FAIL :: $(echo "$out" | head -3 | tr '\n' ' ')"; FF=$((FF+1)); fi
}
shot() {
  type keep_screen_on >/dev/null 2>&1 && keep_screen_on; echo "NOVARA-SHOT $1"; sleep "${2:-8}"; }

# --- attendre la session graphique de l'utilisateur
for _ in $(seq 1 150); do pgrep -u "$USER_NAME" plasmashell >/dev/null && break; sleep 2; done
PID="$(pgrep -u "$USER_NAME" plasmashell | head -1)"
if [ -z "$PID" ]; then echo "CHECK session-plasma FAIL :: plasmashell absent"; echo "=====NOVARA-VMTEST-END====="; exit 0; fi
echo "CHECK session-plasma PASS"
sleep 45   # laisser le bureau se stabiliser (autostarts, démon de notifications)
# hygiène du banc de test (jamais du produit) : l'écran de verrouillage automatique masquait le bureau sur les captures
U kwriteconfig5 --file kscreenlockerrc --group Daemon --key Autolock false 2>/dev/null; U kwriteconfig5 --file kscreenlockerrc --group Daemon --key LockOnResume false 2>/dev/null
loginctl unlock-sessions 2>/dev/null

# variables de session mémorisées : elles restent disponibles quand plasmashell est volontairement tué par un test
for _v in DISPLAY XAUTHORITY LANG; do export "PENV_$_v=$(tr '\0' '\n' < "/proc/$PID/environ" | grep "^$_v=" | head -1 | cut -d= -f2-)"; done
penv() {
  [ -d "/proc/$PID" ] || PID="$(pgrep -u "$USER_NAME" -x plasmashell | head -1)"
  if [ -n "$PID" ] && [ -r "/proc/$PID/environ" ]; then v="$(tr '\0' '\n' < "/proc/$PID/environ" | grep "^$1=" | head -1 | cut -d= -f2-)"; [ -n "$v" ] && { echo "$v"; return; }; fi
  eval "echo \"\$PENV_$1\""
}
U() { runuser -u "$USER_NAME" -- env DISPLAY="$(penv DISPLAY)" XAUTHORITY="$(penv XAUTHORITY)" XDG_RUNTIME_DIR="/run/user/$UIDN" \
        DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$UIDN/bus" HOME="/home/$USER_NAME" LANG="$(penv LANG)" "$@"; }
keep_screen_on() { U xset s off -dpms s noblank 2>/dev/null; U xset dpms force on 2>/dev/null; loginctl unlock-sessions 2>/dev/null; }

close_all_gui() { pkill -u "$USER_NAME" -f '/usr/bin/novara-(settings|menu|quick|control-center|security|monitor|files|notifications|devtools|debug|users|recovery|updater|store|sysinfo|welcome)' 2>/dev/null; rm -f /run/user/$UIDN/novara-menu.pid /run/user/$UIDN/novara-quick.pid; sleep 2; }
win_titles() { U xwininfo -root -tree 2>/dev/null | grep -E '^ +0x[0-9a-f]+ "' | sed -E 's/^ +0x[0-9a-f]+ "([^"]*)".*/\1/'; }
ntoasts() { win_titles | grep -c "^Notification Novara$"; }
nstate() { U sh -c 'ls "$XDG_RUNTIME_DIR/novara-notif" 2>/dev/null | grep "^n" | head -1'; }
ncount() { U python3 -c 'from novara import notify_core as n; print(n.count())'; }
export -f close_all_gui win_titles ntoasts nstate ncount

# ---------- mesure automatique des capsules (fond uni -> marges, écarts, coins arrondis) + diagnostic du thème/panneaux ----------
mkdir -p /usr/local/lib/novara-vmtest
cat > /usr/local/lib/novara-vmtest/measure-capsules.py <<'PYEOF'
import json, os, sys
EXP = int(os.environ.get('NOVARA_EXPECT_RUNS', '4'))
from PyQt5.QtGui import QGuiApplication, QColor
app = QGuiApplication([])
scr = QGuiApplication.primaryScreen()
im = scr.grabWindow(0).toImage()
W, H = im.width(), im.height()
wp = QColor(im.pixel(W // 2, H // 3)).getRgb()[:3]
def is_wp(x, y):
    c = QColor(im.pixel(x, y)).getRgb()[:3]
    return max(abs(c[i] - wp[i]) for i in range(3)) <= 12
band0 = H - 110
cols = []
for x in range(W):
    n = sum(1 for y in range(band0, H) if not is_wp(x, y))
    cols.append(n >= 25)
runs, x = [], 0
while x < W:
    if cols[x]:
        x0 = x
        while x < W and cols[x]:
            x += 1
        runs.append([x0, x - 1])
    else:
        x += 1
runs = [r for r in runs if r[1] - r[0] >= 40]
out = {"screen": [W, H], "wallpaper_rgb": wp, "runs": []}
for x0, x1 in runs:
    xm = (x0 + x1) // 2
    ys = [y for y in range(band0, H) if not is_wp(xm, y)]
    top, bottom = (min(ys), max(ys)) if ys else (None, None)
    def depth(xc, start, step):
        d = 0
        y = start
        while 0 <= y < H and d < 60 and is_wp(xc, y):
            d += 1
            y += step
        return d
    # profondeur de coin : combien de pixels du fond restent visibles à l'extrémité gauche/droite avant la capsule
    out["runs"].append({"x0": x0, "x1": x1, "top": top, "bottom": bottom,
        "tl_wp": is_wp(x0 + 1, top + 1) if top is not None else None,
        "tr_wp": is_wp(x1 - 1, top + 1) if top is not None else None,
        "bl_wp": is_wp(x0 + 1, bottom - 1) if bottom is not None else None,
        "br_wp": is_wp(x1 - 1, bottom - 1) if bottom is not None else None,
        "left_corner_depth": next((y - top for y in range(top, bottom) if not is_wp(x0, y)), 0) if top is not None else 0})
# traits parasites : pixels qui s'écartent nettement de la couleur de la capsule dans la zone des coins (hors icônes), mesurés dans chaque capsule
import statistics
seams = 0
for x0, x1 in runs:
    ys = [y for y in range(band0, H) if not is_wp((x0 + x1) // 2, y)]
    if not ys: continue
    top, bottom = min(ys), max(ys)
    zone = [(x, y) for x in range(x0 + 3, x0 + 22) for y in range(top + 6, bottom - 5)]
    px = [QColor(im.pixel(x, y)).getRgb()[:3] for x, y in zone]
    med = tuple(statistics.median(c[i] for c in px) for i in range(3))
    seams += sum(1 for c in px if max(abs(c[i] - med[i]) for i in range(3)) > 30)
gaps = [runs[i + 1][0] - runs[i][1] - 1 for i in range(len(runs) - 1)]
out["gaps"] = gaps
out["seams"] = seams
out["left_gap"] = runs[0][0] if runs else None
out["right_gap"] = W - 1 - runs[-1][1] if runs else None
out["bottom_gap"] = min((H - 1 - r["bottom"] for r in out["runs"] if r["bottom"] is not None), default=None)
checks = {
  "quatre-capsules": len(runs) == EXP,
  "ecarts-entre-capsules>=12px": len(gaps) == EXP - 1 and all(g >= 12 for g in gaps),
  "marge-gauche>=6px": (out["left_gap"] or 0) >= 6,
  "marge-droite>=6px": (out["right_gap"] or 0) >= 6,
  "marge-bas>=6px": (out["bottom_gap"] or 0) >= 6,
  "pas-de-traits-parasites": out["seams"] <= 60,
  "marges-laterales-symetriques": out["left_gap"] is not None and abs(out["left_gap"] - out["right_gap"]) <= 3,
  "coins-arrondis": bool(out["runs"]) and all(r["tl_wp"] and r["tr_wp"] and r["bl_wp"] and r["br_wp"] and r["left_corner_depth"] >= 8 for r in out["runs"]),
}
out["checks"] = checks
print("MEASURE-CAPSULES " + json.dumps(out))
for k, v in checks.items():
    print("CAPSULECHECK %s %s" % (k, "PASS" if v else "FAIL"))
PYEOF
cat > /tmp/solid.py <<'PYEOF'
from PyQt5.QtGui import QGuiApplication, QImage, QColor
app = QGuiApplication([])
im = QImage(1280, 800, QImage.Format_RGB32); im.fill(QColor(255, 0, 255)); assert im.save('/tmp/solid-magenta.png')
PYEOF
chmod 644 /usr/local/lib/novara-vmtest/measure-capsules.py /tmp/solid.py
set_wall() { U qdbus org.kde.plasmashell /PlasmaShell evaluateScript "var d = desktops(); for (var i = 0; i < d.length; i++) { d[i].wallpaperPlugin = 'org.kde.image'; d[i].currentConfigGroup = ['Wallpaper', 'org.kde.image', 'General']; d[i].writeConfig('Image', '$1'); d[i].reloadConfig(); }" >/dev/null 2>&1; }
capsule_diag() {
  PID="$(pgrep -u "$USER_NAME" plasmashell | head -1)"; export PID
  echo "=====DIAGNOSTIC BARRE ($1)====="
  echo "DIAG plasmarc Theme: $(U kreadconfig5 --file plasmarc --group Theme --key name)"
  echo "DIAG themes utilisateur: $(ls /home/$USER_NAME/.local/share/plasma/desktoptheme 2>/dev/null | tr '\n' ' ')"
  echo "DIAG svg système: floating-center=$(grep -c 'id="floating-center"' /usr/share/plasma/desktoptheme/novara/widgets/panel-background.svg) floating-hint-top-margin=$(grep -c 'id="floating-hint-top-margin"' /usr/share/plasma/desktoptheme/novara/widgets/panel-background.svg)"
  for d in /home/$USER_NAME/.local/share/plasma/desktoptheme/*/; do [ -f "$d/widgets/panel-background.svg" ] && echo "DIAG svg $(basename $d): floating-center=$(grep -c 'id="floating-center"' $d/widgets/panel-background.svg)"; done
  echo "DIAG plasmashell vivant: $(pgrep -u "$USER_NAME" -x plasmashell | tr '\n' ' ') | systemd: $(U systemctl --user is-active plasma-plasmashell.service 2>&1)"
  U bash -c 'journalctl --user --no-pager -n 25 2>/dev/null | grep -i "plasma\|crash\|segv\|drkonqi\|signal" | tail -12; tail -12 ~/.cache/novara-plasmashell.log 2>/dev/null; tail -15 ~/.xsession-errors 2>/dev/null | grep -i "plasma\|crash\|signal\|qml"' 2>&1 | sed 's/^/DIAG   log: /'
  echo "DIAG plasmashellrc PlasmaViews:"; U bash -c 'grep -A3 "PlasmaViews" ~/.config/plasmashellrc | head -60' 2>&1 | sed 's/^/DIAG   /'
  echo "DIAG comptage panneaux: dbus=$(U qdbus org.kde.plasmashell /PlasmaShell evaluateScript 'var n = panels().length; print(n); n' 2>&1 | tr '\n' ' ') api=$(U python3 -c 'from novara import taskbar; print(taskbar.panel_count())' 2>&1 | tail -1)"
  echo "DIAG panneaux (script Plasma):"; U qdbus org.kde.plasmashell /PlasmaShell evaluateScript "var p = panels(); var s = ''; for (var i = 0; i < p.length; i++) { s += 'id=' + p[i].id + ' loc=' + p[i].location + ' h=' + p[i].height + ' off=' + p[i].offset + ' len=' + p[i].length + ' min=' + p[i].minimumLength + ' max=' + p[i].maximumLength + ' align=' + p[i].alignment + ' widgets=' + p[i].widgetIds.length + '\n'; } s" 2>&1 | sed 's/^/DIAG   /'
  echo "DIAG fenêtres plasmashell (géométrie X11):"; U xwininfo -root -tree 2>/dev/null | grep '"plasmashell"' | sed 's/^/DIAG   /' | head -20
}
capsule_check() {   # $1 = étiquette
  PID="$(pgrep -u "$USER_NAME" plasmashell | head -1)"; export PID
  capsule_diag "$1"
  for _ in $(seq 1 40); do U qdbus org.kde.plasmashell /PlasmaShell >/dev/null 2>&1 && break; sleep 2; done
  sleep 6
  [ -f /tmp/solid-magenta.png ] || U env QT_QPA_PLATFORM=offscreen python3 /tmp/solid.py
  set_wall file:///tmp/solid-magenta.png
  sleep 8
  shot "capsules-fond-uni-$1" 4
  U env QT_QPA_PLATFORM=xcb NOVARA_EXPECT_RUNS="${2:-4}" python3 /usr/local/lib/novara-vmtest/measure-capsules.py > /tmp/capsules-$1.txt 2>&1
  sed 's/^/MC /' /tmp/capsules-$1.txt | cut -c1-1500
  LIST='quatre-capsules ecarts-entre-capsules>=12px marge-gauche>=6px marge-droite>=6px marge-bas>=6px coins-arrondis pas-de-traits-parasites marges-laterales-symetriques'
  echo "KNOWN-DEFECT $1 traits-parasites: $(grep -c 'CAPSULECHECK pas-de-traits-parasites PASS' /tmp/capsules-$1.txt) (0 = défaut présent, $(grep -o '"seams": [0-9]*' /tmp/capsules-$1.txt))"   # défaut connu, suivi à part (voir rapport) : n'interrompt pas les tests d'installation
  case "$1" in layout-bar*) LIST='quatre-capsules marge-droite>=6px marge-bas>=6px coins-arrondis pas-de-traits-parasites' ;; esac   # barre compacte alignée à droite : une seule barre flottante (pas de symétrie ni d'écart entre capsules)
  for c in $LIST; do
    chk "capsules-$1-$c" grep -q "CAPSULECHECK $c PASS" /tmp/capsules-$1.txt
  done
  set_wall file:///usr/share/wallpapers/Novara
  sleep 4
}
export -f set_wall capsule_diag capsule_check

# ---------- expérience : variantes du thème de capsule, mesurées automatiquement (traits parasites aux jointures) ----------
cat > /usr/local/lib/novara-vmtest/make-variant.py <<'PYEOF'
import os, re, sys
v, out = sys.argv[1], sys.argv[2]
s = open("/usr/share/plasma/desktoptheme/novara/widgets/panel-background.svg", encoding="utf-8").read()
s = s.replace('class="ColorScheme-Background" fill="currentColor"', 'fill="#3a1030"')
if v in ("B", "F"):      # sans hint-stretch-borders
    s = re.sub(r'<rect id="(floating-)?hint-stretch-borders"[^>]*/>', '', s)
if v in ("C", "F"):      # sans traits de bord (arcs et filets blancs)
    s = re.sub(r'<path d="[^"]*" fill="none" stroke="#ffffff"[^>]*/>', '', s)
    s = re.sub(r'<rect [^>]*fill="#fff" fill-opacity="0.14"/>', '', s)
if v == "D":             # opaque
    s = s.replace('fill-opacity="0.90"', 'fill-opacity="1"')
if v in ("E", "F"):      # sans rectangle transparent de cadrage
    s = re.sub(r'<rect x="[0-9.]+" y="[0-9.]+" width="[0-9.]+" height="[0-9.]+" fill="#000" fill-opacity="0"/>', '', s)
os.makedirs(out + "/widgets", exist_ok=True)
open(out + "/widgets/panel-background.svg", "w", encoding="utf-8").write(s)
name = os.path.basename(out)
open(out + "/metadata.desktop", "w", encoding="utf-8").write("[Desktop Entry]\nName=%s\nX-KDE-PluginInfo-Author=Novara Developpement Team\nX-KDE-PluginInfo-Name=%s\nX-KDE-PluginInfo-Version=1.0\nX-KDE-PluginInfo-License=GPL\n\n[Settings]\nFallbackTheme=breeze-dark\n" % (name, name))
PYEOF
chmod 644 /usr/local/lib/novara-vmtest/make-variant.py
capsule_variant() {   # $1 = lettre de variante
  PID="$(pgrep -u "$USER_NAME" plasmashell | head -1)"; export PID
  U python3 /usr/local/lib/novara-vmtest/make-variant.py "$1" "/home/$USER_NAME/.local/share/plasma/desktoptheme/novara-var-$1"
  U plasma-apply-desktoptheme "novara-var-$1" >/dev/null 2>&1
  U python3 -c "from novara import tint; tint._reload_shell()"
  sleep 20
  for _ in $(seq 1 40); do U qdbus org.kde.plasmashell /PlasmaShell >/dev/null 2>&1 && break; sleep 2; done
  PID="$(pgrep -u "$USER_NAME" plasmashell | head -1)"; export PID
  sleep 8
  shot "variante-$1" 4
  U env QT_QPA_PLATFORM=xcb NOVARA_EXPECT_RUNS=4 python3 /usr/local/lib/novara-vmtest/measure-capsules.py > /tmp/variant-$1.txt 2>&1
  echo "VARIANT $1 $(grep -o '"seams": [0-9]*' /tmp/variant-$1.txt) $(grep -o '"bottom_gap": [0-9]*' /tmp/variant-$1.txt) $(grep -o '"quatre-capsules": [a-z]*' /tmp/variant-$1.txt | head -1)"
}
export -f capsule_variant

# ===================== ÉTAPE 2 : après un VRAI redémarrage (persistance de l'historique des notifications) =====================
if [ -f /var/lib/novara-vmtest/stage2 ]; then
  export -f penv U
  export PID USER_NAME UIDN
  echo "=====ÉTAPE 2 : après redémarrage====="
  EXP="$(cat /var/lib/novara-vmtest/notif-expected-count)"
  chk notificationd-running-after-reboot bash -c 'pgrep -u '"$USER_NAME"' -f novara-notificationd >/dev/null'
  chk notif-persist-count bash -c "test \"\$(ncount)\" = \"$EXP\""
  chk notif-persist-titles bash -c 'U python3 -c "
from novara import notify_core as n
t = [e[\"title\"] for e in n.load_history(limit=None)]
exp = open(\"/var/lib/novara-vmtest/notif-expected-titles\").read().strip().split(\"|\")
assert t == exp, (t, exp)"'
  chk notif-persist-dedup-kept bash -c 'U python3 -c "
from novara import notify_core as n
e = [x for x in n.load_history(limit=None) if x[\"title\"] == \"Doublon\"]
assert len(e) == 1 and e[0][\"count\"] == 2, e"'
  sleep 5
  chk notif-state-regenerated-after-reboot bash -c "test \"\$(nstate)\" = \"n$EXP\""
  shot notif-reboot-pastille 8
  U novara-quick > /tmp/q2.log 2>&1 &
  sleep 7
  shot notif-reboot-historique-quick 8
  close_all_gui
  shell_up() { pgrep -u "$USER_NAME" -x plasmashell >/dev/null; }
  count_panels() { U python3 -c "from novara import taskbar; print(taskbar.panel_count())" 2>/dev/null; }
  one_shell() { [ "$(pgrep -u "$USER_NAME" -x plasmashell | wc -l)" = 1 ]; }
  export -f shell_up count_panels one_shell
  RSX="$(cat /var/lib/novara-vmtest/reboot-style-expected)"
  for _ in $(seq 1 60); do shell_up && break; sleep 2; done
  chk reboot-layout-style-kept bash -c "[ \"\$(U python3 -c \"from novara import settings; print(settings.load()['taskbar']['style'])\")\" = $RSX ]"
  chk reboot-layout-settings-kept bash -c "[ \"\$(U python3 -c \"from novara import settings; t = settings.load()['taskbar']; print(t['style'], t['height'], t.get('position'))\")\" = \"\$(cat /var/lib/novara-vmtest/reboot-settings-expected)\" ]"
  chk reboot-layout-one-panel bash -c 'for _ in $(seq 1 40); do [ "$(count_panels)" = 1 ] && exit 0; sleep 2; done; exit 1'
  chk reboot-layout-pin-kept bash -c "U python3 -c \"
from novara import taskbar
t = open('/home/$USER_NAME/.config/plasma-org.kde.plasma.desktop-appletsrc').read()
assert '\$(cat /var/lib/novara-vmtest/reboot-pin-expected)' in (taskbar.pinned_from_appletsrc(t) or [])\""
  chk reboot-layout-single-shell bash -c 'one_shell'
  shot "layout-apres-redemarrage-$RSX" 6
  capsule_check "layout-$RSX-apres-redemarrage" 1
  echo "=====BILAN====="
  echo "MEASURE checks_pass_stage2 $PF"
  echo "MEASURE checks_fail_stage2 $FF"
  echo "=====NOVARA-VMTEST-END====="
  exit 0
fi

export -f penv U
export PID USER_NAME UIDN

echo "=====MESURES : démarrage ====="
systemd-analyze time
echo "MEASURE boot_to_login_screen_s $(systemctl show sddm.service -p ActiveEnterTimestampMonotonic --value | awk '{printf "%.1f", $1/1000000}')"
systemd-analyze blame | head -12
echo "=====MESURES : mémoire au repos (bureau ouvert)====="
free -m
MEM_USED_BEFORE="$(free -m | awk '/^Mem:/{print $3}')"
echo "MEASURE mem_used_mb_balanced $MEM_USED_BEFORE"
echo "MEASURE mem_available_mb_balanced $(free -m | awk '/^Mem:/{print $7}')"
echo "MEASURE processes $(ps -e --no-headers | wc -l)"
ps -eo rss,comm --sort=-rss | head -10
vmstat 1 5 | tail -2
echo "MEASURE cpu_idle_pct_balanced $(vmstat 1 5 | tail -1 | awk '{print $15}')"
echo "MEASURE rootfs_used $(df -h / | awk 'NR==2{print $3" / "$2}')"

echo "=====SYSTÈME====="
chk os-release grep -q "Novara OS Belgrade" /etc/os-release
chk credits-novara grep -q "Novara Développement Team" /usr/lib/python3/dist-packages/novara/ui.py
# Audit : aucune entrée de menu VISIBLE ne mentionne Kubuntu (les licences/attributions système restent)
KUB=$(grep -il kubuntu /usr/share/applications/*.desktop 2>/dev/null | while read -r d; do grep -qiE '^(NoDisplay|Hidden)=true' "$d" || { grep -iE '^(Name|Comment|GenericName)(\[[a-z_A-Z@]+\])?=.*kubuntu' "$d" >/dev/null && echo "$d"; }; done)
echo "Entrées de menu visibles mentionnant Kubuntu : ${KUB:-aucune}"
chk no-kubuntu-in-visible-menus test -z "$KUB"
chk os-release-not-kubuntu bash -c '! grep -qi "^\(NAME\|PRETTY_NAME\)=.*kubuntu" /etc/os-release'
chk brand-grub-menu bash -c 'grep -E "^[[:space:]]*menuentry" /boot/grub/grub.cfg | head -3 | grep -q "Novara OS" && ! grep -E "^[[:space:]]*menuentry" /boot/grub/grub.cfg | grep -qiE "kubuntu|ubuntu|kde"'
chk brand-etc-issue bash -c '! grep -qiE "ubuntu|kubuntu|kde" /etc/issue /etc/issue.net'
chk brand-etc-issue-novara grep -q "Novara OS" /etc/issue /etc/issue.net
chk brand-plymouth-theme-novara bash -c 'grep -q "^Theme=novara" /etc/plymouth/plymouthd.conf && readlink -f /usr/share/plymouth/themes/default.plymouth | grep -q /novara/'
chk brand-start-menu-clean python3 -c "
import re
from novara import apps_core as a
bad = [x['name'] for x in a.load_apps() if re.search(r'kde|kubuntu|ubuntu|plasma|breeze|calamares', x['name'], re.I)]
assert not bad, bad
assert len(a.load_apps()) > 8"
chk brand-legal-notice-present test -s /usr/share/doc/novara-legal/NOTICE
echo "INFO traces Kubuntu restantes (métadonnées, hors menus) : $(grep -rIil kubuntu /etc /usr/share/applications /usr/share/plasma 2>/dev/null | head -15 | tr '\n' ' ')"
echo "systemd state: $(systemctl is-system-running)"
chk systemd-no-failed-units bash -c 'test -z "$(systemctl --failed --no-legend)"'
echo "failed units: $(systemctl --failed --no-legend | tr '\n' ' ')"
chk ufw-active bash -c 'ufw status | grep -qi "active\|actif"'
chk apparmor-enabled grep -q Y /sys/module/apparmor/parameters/enabled
chk polkit-policy-installed test -f /usr/share/polkit-1/actions/org.novara.admin.policy
chk polkit-action-known bash -c 'pkaction --action-id org.novara.admin --verbose | grep -q auth_admin_keep'
chk helper-installed test -x /usr/libexec/novara-admin-helper
chk helper-refuse-user-sans-pkexec bash -c '! U /usr/libexec/novara-admin-helper ufw-status'
chk helper-rejette-arguments bash -c '! /usr/libexec/novara-admin-helper ufw-allow "80;ls"'
chk helper-ufw-status-root bash -c '/usr/libexec/novara-admin-helper ufw-status | grep -qi "status\|état"'
chk unattended-upgrades-enabled grep -q 'Unattended-Upgrade "1"' /etc/apt/apt.conf.d/20auto-upgrades
chk sysctl-novara bash -c 'sysctl -n vm.swappiness | grep -qx 20'
chk apport-whoopsie-off bash -c '! systemctl is-active --quiet whoopsie && ! systemctl is-active --quiet apport'
chk zram-or-swap bash -c 'swapon --show --noheadings | grep -q .'
chk locale-fr-en bash -c 'locale -a | grep -qi "fr_FR.utf8" && locale -a | grep -qi "en_US.utf8"'

echo "=====RÉSEAU====="
chk nm-running systemctl is-active --quiet NetworkManager
nmcli -t general; nmcli -t device; ip -br addr
chk network-ip bash -c 'ip -4 route | grep -q default'
chk dns-resolves getent hosts archive.ubuntu.com
chk http-ubuntu-archive python3 -c '
import urllib.request as u, time
for i in range(3):
    try:
        assert u.urlopen(u.Request("http://archive.ubuntu.com/ubuntu/dists/noble/Release", headers={"User-Agent": "Novara-test"}), timeout=30).status == 200; break
    except Exception as e:
        err = repr(e); time.sleep(5)
else:
    raise SystemExit(err)'
chk sysinfo-nmcli U python3 -c 'from novara import sysinfo; assert sysinfo.collect()["network"]'

echo "=====SON====="
ls /dev/snd 2>&1 | head -5
chk audio-device bash -c 'ls /dev/snd | grep -q controlC'
chk pipewire-running bash -c 'pgrep -u '"$USER_NAME"' -x pipewire >/dev/null'
chk wireplumber-status U wpctl status
chk volume-control U wpctl set-volume @DEFAULT_AUDIO_SINK@ 30%
chk volume-readback bash -c 'U wpctl get-volume @DEFAULT_AUDIO_SINK@ | grep -q "0.30"'
chk mute-toggle U wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle
U wpctl set-mute @DEFAULT_AUDIO_SINK@ 0

echo "=====MISES À JOUR====="
chk apt-update bash -c 'apt-get update > /tmp/aptu.log 2>&1; tail -3 /tmp/aptu.log; ! grep -q "^E:" /tmp/aptu.log'
echo "mises à jour disponibles : $(apt list --upgradable 2>/dev/null | grep -c upgradable)"
echo "dont sécurité : $(apt list --upgradable 2>/dev/null | grep -c -- '-security')"
chk updater-core U python3 -c 'from novara import updater_core; u, e = updater_core.check_updates(); assert e == "", e'
chk apt-sources-ubuntu bash -c 'grep -rqs "archive.ubuntu.com\|security.ubuntu.com" /etc/apt/sources.list /etc/apt/sources.list.d/'
chk unattended-dry-run bash -c 'unattended-upgrade --dry-run'

echo "=====NOTIFICATIONS====="
chk notificationd-running bash -c 'pgrep -u '"$USER_NAME"' -f novara-notificationd >/dev/null'
chk dbus-service-introspect U gdbus introspect --session --dest org.novara.Notifications --object-path /org/novara/Notifications
for lv in info normal success warning urgent critical; do
  chk "notify-$lv" U novara-notify "$lv" "Test $lv" "Notification de test ($lv)"
done
sleep 1
chk history-has-4 bash -c 'test "$(U python3 -c "from novara import notify_core as n; print(len([e for e in n.load_history() if e[\"title\"].startswith(\"Test \")]))")" -ge 4'
chk dnd-masks-normal U python3 -c '
from novara import notify_core, settings
c = settings.load(); c["dnd"] = True
assert not notify_core.should_show("normal", c) and notify_core.should_show("urgent", c)'
shot notifications-toasts 6
U novara-notify urgent "Urgent" "Reste affichée jusqu'à fermeture"; U novara-notify warning "Avertissement" "Orange"; U novara-notify critical "Erreur critique" "Rouge foncé"; U novara-notify success "Succès" "Vert"; U novara-notify normal "Normale" "Bleue"; U novara-notify info "Information" "Verte"
shot toasts-4-niveaux 6

echo "=====THÈMES====="
for t in burgundy red orange purple blue green light dark glass; do
  chk "theme-$t" U python3 -c "
from novara import themes, settings
c = settings.load(); c['theme'] = '$t'; settings.save(c)
bad = [r.error for r in themes.apply_theme('$t') if not r.ok]
assert not bad, bad"
  chk "theme-$t-appliqué" bash -c "test \"\$(U kreadconfig5 --file kdeglobals --group General --key ColorScheme)\" = \"Novara-${t^}\""
done
chk wallpaper-files bash -c 'test "$(ls /usr/share/novara/wallpapers/*.png | wc -l)" -ge 9'
pkill -u "$USER_NAME" -f '/usr/bin/novara-(settings|control-center|welcome)' 2>/dev/null; sleep 2
shot theme-glass-bureau 6
U python3 -c "
from novara import themes, settings
c = settings.load(); c['theme'] = 'burgundy'; settings.save(c); themes.apply_theme('burgundy')"
# remet un plasmashell identique à la session d'origine (même environnement) : la relance faite par tint depuis le test n'a pas cet environnement
U python3 -c "
import os, subprocess, time
env = dict(kv.split('=', 1) for kv in open('/tmp/session.environ').read().split('\\0') if '=' in kv)
subprocess.run(['pkill', '-x', 'plasmashell']); time.sleep(3)
subprocess.Popen(['plasmashell'], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)"
sleep 20
PID="$(pgrep -u "$USER_NAME" plasmashell | head -1)"; export PID
echo "NOTE plasmashell session restaurée : PID $PID"

pkill -u "$USER_NAME" -f '/usr/bin/novara-(settings|menu|quick|control-center|security|monitor|files|devtools|debug|users|recovery|updater|store|sysinfo|welcome)' 2>/dev/null; sleep 3
cp /proc/$PID/environ /tmp/session.environ; chmod 644 /tmp/session.environ
echo "=====TEINTE ADAPTATIVE DE LA BARRE (vrai fond d'écran, vraie barre)====="
for hue in red:'#d01030':'#400010' blue:'#1040d0':'#001040' green:'#10b050':'#002010'; do
  IFS=: read -r nm c1 c2 <<< "$hue"
  U env QT_QPA_PLATFORM=offscreen python3 -c "
from PyQt5.QtGui import QGuiApplication, QImage, QColor, QPainter, QLinearGradient
app = QGuiApplication([])
im = QImage(640, 360, QImage.Format_RGB32)
g = QLinearGradient(0, 0, 640, 360); g.setColorAt(0, QColor('$c1')); g.setColorAt(1, QColor('$c2'))
p = QPainter(im); p.fillRect(im.rect(), g); p.end()
assert im.save('/tmp/tint-$nm.png')"
  chk "tint-apply-$nm" U python3 -c "
from novara import tint
r = tint.apply_from_wallpaper('/tmp/tint-$nm.png')
assert all(x.ok for x in r), [x.error for x in r]"
  sleep 14   # relance de plasmashell par tint._reload_shell
  PID="$(pgrep -u "$USER_NAME" plasmashell | head -1)"
  BGW="$(U kreadconfig5 --file kdeglobals --group Colors:Window --key BackgroundNormal)"
  echo "NOTE tint-$nm Colors:Window BackgroundNormal=$BGW"
  case $nm in
    red)   chk tint-red-dominant   bash -c "IFS=, read -r r g b <<< '$BGW'; [ \$r -gt \$b ] && [ \$r -gt \$g ]";;
    blue)  chk tint-blue-dominant  bash -c "IFS=, read -r r g b <<< '$BGW'; [ \$b -gt \$r ] && [ \$b -gt \$g ]";;
    green) chk tint-green-dominant bash -c "IFS=, read -r r g b <<< '$BGW'; [ \$g -gt \$r ] && [ \$g -gt \$b ]";;
  esac
  PT="$(U kreadconfig5 --file plasmarc --group Theme --key name)"
  echo "NOTE tint-$nm thème de barre=$PT fond-svg=$(grep -o 'fill="#[0-9a-f]*"' /home/$USER_NAME/.local/share/plasma/desktoptheme/$PT/widgets/panel-background.svg 2>/dev/null | head -1)"
  chk "tint-panel-theme-$nm" bash -c "case '$PT' in novara-tint-*) test -s /home/$USER_NAME/.local/share/plasma/desktoptheme/$PT/widgets/panel-background.svg;; *) exit 1;; esac"
  eval "TINT_$nm=\"\$BGW\""
  shot "tint-barre-$nm" 25
done
chk tint-schemes-differ bash -c '[ "'"$TINT_red"'" != "'"$TINT_blue"'" ] && [ "'"$TINT_blue"'" != "'"$TINT_green"'" ]'
chk panel-svg-follows-scheme grep -q 'class="ColorScheme-Background" fill="currentColor"' /usr/share/plasma/desktoptheme/novara/widgets/panel-background.svg
U python3 -c "
from novara import themes, settings
c = settings.load(); c['theme'] = 'burgundy'; settings.save(c); themes.apply_theme('burgundy')"

echo "=====LANGUE====="
chk i18n-fr bash -c 'U env QT_QPA_PLATFORM=offscreen python3 -c "
from PyQt5.QtWidgets import QApplication
from novara import ui, i18n
app = QApplication([])
i18n.set_language(\"fr\")
w = ui.Settings()
assert w.windowTitle() == \"Réglages Novara\", w.windowTitle()
i18n.set_language(\"en\")
w = ui.Settings()
assert w.windowTitle() == \"Novara Settings\", w.windowTitle()
print(\"fr/en OK\")"'
U python3 -c "
from novara import settings
c = settings.load(); c['language'] = 'fr'; settings.save(c)"

echo "=====APPLICATIONS (ouverture réelle dans la session)====="
pkill -u "$USER_NAME" -f novara-welcome 2>/dev/null; sleep 1
close_all_gui() { pkill -u "$USER_NAME" -f '/usr/bin/novara-(settings|menu|quick|control-center|security|monitor|files|notifications|devtools|debug|users|recovery|updater|store|sysinfo|welcome)' 2>/dev/null; rm -f /run/user/$UIDN/novara-menu.pid /run/user/$UIDN/novara-quick.pid; sleep 2; }
win_titles() { U xwininfo -root -tree 2>/dev/null | grep -E '^ +0x[0-9a-f]+ "' | sed -E 's/^ +0x[0-9a-f]+ "([^"]*)".*/\1/'; }
close_all_gui
echo "NOTE fenêtres avant la boucle : $(win_titles | tr '\n' '|')"
for app in settings about menu quick control-center security monitor files notifications devtools debug users recovery updater store sysinfo welcome; do
  close_all_gui
  case $app in
    menu) WT="Menu Démarrer Novara";; quick) WT="Réglages rapides Novara";; *) WT="";;
  esac
  if [ "$app" = about ]; then U novara-settings --page about > /tmp/app-$app.log 2>&1 & else U novara-$app > /tmp/app-$app.log 2>&1 & fi
  P=$!
  sleep 7
  if kill -0 $P 2>/dev/null; then echo "CHECK app-$app PASS"; PF=$((PF+1)); else echo "CHECK app-$app FAIL :: $(head -3 /tmp/app-$app.log | tr '\n' ' ')"; FF=$((FF+1)); fi
  if [ -n "$WT" ]; then
    if win_titles | grep -qF "$WT"; then echo "CHECK window-mapped-$app PASS"; PF=$((PF+1)); else echo "CHECK window-mapped-$app FAIL :: fenêtre « $WT » absente ; fenêtres : $(win_titles | tr '\n' '|')"; FF=$((FF+1)); fi
  fi
  echo "NOTE fenêtres visibles pendant $app : $(win_titles | tr '\n' '|')"
  shot "app-$app" 3
  kill $P 2>/dev/null; close_all_gui
done
U python3 -c "
from novara import settings
c = settings.load(); c['language'] = 'auto'; settings.save(c)"

echo "=====SÉCURITÉ / RÉCUPÉRATION / FICHIERS====="
chk security-collect U python3 -c 'from novara import security_core as s; i = s.collect(); assert i["apparmor"]["enabled"] and i["polkit"], i'
chk recovery-backup U python3 -c 'from novara import recovery_core as r; x = r.backup_settings(); assert x.ok, x.error; print(x.stdout)'
chk files-list-home U python3 -c 'from novara import files_core as f; e, err = f.list_dir("/home/'"$USER_NAME"'"); assert not err and e'
chk users-parse U python3 -c 'from novara import users_core as u, monitor_core as m; r = u.parse_passwd(m.read("/etc/passwd"), m.read("/etc/group")); assert any(x["name"] == "'"$USER_NAME"'" and x["admin"] for x in r), r'
chk devtools-journal U python3 -c 'from novara import admin_core as a; assert a.journal(20, "info")'
chk services-list U python3 -c 'from novara import admin_core as a; assert any(s["unit"] == "NetworkManager.service" for s in a.list_services())'

echo "=====MESURES : profil Performances====="
# fermer les applications ouvertes pendant les tests pour que la comparaison Équilibré/Performances soit équitable
pkill -u "$USER_NAME" -f '/usr/bin/novara-(settings|control-center|security|monitor|files|notifications|devtools|debug|users|recovery|updater|store|sysinfo|welcome)' || true
sleep 15
echo "MEASURE mem_used_mb_balanced_after_apps $(free -m | awk '/^Mem:/{print $3}')"
U python3 -c "
from novara import themes
res = themes.apply_profile('performance', False, False)
print('profil performances :', [r.error for r in res if not r.ok] or 'OK')"
chk profile-performance-config bash -c 'test "$(U kreadconfig5 --file kdeglobals --group KDE --key AnimationDurationFactor)" = "0" && test "$(U kreadconfig5 --file kwinrc --group Plugins --key blurEnabled)" = "false"'
sleep 20
echo "MEASURE mem_used_mb_performance $(free -m | awk '/^Mem:/{print $3}')"
echo "MEASURE mem_available_mb_performance $(free -m | awk '/^Mem:/{print $7}')"
U python3 -c "
from novara import themes
themes.apply_profile('balanced', True, True)"

echo "=====PHASE 3 : identité, comptes, barre des tâches, profils, Debug====="
# thème Plasma Novara et absence de mention KDE dans ce que l'utilisateur voit
chk laf-novara-installed test -f /usr/share/plasma/look-and-feel/org.novara.desktop/metadata.json
chk laf-no-kde-credit bash -c '! grep -rIl "Plasma made by KDE" /usr/share/plasma/look-and-feel/org.novara.desktop'
chk laf-selected bash -c 'test "$(kreadconfig5 --file /etc/xdg/kdeglobals --group KDE --key LookAndFeelPackage)" = org.novara.desktop && test "$(kreadconfig5 --file /etc/xdg/kscreenlockerrc --group Greeter --key Theme)" = org.novara.desktop'
chk discover-hidden bash -c '! grep -L "NoDisplay=true" /usr/share/applications/org.kde.discover.desktop 2>/dev/null | grep -q . ; grep -q "^Hidden=true" /etc/xdg/autostart/org.kde.discover.notifier.desktop'
# SDDM : seuls les vrais comptes
chk sddm-real-users-only bash -c 'grep -q "MinimumUid=1000" /etc/sddm.conf.d/zz-novara.conf && grep -q "^Current=novara" /etc/sddm.conf.d/zz-novara.conf'
chk sddm-theme-files test -f /usr/share/sddm/themes/novara/Main.qml
# photo de profil : PNG généré, helper privilégié, fichiers lus par SDDM et AccountsService
python3 - <<'PYEOF'
import struct, zlib
def png(w, h, rgb):
    raw = b"".join(b"\x00" + bytes(rgb) * w for _ in range(h))
    ch = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    open("/tmp/face.png", "wb").write(b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + ch(b"IDAT", zlib.compress(raw)) + ch(b"IEND", b""))
png(128, 128, (200, 30, 90))
PYEOF
chk photo-set bash -c '/usr/libexec/novara-admin-helper user-photo '"$USER_NAME"' < /tmp/face.png'
chk photo-files bash -c 'test -s /usr/share/sddm/faces/'"$USER_NAME"'.face.icon && test -s /var/lib/AccountsService/icons/'"$USER_NAME"' && grep -q "^Icon=" /var/lib/AccountsService/users/'"$USER_NAME"
chk photo-refuses-non-png bash -c '! echo "pas une image" | /usr/libexec/novara-admin-helper user-photo '"$USER_NAME"
chk photo-refuses-system-user bash -c '! /usr/libexec/novara-admin-helper user-photo root < /tmp/face.png'
chk display-name-set bash -c 'echo "Testeur Novara" | /usr/libexec/novara-admin-helper user-realname '"$USER_NAME"' && getent passwd '"$USER_NAME"' | grep -q "Testeur Novara"'
chk display-name-refuses-colon bash -c '! echo "a:b" | /usr/libexec/novara-admin-helper user-realname '"$USER_NAME"
chk photo-remove bash -c '/usr/libexec/novara-admin-helper user-photo-remove '"$USER_NAME"' && ! test -e /usr/share/sddm/faces/'"$USER_NAME"'.face.icon'
/usr/libexec/novara-admin-helper user-photo "$USER_NAME" < /tmp/face.png || true
# code Debug : aucun code livré ; définition puis vérification (code de test jetable, VM de test uniquement)
chk debug-no-default-pin bash -c '! test -e /etc/novara/debug-pin'
chk debug-verify-unset bash -c '/usr/libexec/novara-debug-verify <<< "000000"; test $? -eq 4'
chk debug-pin-set bash -c 'echo 135790 | /usr/libexec/novara-admin-helper debug-pin-set && test "$(stat -c %a /etc/novara/debug-pin)" = 600 && ! grep -q 135790 /etc/novara/debug-pin'
chk debug-verify-ok bash -c '/usr/libexec/novara-debug-verify <<< "135790"'
chk debug-verify-wrong bash -c '/usr/libexec/novara-debug-verify <<< "111111"; test $? -eq 1'
chk debug-pin-refuses-short bash -c '! echo 123 | /usr/libexec/novara-admin-helper debug-pin-set'
rm -f /etc/novara/debug-pin /var/lib/novara/debug-attempts.json
# notifications temporisées (SendTimed) et niveaux
U novara-notify info "Test" "Notification temporisée" >/dev/null 2>&1 || true
chk notify-timed U python3 -c 'from novara import notify_core as n; assert n.send_timed("success", "Test", "durée 3 s", "debug", 3000)'
# profils : les trois s'appliquent
for prof in performance economy balanced; do
  chk "profile-$prof" U python3 -c "
from novara import themes
res = themes.apply_profile('$prof', True, True)
bad = [r.error for r in res if not r.ok and 'power-profiles-daemon' not in r.error and 'introuvable' not in r.error]
assert not bad, bad"
done
chk hwdetect-run U python3 -c 'from novara import hwdetect; r = hwdetect.detect(); assert r["profile"] in ("balanced", "performance"), r; print(r)'
# barre des tâches : disposition Novara appliquée, un seul panneau
chk taskbar-apply U python3 -c 'from novara import taskbar; r = taskbar.apply(); assert r.ok, r.error'
sleep 5
APPLETSRC="/home/$USER_NAME/.config/plasma-org.kde.plasma.desktop-appletsrc"
for _ in $(seq 1 20); do grep -q "org.kde.plasma.icontasks" "$APPLETSRC" 2>/dev/null && break; sleep 2; done
chk taskbar-four-capsules bash -c "test \"\$(grep -c 'plugin=org.kde.panel' $APPLETSRC)\" = 4"
chk taskbar-has-tasks-tray-clock bash -c "for w in org.kde.plasma.icontasks org.kde.plasma.systemtray org.kde.plasma.digitalclock org.kde.plasma.keyboardlayout; do grep -q \"plugin=\$w\" $APPLETSRC || exit 1; done"
chk taskbar-launchers-four-or-more bash -c "test \"\$(grep -c 'plugin=org.novara.launcher' $APPLETSRC)\" -ge 4"
chk taskbar-has-launcher grep -q "plugin=org.novara.launcher" "$APPLETSRC"
for _ in $(seq 1 30); do U bash -c 'grep -q "floating=1" ~/.config/plasmashellrc' 2>/dev/null && break; sleep 2; done
sleep 15   # relance de plasmashell par taskbar.enable_floating
chk taskbar-floating-flag-written bash -c "test \"\$(grep -c 'floating=1' /home/$USER_NAME/.config/plasmashellrc)\" -ge 4"
shot "taskbar" 4
capsule_check premier-demarrage
# --- les trois dispositions, choisies par le vrai code de la section « Barre des tâches » des Réglages (aperçus, sélection, application immédiate)
cat > /usr/local/lib/novara-vmtest/switch-style.py <<'PYEOF'
import sys
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from novara import settings, taskbar_panel
conf = settings.load()
def bg(fn, cb, *a):                       # exécuteur synchrone : le même code que dans l'application, sans fil d'exécution
    try:
        r = fn(*a)
    except Exception as e:
        r = e
    cb(r)
p = taskbar_panel.TaskbarPanel(conf, bg)
style = sys.argv[1]
if len(sys.argv) > 2:
    p.w["capsules"]["arrange"].setCurrentIndex(["spread", "center"].index(sys.argv[2]))
p.select(style)
p.timer.stop()
p.apply_now()
v = p.value()
print("SWITCHED style=%s layout=%s busy=%s status=%s" % (v["style"], v["layout"], p._busy, p.status.text()))
sys.exit(0 if not p.status.text().startswith(("Error", "Erreur")) else 1)
PYEOF
cat > /usr/local/lib/novara-vmtest/show-panel.py <<'PYEOF'
import sys
from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from novara import settings, taskbar_panel, themes
conf = settings.load()
app.setStyleSheet(themes.stylesheet(conf["theme"], 100, conf["animations"]))
def bg(fn, cb, *a):                       # exécuteur synchrone : le vrai code applique réellement la disposition choisie
    try:
        r = fn(*a)
    except Exception as e:
        r = e
    cb(r)
p = taskbar_panel.TaskbarPanel(conf, bg)
p.setWindowTitle("Novara - Barre des taches (test)")
p.resize(700, 728)
p.move(8, 8)
p.show()
import os
def poll():
    if os.path.exists("/tmp/panel-quit"):
        app.quit()
    elif os.path.exists("/tmp/panel-select"):
        style = open("/tmp/panel-select").read().strip()
        try:
            os.remove("/tmp/panel-select")
        except OSError:
            open("/tmp/panel-select", "w").close()      # /tmp est « sticky » : à défaut de pouvoir supprimer, on vide le fichier
        if style:
            p.select(style)
            p.timer.stop()
            p.apply_now()                 # la barre réelle en bas d'écran doit correspondre à la carte sélectionnée
timer = QTimer(); timer.timeout.connect(poll); timer.start(300)
QTimer.singleShot(150000, app.quit)
app.exec_()
PYEOF
chmod 644 /usr/local/lib/novara-vmtest/switch-style.py /usr/local/lib/novara-vmtest/show-panel.py
chk taskbar-panel-ui U env QT_QPA_PLATFORM=offscreen python3 -c "
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from novara import settings, taskbar_panel, ui
conf = settings.load()
p = taskbar_panel.TaskbarPanel(conf, lambda fn, cb, *a: None)
assert list(p.cards) == ['capsules', 'single', 'bar'] and p.style == 'capsules'          # les capsules sont la disposition par défaut
for s, c in p.cards.items():
    im = c.preview_pixmap().toImage()
    assert im.width() > 100 and any(im.pixelColor(x, y).alpha() > 0 for x in range(0, im.width(), 7) for y in range(0, im.height(), 7)), s
    assert not c.toolTip() == ''
before = p.value()['pinned']
p.w['capsules']['height'].setValue(56)
p.select('single'); assert p.value()['style'] == 'single' and p.value()['layout'] == 'single'
p.select('bar'); assert p.value()['style'] == 'bar' and p.value()['layout'] == 'bar'
p.select('capsules'); v = p.value()
assert v['style'] == 'capsules' and v['height'] == 56 and v['pinned'] == before, v          # réglages propres à la disposition et épinglages conservés
p.pos.setCurrentIndex(1); assert p.value()['position'] == 'top'
s = ui.Settings(); assert hasattr(s, 'tbp') and s.collect()['taskbar']['style'] == 'capsules'
print('panel ok')"
switch_style() { U env QT_QPA_PLATFORM=offscreen python3 /usr/local/lib/novara-vmtest/switch-style.py "$@"; }
# épinglage fait « par l'utilisateur » directement dans la barre (comme un clic droit > Épingler), à conserver à chaque changement de disposition
EXTRA="$(U python3 -c "from novara import taskbar, settings; p = settings.load()['taskbar']['pinned']; print(next(a for a in taskbar.installed_apps() if a not in p))")"
echo "NOTE application épinglée par l'utilisateur pour le test: $EXTRA"
U qdbus org.kde.plasmashell /PlasmaShell evaluateScript "var ps = panels(); for (var i = 0; i < ps.length; i++) { var ws = ps[i].widgets(); for (var j = 0; j < ws.length; j++) { if (ws[j].type == 'org.kde.plasma.icontasks') { ws[j].currentConfigGroup = ['General']; ws[j].writeConfig('launchers', String(ws[j].readConfig('launchers')) + ',applications:$EXTRA'); ws[j].reloadConfig(); } } }" >/dev/null 2>&1
sleep 25
pins_have_extra() { U python3 -c "
from novara import taskbar
t = open('/home/$USER_NAME/.config/plasma-org.kde.plasma.desktop-appletsrc').read()
assert '$EXTRA' in (taskbar.pinned_from_appletsrc(t) or [])"; }
export -f switch_style pins_have_extra
chk taskbar-user-pin-visible-in-plasma pins_have_extra
for combo in single:1:single bar:1:bar capsules:4:center-grp capsules:4:capsules-spread; do
  IFS=: read -r st nexp tag <<< "$combo"
  case "$tag" in center-grp) arr=center ;; capsules-spread) arr=spread ;; *) arr="" ;; esac
  chk "switch-$tag" switch_style $st $arr
  sleep 3
  chk "switch-$tag-style-saved" U python3 -c "from novara import settings; assert settings.load()['taskbar']['style'] == '$st'"
  chk "switch-$tag-pinned-kept" U python3 -c "
from novara import settings, taskbar
assert '$EXTRA' in settings.load()['taskbar']['pinned']
t = open('/home/$USER_NAME/.config/plasma-org.kde.plasma.desktop-appletsrc').read()
assert '$EXTRA' in (taskbar.pinned_from_appletsrc(t) or [])"
  lab="layout-$tag"; [ "$st" = bar ] && lab=layout-bar
  capsule_check "$lab" "$nexp"
  if [ "$tag" = center-grp ]; then
    chk layout-center-grouped python3 -c "
import json, re
d = json.loads(re.search(r'MEASURE-CAPSULES (.*)', open('/tmp/capsules-$lab.txt').read()).group(1))
assert abs(d['left_gap'] - d['right_gap']) <= 6 and len(d['gaps']) == 3 and max(d['gaps']) - min(d['gaps']) <= 2, d   # regroupées au centre : espaces égaux, marges symétriques"
  fi
  if [ "$st" = bar ]; then
    chk layout-bar-right-aligned-compact python3 -c "
import json, re
d = json.loads(re.search(r'MEASURE-CAPSULES (.*)', open('/tmp/capsules-$lab.txt').read()).group(1))
W = d['screen'][0]; r = d['runs'][0]
assert len(d['runs']) == 1 and 6 <= d['right_gap'] <= 30, d          # collée à droite avec l'espace flottant
assert d['left_gap'] > 0.25 * W and (r['x1'] - r['x0']) < 0.85 * W, d   # compacte : ne couvre pas la largeur de l'écran"
  fi
  shot "layout-$tag-fond-reel" 3
done
# les capsules restent TOUTES flottantes même quand une fenêtre recouvre leur zone (Plasma les recollait au bord : Panel.qml corrigé à la construction)
cat > /usr/local/lib/novara-vmtest/cover-window.py <<'PYEOF'
from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QApplication, QWidget
app = QApplication([])
w = QWidget()
w.setWindowTitle("Novara - fenetre sur la barre (test)")
w.setStyleSheet("background:#204020")
w.setGeometry(0, 0, 560, 748)
w.show()
QTimer.singleShot(80000, app.quit)
app.exec_()
PYEOF
cat > /usr/local/lib/novara-vmtest/bottom-probe.py <<'PYEOF'
import sys
from PyQt5.QtGui import QGuiApplication, QColor
app = QGuiApplication([])
im = QGuiApplication.primaryScreen().grabWindow(0).toImage()
H = im.height()
def c(x, y): return QColor(im.pixel(x, y)).getRgb()[:3]
def magenta(p): return max(abs(p[0] - 255), abs(p[1]), abs(p[2] - 255)) <= 12     # la capture écarte légèrement la couleur (251, 0, 251)
bad = []
for x in map(int, sys.argv[1:]):
    bas, haut = c(x, H - 3), c(x, H - 36)
    print("PROBE x=%d bord-bas=%s capsule=%s" % (x, bas, haut))
    if not magenta(bas) or magenta(haut):
        bad.append(x)
sys.exit(1 if bad else 0)
PYEOF
chmod 644 /usr/local/lib/novara-vmtest/cover-window.py /usr/local/lib/novara-vmtest/bottom-probe.py
set_wall file:///tmp/solid-magenta.png; sleep 8
U env QT_QPA_PLATFORM=xcb python3 /usr/local/lib/novara-vmtest/cover-window.py >/tmp/coverwin.log 2>&1 &
sleep 10
chk capsules-float-under-window U env QT_QPA_PLATFORM=xcb python3 /usr/local/lib/novara-vmtest/bottom-probe.py 100 250 440 700 1000
shot "capsules-flottantes-sous-fenetre" 3
pkill -u "$USER_NAME" -f cover-window.py; sleep 4
set_wall file:///usr/share/wallpapers/Novara; sleep 4
# aperçu de la section Réglages > Barre des tâches (fenêtre réelle) : disposition par défaut, puis sélection de « une barre », puis « barre alignée à droite »
rm -f /tmp/panel-select /tmp/panel-quit
U env QT_QPA_PLATFORM=xcb python3 /usr/local/lib/novara-vmtest/show-panel.py >/tmp/showpanel.log 2>&1 &
sleep 6
shot "reglages-barre-1-capsules" 3
echo single > /tmp/panel-select; chmod 666 /tmp/panel-select; sleep 30
chk settings-card2-real-bar-single U python3 -c "
from novara import taskbar, settings
assert settings.load()['taskbar']['style'] == 'single' and taskbar.panel_count() == 1, (settings.load()['taskbar']['style'], taskbar.panel_count())"
shot "reglages-barre-2-une-barre" 3
echo bar > /tmp/panel-select; chmod 666 /tmp/panel-select; sleep 30
chk settings-card3-real-bar-right-aligned U python3 -c "
from novara import taskbar, settings
assert settings.load()['taskbar']['style'] == 'bar' and taskbar.panel_count() == 1, (settings.load()['taskbar']['style'], taskbar.panel_count())"
shot "reglages-barre-3-barre-droite" 3
touch /tmp/panel-quit; sleep 3; rm -f /tmp/panel-quit
# --- robustesse : changements REPÉTÉS entre les trois dispositions, échec simulé avec restauration automatique, shell tué puis relancé
echo "=====BARRE : CHANGEMENTS RÉPÉTÉS, RESTAURATION, RÉCUPÉRATION====="
shell_up() { pgrep -u "$USER_NAME" -x plasmashell >/dev/null; }
count_panels() { U python3 -c "from novara import taskbar; print(taskbar.panel_count())" 2>/dev/null; }
export -f shell_up count_panels
repeat_switches() {
  local n=0 ok=1 step st arr want got
  for step in single: bar: capsules:center bar: single: capsules:spread bar: capsules:center single: capsules:spread; do   # 10 changements
    n=$((n+1)); st="${step%%:*}"; arr="${step#*:}"
    switch_style $st $arr >/tmp/rep-$n.log 2>&1 || { echo "échec changement $n ($step): $(tail -2 /tmp/rep-$n.log | tr '\n' ' ')"; ok=0; }
    case "$st" in capsules) want=4 ;; *) want=1 ;; esac
    shell_up || { echo "plasmashell absent après le changement $n ($step)"; ok=0; }
    got="$(count_panels)"; [ "$got" = "$want" ] || { echo "changement $n ($step): $got panneau(x), $want attendu(s)"; ok=0; }
    pins_have_extra || { echo "épinglage perdu au changement $n ($step)"; ok=0; }
  done
  [ $ok = 1 ]
}
export -f repeat_switches
chk taskbar-repeated-switches-10 repeat_switches
sleep 5
shot "barre-apres-changements-repetes" 3
# échec simulé : un modèle de disposition qui supprime les panneaux sans en créer -> le shell reste vivant mais vide -> restauration
printf 'var old = panels(); for (var i = 0; i < old.length; i++) { old[i].remove(); }\n' > /tmp/empty-layout.js
chmod 644 /tmp/empty-layout.js
failing_layout() {
  U python3 -c "
from novara import settings, taskbar
before = settings.load()['taskbar']['style']
tb = settings.validate({'taskbar': dict(settings.load()['taskbar'], style='single' if before != 'single' else 'bar')})['taskbar']
r = taskbar.apply(tb, '/tmp/empty-layout.js')
print('avant=', before, 'ok=', r.ok, 'err=', r.error)
assert not r.ok and 'restaur' in r.error, r
after = settings.load()['taskbar']
assert after['style'] == before, (before, after['style'])
"
}
export -f failing_layout
chk taskbar-failed-layout-reports-error-and-restores failing_layout
chk taskbar-restored-shell-has-panels bash -c 'shell_up && [ "$(count_panels)" = 4 ]'
chk taskbar-restored-pins-kept pins_have_extra
chk taskbar-shell-journal-written grep -q 'ÉCHEC' "/home/$USER_NAME/.cache/novara-shell.log"
# --- ARRÊT BRUTAL (SIGKILL) de plasmashell : le bureau doit revenir TOUT SEUL (surveillance de session), avec la bonne disposition, les épinglages et les réglages.
wait_shell() {   # $1 = panneaux attendus, $2 = secondes max
  for _ in $(seq 1 "$2"); do shell_up && [ "$(count_panels)" = "$1" ] && return 0; sleep 1; done; return 1
}
export -f wait_shell
one_shell() { [ "$(pgrep -u "$USER_NAME" -x plasmashell | wc -l)" = 1 ]; }
export -f one_shell
settings_style() { U python3 -c "from novara import settings; print(settings.load()['taskbar']['style'])" 2>/dev/null; }
export -f settings_style
killdiag() {   # preuves sur l'état du shell (processus, noms D-Bus, plantages noyau/session, sortie du shell relancé, journal des changements)
  echo "=====DIAG-KILL $1====="
  ps -u "$USER_NAME" -o pid,ppid,etimes,stat,cmd | grep -i "plasmashell\|ksmserver\|kscreenlocker\|novara-shell-guard" | grep -v grep | sed 's/^/DIAGKILL ps: /'
  U qdbus 2>&1 | grep -i "plasmashell\|ksmserver" | head -6 | sed 's/^/DIAGKILL dbus: /'
  dmesg 2>/dev/null | grep -i "plasmashell\|segfault" | tail -5 | sed 's/^/DIAGKILL dmesg: /'
  journalctl -b --no-pager 2>/dev/null | grep -i "plasmashell\|drkonqi\|kcrash" | tail -8 | cut -c1-200 | sed 's/^/DIAGKILL journal: /'
  tail -12 "/home/$USER_NAME/.cache/novara-plasmashell.log" 2>/dev/null | cut -c1-200 | sed 's/^/DIAGKILL shellerr: /'
  tail -14 "/home/$USER_NAME/.cache/novara-shell.log" 2>/dev/null | cut -c1-200 | sed 's/^/DIAGKILL shelllog: /'
}
chk taskbar-watch-running pgrep -u "$USER_NAME" -f /usr/bin/novara-shell-guard
killdiag "avant la première panne"
for n in 1 2 3; do
  t0=$(date +%s); pkill -9 -u "$USER_NAME" -x plasmashell
  chk "taskbar-kill9-$n-shell-returns-by-itself" wait_shell 4 150
  echo "NOTE panne $n : bureau revenu en $(( $(date +%s) - t0 )) s"
  chk "taskbar-kill9-$n-single-shell" bash -c 'sleep 6; one_shell'
  chk "taskbar-kill9-$n-pins-kept" pins_have_extra
  chk "taskbar-kill9-$n-settings-kept" bash -c '[ "$(settings_style)" = capsules ]'
  killdiag "après la panne $n"
done
shot "barre-apres-kill9-capsules" 3
# quatre gardes simultanés + la surveillance, shell mort : un seul shell
pkill -9 -u "$USER_NAME" -x plasmashell
for i in 1 2 3 4; do U timeout 250 /usr/bin/novara-shell-guard --once >/tmp/guard-par-$i.log 2>&1 & done
wait
chk taskbar-guard-concurrent-one-shell bash -c 'wait_shell 4 150 && sleep 6 && one_shell'
killdiag "après quatre gardes simultanés"
# la panne frappe les deux autres dispositions : retour de la BONNE disposition
for st in single bar; do
  chk "taskbar-prepare-$st" switch_style $st
  chk "taskbar-$st-before-kill-ok" bash -c "wait_shell 1 60"
  pkill -9 -u "$USER_NAME" -x plasmashell
  chk "taskbar-kill9-$st-restores-$st" wait_shell 1 150
  chk "taskbar-kill9-$st-single-shell" bash -c 'sleep 6; one_shell'
  chk "taskbar-kill9-$st-pins-kept" pins_have_extra
  chk "taskbar-kill9-$st-settings-kept" bash -c "[ \"\$(settings_style)\" = $st ]"
  shot "barre-apres-kill9-$st" 3
done
# configuration abîmée par une panne : la surveillance doit revenir à la dernière configuration vérifiée
chk taskbar-prepare-capsules-for-corruption switch_style capsules spread
pkill -9 -u "$USER_NAME" -x plasmashell; sleep 1
printf 'garbage\0\0[[[ not a config\n' > "/home/$USER_NAME/.config/plasma-org.kde.plasma.desktop-appletsrc"
chown "$USER_NAME": "/home/$USER_NAME/.config/plasma-org.kde.plasma.desktop-appletsrc"
chk taskbar-corrupted-config-recovered wait_shell 4 200
chk taskbar-corrupted-config-pins-kept pins_have_extra
chk taskbar-corrupted-config-wallpaper-kept grep -q "wallpapers/Novara" "/home/$USER_NAME/.config/plasma-org.kde.plasma.desktop-appletsrc"
chk taskbar-corrupted-config-copy-kept test -f "/home/$USER_NAME/.config/plasma-org.kde.plasma.desktop-appletsrc.broken"
shot "barre-apres-configuration-abimee" 3
killdiag "fin des tests de récupération"
cp -f "/home/$USER_NAME/.cache/novara-shell.log" /tmp/novara-shell.log 2>/dev/null
echo "=====JOURNAL DU SHELL (novara-shell.log)====="; sed 's/^/SHELLLOG /' /tmp/novara-shell.log 2>/dev/null | tail -80
echo "=====JOURNAL plasmashell relancé====="; sed 's/^/SHELLERR /' "/home/$USER_NAME/.cache/novara-plasmashell.log" 2>/dev/null | tail -30
# retour à la disposition par défaut pour la suite (et pour le redémarrage réel)
switch_style capsules spread >/dev/null 2>&1
capsule_check "final-apres-robustesse" 4
chk shell-guard-autostart-installed test -f /etc/xdg/autostart/novara-shell-guard.desktop
chk shell-guard-executable test -x /usr/bin/novara-shell-guard
chk launcher-plasmoid-installed test -f /usr/share/plasma/plasmoids/org.novara.launcher/contents/ui/main.qml
# écran de verrouillage : verrouillage réel de la session puis capture
echo "NOTE lockrc: $(U kreadconfig5 --file kscreenlockerrc --group Greeter --group Wallpaper --group org.kde.image --group General --key Image) | $(ls -l /usr/share/wallpapers/Novara/contents/images/1920x1080.png 2>&1)"
U qdbus-qt5 org.freedesktop.ScreenSaver /ScreenSaver org.freedesktop.ScreenSaver.Lock 2>/dev/null || loginctl lock-session "$(loginctl list-sessions --no-legend | awk -v u="$USER_NAME" '$3==u{print $1; exit}')" 2>/dev/null || true
sleep 6
shot "lockscreen" 3
shot "lockscreen-interaction" 12
chk lock-greeter-running bash -c 'pgrep -f kscreenlocker_greet >/dev/null'
loginctl unlock-sessions 2>/dev/null || true
sleep 3
# mesures de démarrage et mémoire (chiffres réels uniquement)
echo "NOTE profils : powerprofilesctl est refusé par polkit au compte de test (pas de session logind active pour runuser) ; la partie KDE/KWin des profils est vérifiée, le mode power-profiles-daemon ne l'est pas dans cette VM"
echo "MEASURE systemd_analyze_time $(systemd-analyze time 2>/dev/null | head -1 | tr -s ' ')"
echo "MEASURE services_running $(systemctl list-units --type=service --state=running --no-legend | wc -l)"
echo "MEASURE processes_total $(ps -e --no-headers | wc -l)"
echo "MEASURE top_mem_processes $(ps -eo comm,rss --sort=-rss --no-headers | head -6 | awk '{printf "%s=%dMiB ", $1, $2/1024}')"
systemd-analyze blame --no-pager 2>/dev/null | head -12 | sed 's/^/BLAME /'

chk anim-effects-enabled bash -c 'for k in fadingpopupsEnabled slideEnabled kwin4_effect_squashEnabled; do v=$(runuser -u '"$USER_NAME"' -- kreadconfig5 --file kwinrc --group Plugins --key $k); [ "$v" = true ] || { echo "$k=$v"; exit 1; }; done'
chk sound-player-present bash -c 'which canberra-gtk-play || which paplay || which pw-play'
echo "=====NOVARA UPDATE (OTA)====="
chk ota-build-info bash -c 'python3 -c "import json; d = json.load(open(\"/usr/share/novara/build-info.json\")); assert d[\"build\"] > 0 and d[\"commit\"], d; print(d)"'
chk ota-pubkey-shipped grep -q "BEGIN PUBLIC KEY" /usr/share/novara/update-pubkey.pem
chk ota-refuses-garbage bash -c '! echo "pas un lot" | /usr/libexec/novara-admin-helper ota-apply'
chk ota-refuses-unsigned python3 - <<'PYEOF'
import io, json, subprocess, tarfile, sys
def tar(members):
    b = io.BytesIO()
    with tarfile.open(fileobj=b, mode="w") as t:
        for n, d in members:
            ti = tarfile.TarInfo(n); ti.size = len(d); t.addfile(ti, io.BytesIO(d))
    return b.getvalue()
man = json.dumps({"build": 99999, "min_base_build": 0, "archive_sha256": "0" * 64, "files": {}, "removed": []}).encode()
raw = tar([("manifest.json", man), ("manifest.json.sig", b"\0" * 64), ("payload.tar.gz", b"x")])
p = subprocess.run(["/usr/libexec/novara-admin-helper", "ota-apply"], input=raw, capture_output=True)
sys.exit(0 if p.returncode != 0 and b"signature" in p.stderr + p.stdout else 1)
PYEOF
chk ota-check-api-or-network-unavailable U python3 -c '
import urllib.error
from novara import ota_core
try:
    r = ota_core.check("beta")
    print("disponible" if r else "à jour")
except (urllib.error.URLError, OSError, TimeoutError) as e:
    print("RÉSEAU/API INDISPONIBLE (non prouvé dans cette exécution) :", e)'
echo "=====NOVARA UPDATE : mise à jour réelle sur le système installé (clés JETABLES du disque de test)====="
OTA=/usr/local/lib/novara-vmtest/ota
if [ -f "$OTA/bundle-good.tar" ]; then
  HELPER=/usr/libexec/novara-admin-helper
  PUB=/usr/share/novara/update-pubkey.pem; EK=/usr/share/novara/update-enc.key
  chk ota-cryptography-available python3 -c "import cryptography"
  BEFORE="$(python3 -c "import json;print(json.load(open('/usr/share/novara/build-info.json'))['build'])")"
  # 1) la clé du produit refuse un lot signé avec une autre clé
  chk ota-e2e-product-key-refuses bash -c "! $HELPER ota-apply < $OTA/bundle-good.tar"
  # 2) clés de test (disque jetable uniquement) ; la clé produit est sauvegardée puis restaurée
  cp -p "$PUB" /tmp/pub.product; HAD_EK=0; [ -f "$EK" ] && { HAD_EK=1; cp -p "$EK" /tmp/ek.product; }
  install -m 0644 "$OTA/test-pub.pem" "$PUB"; install -m 0600 "$OTA/test-enc.key" "$EK"
  # 3) lot falsifié refusé, rien n'est écrit
  chk ota-e2e-tampered-refused bash -c "! $HELPER ota-apply < $OTA/bundle-tampered.tar && test ! -e /usr/share/novara/ota-test-marker.txt"
  # 4) données utilisateur avant
  install -d -o "$USER_NAME" -g "$USER_NAME" "/home/$USER_NAME/Documents"
  echo "mes données" > "/home/$USER_NAME/Documents/ota-keep.txt"; chown "$USER_NAME:$USER_NAME" "/home/$USER_NAME/Documents/ota-keep.txt"
  H1="$(sha256sum "/home/$USER_NAME/Documents/ota-keep.txt" "/home/$USER_NAME/.config/novara/settings.json" 2>/dev/null | sha256sum)"
  # 5) application réelle
  chk ota-e2e-apply bash -c "$HELPER ota-apply < $OTA/bundle-good.tar"
  chk ota-e2e-build-updated bash -c "python3 -c \"import json;assert json.load(open('/usr/share/novara/build-info.json'))['build']==999999\""
  chk ota-e2e-marker-present grep -qx "ota-e2e-ok" /usr/share/novara/ota-test-marker.txt
  chk ota-e2e-apps-still-import python3 -c "import novara.ui, novara.shell_ui"
  chk ota-e2e-user-data-kept bash -c "test \"\$(sha256sum /home/$USER_NAME/Documents/ota-keep.txt /home/$USER_NAME/.config/novara/settings.json 2>/dev/null | sha256sum)\" = \"$H1\""
  # 6) retour arrière
  chk ota-e2e-rollback bash -c "$HELPER ota-rollback"
  chk ota-e2e-rollback-build-restored bash -c "python3 -c \"import json;assert json.load(open('/usr/share/novara/build-info.json'))['build']==$BEFORE\""
  chk ota-e2e-rollback-marker-removed test ! -e /usr/share/novara/ota-test-marker.txt
  chk ota-e2e-user-data-kept-after-rollback bash -c "test \"\$(sha256sum /home/$USER_NAME/Documents/ota-keep.txt /home/$USER_NAME/.config/novara/settings.json 2>/dev/null | sha256sum)\" = \"$H1\""
  # 7) restauration des clés du produit
  cp -p /tmp/pub.product "$PUB"; if [ "$HAD_EK" = 1 ]; then cp -p /tmp/ek.product "$EK"; else rm -f "$EK"; fi
  chk ota-e2e-product-key-restored grep -q "BEGIN PUBLIC KEY" "$PUB"
else
  echo "NOTE ota-e2e non exécuté : aucun lot de test injecté"
fi

echo "=====SECRETS : aucune clé privée de signature Novara dans le système installé====="
chk secrets-no-signing-private-key bash -c '
PUBFP="$(openssl pkey -pubin -in /usr/share/novara/update-pubkey.pem -pubout -outform DER 2>/dev/null | sha256sum | cut -d" " -f1)"
found=0
while IFS= read -r f; do
  fp="$(openssl pkey -in "$f" -pubout -outform DER 2>/dev/null | sha256sum | cut -d" " -f1)"
  [ "$fp" = "$PUBFP" ] && { echo "CLÉ PRIVÉE DE SIGNATURE TROUVÉE : $f"; found=1; }
done < <(grep -rIl --exclude-dir=proc --exclude-dir=sys --exclude-dir=dev --exclude-dir=run -e "-----BEGIN PRIVATE KEY-----" -e "-----BEGIN OPENSSH PRIVATE KEY-----" /usr /etc /var/lib /opt /root /home /srv 2>/dev/null)
test $found = 0'
chk secrets-enc-key-root-only bash -c '[ ! -e /usr/share/novara/update-enc.key ] || [ "$(stat -c %a:%U /usr/share/novara/update-enc.key)" = "600:root" ]'
chk secrets-no-debug-pin-in-system bash -c '! grep -rIl --exclude-dir=proc --exclude-dir=sys 972350 /usr/share/novara /usr/lib/python3/dist-packages/novara /usr/libexec /etc/novara 2>/dev/null | grep -q .'

echo "=====NOVARA OS SERVER : publication signée de bout en bout (clé jetable, dépôt simulé)====="
SRV=/usr/local/lib/novara-vmtest/server
if [ -x "$SRV/install-server-edition.sh" ]; then
  chk server-desktop-has-no-publisher bash -c '! test -e /usr/bin/novara-publisher && ! test -e /usr/bin/novara-publisher-cli && ! test -e /var/lib/novara-server && ! grep -qx server /etc/novara/edition 2>/dev/null'
  chk server-cli-refused-on-desktop bash -c "! python3 $SRV/usr/bin/novara-publisher-cli status"
  chk server-install bash "$SRV/install-server-edition.sh" "$USER_NAME"
  chk server-edition-file grep -qx server /etc/novara/edition
  chk server-keydir-private bash -c "test \"\$(stat -c %a:%U /var/lib/novara-server/keys)\" = \"700:$USER_NAME\""
  chk server-keygen bash -c "echo 'phrase-secrete-vm-test-1' | runuser -u $USER_NAME -- novara-publisher-cli keygen"
  chk server-key-encrypted grep -q "ENCRYPTED" /var/lib/novara-server/keys/signing-key.enc.pem
  chk server-key-mode-600 bash -c 'test "$(stat -c %a /var/lib/novara-server/keys/signing-key.enc.pem)" = 600'
  chk server-key-not-the-product-key bash -c '! cmp -s /var/lib/novara-server/keys/signing-pub.pem /usr/share/novara/update-pubkey.pem'
  rm -rf /tmp/pubsrc /tmp/ghsim; mkdir -p /tmp/pubsrc/usr/share/novara; printf 'server-e2e-ok' > /tmp/pubsrc/usr/share/novara/server-e2e-marker.txt
  chmod -R a+rX /tmp/pubsrc
  echo '{"source_dir":"/tmp/pubsrc","version":"9.9.9","build":9999999,"channel":"stable","title":"Test Server VM","description":"essai","news":["a"]}' > /tmp/pubspec.json
  chk server-publish-wrong-passphrase bash -c "! (echo 'mauvaise-phrase-1234' | runuser -u $USER_NAME -- novara-publisher-cli publish /tmp/pubspec.json --yes --uploader dir:/tmp/ghsim) && ! test -e /tmp/ghsim"
  chk server-publish-dry-run bash -c "echo 'phrase-secrete-vm-test-1' | runuser -u $USER_NAME -- novara-publisher-cli publish /tmp/pubspec.json --dry-run --uploader dir:/tmp/ghsim && ! test -e /tmp/ghsim"
  chk server-publish bash -c "echo 'phrase-secrete-vm-test-1' | runuser -u $USER_NAME -- novara-publisher-cli publish /tmp/pubspec.json --yes --uploader dir:/tmp/ghsim"
  chk server-publish-assets bash -c 'ls /tmp/ghsim/belgrade-b9999999/ | tr "\n" " " | grep -q "manifest.json.sig" && test -f /tmp/ghsim/belgrade-b9999999/novara-update-b9999999.tar.gz'
  chk server-history-recorded bash -c 'test "$(grep -c published /var/lib/novara-server/history.jsonl)" = 1'
  chk server-publish-downgrade-refused bash -c "! (echo 'phrase-secrete-vm-test-1' | runuser -u $USER_NAME -- novara-publisher-cli publish /tmp/pubspec.json --yes --uploader dir:/tmp/ghsim) && test \"\$(ls /tmp/ghsim | wc -l)\" = 1"
  chk server-client-verifies-publication python3 /usr/local/lib/novara-vmtest/server-client-check.py /tmp/ghsim/belgrade-b9999999 9999999 /var/lib/novara-server/keys/signing-pub.pem /usr/share/novara/update-pubkey.pem
  U bash -c 'nohup novara-publisher >/tmp/pub-gui.log 2>&1 &'
  sleep 10
  chk server-gui-window-running pgrep -u "$USER_NAME" -f "/usr/bin/novara-publisher"
  shot guest-publisher 4
  pkill -u "$USER_NAME" -f "/usr/bin/novara-publisher" || true
  # retour à l'édition Desktop (la VM jetable ne doit pas rester en Server pour la suite)
  rm -f /usr/bin/novara-publisher /usr/bin/novara-publisher-cli /usr/share/applications/novara-publisher.desktop /usr/lib/python3/dist-packages/novara/publisher_ui.py /etc/novara/edition
  rm -rf /var/lib/novara-server /tmp/pubsrc /tmp/ghsim /tmp/pubspec.json
  chk server-cleanup-back-to-desktop bash -c '! test -e /usr/bin/novara-publisher && ! test -e /etc/novara/edition'
else
  echo "NOTE server non exécuté : édition Server non injectée"
fi

chk installer-no-kde-ubuntu-in-slides bash -c '! grep -rIil "kde\|ubuntu\|kubuntu" /etc/calamares/branding/novara/ 2>/dev/null'

echo "=====NOTIFICATIONS (système complet : niveaux, 20 s, doublons, historique, compteur, sons, menus)====="
close_all_gui
U python3 -c "from novara import notify_core as n; n.clear_history()"
pkill -u "$USER_NAME" -f novara-notificationd 2>/dev/null; sleep 2
U novara-notificationd > /tmp/notifd.log 2>&1 &
sleep 4
chk notif-daemon-restarted bash -c 'pgrep -u '"$USER_NAME"' -f novara-notificationd >/dev/null'
chk notif-count-zero-state bash -c 'test "$(nstate)" = n0'
chk notif-dbus-count U bash -c 'gdbus call --session --dest org.novara.Notifications --object-path /org/novara/Notifications --method org.novara.Notifications.Count | grep -q "(0,)"'

# --- jamais au-dessus du menu Démarrer / des Quick Settings
for pop in menu quick; do
  U novara-$pop > /tmp/pop-$pop.log 2>&1 &
  sleep 6
  NB="$(ntoasts)"
  U novara-notify info "Pendant $pop" "Ne doit pas masquer le $pop" >/dev/null 2>&1
  sleep 3
  chk "notif-held-while-$pop-open" bash -c 'test "$(ntoasts)" = '"$NB"
  shot "notif-$pop-ouvert-sans-toast" 8
  close_all_gui
  sleep 3
  chk "notif-released-after-$pop" bash -c 'test "$(ntoasts)" -gt '"$NB"
  sleep 22   # laisse expirer (20 s) la notification libérée pour que la mesure suivante parte de zéro
done
chk notif-count-after-popups bash -c 'test "$(ncount)" = 2 && test "$(nstate)" = n2'
shot notif-liberees-apres-menus 8
sleep 26
chk notif-auto-dismissed-after-20s bash -c 'test "$(ntoasts)" = 0'
chk notif-kept-in-history-after-20s bash -c 'test "$(ncount)" = 2'

# --- anti-spam : 12 notifications d'une même application en salve
cleanup_spam() { U python3 -c 'from novara import notify_core as n
for e in n.load_history(limit=None):
    if e.get("app") == "spamtest": n.delete(e["id"])'; }
export -f cleanup_spam
U python3 -c 'from novara import notify_core as n
for i in range(12): n.send("info", "Salve %d" % i, "message %d" % i, "spamtest")'
sleep 4
chk notif-antispam-history-keeps-all bash -c 'test "$(ncount)" = 14'
chk notif-antispam-limits-toasts bash -c 'test "$(ntoasts)" -ge 1 && test "$(ntoasts)" -le 6'
shot notif-antispam-actif 6
cleanup_spam
sleep 24
U python3 -c 'from novara import settings; settings.save({**settings.load(), "antispam": False})'
U python3 -c 'from novara import notify_core as n
for i in range(8): n.send("info", "Libre %d" % i, "message %d" % i, "spamtest")'
sleep 4
chk notif-antispam-off-shows-all bash -c 'test "$(ntoasts)" -ge 7'
cleanup_spam
U python3 -c 'from novara import settings; settings.save({**settings.load(), "antispam": True})'
sleep 24
chk notif-antispam-cleanup-count bash -c 'test "$(ncount)" = 2 && test "$(ntoasts)" = 0'

# --- niveaux, doublons, compteur
for lv in info normal success warning urgent critical; do
  chk "notif-send-$lv" U novara-notify "$lv" "Niveau $lv" "Notification de test ($lv)"
done
chk notif-count-8 bash -c 'test "$(ncount)" = 8 && test "$(nstate)" = n8'
U novara-notify info "Doublon" "même texte" >/dev/null 2>&1
U novara-notify info "Doublon" "même texte" >/dev/null 2>&1
chk notif-no-duplicate-count bash -c 'test "$(ncount)" = 9'
chk notif-duplicate-counter-x2 bash -c 'U python3 -c "
from novara import notify_core as n
e = [x for x in n.load_history(limit=None) if x[\"title\"] == \"Doublon\"]
assert len(e) == 1 and e[0][\"count\"] == 2, e"'
sleep 2
shot notif-6-niveaux-et-pastille 10
chk notif-toast-windows-visible bash -c 'test "$(ntoasts)" -ge 6'

# --- l'historique survit à un redémarrage du service de notifications
pkill -u "$USER_NAME" -f novara-notificationd 2>/dev/null; sleep 2
U novara-notificationd > /tmp/notifd2.log 2>&1 &
sleep 4
chk notif-persist-across-daemon-restart bash -c 'test "$(ncount)" = 9 && test "$(nstate)" = n9'

# --- fermeture avec le trait : l'hôte clique sur le trait du toast (marqueur), la notification reste dans l'historique
U novara-notify critical "À fermer" "avec le trait" >/dev/null 2>&1
sleep 3
chk notif-single-toast-before-click bash -c 'test "$(ntoasts)" = 1'
shot notif-avant-clic-trait 6
shot notif-clic-trait 12
chk notif-bar-click-closes-toast bash -c 'test "$(ntoasts)" = 0'
chk notif-bar-click-keeps-history bash -c 'test "$(ncount)" = 10 && test "$(nstate)" = n10'

# --- durée choisie : un toast de 2 s disparaît tout seul, l'historique le garde
N0="$(ntoasts)"
U gdbus call --session --dest org.novara.Notifications --object-path /org/novara/Notifications --method org.novara.Notifications.SendTimed info "Éphémère" "2 s" test 2000 >/dev/null 2>&1
sleep 1.2
chk notif-timed-appears bash -c 'test "$(ntoasts)" -gt '"$N0"
sleep 4
chk notif-timed-disappears bash -c 'test "$(ntoasts)" -le '"$N0"
chk notif-timed-kept-in-history bash -c 'test "$(ncount)" = 11'

# --- sons : un son distinct par niveau, fichiers et lecteur présents (la lecture audible n'est pas vérifiable dans la VM)
chk notif-sound-files-and-player U python3 -c "
from novara import notify_core as n
cmds = [n.sound_command(lv, {'notify_sound': True}) for lv in n.LEVELS]
assert all(cmds), cmds
assert len({c[1] for c in cmds}) == len(n.LEVELS), cmds"
chk notif-sound-off-setting U python3 -c "
from novara import notify_core as n
assert n.sound_command('info', {'notify_sound': False}) is None"

# --- interface réelle (hors écran) : trait, animations, suppression, « Tout effacer » avec confirmation, maintien
chk notif-ui-behaviour U env QT_QPA_PLATFORM=offscreen python3 -c "
import os, time
from PyQt5.QtWidgets import QApplication, QPushButton
from novara import notify_core as n, shell_ui, ui, settings
app = QApplication([])
def spin(ms):
    end = time.time() + ms / 1000
    while time.time() < end:
        app.processEvents(); time.sleep(0.01)
# durées
assert ui.Toast('info', 'T', 'b').timeout == 20000
assert ui.Toast('critical', 'T', 'b').timeout == 0
assert ui.Toast('urgent', 'T', 'b').timeout > 20000
# sons demandés à l'affichage
played = []
n.play_sound = lambda lv, conf, **k: played.append(lv)
before = n.count()
t = ui.Toast('info', 'Anim', 'x', 0, 'updater'); t.animated = True
t._display(); spin(450)
assert t.isVisible() and abs(t.windowOpacity() - 1.0) < 0.02, t.windowOpacity()      # fondu d'entrée terminé
assert played == ['info'], played
t.bar.clicked.emit(); spin(450)                                                      # le trait ferme (fondu de sortie)
from PyQt5 import sip
assert sip.isdeleted(t) or not t.isVisible()
assert n.count() == before                                                           # fermer à l'écran ne supprime rien
# maintien pendant un menu ouvert
rt = os.environ['XDG_RUNTIME_DIR']; pf = os.path.join(rt, 'novara-quick.pid'); open(pf, 'w').write(str(os.getpid()))
h = ui.Toast('info', 'Tenue', 'x', 0); h.present()
assert h in ui.Toast.HELD and not h.isVisible()
os.unlink(pf); ui.Toast._release(); spin(300)
assert h.isVisible() and h not in ui.Toast.HELD
h.dismiss(); spin(450)
assert sip.isdeleted(h) or not h.isVisible()
# Quick Settings : liste, suppression, tout effacer avec confirmation
q = shell_ui.QuickSettings()
total = n.count(); assert total > 0 and q.n_list.count() == total, (total, q.n_list.count())
btn = [b for b in q.n_list.itemWidget(q.n_list.item(0)).findChildren(QPushButton)][0]
btn.click(); assert n.count() == total - 1 and q.n_list.count() == total - 1
q.ask_clear(True); assert not q.btn_yes.isHidden() and not q.n_ask.isHidden()
q.ask_clear(False); assert n.count() == total - 1                                    # annuler ne supprime rien
q.ask_clear(True); q.do_clear(); assert n.count() == 0 and q.n_list.count() == 1     # (1 ligne « Aucune notification »)
print('ui ok')"
chk notif-count-zero-after-clear bash -c 'sleep 1; test "$(nstate)" = n0'

# --- recrée un historique connu pour la vérification après VRAI redémarrage (étape 2)
for t in "Mise à jour" "Sécurité" "Doublon"; do U novara-notify normal "$t" "persistance" >/dev/null 2>&1; done
U novara-notify normal "Doublon" "persistance" >/dev/null 2>&1
sleep 2
mkdir -p /var/lib/novara-vmtest
ncount > /var/lib/novara-vmtest/notif-expected-count
U python3 -c 'from novara import notify_core as n; print("|".join(e["title"] for e in n.load_history(limit=None)))' > /var/lib/novara-vmtest/notif-expected-titles
echo "NOTE historique attendu après redémarrage : $(cat /var/lib/novara-vmtest/notif-expected-count) entrées : $(cat /var/lib/novara-vmtest/notif-expected-titles)"
shot notif-avant-redemarrage 8
close_all_gui

# disposition choisie AVANT le redémarrage réel (une barre flottante ou barre alignée à droite selon l'installation) : doit être conservée
RS="$(cat /usr/local/lib/novara-vmtest/reboot-style 2>/dev/null || echo single)"
chk reboot-style-apply switch_style "$RS"
sleep 20
chk reboot-style-panels bash -c '[ "$(count_panels)" = 1 ]'
shot "layout-avant-redemarrage-$RS" 4
echo "$RS" > /var/lib/novara-vmtest/reboot-style-expected
echo "$EXTRA" > /var/lib/novara-vmtest/reboot-pin-expected
U python3 -c "from novara import settings; t = settings.load()['taskbar']; print(t['style'], t['height'], t.get('position'))" > /var/lib/novara-vmtest/reboot-settings-expected
echo "=====BILAN====="
echo "MEASURE checks_pass $PF"
echo "MEASURE checks_fail $FF"
# redémarrage RÉEL : l'étape 2 (même script) vérifie que l'historique a persisté
touch /var/lib/novara-vmtest/stage2
sync
echo "NOVARA-REBOOTING"
systemctl reboot
