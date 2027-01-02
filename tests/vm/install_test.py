#!/usr/bin/env python3
"""Test d'installation complet de Novara OS Belgrade dans QEMU (UEFI), 100 % isolé.

Déroulement :
  A. Démarrage de l'ISO -> installateur Novara plein écran -> parcours des pages au clavier
     (langue, clavier, paquets, partitionnement sur disque entier, compte utilisateur, résumé, installation).
  B. Redémarrage automatique (QEMU se termine, -no-reboot) puis démarrage du disque installé SANS l'ISO,
     écran de connexion, connexion de l'utilisateur créé, bureau.
  C. Montage du disque installé sur l'hôte et vérifications objectives (os-release, utilisateur, GRUB, ...).

Usage : install_test.py <iso> <dossier-de-sortie> [--install-timeout 2700]
Le mot de passe ci-dessous est celui d'un compte de test éphémère dans une VM jetable (jamais celui du produit).
Code de sortie : 0 si toutes les vérifications hôte passent, 1 sinon.
"""
import argparse
import glob
import json
import re
import os
import shutil
import socket
import subprocess
import sys
import time

TEST_FULLNAME = "Test Novara"
TEST_PASSWORD = "novaratest26"
# Le clavier de l'installateur et du système installé est « français (AZERTY) » alors que QEMU envoie des
# scancodes QWERTY : on traduit chaque caractère voulu vers la combinaison de touches QWERTY correspondante.
KEYMAP = {c: [c] for c in "bcdefghijklnopqrstuvxy"}
KEYMAP.update({"a": ["q"], "q": ["a"], "z": ["w"], "w": ["z"], "m": ["semicolon"]})
KEYMAP.update({d: ["shift", d] for d in "0123456789"})
KEYMAP.update({" ": ["spc"], "-": ["6"], ".": ["shift", "comma"], "/": ["shift", "dot"]})


def sh(cmd, check=True, **kw):
    return subprocess.run(cmd, check=check, text=True, capture_output=True, **kw)


class VM:
    def __init__(self, name, args, outdir):
        self.name, self.outdir, self.shots, self.page = name, outdir, 0, None
        self.sock = os.path.join("/tmp", f"novara-{name}-{os.getpid()}.qmp")
        self.proc = subprocess.Popen(
            ["qemu-system-x86_64", *args, "-display", "none", "-no-reboot",
             "-qmp", f"unix:{self.sock},server,nowait"],
            stdout=subprocess.DEVNULL, stderr=open(os.path.join(outdir, f"qemu-{name}.log"), "w"))
        for _ in range(60):
            if os.path.exists(self.sock):
                break
            time.sleep(1)
        self.q = socket.socket(socket.AF_UNIX)
        self.q.connect(self.sock)
        self.q.settimeout(10)
        self.buf = b""
        self._read()
        self.cmd("qmp_capabilities")

    def _read(self):
        try:
            self.buf += self.q.recv(65536)
        except socket.timeout:
            pass

    def cmd(self, name, **args):
        self.q.sendall((json.dumps({"execute": name, "arguments": args}) + "\n").encode())
        for _ in range(50):
            while b"\n" in self.buf:
                line, self.buf = self.buf.split(b"\n", 1)
                try:
                    msg = json.loads(line)
                except ValueError:
                    continue
                if "return" in msg or "error" in msg:
                    return msg
            self._read()
        return {}

    def alive(self):
        return self.proc.poll() is None

    def key(self, *names, hold=120):
        self.cmd("send-key", keys=[{"type": "qcode", "data": n} for n in names], **{"hold-time": hold})
        time.sleep(0.4)

    def click(self, px, py, w=1280, h=800):
        """Clic absolu (tablette USB) en coordonnées d'écran 1280x800."""
        x, y = int(px / w * 32767), int(py / h * 32767)
        self.cmd("input-send-event", events=[{"type": "abs", "data": {"axis": "x", "value": x}},
                                             {"type": "abs", "data": {"axis": "y", "value": y}}])
        time.sleep(0.3)
        self.cmd("input-send-event", events=[{"type": "btn", "data": {"down": True, "button": "left"}}])
        time.sleep(0.15)
        self.cmd("input-send-event", events=[{"type": "btn", "data": {"down": False, "button": "left"}}])
        time.sleep(0.5)

    def type(self, text):
        for ch in text:
            self.key(*KEYMAP[ch])

    def shot(self, label, analyze=True):
        self.shots += 1
        base = os.path.join(self.outdir, f"{self.name}-{self.shots:02d}-{label}")
        self.cmd("screendump", filename=base + ".ppm")
        time.sleep(1)
        self.page = sidebar_page(base + ".ppm") if analyze and os.path.exists(base + ".ppm") else None
        if os.path.exists(base + ".ppm"):
            subprocess.run(["convert", base + ".ppm", base + ".png"], check=False)
            os.remove(base + ".ppm")
        print(f"[{self.name}] capture {os.path.basename(base)}.png page={PAGES[self.page] if self.page is not None else '?'}", flush=True)

    def wait(self, seconds):
        end = time.time() + seconds
        while time.time() < end and self.alive():
            time.sleep(1)

    def stop(self):
        if self.alive():
            self.cmd("quit")
            try:
                self.proc.wait(timeout=20)
            except subprocess.TimeoutExpired:
                self.proc.kill()


