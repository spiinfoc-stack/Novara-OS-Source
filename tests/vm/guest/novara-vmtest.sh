#!/bin/bash
# Test fonctionnel EXÉCUTÉ DANS LA VM, sur le système installé, après la première connexion de l'utilisateur de test.
# Injecté par tests/vm/install_test.py (uniquement sur le disque de test jetable). Sortie : port série /dev/ttyS0 -> journal CI.
# Les lignes « CHECK <nom> PASS|FAIL|SKIP » sont exploitées par l'hôte ; « NOVARA-SHOT <nom> » demande une capture d'écran.
exec > /dev/ttyS0 2>&1
USER_NAME="${1:-testnovara}"
UIDN="$(id -u "$USER_NAME")"
echo "=====NOVARA-VMTEST-BEGIN====="
date -u

PF=0; FF=0
chk() { # chk <nom> <commande...> : PASS si la commande réussit
  local name="$1"; shift
  if out="$("$@" 2>&1)"; then echo "CHECK $name PASS"; PF=$((PF+1)); else echo "CHECK $name FAIL :: $(echo "$out" | head -3 | tr '\n' ' ')"; FF=$((FF+1)); fi
}
shot() { echo "NOVARA-SHOT $1"; sleep "${2:-8}"; }

# --- attendre la session graphique de l'utilisateur
for _ in $(seq 1 150); do pgrep -u "$USER_NAME" plasmashell >/dev/null && break; sleep 2; done
PID="$(pgrep -u "$USER_NAME" plasmashell | head -1)"
if [ -z "$PID" ]; then echo "CHECK session-plasma FAIL :: plasmashell absent"; echo "=====NOVARA-VMTEST-END====="; exit 0; fi
echo "CHECK session-plasma PASS"
sleep 45   # laisser le bureau se stabiliser (autostarts, démon de notifications)

penv() { tr '\0' '\n' < "/proc/$PID/environ" | grep "^$1=" | head -1 | cut -d= -f2-; }
U() { runuser -u "$USER_NAME" -- env DISPLAY="$(penv DISPLAY)" XAUTHORITY="$(penv XAUTHORITY)" XDG_RUNTIME_DIR="/run/user/$UIDN" \
        DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$UIDN/bus" HOME="/home/$USER_NAME" LANG="$(penv LANG)" "$@"; }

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
for lv in info normal important urgent; do
  chk "notify-$lv" U novara-notify "$lv" "Test $lv" "Notification de test ($lv)"
done
sleep 1
chk history-has-4 bash -c 'test "$(U python3 -c "from novara import notify_core as n; print(len([e for e in n.load_history() if e[\"title\"].startswith(\"Test \")]))")" -ge 4'
chk dnd-masks-normal U python3 -c '
from novara import notify_core, settings
c = settings.load(); c["dnd"] = True
assert not notify_core.should_show("normal", c) and notify_core.should_show("urgent", c)'
shot notifications-toasts 6
U novara-notify urgent "Urgent" "Reste affichée jusqu'à fermeture"; U novara-notify important "Important" "Orange"; U novara-notify normal "Normale" "Bleue"; U novara-notify info "Information" "Verte"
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
shot theme-glass-bureau 6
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
for app in settings control-center security monitor files notifications devtools users recovery updater store sysinfo welcome; do
  U novara-$app > /tmp/app-$app.log 2>&1 &
  P=$!
  sleep 7
  if kill -0 $P 2>/dev/null; then echo "CHECK app-$app PASS"; PF=$((PF+1)); else echo "CHECK app-$app FAIL :: $(head -3 /tmp/app-$app.log | tr '\n' ' ')"; FF=$((FF+1)); fi
  shot "app-$app" 3
  kill $P 2>/dev/null; sleep 1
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
pkill -u "$USER_NAME" -f '/usr/bin/novara-(settings|control-center|security|monitor|files|notifications|devtools|users|recovery|updater|store|sysinfo|welcome)' || true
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

echo "=====BILAN====="
echo "MEASURE checks_pass $PF"
echo "MEASURE checks_fail $FF"
echo "=====NOVARA-VMTEST-END====="
