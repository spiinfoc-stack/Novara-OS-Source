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
import json
import os
import shutil
import socket
import subprocess
import sys
import time

TEST_FULLNAME = "Test Novara"
TEST_PASSWORD = "novaratest26"
KEYMAP = {c: c for c in "abcdefghijklmnopqrstuvwxyz0123456789"}
KEYMAP.update({" ": "spc", "-": "minus", ".": "dot"})


def sh(cmd, check=True, **kw):
    return subprocess.run(cmd, check=check, text=True, capture_output=True, **kw)


class VM:
    def __init__(self, name, args, outdir):
        self.name, self.outdir, self.shots = name, outdir, 0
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

    def type(self, text):
        for ch in text:
            self.key(KEYMAP[ch])

    def shot(self, label):
        self.shots += 1
        base = os.path.join(self.outdir, f"{self.name}-{self.shots:02d}-{label}")
        self.cmd("screendump", filename=base + ".ppm")
        time.sleep(1)
        if os.path.exists(base + ".ppm"):
            subprocess.run(["convert", base + ".ppm", base + ".png"], check=False)
            os.remove(base + ".ppm")
        print(f"[{self.name}] capture {os.path.basename(base)}.png", flush=True)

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


def find_ovmf():
    for code, vars_ in (("/usr/share/OVMF/OVMF_CODE_4M.fd", "/usr/share/OVMF/OVMF_VARS_4M.fd"),
                        ("/usr/share/OVMF/OVMF_CODE.fd", "/usr/share/OVMF/OVMF_VARS.fd")):
        if os.path.exists(code) and os.path.exists(vars_):
            return code, vars_
    sys.exit("firmware OVMF introuvable (paquet ovmf)")