PAGES = ["Bienvenue", "Emplacement", "Clavier", "Partitions", "Utilisateurs", "Résumé", "Installer", "Terminer"]


def sidebar_page(ppm_path):
    """Index de l'étape en cours d'après la barre latérale Novara (rail vertical + point central rose de l'étape courante).

    Colonne x=32 : le cœur de l'étape courante est rose clair (255,77,141) ; le haut du rail rempli marque le premier point.
    """
    try:
        data = open(ppm_path, "rb").read()
        _magic, dims, _maxv, pix = data.split(b"\n", 3)
        w, h = (int(v) for v in dims.split())
    except (OSError, ValueError):
        return None
    core, fill = [], []
    for y in range(80, min(h, 760)):
        o = (y * w + 32) * 3
        r, g, b = pix[o], pix[o + 1], pix[o + 2]
        if r >= 245 and 60 <= g <= 100 and 110 <= b <= 170:
            core.append(y)
        if r >= 200 and g < 70:
            fill.append(y)
    if not core or not fill:
        return fullscreen_install_page(pix, w, h)
    yc = sum(core) / len(core)
    return max(0, round((yc - (min(fill) + 5.5)) / 46))


def fullscreen_install_page(pix, w, h):
    """Pendant l'installation, Calamares (patché Novara) masque la barre latérale : écran plein, barre de progression en bas.
    Reconnu à la barre de progression (dégradé rose→violet) tout en bas à gauche et à l'absence de rail latéral."""
    y = h - 18
    for x in range(8, 60, 4):
        o = (y * w + x) * 3
        r, g, b = pix[o], pix[o + 1], pix[o + 2]
        if r >= 120 and b >= 70 and g < 80 and r > g + 60:
            return PAGES.index("Installer")
    return None


