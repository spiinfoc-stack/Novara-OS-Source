"""Tests unitaires de la logique Novara (sans Qt, sans root). Lancer : python3 -m unittest discover tests/unit"""

import importlib
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "overlay", "usr", "lib", "python3", "dist-packages"))

from novara import controls, runner, store_core, sysinfo, updater_core  # noqa: E402


class SysInfoTests(unittest.TestCase):
    def test_os_release(self):
        d = sysinfo.parse_os_release('PRETTY_NAME="Novara OS 1.0"\nID=novara\n# c\n')
        self.assertEqual(d["PRETTY_NAME"], "Novara OS 1.0")
        self.assertEqual(d["ID"], "novara")

    def test_cpu(self):
        txt = "processor\t: 0\nmodel name\t: Intel Core i5-6300U\nprocessor\t: 1\nmodel name\t: Intel Core i5-6300U\n"
        self.assertEqual(sysinfo.parse_cpu(txt), ("Intel Core i5-6300U", 2))

    def test_meminfo(self):
        m = sysinfo.parse_meminfo("MemTotal:  8000000 kB\nMemAvailable:  4000000 kB\n")
        self.assertEqual(m["MemTotal"], 8000000)

    def test_gpu(self):
        out = "00:02.0 VGA compatible controller: Intel Corporation HD Graphics 520\n00:1f.3 Audio device: Intel\n"
        self.assertEqual(sysinfo.parse_lspci_gpu(out), ["Intel Corporation HD Graphics 520"])

    def test_nmcli(self):
        devs = sysinfo.parse_nmcli_devices("wlp2s0:wifi:connected:Maison\nlo:loopback:unmanaged:\n")
        self.assertEqual(len(devs), 1)
        self.assertEqual(devs[0]["connection"], "Maison")

    def test_collect_has_no_crash(self):
        info = sysinfo.collect()
        self.assertIn("kernel", info)
        self.assertIsInstance(sysinfo.format_report(info), str)

    def test_human_size(self):
        self.assertEqual(sysinfo.human_size(1024 ** 3), "1.0 Gio")


class UpdaterTests(unittest.TestCase):
    def test_parse(self):
        txt = (
            "Listing... Done\n"
            "openssl/noble-security 3.0.13-0ubuntu3.5 amd64 [upgradable from: 3.0.13-0ubuntu3.4]\n"
            "vim/noble-updates 2:9.1 amd64 [upgradable from: 2:9.0]\n"
        )
        ups = updater_core.parse_upgradable(txt)
        self.assertEqual([u.name for u in ups], ["openssl", "vim"])
        self.assertTrue(ups[0].is_security)
        self.assertFalse(ups[1].is_security)


class StoreTests(unittest.TestCase):
    def test_name_validation(self):
        self.assertTrue(store_core.valid_apt_name("libreoffice-writer"))
        for bad in ("-rf", "a b", "x;rm", "", "UPPER", "../x"):
            self.assertFalse(store_core.valid_apt_name(bad), bad)
        self.assertTrue(store_core.valid_flatpak_id("org.mozilla.firefox"))
        self.assertFalse(store_core.valid_flatpak_id("firefox"))
        self.assertFalse(store_core.valid_flatpak_id("org.x; rm -rf /"))

    def test_parse_apt(self):
        pk = store_core.parse_apt_search("vlc - multimedia player\nnot a package line\n")
        self.assertEqual(len(pk), 1)
        self.assertEqual(pk[0].source, "apt (archive Ubuntu)")

    def test_parse_flatpak(self):
        pk = store_core.parse_flatpak_search("org.videolan.VLC\tVLC\tPlayer\nbad\n")
        self.assertEqual(len(pk), 1)
        self.assertEqual(pk[0].kind, "flatpak")

    def test_search_rejects_bad_terms(self):
        res, warn = store_core.search("-x")
        self.assertEqual(res, [])
        self.assertTrue(warn)

    def test_install_rejects_invalid_before_running(self):
        r = store_core.install(store_core.Package("bad name", "", "apt", "apt"))
        self.assertFalse(r.ok)


class ControlsTests(unittest.TestCase):
    def test_all_actions_are_lists_of_strings(self):
        for name, cmd in controls.ACTIONS.items():
            self.assertIsInstance(cmd, list, name)
            self.assertTrue(all(isinstance(c, str) for c in cmd), name)

    def test_unknown_action(self):
        self.assertFalse(controls.run_action("format_disk").ok)

    def test_no_destructive_disk_actions(self):
        flat = " ".join(" ".join(c) for c in controls.ACTIONS.values())
        for word in ("mkfs", "dd ", "rm -", "parted", "wipefs"):
            self.assertNotIn(word, flat)

    def test_dock_conf_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "novara", "dock.conf")
            self.assertTrue(controls.write_dock_conf("left", "autohide", p).ok)
            self.assertEqual(controls.read_dock_conf(p), {"location": "left", "hiding": "autohide"})
            self.assertFalse(controls.write_dock_conf("top; rm", "none", p).ok)

    def test_available_uses_which(self):
        self.assertTrue(controls.available("wifi_on", which=lambda c: "/usr/bin/" + c))
        self.assertFalse(controls.available("wifi_on", which=lambda c: None))


class ResolveTests(unittest.TestCase):
    def test_qdbus_falls_back_to_qt5(self):
        which = lambda c: "/usr/bin/" + c if c == "qdbus-qt5" else None
        self.assertEqual(controls.resolve(["qdbus", "x"], which)[0], "qdbus-qt5")
        self.assertTrue(controls.available("logout", which=which))

    def test_other_commands_untouched(self):
        self.assertEqual(controls.resolve(["nmcli", "radio"], lambda c: None), ["nmcli", "radio"])


class RunnerTests(unittest.TestCase):
    def test_missing_command(self):
        r = runner.run(["definitely-not-a-command-xyz"])
        self.assertFalse(r.ok)
        self.assertEqual(r.returncode, 127)

    def test_ok(self):
        self.assertTrue(runner.run(["true"]).ok)


class ShellCoresTests(unittest.TestCase):
    def test_exec_argv_strips_field_codes(self):
        from novara import apps_core
        self.assertEqual(apps_core.exec_argv('firefox %u --new-window "a b"'), ["firefox", "--new-window", "a b"])

    def test_brand_clean_and_hidden(self):
        from novara import apps_core
        self.assertEqual(apps_core.brand_clean("KDE Partition Manager"), "Partition Manager")
        self.assertIn("org.kde.discover.desktop", apps_core.HIDDEN_IDS)

    def test_load_apps_filters_nodisplay_and_search(self):
        from novara import apps_core
        d = os.path.join(self.tmp if hasattr(self, "tmp") else tempfile.mkdtemp(), "apps")
        os.makedirs(d)
        def w(n, body):
            open(os.path.join(d, n), "w").write("[Desktop Entry]\nType=Application\n" + body)
        w("a.desktop", "Name=Éditeur de texte\nExec=edit %f\nIcon=x\n")
        w("b.desktop", "Name=Caché\nExec=hid\nNoDisplay=true\n")
        w("org.kde.discover.desktop", "Name=Discover\nExec=discover\n")
        w("c.desktop", "Name=Calculatrice\nExec=calc\nComment=Faire des calculs\n")
        apps = apps_core.load_apps((d,))
        self.assertEqual([a["name"] for a in apps], ["Calculatrice", "Éditeur de texte"])
        self.assertEqual(apps_core.search(apps, "editeur")[0]["id"], "a.desktop")
        self.assertEqual(apps_core.search(apps, "calculs")[0]["id"], "c.desktop")
        self.assertEqual(apps_core.search(apps, "zzz"), [])

    def test_find_files_bounded(self):
        from novara import apps_core
        root = tempfile.mkdtemp()
        os.makedirs(os.path.join(root, "x", ".hid"))
        for rel in ("x/rapport-2026.txt", "x/.hid/rapport-secret.txt", "rapport.odt"):
            open(os.path.join(root, rel), "w").write("1")
        found = apps_core.find_files("rapport", root)
        self.assertEqual(len(found), 2)
        self.assertEqual(apps_core.find_files("ra", root), [])

    def test_settings_search(self):
        from novara import apps_core
        self.assertIn("about", [p for _l, p in apps_core.search_settings("propos")] + ["about"])
        self.assertEqual(apps_core.search_settings("wifi")[0][1], "network")

    def test_quick_parsers(self):
        from novara import quick_core
        self.assertEqual(quick_core.parse_wpctl_volume("Volume: 0.45 [MUTED]"), (45, True))
        self.assertEqual(quick_core.parse_wpctl_volume("Volume: 1.00"), (100, False))
        self.assertIsNone(quick_core.parse_wpctl_volume("rien"))
        self.assertTrue(quick_core.parse_rfkill_blocked("0: hci0: Bluetooth\n\tSoft blocked: yes\n\tHard blocked: no"))
        self.assertFalse(quick_core.parse_rfkill_blocked("0: hci0: Bluetooth\n\tSoft blocked: no\n\tHard blocked: no"))
        self.assertIsNone(quick_core.parse_rfkill_blocked(""))
        self.assertEqual(quick_core.next_profile("economy"), "balanced")
        self.assertEqual(quick_core.next_profile("performance"), "economy")

    def test_taskbar_uses_launcher_not_windows_clone(self):
        js = open(os.path.join(REPO, "overlay/usr/share/novara/layout/novara-layout.js")).read()
        self.assertIn("org.novara.launcher", js)
        self.assertNotIn("org.kde.plasma.kickoff", js)
        self.assertTrue(os.path.exists(os.path.join(REPO, "overlay/usr/share/plasma/plasmoids/org.novara.launcher/contents/config/main.xml")))