def host_checks(disk_qcow, outdir, user):
    """Monte le disque installé (lecture seule) et vérifie son contenu. Retourne une liste (nom, ok, détail)."""
    results = []
    raw = disk_qcow.replace(".qcow2", ".raw")
    sh(["qemu-img", "convert", "-O", "raw", disk_qcow, raw])
    loop = sh(["sudo", "losetup", "-Pf", "--show", raw]).stdout.strip()
    mnt = os.path.join(os.path.dirname(raw), "mnt")
    os.makedirs(mnt, exist_ok=True)
    try:
        parts = sh(["lsblk", "-nrpo", "NAME,FSTYPE,SIZE", loop]).stdout.splitlines()
        with open(os.path.join(outdir, "installed-partitions.txt"), "w") as fh:
            fh.write("\n".join(parts) + "\n")
        ext = [p.split()[0] for p in parts if len(p.split()) >= 3 and p.split()[1] in ("ext4", "btrfs", "xfs")]
        efi = [p.split()[0] for p in parts if len(p.split()) >= 2 and p.split()[1] == "vfat"]
        results.append(("partition EFI (vfat) créée", bool(efi), ",".join(efi)))
        results.append(("partition racine Linux créée", bool(ext), ",".join(ext)))
        if not ext:
            return results
        root = ext[-1]
        sh(["sudo", "mount", "-o", "ro,noload" if False else "ro", root, mnt])

        def rd(path):
            p = os.path.join(mnt, path.lstrip("/"))
            try:
                return open(p, errors="replace").read()
            except OSError:
                return None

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
        results.append(("paquet Python novara installé", os.path.exists(os.path.join(mnt, "usr/lib/python3/dist-packages/novara/__init__.py")), ""))
        results.append(("installateur retiré du système installé", not os.path.exists(os.path.join(mnt, "usr/bin/calamares")), ""))
        grubdef = rd("/etc/default/grub") or ""
        results.append(("GRUB_DISTRIBUTOR Novara", 'GRUB_DISTRIBUTOR="Novara OS"' in grubdef, ""))
        grubcfg = rd("/boot/grub/grub.cfg") or ""
        results.append(("grub.cfg contient l'entrée Novara OS", "Novara OS" in grubcfg, ""))
        results.append(("noyau installé dans /boot", any(n.startswith("vmlinuz") for n in os.listdir(os.path.join(mnt, "boot"))) if os.path.isdir(os.path.join(mnt, "boot")) else False, ""))
        hostname = (rd("/etc/hostname") or "").strip()
        results.append(("nom de machine défini", bool(hostname), hostname))
        home = os.path.join(mnt, "home", user)
        results.append(("dossier personnel créé", os.path.isdir(home), ""))
        results.append(("première session Plasma exécutée (config Novara du premier login)",
                        os.path.exists(os.path.join(home, ".config/novara/first-login-done")), "créé par novara-first-login"))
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("iso")
    ap.add_argument("outdir")
    ap.add_argument("--install-timeout", type=int, default=2700)
    ap.add_argument("--user", default="testnovara")
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    work = os.path.join(a.outdir, "vmwork")
    os.makedirs(work, exist_ok=True)
    disk = os.path.join(work, "disk.qcow2")
    sh(["qemu-img", "create", "-f", "qcow2", disk, "24G"])
    code, vars_tpl = find_ovmf()
    vars_ = os.path.join(work, "OVMF_VARS.fd")
    shutil.copy(vars_tpl, vars_)
    accel = ["-enable-kvm", "-cpu", "host"] if os.access("/dev/kvm", os.W_OK) else []
    base = ["-m", "6144", "-smp", "4", *accel, "-machine", "q35",
            "-drive", f"if=pflash,format=raw,unit=0,readonly=on,file={code}",
            "-drive", f"if=pflash,format=raw,unit=1,file={vars_}",
            "-drive", f"file={disk},format=qcow2,if=virtio",
            "-netdev", "user,id=n0", "-device", "virtio-net-pci,netdev=n0",
            "-device", "virtio-vga", "-device", "qemu-xhci", "-device", "usb-tablet"]
    report = {"steps": [], "start": time.strftime("%Y-%m-%d %H:%M:%S")}
    t0 = time.time()

    # ---------- Phase A : installation ----------
    vm = VM("install", base + ["-cdrom", a.iso, "-boot", "d"], a.outdir)
    try:
        vm.wait(150)
        vm.shot("01-demarrage-installateur")
        pages = [("welcome", ["alt", "n"]), ("location", ["alt", "n"]), ("keyboard", ["alt", "n"]), ("packages", ["alt", "n"])]
        for name, keys in pages:
            vm.shot(f"page-{name}")
            vm.key(*keys)
            vm.wait(6)
        vm.shot("page-partition")
        vm.key("alt", "n")
        vm.wait(10)
        vm.shot("page-users-vide")
        vm.type(TEST_FULLNAME.lower().replace(" ", " "))
        vm.shot("users-nom-saisi")
        # Calamares dérive l'identifiant et le nom de machine ; on force l'identifiant attendu
        vm.key("tab")
        vm.key("ctrl", "a")
        vm.type(a.user)
        vm.key("tab")          # nom de machine (laissé tel quel)
        vm.key("tab")
        vm.type(TEST_PASSWORD)
        vm.key("tab")
        vm.type(TEST_PASSWORD)
        vm.wait(2)
        vm.shot("users-rempli")
        vm.key("alt", "n")
        vm.wait(8)
        vm.shot("page-resume")
        vm.key("alt", "i")
        vm.wait(4)
        vm.shot("confirmation-installation")
        vm.key("alt", "i")
        vm.wait(20)
        vm.shot("installation-demarree")
        deadline = t0 + a.install_timeout
        tick = 0
        while vm.alive() and time.time() < deadline:
            vm.wait(60)
            tick += 1
            if tick % 3 == 0:
                vm.shot(f"progression-{tick:02d}")
            if time.time() - t0 > 420:
                vm.key("alt", "d")      # bouton « Terminé » de la page finale (sans effet avant)
        installed = not vm.alive()
        if not installed:
            vm.shot("timeout-installation")
        report["steps"].append(["installation terminée et redémarrage demandé (QEMU quitte)", installed, f"{int(time.time()-t0)} s"])
    finally:
        vm.stop()

    if not report["steps"][-1][1]:
        finish(report, a.outdir, [])
        return 1

    # ---------- Phase B : premier démarrage du disque installé ----------
    t1 = time.time()
    vm = VM("firstboot", base, a.outdir)
    try:
        vm.wait(100)
        vm.shot("01-ecran-de-connexion")
        vm.wait(20)
        vm.type(TEST_PASSWORD)
        vm.key("ret")
        vm.wait(75)
        vm.shot("02-bureau-apres-connexion")
        vm.wait(60)
        vm.shot("03-bureau-stabilise")
        report["steps"].append(["disque installé démarre sans l'ISO (captures prises)", vm.alive(), f"{int(time.time()-t1)} s"])
        vm.cmd("system_powerdown")
        vm.wait(60)
    finally:
        vm.stop()

    # ---------- Phase C : contrôle objectif du disque ----------
    checks = host_checks(disk, a.outdir, a.user)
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