def inject_guest_tests(raw, user, reboot_style="single"):
    """Monte le disque de test en écriture et y dépose le test fonctionnel + son unité systemd (disque jetable)."""
    loop = sh(["sudo", "losetup", "-Pf", "--show", raw]).stdout.strip()
    mnt = os.path.join(os.path.dirname(raw), "mnt-inject")
    os.makedirs(mnt, exist_ok=True)
    here = os.path.dirname(os.path.abspath(__file__))
    try:
        sh(["sudo", "partprobe", loop], check=False)
        sh(["sudo", "udevadm", "settle"], check=False)
        time.sleep(3)
        root = None
        for dev in sorted(glob.glob(loop + "p*")):
            if sh(["sudo", "blkid", "-p", "-o", "value", "-s", "TYPE", dev], check=False).stdout.strip() == "ext4":
                root = dev
        sh(["sudo", "mount", root, mnt])
        sh(["sudo", "install", "-d", f"{mnt}/usr/local/lib/novara-vmtest", f"{mnt}/etc/systemd/system/graphical.target.wants"])
        sh(["sudo", "install", "-m", "0755", f"{here}/guest/novara-vmtest.sh", f"{mnt}/usr/local/lib/novara-vmtest/novara-vmtest.sh"])
        sh(["sudo", "bash", "-c", f"printf '%s\\n' {reboot_style} > {mnt}/usr/local/lib/novara-vmtest/reboot-style"])   # disposition choisie avant le VRAI redémarrage
        sh(["sudo", "install", "-m", "0644", f"{here}/guest/novara-vmtest.service", f"{mnt}/etc/systemd/system/novara-vmtest.service"])
        fx = os.path.join(here, "ota-fixture")
        if os.path.isdir(fx):          # lots de test Novara Update (clés jetables), voir make_ota_fixture.sh
            sh(["sudo", "install", "-d", f"{mnt}/usr/local/lib/novara-vmtest/ota"])
            for f in sorted(os.listdir(fx)):
                sh(["sudo", "install", "-m", "0644", os.path.join(fx, f), f"{mnt}/usr/local/lib/novara-vmtest/ota/{f}"])
        srv = os.path.join(os.path.dirname(os.path.dirname(here)), "server")
        if os.path.isdir(srv):         # édition Server : installée dans la VM jetable pour tester la publication de bout en bout
            sh(["sudo", "install", "-d", f"{mnt}/usr/local/lib/novara-vmtest/server"])
            sh(["sudo", "cp", "-a", srv + "/.", f"{mnt}/usr/local/lib/novara-vmtest/server/"])
            sh(["sudo", "install", "-m", "0644", f"{here}/guest/server-client-check.py", f"{mnt}/usr/local/lib/novara-vmtest/server-client-check.py"])
        # photo de profil de TEST (image générée, aucun droit d'auteur) pour vérifier l'avatar de l'écran de connexion
        photo = os.path.join(os.path.dirname(raw), "test-face.png")
        sh(["convert", "-size", "256x256", "radial-gradient:#ff9a3c-#7a0f3a", "-gravity", "center", "-fill", "white",
            "-pointsize", "120", "-annotate", "0", "T", photo], check=False)
        if os.path.exists(photo):
            sh(["sudo", "install", "-d", f"{mnt}/usr/share/sddm/faces"])
            sh(["sudo", "install", "-m", "0644", photo, f"{mnt}/usr/share/sddm/faces/{user}.face.icon"])
        sh(["sudo", "ln", "-sf", "/etc/systemd/system/novara-vmtest.service", f"{mnt}/etc/systemd/system/graphical.target.wants/novara-vmtest.service"])
    finally:
        sh(["sudo", "umount", mnt], check=False)
        sh(["sudo", "losetup", "-d", loop], check=False)


def parse_guest_log(path, write_measures=True):
    """Lit le journal série de la VM et retourne [(nom, ok, détail)] pour chaque ligne CHECK ; écrit measures.json."""
    try:
        text = open(path, errors="replace").read()
    except OSError:
        return []
    checks = []
    for m in re.finditer(r"^CHECK (\S+) (PASS|FAIL|SKIP)(?: :: (.*))?$", text, re.M):
        checks.append((m.group(1), m.group(2) != "FAIL", (m.group(3) or "").strip()))
    measures = {m.group(1): m.group(2).strip() for m in re.finditer(r"^MEASURE (\S+) (.*)$", text, re.M)}
    outdir = os.path.dirname(path)
    if write_measures:
        with open(os.path.join(outdir, "measures.json"), "w") as fh:
            json.dump(measures, fh, indent=2, ensure_ascii=False)
    return checks


