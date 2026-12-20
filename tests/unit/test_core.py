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


if __name__ == "__main__":
    unittest.main()