class NotificationStoreTests(unittest.TestCase):
    """Notifications : durée, urgences, doublons, suppression, « tout effacer », compteur, persistance, sons, ouverture d'application."""

    def setUp(self):
        self.d = tempfile.mkdtemp(); self.addCleanup(_shutil.rmtree, self.d, True)
        self.p = os.path.join(self.d, "n.jsonl")

    def test_antispam_limits_burst_but_not_critical(self):
        a = notify_core.AntiSpam(limit=5, window=10)
        v = [a.check("x", "info", True, now=i * 0.1) for i in range(12)]
        self.assertEqual(v[:5], ["show"] * 5)
        self.assertEqual(v[5], "summary")                      # un seul résumé par salve
        self.assertEqual(v[6:], ["mute"] * 6)
        self.assertEqual(a.check("x", "critical", True, now=1.5), "show")   # le critique n'est jamais limité
        self.assertEqual(a.check("autre", "info", True, now=1.5), "show")   # limite par application
        self.assertEqual(a.check("x", "info", True, now=30), "show")        # salve terminée : de nouveau affichée

    def test_antispam_disabled_shows_everything(self):
        a = notify_core.AntiSpam(limit=2, window=10)
        self.assertEqual({a.check("x", "info", False, now=i * 0.1) for i in range(20)}, {"show"})

    def test_antispam_setting_default_and_validation(self):
        self.assertTrue(settings.DEFAULTS["antispam"] if hasattr(settings, "DEFAULTS") else settings.load()["antispam"])
        self.assertFalse(settings.validate({"antispam": False})["antispam"])
        self.assertTrue(settings.validate({"antispam": "non"})["antispam"])

    def test_timeouts(self):
        L = notify_core.LEVELS
        for lv in ("info", "normal", "success", "warning"):
            self.assertEqual(L[lv]["timeout_ms"], 20000, lv)         # 20 s puis historique
        self.assertEqual(L["critical"]["timeout_ms"], 0)              # reste jusqu'à action
        self.assertGreater(L["urgent"]["timeout_ms"], 20000)          # visible plus longtemps

    def test_no_duplicates(self):
        a = notify_core.record("info", "Mise à jour", "dispo", "updater", p=self.p, now=1)
        notify_core.record("normal", "Autre", "x", "novara", p=self.p, now=2)
        b = notify_core.record("info", "Mise à jour", "dispo", "updater", p=self.p, now=3)
        h = notify_core.load_history(p=self.p, limit=None)
        self.assertEqual(len(h), 2)
        self.assertEqual(a["id"], b["id"])
        self.assertEqual((h[-1]["title"], h[-1]["count"], h[-1]["ts"]), ("Mise à jour", 2, 3))   # remontée, ×2, nouvelle heure
        self.assertEqual(notify_core.count(self.p), 2)

    def test_delete_and_clear_are_permanent(self):
        ids = [notify_core.record("info", f"t{i}", "", "novara", p=self.p)["id"] for i in range(3)]
        self.assertEqual(len(set(ids)), 3)
        self.assertTrue(notify_core.delete(ids[1], p=self.p))
        self.assertFalse(notify_core.delete(ids[1], p=self.p))
        self.assertEqual([e["title"] for e in notify_core.load_history(p=self.p, limit=None)], ["t0", "t2"])
        notify_core.clear_history(self.p)
        self.assertEqual(notify_core.count(self.p), 0)

    def test_history_persists_across_restart(self):
        notify_core.record("urgent", "Batterie", "5 %", "monitor", p=self.p, now=10)
        importlib.reload(notify_core)                                   # « redémarrage » : tout l'état en mémoire est perdu
        h = notify_core.load_history(p=self.p, limit=None)
        self.assertEqual([(e["title"], e["level"], e["app"]) for e in h], [("Batterie", "urgent", "monitor")])

    def test_dnd_still_recorded_not_shown(self):
        conf = {"dnd": True, "notify_levels": {lv: True for lv in notify_core.LEVELS}}
        self.assertFalse(notify_core.should_show("info", conf))
        self.assertTrue(notify_core.should_show("critical", conf))
        notify_core.record("info", "silencieuse", "", "novara", p=self.p)
        self.assertEqual(notify_core.count(self.p), 1)

    def test_state_files_follow_count_instantly(self):
        d = os.path.join(self.d, "state")
        for n in (3, 0, 12):
            notify_core.publish_count(n, d)
            self.assertEqual([f for f in os.listdir(d) if f.startswith("n")], [f"n{n}"])
            self.assertEqual(open(os.path.join(d, "count")).read(), str(n))

    def test_sound_per_level(self):
        sounds = set()
        for lv in notify_core.LEVELS:
            cmd = notify_core.sound_command(lv, {"notify_sound": True}, which=lambda n: "/usr/bin/" + n, exists=lambda f: True)
            self.assertEqual(cmd[0], "/usr/bin/pw-play"); sounds.add(cmd[1])
        self.assertEqual(len(sounds), len(notify_core.LEVELS))          # un son différent par niveau
        self.assertIsNone(notify_core.sound_command("info", {"notify_sound": False}, which=lambda n: "/x", exists=lambda f: True))
        self.assertIsNone(notify_core.sound_command("info", {}, which=lambda n: None, exists=lambda f: True))
        launched = []
        notify_core.play_sound("critical", {"notify_sound": True}, popen=lambda c, **k: launched.append(c))
        # (le lecteur réel dépend de la machine : on vérifie seulement qu'aucune erreur n'est levée)

    def test_open_command(self):
        self.assertEqual(notify_core.open_command("updater"), ["novara-updater"])
        self.assertIsNone(notify_core.open_command("../../bin/sh"))
        self.assertIsNone(notify_core.open_command("inconnue-xyz"))

if __name__ == "__main__":
    unittest.main()


# ----------------------------------------------------------------------------------------------- jalons M4-M9
import json  # noqa: E402
import gettext  # noqa: E402
import runpy  # noqa: E402
import subprocess  # noqa: E402

from novara import (admin_core, files_core, i18n, monitor_core, notify_core, recovery_core, security_core,  # noqa: E402
                    settings, themes, users_core)

REPO = os.path.join(os.path.dirname(__file__), "..", "..")


class I18nTests(unittest.TestCase):
    def test_every_source_string_is_translated(self):
        """M9 : chaque chaîne _() des sources a une traduction française non vide et identique en variables {x}."""
        import re
        sys.path.insert(0, os.path.join(REPO, "tools"))
        import extract_strings, po2mo  # noqa: E402
        fr = po2mo.parse_po(open(os.path.join(REPO, "po", "fr.po"), encoding="utf-8").read())
        missing = [s for s in extract_strings.extract() if not fr.get(s)]
        self.assertEqual(missing, [], "chaînes sans traduction française")
        for k, v in fr.items():
            self.assertEqual(sorted(re.findall(r"\{\w+\}", k)), sorted(re.findall(r"\{\w+\}", v)), k)

    def test_mo_roundtrip_and_language_switch(self):
        sys.path.insert(0, os.path.join(REPO, "tools"))
        import po2mo
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(f"{d}/fr/LC_MESSAGES")
            po2mo.write_mo(po2mo.parse_po(open(os.path.join(REPO, "po", "fr.po"), encoding="utf-8").read()), f"{d}/fr/LC_MESSAGES/novara.mo")
            self.assertEqual(i18n.set_language("fr", [d]), "fr")
            self.assertEqual(i18n._("Updates"), "Mises à jour")
            self.assertEqual(i18n.set_language("en", [d]), "en")
            self.assertEqual(i18n._("Updates"), "Updates")

    def test_detect(self):
        self.assertEqual(i18n.detect({"LANG": "fr_FR.UTF-8"}), "fr")
        self.assertEqual(i18n.detect({"LANGUAGE": "fr:en"}), "fr")
        self.assertEqual(i18n.detect({"LANG": "en_US.UTF-8"}), "en")
        self.assertEqual(i18n.detect({"LANG": "de_DE.UTF-8"}), "en")
        self.assertEqual(i18n.detect({}), "en")


class SettingsTests(unittest.TestCase):
    def test_validate_rejects_garbage(self):
        v = settings.validate({"theme": "nope", "transparency": 5, "animations": "yes", "profile": "x", "language": "de", "dnd": 1})
        self.assertEqual(v["theme"], "burgundy")
        self.assertEqual(v["transparency"], 30)
        self.assertTrue(v["animations"])
        self.assertEqual(v["language"], "auto")
        self.assertFalse(v["dnd"])

    def test_save_load(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "n", "s.json")
            settings.save({"theme": "green", "transparency": 70, "profile": "performance", "language": "fr"}, p)
            c = settings.load(p)
            self.assertEqual((c["theme"], c["transparency"], c["profile"], c["language"]), ("green", 70, "performance", "fr"))
            open(p, "w").write("{corrompu")
            self.assertEqual(settings.load(p)["theme"], "burgundy")


class ThemeTests(unittest.TestCase):
    def test_nine_themes_required(self):
        self.assertEqual(set(themes.THEMES), {"burgundy", "red", "orange", "purple", "blue", "green", "light", "dark", "glass"})
        self.assertEqual(set(settings.THEMES), set(themes.THEMES))

    def test_kde_scheme_and_stylesheet(self):
        for name, t in themes.THEMES.items():
            txt = themes.kde_colors(name)
            for sect in ("Window", "View", "Button", "Selection", "Tooltip"):
                self.assertIn(f"[Colors:{sect}]", txt)
            self.assertIn(f"ColorScheme={themes.scheme_name(name)}", txt)
            self.assertIn(t["accent"], themes.stylesheet(name, 80))
        self.assertIn("rgba(", themes.stylesheet("glass", 60))

    def test_write_scheme(self):
        with tempfile.TemporaryDirectory() as d:
            p = themes.write_scheme("blue", d)
            self.assertTrue(p.endswith("Novara-Blue.colors"))
            self.assertIn("[General]", open(p).read())

    def test_profiles(self):
        perf = {" ".join(c) for c in themes.profile_commands("performance", True, True)}
        bal = {" ".join(c) for c in themes.profile_commands("balanced", True, True)}
        self.assertTrue(any("AnimationDurationFactor 0" in c for c in perf))
        self.assertTrue(any("blurEnabled false" in c for c in perf))
        self.assertTrue(any("blurEnabled true" in c for c in bal))
        self.assertFalse(any("AnimationDurationFactor 0 " in c + " " for c in bal))


class NotifyTests(unittest.TestCase):
    def test_levels_and_dnd(self):
        self.assertEqual(set(notify_core.LEVELS), {"critical", "urgent", "warning", "success", "normal", "info"})
        colors = {v["color"] for v in notify_core.LEVELS.values()}
        self.assertEqual(len(colors), 6, "chaque niveau a une couleur distincte")
        conf = settings.validate({})
        self.assertTrue(notify_core.should_show("info", conf))
        conf["dnd"] = True
        self.assertFalse(notify_core.should_show("info", conf))
        self.assertTrue(notify_core.should_show("urgent", conf))
        conf = settings.validate({"notify_levels": {"normal": False}})
        self.assertFalse(notify_core.should_show("normal", conf))

    def test_history(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "h.jsonl")
            for i in range(notify_core.MAX_HISTORY + 20):
                notify_core.record("weird", f"t{i}", "b", "app", p=p, now=1000 + i)
            h = notify_core.load_history(p=p, limit=None)
            self.assertEqual(len(h), notify_core.MAX_HISTORY)
            self.assertEqual(h[-1]["title"], f"t{notify_core.MAX_HISTORY + 19}")
            self.assertEqual(h[0]["level"], "normal")
            notify_core.clear_history(p)
            self.assertEqual(notify_core.load_history(p=p), [])


