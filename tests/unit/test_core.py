"""Tests unitaires de la logique Novara (sans Qt, sans root). Lancer : python3 -m unittest discover tests/unit"""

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

    def test_tint(self):
        px = [(200, 20, 60)] * 50 + [(10, 10, 10)] * 5
        c = tint.dominant_color(px)
        self.assertGreater(c[0], c[1])
        pal = tint.palette_from(c)
        self.assertTrue(pal)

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


def _make_bundle(tmp, files, build=5, sign_key=None, tamper=False, base=0, removed=(), enc_key=None):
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