def find_ovmf():
    for code, vars_ in (("/usr/share/OVMF/OVMF_CODE_4M.fd", "/usr/share/OVMF/OVMF_VARS_4M.fd"),
                        ("/usr/share/OVMF/OVMF_CODE.fd", "/usr/share/OVMF/OVMF_VARS.fd")):
        if os.path.exists(code) and os.path.exists(vars_):
            return code, vars_
    sys.exit("firmware OVMF introuvable (paquet ovmf)")


def host_checks(raw, outdir, user):
    """Monte le disque installé (lecture seule) et vérifie son contenu. Retourne une liste (nom, ok, détail)."""
    results = []
    loop = sh(["sudo", "losetup", "-Pf", "--show", raw]).stdout.strip()
    mnt = os.path.join(os.path.dirname(raw), "mnt")
    os.makedirs(mnt, exist_ok=True)
    try:
        sh(["sudo", "partprobe", loop], check=False)
        sh(["sudo", "udevadm", "settle"], check=False)
        time.sleep(3)
        parts = []
        for dev in sorted(glob.glob(loop + "p*")):
            fst = sh(["sudo", "blkid", "-p", "-o", "value", "-s", "TYPE", dev], check=False).stdout.strip()
            size = sh(["sudo", "blockdev", "--getsize64", dev], check=False).stdout.strip()
            parts.append(f"{dev} {fst or '?'} {size}")
        with open(os.path.join(outdir, "installed-partitions.txt"), "w") as fh:
            fh.write("\n".join(parts) + "\n")
        ext = [p.split()[0] for p in parts if len(p.split()) >= 3 and p.split()[1] in ("ext4", "btrfs", "xfs")]
        efi = [p.split()[0] for p in parts if len(p.split()) >= 2 and p.split()[1] == "vfat"]
        results.append(("partition EFI (vfat) créée", bool(efi), ",".join(efi)))
        results.append(("partition racine Linux créée", bool(ext), ",".join(ext)))
        if not ext:
            return results
        root = ext[-1]
        sh(["sudo", "mount", "-o", "ro", root, mnt])

        def rd(path):
            r = subprocess.run(["sudo", "cat", os.path.join(mnt, path.lstrip("/"))], capture_output=True, text=True, errors="replace")
            return r.stdout if r.returncode == 0 else None

        def exists(path):
            return subprocess.run(["sudo", "test", "-e", os.path.join(mnt, path.lstrip("/"))]).returncode == 0

        osr = rd("/etc/os-release") or ""
        results.append(("os-release = Novara OS Belgrade", "Novara OS Belgrade" in osr, osr.splitlines()[0] if osr else "absent"))
        passwd = rd("/etc/passwd") or ""
        results.append((f"utilisateur « {user} » créé", any(l.startswith(user + ":") for l in passwd.splitlines()), ""))
        shadow = rd("/etc/shadow") or ""
        line = next((l for l in shadow.splitlines() if l.startswith(user + ":")), "")
        results.append(("mot de passe haché (jamais en clair)", line.split(":")[1].startswith("$") if line else False, "hash $y$/$6$ attendu"))
        results.append(("pas de compte root avec mot de passe", (next((l for l in shadow.splitlines() if l.startswith("root:")), "root:*").split(":")[1] in ("*", "!", "!*", "")), ""))
        group = rd("/etc/group") or ""
        results.append((f"« {user} » dans le groupe sudo", any(l.startswith("sudo:") and user in l for l in group.splitlines()), ""))
        results.append(("fstab présent", bool(rd("/etc/fstab")), ""))
        results.append(("UFW activé", "ENABLED=yes" in (rd("/etc/ufw/ufw.conf") or ""), ""))
        results.append(("thème SDDM Novara configuré", "Current=novara" in (rd("/etc/sddm.conf.d/zz-novara.conf") or ""), ""))
        results.append(("paquet Python novara installé", exists("usr/lib/python3/dist-packages/novara/__init__.py"), ""))
        results.append(("installateur retiré du système installé", not exists("usr/bin/calamares"), ""))
        grubdef = rd("/etc/default/grub") or ""
        results.append(("GRUB_DISTRIBUTOR Novara", "Novara" in "".join(l for l in grubdef.splitlines() if l.startswith("GRUB_DISTRIBUTOR")), " | ".join(l for l in grubdef.splitlines() if l.startswith("GRUB_DISTRIBUTOR"))))
        grubcfg = rd("/boot/grub/grub.cfg") or ""
        results.append(("grub.cfg contient l'entrée Novara OS", "Novara OS" in grubcfg, " | ".join(l.strip() for l in grubcfg.splitlines() if l.startswith("menuentry"))[:200]))
        results.append(("noyau installé dans /boot", "vmlinuz" in sh(["sudo", "ls", os.path.join(mnt, "boot")], check=False).stdout, ""))
        hostname = (rd("/etc/hostname") or "").strip()
        results.append(("nom de machine défini", bool(hostname), hostname))
        home = os.path.join(mnt, "home", user)
        results.append(("dossier personnel créé", exists(f"home/{user}"), ""))
        results.append(("première session Plasma exécutée (config Novara du premier login)",
                        exists(f"home/{user}/.config/novara/first-login-done"), "créé par novara-first-login"))
        if efi:
            sh(["sudo", "umount", mnt], check=False)
            sh(["sudo", "mount", "-o", "ro", efi[0], mnt], check=False)
            efi_files = sh(["sudo", "find", mnt], check=False).stdout
            with open(os.path.join(outdir, "installed-efi-files.txt"), "w") as fh:
                fh.write(efi_files)
            results.append(("chargeur EFI installé (grubx64/shimx64)", "grubx64.efi" in efi_files or "shimx64.efi" in efi_files, ""))
    finally:
        sh(["sudo", "umount", mnt], check=False)
        sh(["sudo", "losetup", "-d", loop], check=False)
        if os.path.exists(raw):
            os.remove(raw)
    return results