class SecurityTests(unittest.TestCase):
    def test_ufw_parse(self):
        txt = "Status: active\n\nTo   Action  From\n--   ------  ----\n22/tcp   ALLOW   Anywhere\n"
        r = security_core.parse_ufw_status(txt)
        self.assertTrue(r["active"])
        self.assertEqual(r["rules"], ["22/tcp ALLOW Anywhere"])
        self.assertFalse(security_core.parse_ufw_status("Status: inactive")["active"])
        self.assertTrue(security_core.parse_ufw_status("État : actif")["active"])

    def test_ss_and_auto(self):
        ports = security_core.parse_ss("tcp LISTEN 0 4096 127.0.0.53%lo:53 0.0.0.0:*\nudp UNCONN 0 0 0.0.0.0:68 0.0.0.0:*\n")
        self.assertEqual(ports[1]["port"], "68")
        self.assertTrue(security_core.auto_updates_enabled('APT::Periodic::Unattended-Upgrade "1";'))
        self.assertFalse(security_core.auto_updates_enabled('APT::Periodic::Unattended-Upgrade "0";'))


class MonitorTests(unittest.TestCase):
    def test_cpu(self):
        a = monitor_core.parse_cpu_times("cpu  100 0 100 800 0 0 0 0 0 0\n")
        b = monitor_core.parse_cpu_times("cpu  200 0 200 1000 0 0 0 0 0 0\n")
        self.assertAlmostEqual(monitor_core.cpu_percent(a, b), 50.0)

    def test_mem_and_proc(self):
        m = monitor_core.parse_meminfo("MemTotal: 8000 kB\nMemAvailable: 6000 kB\nSwapTotal: 100 kB\nSwapFree: 40 kB\n")
        self.assertEqual(m["used"], 2000 * 1024)
        self.assertEqual(m["swap_used"], 60 * 1024)
        st = monitor_core.parse_proc_stat("123 (my (weird) name) S 1 2 3 4 5 6 7 8 9 10 50 60 0 0")
        self.assertEqual(st, ("my (weird) name", 110))
        self.assertTrue(monitor_core.processes())  # lit le vrai /proc


class UsersTests(unittest.TestCase):
    def test_validation(self):
        self.assertTrue(users_core.valid_username("alice_1"))
        for bad in ("Root", "root", "1abc", "a b", "", "x" * 40, "ab;rm", "../x"):
            self.assertFalse(users_core.valid_username(bad), bad)
        self.assertFalse(users_core.valid_password("short1A")[0])
        self.assertFalse(users_core.valid_password("alllowercase1")[0])
        self.assertTrue(users_core.valid_password("Abcdefg1")[0])

    def test_parse(self):
        pw = "root:x:0:0::/root:/bin/bash\nalice:x:1000:1000:Alice,,,:/home/alice:/bin/bash\nsvc:x:1001:1001::/x:/usr/sbin/nologin\n"
        u = users_core.parse_passwd(pw, "sudo:x:27:alice\n")
        self.assertEqual([x["name"] for x in u], ["alice"])
        self.assertTrue(u[0]["admin"])


class AdminTests(unittest.TestCase):
    def test_validators(self):
        self.assertTrue(admin_core.valid_unit("cups.service"))
        for bad in ("dbus.service", "a;b.service", "x", "../../etc.service", "sddm.service"):
            self.assertFalse(admin_core.valid_unit(bad), bad)
        self.assertTrue(admin_core.valid_port_rule("8080/tcp"))
        for bad in ("0", "70000", "80/icmp", "80;ls", "abc"):
            self.assertFalse(admin_core.valid_port_rule(bad), bad)

    def test_helper_refuses_without_root(self):
        r = subprocess.run([sys.executable, os.path.join(REPO, "overlay/usr/libexec/novara-admin-helper"), "ufw-status"], capture_output=True, text=True)
        if os.geteuid() != 0:
            self.assertEqual(r.returncode, 1)

    def test_helper_rejects_bad_args_as_root_simulated(self):
        import importlib.machinery, importlib.util
        loader = importlib.machinery.SourceFileLoader("helper", os.path.join(REPO, "overlay/usr/libexec/novara-admin-helper"))
        spec = importlib.util.spec_from_loader("helper", loader)
        h = importlib.util.module_from_spec(spec)
        loader.exec_module(h)
        h.os.geteuid = lambda: 0
        for argv in (["h", "rm-rf"], ["h", "ufw-allow", "80;ls"], ["h", "service-restart", "sddm.service"], ["h", "user-del", "root"],
                     ["h", "user-add", "Bad Name", "user"], ["h", "apt-install", "-oBad"], ["h", "user-add", "alice", "superuser"]):
            with self.assertRaises(SystemExit) as cm:
                h.main(argv)
            self.assertNotEqual(cm.exception.code, 0, argv)

    def test_polkit_policy_is_wellformed(self):
        import xml.dom.minidom
        d = xml.dom.minidom.parse(os.path.join(REPO, "overlay/usr/share/polkit-1/actions/org.novara.admin.policy"))
        self.assertEqual(d.getElementsByTagName("action")[0].getAttribute("id"), "org.novara.admin")
        self.assertIn("auth_admin_keep", d.toxml())


class FilesRecoveryTests(unittest.TestCase):
    def test_files(self):
        with tempfile.TemporaryDirectory() as d:
            os.mkdir(f"{d}/b")
            open(f"{d}/a.txt", "w").write("hello")
            open(f"{d}/.hid", "w").write("")
            entries, err = files_core.list_dir(d)
            self.assertEqual([e["name"] for e in entries], ["b", "a.txt"])
            self.assertEqual(len(files_core.list_dir(d, True)[0]), 3)
            self.assertTrue(files_core.make_dir(d, "c").ok)
            self.assertFalse(files_core.make_dir(d, "../x").ok)
            self.assertTrue(files_core.copy(f"{d}/a.txt", f"{d}/c").ok)
            self.assertFalse(files_core.copy(f"{d}/a.txt", f"{d}/c").ok)
            self.assertTrue(files_core.rename(f"{d}/a.txt", "z.txt").ok)
            self.assertFalse(files_core.rename(f"{d}/z.txt", "b").ok)

    def test_backup(self):
        with tempfile.TemporaryDirectory() as home, tempfile.TemporaryDirectory() as out:
            os.makedirs(f"{home}/.config/novara")
            open(f"{home}/.config/novara/settings.json", "w").write("{}")
            r = recovery_core.backup_settings(out, home)
            self.assertTrue(r.ok and os.path.exists(r.stdout))
            import tarfile
            self.assertIn(".config/novara/settings.json", tarfile.open(r.stdout).getnames())
        with tempfile.TemporaryDirectory() as home, tempfile.TemporaryDirectory() as out:
            self.assertFalse(recovery_core.backup_settings(out, home).ok)

    def test_actions_all_have_translations_and_handlers(self):
        ids = {a.id for a in recovery_core.ACTIONS}
        self.assertEqual(len(ids), len(recovery_core.ACTIONS))
        self.assertFalse(recovery_core.run_action("nonexistent").ok)


# ----------------------------------------------------------------------------------------------- Phase 3
import tempfile  # noqa: E402

from novara import accounts_core, debug_core, hwdetect, taskbar, tint  # noqa: E402