def manual_partitioning(vm, expect):
    """Éditeur manuel : nouvelle table GPT, EFI fat32 512 Mio sur /boot/efi, racine ext4 sur / (coordonnées calibrées en CI)."""
    NEXT = (1091, 775)
    vm.click(343, 130); vm.wait(3); vm.click(*NEXT); vm.wait(10); vm.shot("manuel-editeur")
    vm.click(332, 657); vm.wait(4); vm.shot("manuel-nouvelle-table")
    vm.click(734, 442); vm.wait(4); vm.shot("manuel-table-gpt")
    # 1) partition EFI
    vm.click(260, 199); vm.wait(2); vm.click(1003, 657); vm.wait(4)
    vm.click(470, 130); vm.key("ctrl", "q"); vm.key("home"); vm.key("shift", "end"); vm.type("512")
    vm.click(457, 239); vm.wait(2); vm.key("down"); vm.key("down"); vm.key("down"); vm.key("ret"); vm.wait(2)
    vm.click(700, 328); vm.key("ctrl", "q"); vm.type("/boot/efi"); vm.wait(1)
    vm.click(413, 437); vm.wait(1)      # indicateur « amorçage » (ESP) : exigé par l'installateur pour démarrer en UEFI
    vm.shot("manuel-efi-formulaire")
    vm.click(834, 695); vm.wait(4); vm.shot("manuel-efi-creee")
    # 2) partition racine sur l'espace libre restant
    vm.click(260, 225); vm.wait(2); vm.shot("manuel-espace-libre"); vm.click(1003, 657); vm.wait(4)
    vm.click(700, 343); vm.key("ctrl", "q"); vm.type("/"); vm.wait(1)
    vm.shot("manuel-racine-formulaire")
    vm.click(834, 695); vm.wait(4); vm.shot("manuel-racine-creee")
    vm.click(*NEXT); vm.wait(10); vm.shot("manuel-apres-suivant")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("iso")
    ap.add_argument("outdir")
    ap.add_argument("--install-timeout", type=int, default=2700)
    ap.add_argument("--user", default="testnovara")
    ap.add_argument("--manual", action="store_true", help="partitionnement manuel : GPT, EFI fat32 /boot/efi 512 Mio, racine ext4 /")
    ap.add_argument("--stop-at", choices=["summary", "full"], default="full")
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    work = os.path.join(a.outdir, "vmwork")
    os.makedirs(work, exist_ok=True)
    disk = os.path.join(work, "disk.raw")
    sh(["truncate", "-s", "24G", disk])
    code, vars_tpl = find_ovmf()
    vars_ = os.path.join(work, "OVMF_VARS.fd")
    shutil.copy(vars_tpl, vars_)
    accel = ["-enable-kvm", "-cpu", "host"] if os.access("/dev/kvm", os.W_OK) else []
    base = ["-m", "6144", "-smp", "4", *accel, "-machine", "q35",
            "-drive", f"if=pflash,format=raw,unit=0,readonly=on,file={code}",
            "-drive", f"if=pflash,format=raw,unit=1,file={vars_}",
            "-drive", f"file={disk},format=raw,if=virtio",
            "-netdev", "user,id=n0", "-device", "virtio-net-pci,netdev=n0",
            "-device", "virtio-vga", "-device", "qemu-xhci", "-device", "usb-tablet",
            "-audiodev", "none,id=snd0", "-device", "intel-hda", "-device", "hda-duplex,audiodev=snd0"]
    os.makedirs(os.path.join(a.outdir, "live-logs"), exist_ok=True)
    base += ["-virtfs", f"local,path={os.path.abspath(os.path.join(a.outdir, 'live-logs'))},mount_tag=novlogs,security_model=none,id=novlogs"]
    report = {"steps": [], "start": time.strftime("%Y-%m-%d %H:%M:%S")}
    t0 = time.time()

    # ---------- Phase A : installation ----------
    serial_live = os.path.abspath(os.path.join(a.outdir, "live-logs", "serial-live.log"))
    vm = VM("install", base + ["-serial", "file:" + serial_live, "-cdrom", a.iso, "-boot", "d"], a.outdir)
    try:
        vm.wait(150)
        vm.shot("01-demarrage-installateur")
        # Bouton « Suivant » / « Installer » : en bas à droite, même position sur toutes les pages (français, 1280x800)
        NEXT = (1091, 775)

        def diagnose_error_dialog():
            """Capture le détail de l'erreur, ferme Calamares et récupère les journaux déposés par la session live
            sur le disque de journaux (étiquette NOVARA-LOGS, présent uniquement dans ce test)."""
            vm.click(481, 204)      # bouton « agrandir » de la boîte d'erreur
            vm.wait(3)
            vm.shot("erreur-agrandie")
            vm.click(1228, 773)     # « Fermer » : Calamares quitte, la session live collecte ses journaux
            vm.wait(40)
            vm.stop()
            print("[install] journaux live récupérés :", os.listdir(os.path.join(a.outdir, "live-logs")), flush=True)

        def expect(page_name, label):
            ok = vm.page == PAGES.index(page_name)
            report["steps"].append([f"page « {page_name} » atteinte ({label})", ok, f"page détectée : {PAGES[vm.page] if vm.page is not None else 'inconnue'}"])
            if not ok:
                if page_name == "Installer":
                    diagnose_error_dialog()
                vm.stop()
                finish(report, a.outdir, [])
                sys.exit(1)

        expect("Bienvenue", "démarrage direct sur l'installateur Novara")
        for target in ("Emplacement", "Clavier", "Partitions"):
            vm.click(*NEXT)
            vm.wait(8)
            vm.shot(f"page-{target.lower()}")
            expect(target, "navigation")
        vm.wait(6)
        if a.manual:
            manual_partitioning(vm, expect)
        else:
            vm.click(343, 65)       # libellé « Effacer le disque »
            vm.wait(4)
            vm.shot("partitions-effacer-le-disque")
            vm.click(*NEXT)
        vm.wait(10)
        vm.shot("page-utilisateurs-vide")
        expect("Utilisateurs", "partitionnement accepté")
        vm.type(TEST_FULLNAME.lower())
        vm.shot("utilisateurs-nom-saisi")
        # Calamares dérive l'identifiant (testnovara) et le nom de machine depuis le nom complet.
        vm.key("tab")
        vm.key("ctrl", "a")
        vm.type(a.user)
        vm.key("tab")          # nom de machine : laissé tel quel
        vm.key("tab")          # mot de passe
        vm.type(TEST_PASSWORD)
        vm.key("tab")          # confirmation
        vm.type(TEST_PASSWORD)
        vm.wait(2)
        vm.shot("utilisateurs-rempli")
        vm.click(*NEXT)
        vm.wait(8)
        vm.shot("page-resume")
        expect("Résumé", "compte utilisateur accepté")
        if a.stop_at == "summary":
            vm.stop()
            finish(report, a.outdir, [])
            return 0
        vm.click(*NEXT)        # « Installer »
        vm.wait(4)
        vm.shot("confirmation-installation")
        vm.key("ret")          # bouton par défaut de la confirmation
        vm.wait(20)
        vm.shot("installation-demarree")
        expect("Installer", "installation lancée")
        deadline = t0 + a.install_timeout
        tick = 0
        failed_early = False
        while vm.alive() and time.time() < deadline:
            vm.wait(60)
            tick += 1
            vm.shot(f"progression-{tick:02d}")
            if vm.page == PAGES.index("Terminer"):
                vm.click(1217, 775)     # bouton « Terminé » (redémarrer maintenant) ; en cas d'échec, ferme Calamares
                vm.wait(60)
                if vm.alive():
                    vm.shot("apres-termine")        # normalement : « retirez le support d'installation, puis Entrée »
                    vm.key("ret")
                    vm.wait(45)
                if vm.alive():
                    # Calamares a quitté sans redémarrage : l'installation a échoué ; ses journaux sont dans live-logs/
                    failed_early = True
                    vm.shot("echec-installation")
                    vm.wait(30)
                    print("[install] journaux live :", os.listdir(os.path.join(a.outdir, "live-logs")), flush=True)
                break
        installed = not vm.alive()
        if not installed:
            vm.shot("timeout-installation")
        report["steps"].append(["installation terminée et redémarrage demandé (QEMU quitte)", installed, f"{int(time.time()-t0)} s"])
    finally:
        vm.stop()

    if not report["steps"][-1][1]:
        finish(report, a.outdir, [])
        return 1

    # ---------- Injection des tests fonctionnels dans le disque de TEST (jamais dans le produit) ----------
    inject_guest_tests(disk, a.user, "bar" if a.manual else "single")   # installation auto : « une barre » ; manuelle : « barre alignée à droite »

    # ---------- Phase B : premier démarrage du disque installé + tests fonctionnels dans la VM ----------
    t1 = time.time()
    serial_guest = os.path.abspath(os.path.join(a.outdir, "guest-serial.log"))
    vm = VM("firstboot", base + ["-serial", "file:" + serial_guest], a.outdir)
    guest_checks = []
    try:
        vm.wait(100)
        vm.shot("01-ecran-de-connexion")
        vm.wait(20)
        vm.click(640, 400)          # interaction : l'avatar et le champ mot de passe doivent apparaître
        vm.wait(3)
        vm.shot("01b-connexion-apres-clic")
        vm.type(TEST_PASSWORD[:6])  # saisie partielle : les points du champ doivent s'afficher
        vm.wait(1)
        vm.shot("01c-champ-mot-de-passe-saisie")
        vm.type(TEST_PASSWORD[6:])
        vm.key("ret")
        vm.wait(75)
        vm.shot("02-bureau-apres-connexion")
        vm.wait(60)
        vm.shot("03-bureau-stabilise")
        report["steps"].append(["disque installé démarre sans l'ISO (captures prises)", vm.alive(), f"{int(time.time()-t1)} s"])
        # Tests fonctionnels invité : on suit le journal série, une capture d'écran à chaque marqueur NOVARA-SHOT
        def watch(machine, serial, seconds, stop_marker):
            seen, deadline, text = set(), time.time() + seconds, ""
            while machine.alive() and time.time() < deadline:
                time.sleep(1)
                try:
                    text = open(serial, errors="replace").read()
                except OSError:
                    continue
                for m in re.finditer(r"NOVARA-SHOT (\S+)", text):
                    if m.start() not in seen:
                        seen.add(m.start())
                        if m.group(1) == "notif-clic-trait":
                            machine.click(1238, 34)      # le trait de fermeture du toast (en haut à droite)
                            machine.wait(2)
                        if m.group(1) == "lockscreen-interaction":
                            machine.click(640, 400)      # interaction : champ mot de passe / bouton d'accessibilité attendus
                            machine.wait(2)
                        machine.shot("guest-" + m.group(1), analyze=False)
                if stop_marker in text:
                    break
            return text
        text = watch(vm, serial_guest, 4500, "NOVARA-REBOOTING")
        guest_checks = parse_guest_log(serial_guest)
        if "NOVARA-REBOOTING" in text:
            # REDÉMARRAGE RÉEL de la VM (QEMU est lancé avec -no-reboot : il se termine, on relance le même disque)
            for _ in range(60):
                if not vm.alive():
                    break
                time.sleep(2)
            vm.stop()
            serial2 = os.path.abspath(os.path.join(a.outdir, "guest-serial-stage2.log"))
            vm = VM("rebooted", base + ["-serial", "file:" + serial2], a.outdir)
            vm.wait(100)
            vm.shot("01-ecran-de-connexion-apres-redemarrage", analyze=False)
            vm.click(640, 400); vm.wait(2)
            vm.type(TEST_PASSWORD)
            vm.key("ret")
            watch(vm, serial2, 1200, "NOVARA-VMTEST-END")
            guest_checks += parse_guest_log(serial2, write_measures=False)
        vm.cmd("system_powerdown")
        vm.wait(60)
    finally:
        vm.stop()
    report["steps"].append([f"tests fonctionnels dans la VM terminés ({len(guest_checks)} contrôles)", bool(guest_checks), ""])

    # ---------- Phase C : contrôle objectif du disque ----------
    checks = host_checks(disk, a.outdir, a.user) + guest_checks
    finish(report, a.outdir, checks)
    return 0 if all(ok for _, ok, _ in checks) else 1


def finish(report, outdir, checks):
    report["checks"] = [{"name": n, "ok": ok, "detail": d} for n, ok, d in checks]
    with open(os.path.join(outdir, "install-report.json"), "w") as fh:
        json.dump(report, fh, indent=2, ensure_ascii=False)
    lines = ["# Rapport du test d'installation", ""]
    for n, ok, d in report["steps"]:
        lines.append(f"- {'OK   ' if ok else 'ECHEC'} {n} {d}")
    for n, ok, d in checks:
        lines.append(f"- {'OK   ' if ok else 'ECHEC'} {n} {('(' + d + ')') if d else ''}")
    open(os.path.join(outdir, "install-report.md"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))
    shutil.rmtree(os.path.join(outdir, "vmwork"), ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