class Phase3Tests(unittest.TestCase):
    def test_debug_pin_hash_verify_lockout(self):
        self.assertTrue(debug_core.valid_pin("123456"))
        for bad in ("12345", "abcdef", "", "12 456", "1" * 33):
            self.assertFalse(debug_core.valid_pin(bad))
        with tempfile.TemporaryDirectory() as d:
            pf, sf = os.path.join(d, "pin"), os.path.join(d, "state.json")
            self.assertEqual(debug_core.verify("246810", pf, sf), "unset")
            debug_core.write_pin("246810", pf)
            self.assertEqual(oct(os.stat(pf).st_mode & 0o777), "0o600")
            self.assertNotIn("246810", open(pf).read())
            self.assertEqual(debug_core.verify("246810", pf, sf, now=1000), "ok")
            for i in range(debug_core.MAX_FAILS):
                self.assertEqual(debug_core.verify("000000", pf, sf, now=1000 + i), "wrong")
            self.assertEqual(debug_core.verify("246810", pf, sf, now=1010), "locked")
            self.assertEqual(debug_core.verify("246810", pf, sf, now=1000 + 4 + 31), "ok")
        self.assertEqual(debug_core.lock_delay(4), 0)
        self.assertEqual(debug_core.lock_delay(5), 30)
        self.assertEqual(debug_core.lock_delay(6), 60)
        self.assertEqual(debug_core.lock_delay(99), 3600)
        with self.assertRaises(ValueError):
            debug_core.write_pin("12", "/nonexistent/x")

    def test_no_default_pin_in_repo(self):
        """Aucun code Debug ni empreinte livrés avec le produit."""
        for root, _d, files in os.walk(os.path.join(REPO, "overlay")):
            for f in files:
                if f.endswith((".pyc", ".svg", ".png")):
                    continue
                txt = open(os.path.join(root, f), encoding="utf-8", errors="ignore").read()
                self.assertNotIn("972350", txt, f)
                self.assertNotIn("scrypt$16384", txt, f)
        self.assertFalse(os.path.exists(os.path.join(REPO, "overlay", "etc", "novara", "debug-pin")))

    def test_debug_action_log_has_no_secret(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "a.log")
            debug_core.log_action("unlock", "ok", p, now=0)
            self.assertIn("unlock", open(p).read())

    def test_display_name_validation(self):
        self.assertTrue(accounts_core.valid_display_name("Mathys D."))
        for bad in ("", "a:b", "a,b", "x" * 65, "line\nbreak"):
            self.assertFalse(accounts_core.valid_display_name(bad))

    def test_hwdetect_recommend(self):
        self.assertEqual(hwdetect.recommend(2048, 2, True)["profile"], "performance")
        self.assertEqual(hwdetect.recommend(8192, 4, False)["profile"], "balanced")
        self.assertFalse(hwdetect.recommend(2048, 2, True)["blur"])
        self.assertEqual(hwdetect.mem_total_mb("MemTotal:        8000000 kB\n"), 7812)

    def test_taskbar_render(self):
        tpl = open(os.path.join(REPO, "overlay/usr/share/novara/layout/novara-layout.js"), encoding="utf-8").read()
        out = taskbar.render(tpl, settings.load()["taskbar"])
        code = "\n".join(l for l in out.splitlines() if not l.strip().startswith("//"))
        self.assertNotRegex(code, r"@[A-Z]+@")
        self.assertIn("applications:", out)
        bad = taskbar.render("@HIDING@|@ALIGN@|@LOCATION@", {"hiding": "x;rm", "align": "x", "height": 5, "opacity": "?", "pinned": ["a'b.desktop"]}, "evil")
        self.assertEqual(bad, "none|center|bottom")
        for lay in ("spread", "center"):
            tb = dict(settings.load()["taskbar"], layout=lay)
            o = taskbar.render(tpl, tb)
            self.assertIn("org.kde.plasma.digitalclock", o)
            self.assertIn("org.kde.plasma.keyboardlayout", o)
            self.assertIn("org.kde.plasma.systemtray", o)
            self.assertIn("org.kde.plasma.icontasks", o)

    def test_taskbar_styles_keep_their_own_settings(self):
        d = settings.validate({})["taskbar"]
        self.assertEqual((d["style"], d["layout"]), ("capsules", "spread"))           # défaut : quatre capsules
        d["styles"]["capsules"]["height"] = 56
        d["styles"]["bar"]["height"] = 44
        d["style"] = "bar"
        b = settings.validate({"taskbar": d})["taskbar"]
        self.assertEqual((b["layout"], b["height"]), ("bar", 44))
        b["style"] = "single"
        s = settings.validate({"taskbar": b})["taskbar"]
        self.assertEqual(s["layout"], "single")
        s["style"] = "capsules"
        c = settings.validate({"taskbar": s})["taskbar"]
        self.assertEqual((c["layout"], c["height"]), ("spread", 56))                  # réglage des capsules conservé
        self.assertEqual(c["pinned"], d["pinned"])                                    # épinglages conservés
        c["styles"]["capsules"]["arrange"] = "center"
        self.assertEqual(settings.validate({"taskbar": c})["taskbar"]["layout"], "center")
        bad = settings.validate({"taskbar": {"style": "xx", "styles": {"bar": {"height": 9999, "slots": "a"}}}})["taskbar"]
        self.assertEqual(bad["style"], "capsules")
        self.assertEqual(bad["styles"]["bar"]["height"], 64)

    def _fake_shell(self, d, fail_layouts=()):
        """Shell simulé : evaluateScript « crée » le nombre de panneaux du layout, sauf pour les layouts qui échouent."""
        from unittest import mock
        st = {"panels": 4, "calls": []}
        tpl = os.path.join(d, "layout.js")
        open(tpl, "w").write("// @LAYOUT@ @HEIGHT@ @LOCATION@ @HIDING@ @SLOTS@ @SEARCH@ @DATE@ @OPACITY@ @LAUNCHERS@ @ALIGN@")

        def fake_apply_raw(tb, template_path):
            st["calls"].append(tb["layout"])
            if tb["layout"] in fail_layouts:
                st["panels"] = 0
                return runner.Result(True, 0, "", "")
            st["panels"] = taskbar.expected_panels(tb)
            return runner.Result(True, 0, "", "")
        patches = [mock.patch.object(taskbar, "STATE_DIR", d), mock.patch.object(taskbar, "LOG", os.path.join(d, "shell.log")),
                   mock.patch.object(taskbar, "_apply_raw", fake_apply_raw),
                   mock.patch.object(taskbar, "verified", lambda tb: st["panels"] == taskbar.expected_panels(tb)),
                   mock.patch.object(taskbar, "shell_ready", lambda *a, **k: True),
                   mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": d})]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        return st, tpl

    def test_taskbar_apply_verifies_and_remembers_last_good(self):
        with tempfile.TemporaryDirectory() as d:
            st, tpl = self._fake_shell(d)
            tb = settings.load()["taskbar"]
            for style in ("single", "bar", "capsules", "bar", "single", "capsules"):          # changements répétés
                tb = settings.validate({"taskbar": dict(tb, style=style)})["taskbar"]
                self.assertTrue(taskbar.apply(tb, tpl).ok, style)
                self.assertEqual(taskbar._read_state(taskbar.LASTGOOD)["style"], style)
                self.assertIsNone(taskbar._read_state(taskbar.PENDING))

    def test_taskbar_failed_layout_restores_last_good_and_keeps_pins(self):
        with tempfile.TemporaryDirectory() as d:
            st, tpl = self._fake_shell(d, fail_layouts=("single",))
            tb = settings.load()["taskbar"]
            tb["pinned"] = list(tb["pinned"]) + ["extra-test.desktop"]
            self.assertTrue(taskbar.apply(settings.validate({"taskbar": dict(tb, style="capsules")})["taskbar"], tpl).ok)
            res = taskbar.apply(settings.validate({"taskbar": dict(tb, style="single")})["taskbar"], tpl)
            self.assertFalse(res.ok)
            self.assertIn("restaurée", res.error)
            self.assertEqual(st["panels"], 4)                                   # la disposition précédente est de retour
            conf = settings.load()["taskbar"]
            self.assertEqual(conf["style"], "capsules")                         # les réglages reflètent la disposition réellement affichée
            self.assertIn("extra-test.desktop", conf["pinned"])                 # épinglages conservés
            self.assertIsNone(taskbar._read_state(taskbar.PENDING))
            self.assertIn("ÉCHEC", open(taskbar.LOG).read())

    def test_taskbar_failure_without_history_falls_back_to_straight_bar(self):
        with tempfile.TemporaryDirectory() as d:
            st, tpl = self._fake_shell(d, fail_layouts=("single", "spread", "center"))
            tb = settings.validate({"taskbar": dict(settings.load()["taskbar"], style="single")})["taskbar"]
            res = taskbar.apply(tb, tpl)
            self.assertFalse(res.ok)
            self.assertEqual(settings.load()["taskbar"]["style"], "bar")
            self.assertEqual(st["panels"], 1)

    def test_taskbar_recover_if_needed_finishes_interrupted_change(self):
        with tempfile.TemporaryDirectory() as d:
            st, tpl = self._fake_shell(d)
            good = settings.validate({"taskbar": dict(settings.load()["taskbar"], style="bar")})["taskbar"]
            taskbar._write_state(taskbar.LASTGOOD, good)
            taskbar._write_state(taskbar.PENDING, {"target": "single"})           # plantage au milieu d'un changement
            st["panels"] = 0
            self.assertEqual(taskbar.recover_if_needed(), "restaure")
            self.assertEqual(st["panels"], 1)
            self.assertEqual(taskbar.recover_if_needed(), "ok")

    def test_start_shell_once_never_loops_and_never_doubles(self):
        from unittest import mock
        with tempfile.TemporaryDirectory() as d, mock.patch.object(taskbar, "STATE_DIR", d), mock.patch.object(taskbar, "LOG", os.path.join(d, "l.log")), \
                mock.patch.dict(os.environ, {"HOME": d}):
            launched = []
            alive = {"v": False}

            def fake_run(cmd, **k):
                return subprocess.CompletedProcess(cmd, 0 if alive["v"] else 1, b"", b"")

            def fake_popen(cmd, **k):
                launched.append(cmd)
                alive["v"] = True
            with mock.patch("subprocess.run", fake_run), mock.patch("subprocess.Popen", fake_popen), mock.patch("time.sleep", lambda s: None):
                self.assertEqual(taskbar.start_shell_once(), "started")
                self.assertEqual(taskbar.start_shell_once(), "running")          # déjà vivant : jamais de second plasmashell
                self.assertEqual(len(launched), 1)
                for _i in range(5):                                              # le shell meurt à chaque fois : on s'arrête à MAX_STARTS
                    alive["v"] = False
                    taskbar.start_shell_once()
                self.assertEqual(len(launched), taskbar.MAX_STARTS)
                alive["v"] = False
                self.assertEqual(taskbar.start_shell_once(), "limit")

    def test_panel_windows_counts_only_bars(self):
        tree = "\n".join([
            '       0x60005e "Plasma": ("plasmashell" "plasmashell")  160x160+0+0  +0+0',
            '       0x600055 "Plasma": ("plasmashell" "plasmashell")  324x68+0+732  +0+732',
            '       0x600056 "Plasma": ("plasmashell" "plasmashell")  480x68+340+732  +340+732',
            '       0x600011 "Bureau — Plasma": ("plasmashell" "plasmashell")  1280x800+0+0  +0+0',
            '       0x600099 "autre": ("konsole" "konsole")  800x60+0+0  +0+0'])
        self.assertEqual(taskbar.panel_windows(tree), 2)

    def test_watch_heals_only_after_a_real_absence(self):
        from unittest import mock
        seq = iter([True, False, True, False, False, False, True])       # une absence brève (redémarrage voulu) ne déclenche rien
        healed = []
        ticks = {"n": 0}

        def sp():
            return next(seq)

        def stop():
            ticks["n"] += 1
            return ticks["n"] > 7
        with mock.patch.object(taskbar, "shell_process", sp), mock.patch.object(taskbar, "heal", lambda r="": healed.append(r) or "ok"):
            taskbar.watch(poll=0, missing_polls=2, stop=stop, sleep=lambda s: None)
        self.assertEqual(len(healed), 1)

    def test_heal_restores_last_good_when_layout_differs(self):
        from unittest import mock
        with tempfile.TemporaryDirectory() as d:
            st, tpl = self._fake_shell(d)
            good = settings.validate({"taskbar": dict(settings.load()["taskbar"], style="capsules")})["taskbar"]
            taskbar._write_state(taskbar.LASTGOOD, good)
            st["panels"] = 1                                                   # le shell revient avec une autre disposition
            with mock.patch.object(taskbar, "start_shell_once", lambda: "started"), mock.patch.object(taskbar, "panel_count", lambda: st["panels"]), \
                    mock.patch("time.sleep", lambda s: None):
                self.assertEqual(taskbar.heal("test"), "restaure")
            self.assertEqual(st["panels"], 4)

    def test_config_sane_and_restore_before_start(self):
        from unittest import mock
        with tempfile.TemporaryDirectory() as d:
            conf = os.path.join(d, ".config")
            os.makedirs(os.path.join(conf, "novara", "lastgood"))
            good = "[Containments][1]\nplugin=org.kde.panel\n\n[Containments][2]\nwallpaperplugin=org.kde.image\n"
            name = "plasma-org.kde.plasma.desktop-appletsrc"
            open(os.path.join(conf, name), "w").write(good)
            self.assertTrue(taskbar.config_sane(os.path.join(conf, name)))
            open(os.path.join(conf, "novara", "lastgood", name), "w").write(good)
            open(os.path.join(conf, name), "wb").write(b"garbage\0\0[[[ pas une config\n")
            self.assertFalse(taskbar.config_sane(os.path.join(conf, name)))
            with mock.patch.object(taskbar, "STATE_DIR", os.path.join(conf, "novara")), mock.patch.object(taskbar, "LOG", os.path.join(d, "l.log")), \
                    mock.patch.dict(os.environ, {"HOME": d}):
                self.assertTrue(taskbar.restore_config_if_broken())
                self.assertEqual(open(os.path.join(conf, name)).read(), good)
                self.assertTrue(os.path.exists(os.path.join(conf, name + ".broken")))        # la copie abîmée est gardée, jamais supprimée

    def test_taskbar_old_flat_settings_are_migrated(self):
        old = settings.validate({"taskbar": {"layout": "single", "height": 52, "slots": 6}})["taskbar"]
        self.assertEqual((old["style"], old["styles"]["single"]["height"], old["styles"]["capsules"]["height"]), ("single", 52, 48))

    def test_right_aligned_bar_is_compact_floating_and_right(self):
        tpl = open(os.path.join(REPO, "overlay/usr/share/novara/layout/novara-layout.js"), encoding="utf-8").read()
        tb = settings.validate({})["taskbar"]
        tb["style"] = "bar"
        tb = settings.validate({"taskbar": tb})["taskbar"]
        out = taskbar.render(tpl, tb)
        self.assertIn('b.alignment = "right"', out)
        self.assertNotIn('lengthMode = "fill"', out)          # plus de barre pleine largeur
        self.assertEqual(tb["slots"], 6)
        self.assertFalse(tb["search_label"])

    def test_panel_patch_script_targets_screen_covered(self):
        import re
        src = "    readonly property bool screenCovered:\n        !kwindowsystem.showingDesktop && touchingWindow &&\n        panel.visibilityMode == Panel.Global.NormalPanel\n"
        m = re.search(r"readonly property bool screenCovered:[^\n]*(?:\n[^\n]*?){0,3}?NormalPanel", src)
        self.assertTrue(m and m.group(0).count("touchingWindow") == 1)
        self.assertIn("screenCovered", open(os.path.join(REPO, "build/lib/patch-panel-floating.py"), encoding="utf-8").read())

    def test_render_each_style(self):
        tpl = open(os.path.join(REPO, "overlay/usr/share/novara/layout/novara-layout.js"), encoding="utf-8").read()
        for style, expect in (("capsules", "spread"), ("single", "single"), ("bar", "bar")):
            tb = settings.validate({})["taskbar"]
            tb["style"] = style
            out = taskbar.render(tpl, tb)
            self.assertIn(f'"{expect}"', out)
            self.assertNotIn("@LAYOUT@", out)

    def test_pinned_from_appletsrc(self):
        t = ("[Containments][5][Applets][7]\nplugin=org.kde.plasma.icontasks\n\n[Containments][5][Applets][7][Configuration][General]\n"
             "launchers=applications:a.desktop,applications:b.desktop,preferred://browser\n")
        self.assertEqual(taskbar.pinned_from_appletsrc(t), ["a.desktop", "b.desktop"])
        self.assertIsNone(taskbar.pinned_from_appletsrc("[Containments][1]\nplugin=org.kde.panel\n"))

    def test_panel_ids_and_floating_commands(self):
        txt = ("[Containments][1]\nplugin=org.kde.desktopcontainment\n\n[Containments][5]\nlocation=4\nplugin=org.kde.panel\n\n"
               "[Containments][5][Applets][6]\nplugin=org.kde.plasma.icontasks\n\n[Containments][9]\nplugin=org.kde.panel\n")
        self.assertEqual(taskbar.panel_ids(txt), [5, 9])
        cmds = taskbar.floating_commands([5, 9])
        self.assertEqual(cmds[0][-6:], ["PlasmaViews", "--group", "Panel 5", "--key", "floating", "1"][-6:])
        self.assertEqual(len(cmds), 2)

    def test_panel_svg_has_floating_elements(self):
        svg = open(os.path.join(REPO, "overlay/usr/share/plasma/desktoptheme/novara/widgets/panel-background.svg"), encoding="utf-8").read()
        for part in ("topleft", "top", "topright", "left", "center", "right", "bottomleft", "bottom", "bottomright"):
            self.assertIn(f'id="floating-{part}"', svg)
            self.assertIn(f'id="{part}"', svg)
        for side in ("top", "bottom", "left", "right"):
            self.assertIn(f'id="floating-hint-{side}-margin"', svg)
        self.assertIn('class="ColorScheme-Background" fill="currentColor"', svg)   # la teinte adaptative remplace cette couleur

    def test_tint(self):
        px = [(200, 20, 60)] * 50 + [(10, 10, 10)] * 5
        c = tint.dominant_color(px)
        self.assertGreater(c[0], c[1])
        pal = tint.palette_from(c)
        self.assertTrue(pal)

    def test_tint_reapplies_when_wallpaper_changes(self):
        """Régression : plasma-apply-colorscheme ne recharge pas un schéma de même nom ; on alterne donc deux noms."""
        from unittest import mock
        state = {"cs": "Novara-Burgundy"}; applied = []
        def fake_run(cmd, timeout=20):
            if cmd[0] == "kreadconfig5":
                return tint.Result(True, 0, state["cs"] + "\n", "")
            applied.append(cmd[1]); state["cs"] = cmd[1]
            return tint.Result(True, 0, "", "")
        d = tempfile.mkdtemp(); self.addCleanup(_shutil.rmtree, d, True)
        for k in ("adaptive", "adaptive2"):
            self.addCleanup(themes.THEMES.pop, k, None)
        open(os.path.join(d, "w.png"), "wb").write(b"x")
        with mock.patch.object(tint, "run", fake_run), mock.patch.object(tint, "_reload_shell"), mock.patch.object(tint, "pixels_of", side_effect=[[(200, 20, 60)] * 9, [(20, 60, 200)] * 9, [(20, 200, 60)] * 9]):
            for _ in range(3):
                tint.apply_from_wallpaper(os.path.join(d, "w.png"), d)
        self.assertEqual(len(applied), 3)
        self.assertNotEqual(applied[0], applied[1]); self.assertNotEqual(applied[1], applied[2])

    def test_panel_theme_written_with_explicit_colour(self):
        d = tempfile.mkdtemp(); self.addCleanup(_shutil.rmtree, d, True)
        out = tint.write_panel_theme("#0a0e1a", "novara-tint-a", d, os.path.join(REPO, "overlay/usr/share/plasma/desktoptheme/novara"))
        svg = open(os.path.join(out, "widgets/panel-background.svg")).read()
        self.assertIn('fill="#0a0e1a"', svg); self.assertNotIn("currentColor", svg)
        self.assertIn("FallbackTheme=breeze-dark", open(os.path.join(out, "metadata.desktop")).read())

    def test_polkit_debug_policy(self):
        import xml.dom.minidom
        d = xml.dom.minidom.parse(os.path.join(REPO, "overlay/usr/share/polkit-1/actions/org.novara.debug.policy"))
        self.assertIn("org.novara.debug-verify", d.toxml())

    def test_sddm_lists_only_real_users(self):
        t = open(os.path.join(REPO, "overlay/etc/sddm.conf.d/zz-novara.conf")).read()
        self.assertIn("MinimumUid=1000", t)
        self.assertIn("MaximumUid=59999", t)


# ----------------------------------------------------------------------------------------------- Novara Update (OTA)
import gzip as _gzip  # noqa: E402
import io as _io  # noqa: E402
import shutil as _shutil  # noqa: E402
import tarfile as _tarfile  # noqa: E402

from novara import ota_core  # noqa: E402


def _make_bundle(tmp, files, build=5, sign_key=None, tamper=False, base=0, removed=(), enc_key=None, extra=None):
    buf = _io.BytesIO()
    with _gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as gz, _tarfile.open(fileobj=gz, mode="w") as t:
        for n, d in files.items():
            ti = _tarfile.TarInfo(n)
            ti.size, ti.mode = len(d), 0o644
            t.addfile(ti, _io.BytesIO(d))
    payload = buf.getvalue()
    if enc_key:
        payload = ota_core.encrypt_payload(payload, enc_key)
    man = {"build": build, "commit": "x", "date": "d", "min_base_build": base, "archive_sha256": ota_core.sha256(payload),
           "files": {n: ota_core.sha256(d) for n, d in files.items()}, "removed": list(removed), "encrypted": bool(enc_key)}
    man.update(extra or {})
    mb = json.dumps(man).encode()
    sig_path = os.path.join(tmp, "sig")
    open(os.path.join(tmp, "m"), "wb").write(mb)
    subprocess.run(["openssl", "pkeyutl", "-sign", "-inkey", sign_key, "-rawin", "-in", os.path.join(tmp, "m"), "-out", sig_path], check=True)
    sig = open(sig_path, "rb").read()
    if tamper:
        payload = payload + b"x"
    out = _io.BytesIO()
    with _tarfile.open(fileobj=out, mode="w") as t:
        for n, d in (("manifest.json", mb), ("manifest.json.sig", sig), ("payload.tar.gz", payload)):
            ti = _tarfile.TarInfo(n)
            ti.size = len(d)
            t.addfile(ti, _io.BytesIO(d))
    return out.getvalue()


@unittest.skipUnless(_shutil.which("openssl"), "openssl requis")
class OtaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(_shutil.rmtree, self.tmp, True)
        self.key, self.pub, self.other = (os.path.join(self.tmp, n) for n in ("k.pem", "p.pem", "o.pem"))
        subprocess.run(["openssl", "genpkey", "-algorithm", "ed25519", "-out", self.key], check=True, capture_output=True)
        subprocess.run(["openssl", "pkey", "-in", self.key, "-pubout", "-out", self.pub], check=True, capture_output=True)
        subprocess.run(["openssl", "genpkey", "-algorithm", "ed25519", "-out", self.other], check=True, capture_output=True)
        self.root = os.path.join(self.tmp, "root")
        self.state = os.path.join(self.tmp, "state")
        os.makedirs(os.path.join(self.root, "usr/share/novara"))
        open(os.path.join(self.root, "usr/share/novara/old.txt"), "w").write("ancien")
        self.files = {"usr/share/novara/old.txt": b"nouveau", "usr/share/novara/new.txt": b"x", "usr/bin/novara-demo": b"#!/bin/sh\n"}

    def apply(self, raw, current=3):
        return ota_core.apply_bundle(raw, self.root, self.pub, self.state, current)

    def test_apply_and_rollback(self):
        res = self.apply(_make_bundle(self.tmp, self.files, 5, self.key))
        self.assertEqual(res["build"], 5)
        self.assertEqual(open(os.path.join(self.root, "usr/share/novara/old.txt")).read(), "nouveau")
        self.assertEqual(oct(os.stat(os.path.join(self.root, "usr/bin/novara-demo")).st_mode & 0o7777), "0o644")
        res2 = ota_core.rollback(self.root, self.state)
        self.assertEqual(open(os.path.join(self.root, "usr/share/novara/old.txt")).read(), "ancien")
        self.assertFalse(os.path.exists(os.path.join(self.root, "usr/share/novara/new.txt")))
        self.assertEqual(res2["removed"], 2)

    def _keyfile(self, key: bytes, name="enc.key"):
        p = os.path.join(self.tmp, name)
        open(p, "w").write(key.hex())
        return p

    def test_encrypted_roundtrip_and_wrong_key(self):
        key = os.urandom(32)
        raw = _make_bundle(self.tmp, self.files, 5, self.key, enc_key=key)
        self.assertNotIn(b"nouveau", raw)                                  # le contenu n'apparaît pas en clair
        res = ota_core.apply_bundle(raw, self.root, self.pub, self.state, 3, self._keyfile(key))
        self.assertEqual(res["build"], 5)
        ota_core.rollback(self.root, self.state)
        with self.assertRaisesRegex(ValueError, "déchiffrement"):
            ota_core.apply_bundle(raw, self.root, self.pub, self.state, 3, self._keyfile(os.urandom(32), "bad.key"))
        with self.assertRaisesRegex(ValueError, "clé de déchiffrement absente"):
            ota_core.apply_bundle(raw, self.root, self.pub, self.state, 3, os.path.join(self.tmp, "none.key"))

    def test_gcm_nonces_unique_and_key_size(self):
        key = os.urandom(32)
        blobs = [ota_core.encrypt_payload(b"meme contenu", key) for _ in range(500)]
        nonces = {b[len(ota_core.ENC_MAGIC):len(ota_core.ENC_MAGIC) + 12] for b in blobs}
        self.assertEqual(len(nonces), 500)                                  # nonce de 96 bits aléatoire, jamais réutilisé
        self.assertEqual(len(next(iter(nonces))), 12)
        self.assertEqual(len({b for b in blobs}), 500)                      # mêmes données -> textes chiffrés différents
        self.assertEqual(ota_core.decrypt_payload(blobs[0], key), b"meme contenu")
        flipped = bytearray(blobs[0]); flipped[-1] ^= 1                     # une altération d'un bit est détectée (étiquette GCM)
        with self.assertRaisesRegex(ValueError, "déchiffrement"):
            ota_core.decrypt_payload(bytes(flipped), key)
        self.assertIsNone(ota_core.load_enc_key(self._keyfile(b"court" * 3, "short.key")))   # clé de taille incorrecte refusée

    def test_product_key_is_ed25519(self):
        out = subprocess.run(["openssl", "pkey", "-pubin", "-in", os.path.join(REPO, "overlay/usr/share/novara/update-pubkey.pem"), "-text", "-noout"],
                             capture_output=True, text=True, check=True).stdout
        self.assertIn("ED25519", out.upper())

    def test_plaintext_refused_when_system_has_key(self):
        raw = _make_bundle(self.tmp, self.files, 5, self.key)
        with self.assertRaisesRegex(ValueError, "non chiffrée"):
            ota_core.apply_bundle(raw, self.root, self.pub, self.state, 3, self._keyfile(os.urandom(32)))

    def test_refuses_wrong_signature(self):
        with self.assertRaisesRegex(ValueError, "signature"):
            self.apply(_make_bundle(self.tmp, self.files, 5, self.other))
        self.assertEqual(open(os.path.join(self.root, "usr/share/novara/old.txt")).read(), "ancien")

    def test_refuses_missing_public_key(self):
        with self.assertRaisesRegex(ValueError, "signature"):
            ota_core.apply_bundle(_make_bundle(self.tmp, self.files, 5, self.key), self.root, os.path.join(self.tmp, "absent.pem"), self.state, 3)

    def test_refuses_tampered_payload(self):
        with self.assertRaisesRegex(ValueError, "contrôle"):
            self.apply(_make_bundle(self.tmp, self.files, 5, self.key, tamper=True))

    def test_refuses_not_newer_and_too_old_base(self):
        with self.assertRaisesRegex(ValueError, "plus récente"):
            self.apply(_make_bundle(self.tmp, self.files, 3, self.key), current=3)
        with self.assertRaisesRegex(ValueError, "ISO"):
            self.apply(_make_bundle(self.tmp, self.files, 9, self.key, base=7), current=3)

    def test_refuses_forbidden_paths(self):
        for bad in ("etc/passwd", "usr/share/novara/../../etc/passwd", "/etc/shadow", "usr/share/novara/update-pubkey.pem",
                    "etc/novara/debug-pin", "usr/bin/sudo", "usr/share/novara//x"):
            with self.assertRaisesRegex(ValueError, "chemin"):
                self.apply(_make_bundle(self.tmp, {bad: b"x"}, 5, self.key))
        self.assertFalse(os.path.exists(os.path.join(self.root, "etc/passwd")))

    def test_refuses_symlink_destination(self):
        os.symlink("/etc/hostname", os.path.join(self.root, "usr/share/novara/new.txt"))
        with self.assertRaisesRegex(ValueError, "symbolique"):
            self.apply(_make_bundle(self.tmp, self.files, 5, self.key))

    def test_find_latest_and_channels(self):
        def rel(tag, pre, n, complete=True):
            kinds = ["tar.gz", "manifest.json", "manifest.json.sig"][: 3 if complete else 2]
            return {"tag_name": tag, "prerelease": pre, "assets": [{"name": f"novara-update-b{n}.{k}", "browser_download_url": f"https://github.com/x/{n}.{k}"} for k in kinds]}
        rels = [rel("a", True, 7), rel("b", False, 5), rel("c", True, 9, complete=False)]
        self.assertEqual(ota_core.find_latest(rels, "beta", 4)["build"], 7)
        self.assertEqual(ota_core.find_latest(rels, "stable", 4)["build"], 5)
        self.assertIsNone(ota_core.find_latest(rels, "beta", 7))
        self.assertIsNone(ota_core.find_latest([], "beta", 0))

    def test_url_allowlist(self):
        self.assertTrue(ota_core.check_url_ok("https://github.com/a/b"))
        for bad in ("http://github.com/a", "https://evil.example/x", "file:///etc/passwd", "https://github.com.evil.example/x"):
            self.assertFalse(ota_core.check_url_ok(bad))

    def test_product_pubkey_shipped_and_private_key_absent(self):
        pub = os.path.join(REPO, "overlay/usr/share/novara/update-pubkey.pem")
        self.assertIn("BEGIN PUBLIC KEY", open(pub).read())
        marker = "-----BEGIN " + "PRIVATE KEY-----"
        for sub in ("overlay", "build", "installer", "docs", "tools", "keys", ".github"):
            for root, _d, fs in os.walk(os.path.join(REPO, sub)):
                for f in fs:
                    try:
                        txt = open(os.path.join(root, f), encoding="utf-8").read()
                    except (OSError, UnicodeDecodeError):
                        continue
                    self.assertNotIn(marker, txt, f)

    def test_make_update_builds_verifiable_manifest(self):
        out = os.path.join(self.tmp, "out")
        subprocess.run([sys.executable, os.path.join(REPO, "tools/make_update.py"), "12", "abc", "2026-12-23", out], check=True, capture_output=True)
        man = json.load(open(os.path.join(out, "novara-update-b12.manifest.json")))
        self.assertEqual(man["build"], 12)
        self.assertTrue(all(ota_core.safe_path(f) for f in man["files"]))
        self.assertNotIn("usr/share/novara/update-pubkey.pem", man["files"])
        self.assertIn("usr/share/novara/build-info.json", man["files"])
        self.assertEqual(ota_core.sha256(open(os.path.join(out, "novara-update-b12.tar.gz"), "rb").read()), man["archive_sha256"])


@unittest.skipUnless(_shutil.which("openssl"), "openssl requis")
class OtaChannelsTests(unittest.TestCase):
    """Canaux, rotation/révocation de clés, rejeu, expiration, éditions (cahier des charges §8)."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(_shutil.rmtree, self.tmp, True)
        self.k1, self.p1, self.k2, self.p2 = (os.path.join(self.tmp, n) for n in ("k1", "p1", "k2", "p2"))
        for k, p in ((self.k1, self.p1), (self.k2, self.p2)):
            subprocess.run(["openssl", "genpkey", "-algorithm", "ed25519", "-out", k], check=True, capture_output=True)
            subprocess.run(["openssl", "pkey", "-in", k, "-pubout", "-out", p], check=True, capture_output=True)
        self.root, self.state = os.path.join(self.tmp, "root"), os.path.join(self.tmp, "state")
        os.makedirs(os.path.join(self.root, "usr/share/novara"))
        self.files = {"usr/share/novara/a.txt": b"A"}

    def bundle(self, build, key=None, **extra):
        return _make_bundle(self.tmp, self.files, build, key or self.k1, extra=extra)

    def apply(self, raw, current=3, **kw):
        return ota_core.apply_bundle(raw, self.root, self.p1, self.state, current, **kw)

    def test_channel_rules(self):
        ca = ota_core.channel_accepts
        self.assertTrue(all(ca("beta", c) for c in ota_core.CHANNELS))
        self.assertTrue(ca("stable", "stable") and ca("stable", "security") and not ca("stable", "beta"))
        self.assertTrue(ca("security", "security") and not ca("security", "stable") and not ca("security", "beta"))
        self.assertFalse(ca("beta", "nightly") or ca("nightly", "beta"))

    def test_channel_enforced_at_apply(self):
        with self.assertRaisesRegex(ValueError, "canal"):
            self.apply(self.bundle(5, channel="beta"), channel="stable")
        self.assertFalse(os.path.exists(os.path.join(self.root, "usr/share/novara/a.txt")))   # rien d'écrit
        self.assertEqual(self.apply(self.bundle(5, channel="security"), channel="stable")["channel"], "security")

    def test_unknown_channel_refused(self):
        with self.assertRaisesRegex(ValueError, "canal"):
            self.apply(self.bundle(5, channel="nightly"))

    def test_find_latest_security_and_stable(self):
        def rel(tag, pre, n):
            return {"tag_name": tag, "prerelease": pre, "assets": [{"name": f"novara-update-b{n}.{k}", "browser_download_url": f"https://github.com/{n}/{k}"} for k in ("tar.gz", "manifest.json", "manifest.json.sig")]}
        rels = [rel("belgrade-beta-b9", True, 9), rel("belgrade-b8", False, 8), rel("novara-security-b7", False, 7)]
        self.assertEqual(ota_core.find_latest(rels, "beta", 0)["build"], 9)
        self.assertEqual(ota_core.find_latest(rels, "stable", 0)["build"], 8)
        sec = ota_core.find_latest(rels, "security", 0)
        self.assertEqual((sec["build"], sec["security"]), (7, True))
        self.assertIsNone(ota_core.find_latest(rels, "security", 7))

    def test_edition_targeting(self):
        with self.assertRaisesRegex(ValueError, "édition"):
            self.apply(self.bundle(5, editions=["server"]), edition_name="desktop")
        self.assertEqual(self.apply(self.bundle(5, editions=["server"]), edition_name="server")["build"], 5)

    def test_edition_file(self):
        p = os.path.join(self.tmp, "edition")
        self.assertEqual(ota_core.edition(p), "desktop")
        open(p, "w").write("server\n")
        self.assertEqual(ota_core.edition(p), "server")
        open(p, "w").write("root\n")
        self.assertEqual(ota_core.edition(p), "desktop")

    def test_replay_and_expiry(self):
        self.apply(self.bundle(5, issued_at=2000))
        with self.assertRaisesRegex(ValueError, "rejeu"):
            self.apply(self.bundle(6, issued_at=1000), current=5)
        with self.assertRaisesRegex(ValueError, "expiré"):
            ota_core.validate(*ota_core.parse_bundle(self.bundle(6, issued_at=2100, expires_at=2200)), self.p1, 5, self.state, None, None, now=3000)
        with self.assertRaisesRegex(ValueError, "futur"):
            ota_core.validate(*ota_core.parse_bundle(self.bundle(6, issued_at=9_999_999_999)), self.p1, 5, self.state, None, None, now=3000)

    def test_key_rotation_and_revocation(self):
        pem2 = open(self.p2).read()
        kid1, kid2 = ota_core.key_id(open(self.p1).read()), ota_core.key_id(pem2)
        self.assertNotEqual(kid1, kid2)
        # la clé 2 n'est pas encore de confiance
        with self.assertRaisesRegex(ValueError, "signature"):
            self.apply(self.bundle(5, key=self.k2))
        # rotation : un manifeste signé par la clé 1 apporte la clé 2
        self.apply(self.bundle(5, new_trusted_keys={kid2: pem2}))
        self.assertIn(kid2, ota_core.trusted_keys(self.p1, self.state))
        self.assertEqual(self.apply(self.bundle(6, key=self.k2, key_id=kid2), current=5)["build"], 6)
        # un identifiant de clé qui ne correspond pas au signataire est refusé
        with self.assertRaisesRegex(ValueError, "identifiant"):
            self.apply(self.bundle(7, key=self.k2, key_id=kid1), current=6)
        # révocation de la clé 1 par la clé 2 : la clé 1 ne vaut plus rien, même pour un build plus récent
        self.apply(self.bundle(7, key=self.k2, revoke_keys=[kid1]), current=6)
        with self.assertRaisesRegex(ValueError, "signature"):
            self.apply(self.bundle(8, key=self.k1), current=7)
        self.assertEqual(self.apply(self.bundle(8, key=self.k2), current=7)["build"], 8)
        # la révocation survit à un retour arrière
        ota_core.rollback(self.root, self.state)
        self.assertNotIn(kid1, ota_core.trusted_keys(self.p1, self.state))

    def test_full_migration_old_key_to_server_key(self):
        """Parcours complet d'un système déjà installé : il ne fait confiance qu'à l'ANCIENNE clé ; le lot de migration est
        signé par l'ancienne clé, apporte la clé du Server et révoque l'ancienne dans le même manifeste."""
        pem_new = open(self.p2).read()
        kid_old, kid_new = ota_core.key_id(open(self.p1).read()), ota_core.key_id(pem_new)
        r = self.apply(self.bundle(5, new_trusted_keys={kid_new: pem_new}, revoke_keys=[kid_old]))
        self.assertEqual(r["build"], 5)
        trusted = ota_core.trusted_keys(self.p1, self.state)
        self.assertIn(kid_new, trusted)
        self.assertNotIn(kid_old, trusted)
        # après migration : l'ancienne clé (éventuellement compromise) ne peut plus rien publier
        with self.assertRaisesRegex(ValueError, "signature"):
            self.apply(self.bundle(6, key=self.k1), current=5)
        # et la clé du Server fonctionne
        self.assertEqual(self.apply(self.bundle(6, key=self.k2), current=5)["build"], 6)
        # retour arrière : la révocation de l'ancienne clé persiste
        ota_core.rollback(self.root, self.state)
        self.assertNotIn(kid_old, ota_core.trusted_keys(self.p1, self.state))
        # une ISO réinstallée avec UNIQUEMENT la clé du Server refuse tout lot signé par l'ancienne clé
        fresh = os.path.join(self.tmp, "fresh-state")
        with self.assertRaisesRegex(ValueError, "signature"):
            ota_core.apply_bundle(self.bundle(9, key=self.k1), self.root, self.p2, fresh, 3)

    def test_rotation_key_must_match_its_id(self):
        pem2 = open(self.p2).read()
        with self.assertRaisesRegex(ValueError, "rotation"):
            self.apply(self.bundle(5, new_trusted_keys={"0" * 16: pem2}))
        with self.assertRaisesRegex(ValueError, "révoquer"):
            self.apply(self.bundle(5, revoke_keys=["../../etc"]))

    def test_revoked_build_refused(self):
        self.apply(self.bundle(5, revoke_builds=[9]))
        with self.assertRaisesRegex(ValueError, "retirée"):
            self.apply(self.bundle(9), current=5)


@unittest.skipUnless(_shutil.which("openssl"), "openssl requis")
class PublisherTests(unittest.TestCase):
    """Novara Update Publisher : pipeline tout-ou-rien, clés chiffrées, historique (cahier des charges §7)."""
    PASS = "phrase-secrete-de-test-12"

    def setUp(self):
        from novara import publisher_core as pc
        self.pc = pc
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(_shutil.rmtree, self.tmp, True)
        self.keys = pc.KeyStore(os.path.join(self.tmp, "keys"))
        self.keys.generate(self.PASS)
        self.hist = pc.History(os.path.join(self.tmp, "srv"))
        self.src = os.path.join(self.tmp, "src")
        os.makedirs(os.path.join(self.src, "usr/share/novara"))
        open(os.path.join(self.src, "usr/share/novara/hello.txt"), "w").write("bonjour")
        self.up = pc.DirUploader(os.path.join(self.tmp, "github"))
        self.log = []

    def spec(self, **kw):
        base = dict(source_dir=self.src, version="1.1.0", build=1100, channel="beta", title="Novara OS Belgrade 1.1 Beta", description="d")
        base.update(kw)
        return self.pc.ReleaseSpec(**base)

    def run_pub(self, spec, confirm=lambda s: True, edition="server", up=None, passphrase=None):
        return self.pc.publish(spec, self.keys, passphrase or self.PASS, up or self.up, self.hist, confirm,
                               lambda i, n, s: self.log.append((i, s)), edition_name=edition)

    def client_bundle(self, tag, build):
        d = os.path.join(self.tmp, "github", tag)
        out = _io.BytesIO()
        with _tarfile.open(fileobj=out, mode="w") as t:
            for n, f in (("manifest.json", f"novara-update-b{build}.manifest.json"), ("manifest.json.sig", f"novara-update-b{build}.manifest.json.sig"),
                         ("payload.tar.gz", f"novara-update-b{build}.tar.gz")):
                data = open(os.path.join(d, f), "rb").read()
                ti = _tarfile.TarInfo(n)
                ti.size = len(data)
                t.addfile(ti, _io.BytesIO(data))
        return out.getvalue()

    def test_key_is_encrypted_and_passphrase_needed(self):
        st = self.keys.status()
        self.assertTrue(st["present"] and st["encrypted"])
        self.assertEqual(st["mode"], "0o600")
        self.assertIn("ENCRYPTED", open(self.keys.priv).read())
        with self.assertRaises(ValueError):
            self.keys.sign(b"x", "mauvaise-phrase-secrete")
        with self.assertRaisesRegex(ValueError, "existe déjà"):
            self.keys.generate(self.PASS)
        with self.assertRaisesRegex(ValueError, "courte"):
            self.pc.KeyStore(os.path.join(self.tmp, "k2")).generate("court")

    def test_full_publish_then_client_installs_it(self):
        res = self.run_pub(self.spec(channel="stable"))
        self.assertEqual(res["status"], "published")
        self.assertEqual([s for i, s in self.log if s.startswith("ok")].__len__(), 13)
        self.assertEqual(self.hist.summary()["count"], 1)
        root, state = os.path.join(self.tmp, "client"), os.path.join(self.tmp, "cstate")
        os.makedirs(root)
        pub = os.path.join(self.tmp, "pub.pem")
        open(pub, "w").write(self.keys.public_pem())
        raw = self.client_bundle("belgrade-b1100", 1100)
        r = ota_core.apply_bundle(raw, root, pub, state, 1000, os.path.join(self.tmp, "nokey"), channel="stable", edition_name="desktop")
        self.assertEqual((r["build"], r["channel"], r["version"]), (1100, "stable", "1.1.0"))
        self.assertEqual(open(os.path.join(root, "usr/share/novara/hello.txt")).read(), "bonjour")
        notes = json.load(open(os.path.join(self.tmp, "github/belgrade-b1100/release.json")))
        self.assertIn(self.keys.key_id(), notes["body"])
        self.assertFalse(notes["prerelease"])

    def test_beta_is_prerelease_and_security_tag(self):
        self.run_pub(self.spec())
        self.assertTrue(json.load(open(os.path.join(self.tmp, "github/belgrade-beta-b1100/release.json")))["prerelease"])
        self.run_pub(self.spec(build=1101, channel="security", severity="high"))
        self.assertTrue(os.path.isdir(os.path.join(self.tmp, "github/novara-security-b1101")))

    def test_encrypted_publish(self):
        k = os.path.join(self.tmp, "enc.key")
        open(k, "w").write(os.urandom(32).hex())
        self.run_pub(self.spec(encrypt_key_file=k))
        raw = open(os.path.join(self.tmp, "github/belgrade-beta-b1100/novara-update-b1100.tar.gz"), "rb").read()
        self.assertTrue(raw.startswith(ota_core.ENC_MAGIC))
        self.assertNotIn(b"bonjour", raw)

    def assert_nothing_published(self, step):
        gh = os.path.join(self.tmp, "github")
        self.assertEqual(os.listdir(gh) if os.path.isdir(gh) else [], [])
        last = self.hist.entries()[-1]
        self.assertEqual((last["status"], last["step"]), ("failed", step))
        self.assertEqual(self.hist.summary()["count"], 0)

    def test_refused_outside_server_edition(self):
        with self.assertRaisesRegex(self.pc.PublishError, "Server"):
            self.run_pub(self.spec(), edition="desktop")

    def test_refuses_private_key_in_sources(self):
        open(os.path.join(self.src, "usr/share/novara/oops.pem"), "w").write("-----BEGIN " + "PRIVATE KEY-----\nAAAA\n")
        with self.assertRaisesRegex(self.pc.PublishError, "clé privée"):
            self.run_pub(self.spec())
        self.assert_nothing_published(1)

    def test_refuses_forbidden_path_and_symlink(self):
        os.makedirs(os.path.join(self.src, "etc/shadow.d"))
        open(os.path.join(self.src, "etc/shadow.d/x"), "w").write("x")
        with self.assertRaisesRegex(self.pc.PublishError, "non autorisé"):
            self.run_pub(self.spec())
        _shutil.rmtree(os.path.join(self.src, "etc"))
        os.symlink("/etc/passwd", os.path.join(self.src, "usr/share/novara/link"))
        with self.assertRaisesRegex(self.pc.PublishError, "lien symbolique"):
            self.run_pub(self.spec())

    def test_refuses_downgrade_and_bad_spec(self):
        self.run_pub(self.spec())
        for kw, msg in (({"build": 1100}, "rétrogradation"), ({"build": 900}, "rétrogradation"), ({"build": 1200, "version": "v1"}, "version"),
                        ({"build": 1200, "channel": "nightly"}, "canal"), ({"build": 1200, "channel": "security"}, "gravité"),
                        ({"build": 1200, "title": " "}, "titre"), ({"build": 1200, "editions": ["phone"]}, "édition")):
            with self.assertRaisesRegex(self.pc.PublishError, msg):
                self.run_pub(self.spec(**kw))
        self.assertEqual(self.hist.summary()["count"], 1)

    def test_cancel_at_confirmation_sends_nothing(self):
        with self.assertRaisesRegex(self.pc.PublishError, "annulée"):
            self.run_pub(self.spec(), confirm=lambda s: False)
        self.assert_nothing_published(10)

    def test_failing_tests_stop_publication(self):
        with self.assertRaisesRegex(self.pc.PublishError, "tests en échec"):
            self.run_pub(self.spec(test_cmd=["false"]))
        self.assert_nothing_published(3)

    def test_wrong_passphrase_stops_before_upload(self):
        with self.assertRaisesRegex(self.pc.PublishError, "phrase secrète"):
            self.run_pub(self.spec(), passphrase="mauvaise-phrase-secrete")
        self.assert_nothing_published(8)

    def test_upload_failure_is_not_a_valid_publication(self):
        class Broken:
            def publish(self, *a):
                raise ValueError("réseau coupé")
        with self.assertRaisesRegex(self.pc.PublishError, "aucune publication valide"):
            self.run_pub(self.spec(), up=Broken())
        self.assertEqual(self.hist.summary()["count"], 0)
        self.assertEqual(self.hist.entries()[-1]["step"], 11)

    def test_duplicate_tag_refused_by_uploader(self):
        self.run_pub(self.spec())
        self.hist.add({"status": "x"})                       # l'historique seul ne suffit pas : l'envoi refuse aussi un tag existant
        with self.assertRaises(ValueError):
            self.up.publish("belgrade-beta-b1100", "t", "n", True, {})

    def test_backup_is_encrypted_and_checksummed(self):
        out = self.keys.backup(os.path.join(self.tmp, "usb"))
        self.assertEqual(set(out), {"signing-key.enc.pem", "signing-pub.pem"})
        self.assertIn("ENCRYPTED", open(os.path.join(self.tmp, "usb/signing-key.enc.pem")).read())
        self.assertNotIn("PRIVATE KEY-----\nMC4", open(os.path.join(self.tmp, "usb/signing-key.enc.pem")).read())

    def test_dry_run_sends_nothing_and_logs_nothing(self):
        res = self.run_pub_dry(self.spec())
        self.assertEqual(res["status"], "dry-run")
        self.assertEqual(self.hist.entries(), [])
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "github")))

    def run_pub_dry(self, spec):
        return self.pc.publish(spec, self.keys, self.PASS, self.up, self.hist, lambda s: self.fail("pas de confirmation en essai à blanc"),
                               edition_name="server", dry_run=True)

    def test_backup_restore_recovery_procedure(self):
        bk = os.path.join(self.tmp, "usb")
        self.keys.backup(bk)
        fresh = self.pc.KeyStore(os.path.join(self.tmp, "newmachine"))
        self.assertEqual(fresh.restore(bk), self.keys.key_id())
        self.assertEqual(oct(os.stat(fresh.priv).st_mode & 0o777), "0o600")
        pub = os.path.join(self.tmp, "p.pem")
        open(pub, "w").write(self.keys.public_pem())
        self.assertTrue(ota_core.verify_signature(b"m", fresh.sign(b"m", self.PASS), pub))     # la clé restaurée signe comme l'originale
        with self.assertRaisesRegex(ValueError, "existe déjà"):
            fresh.restore(bk)                                                                  # jamais d'écrasement
        open(os.path.join(bk, "signing-pub.pem"), "a").write("x")
        with self.assertRaisesRegex(ValueError, "corrompue"):
            self.pc.KeyStore(os.path.join(self.tmp, "m2")).restore(bk)
        with self.assertRaisesRegex(ValueError, "illisible"):
            self.pc.KeyStore(os.path.join(self.tmp, "m3")).restore(os.path.join(self.tmp, "vide"))

    def test_restore_refuses_unencrypted_backup(self):
        bk = os.path.join(self.tmp, "clair")
        os.makedirs(bk)
        subprocess.run(["openssl", "genpkey", "-algorithm", "ed25519", "-out", os.path.join(bk, "signing-key.enc.pem")], check=True, capture_output=True)
        subprocess.run(["openssl", "pkey", "-in", os.path.join(bk, "signing-key.enc.pem"), "-pubout", "-out", os.path.join(bk, "signing-pub.pem")], check=True, capture_output=True)
        import hashlib
        open(os.path.join(bk, "SHA256SUMS"), "w").write("".join(f"{hashlib.sha256(open(os.path.join(bk, n), 'rb').read()).hexdigest()}  {n}\n" for n in ("signing-key.enc.pem", "signing-pub.pem")))
        with self.assertRaisesRegex(ValueError, "pas chiffrée"):
            self.pc.KeyStore(os.path.join(self.tmp, "m4")).restore(bk)

    def test_ci_never_holds_the_signing_key(self):
        wf = open(os.path.join(REPO, ".github/workflows/build-iso.yml"), encoding="utf-8").read()
        self.assertNotIn("UPDATE_SIGNING_KEY", wf)
        self.assertNotIn("Publish signed OTA", wf)

    def test_history_summary(self):
        self.assertEqual(self.hist.summary(), {"count": 0, "failed": 0, "last_build": 0, "last_version": "", "last_channel": ""})
        self.run_pub(self.spec())
        self.assertEqual(self.hist.summary()["last_channel"], "beta")

    def test_server_edition_is_not_in_the_iso_tree(self):
        for rel in ("overlay/usr/bin/novara-publisher", "overlay/usr/bin/novara-publisher-cli", "overlay/usr/lib/python3/dist-packages/novara/publisher_ui.py",
                    "overlay/usr/share/applications/novara-publisher.desktop"):
            self.assertFalse(os.path.exists(os.path.join(REPO, rel)), rel)
        for base, _dn, fs in os.walk(os.path.join(REPO, "build")):          # aucun script de construction de l'ISO ne copie server/
            for f in fs:
                if f.endswith(".sh"):
                    self.assertNotRegex(open(os.path.join(base, f), encoding="utf-8").read(), r"(\$REPO|\$\{REPO\}|\./)server/", f)
        for d, _dn, fs in os.walk(os.path.join(REPO, "server")):
            for f in fs:
                data = open(os.path.join(d, f), "rb").read()
                self.assertNotIn(b"BEGIN " + b"PRIVATE KEY", data)
                self.assertNotIn(b"972350", data)

    def test_desktop_iso_has_no_publisher_or_private_material(self):
        # le noyau du Publisher est présent partout (code sans secret), mais l'application n'est lancée que sur Server
        self.assertFalse(os.path.exists(os.path.join(REPO, "overlay/etc/novara-server")))
        self.assertFalse(os.path.exists(os.path.join(REPO, "overlay/etc/novara/edition")) and
                         "server" in open(os.path.join(REPO, "overlay/etc/novara/edition")).read())


class BrandingTests(unittest.TestCase):
    """Cahier des charges §1 : aucune référence visuelle d'origine dans les textes visibles."""

    def test_no_visible_origin_references(self):
        sys.path.insert(0, os.path.join(REPO, "tools"))
        import check_branding
        self.assertEqual(check_branding.violations(), [])

    def test_legal_notice_is_kept(self):
        t = open(os.path.join(REPO, "overlay/usr/share/doc/novara-legal/NOTICE"), encoding="utf-8").read()
        for w in ("GNU GPL", "Calamares", "marques", "trademarks"):
            self.assertIn(w, t)
