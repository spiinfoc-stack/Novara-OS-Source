#!/usr/bin/env python3
"""Scénarios de l'installateur (QEMU/UEFI, jetable) : détection disque, réseau, partitionnement.

  nodisk  : aucun disque, réseau NAT   -> l'installateur DOIT bloquer (prérequis stockage) : le contrôle de sécurité est conservé.
  offline : disque vierge 24 Gio, SANS réseau -> l'installateur doit autoriser la suite (Internet n'est pas requis).
  nat     : disque vierge, NAT          -> pages jusqu'à « Partitions », disque vda détecté (capture).
  manual  : disque vierge, NAT          -> choix « Partitionnement manuel » puis page de l'éditeur (capture).

Usage : installer_scenarios.py <iso> <dossier-de-sortie>. Code de sortie 1 si un scénario échoue.
"""
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_test as it  # noqa: E402

NEXT = (1091, 775)
MANUAL = (343, 130)


def run(name, iso, out, disk, net):
    code, vars_tpl = it.find_ovmf()
    work = os.path.join(out, "work-" + name)
    os.makedirs(work, exist_ok=True)
    vars_ = os.path.join(work, "VARS.fd")
    shutil.copy(vars_tpl, vars_)
    args = ["-m", "4096", "-smp", "2", "-machine", "q35",
            "-drive", f"if=pflash,format=raw,unit=0,readonly=on,file={code}",
            "-drive", f"if=pflash,format=raw,unit=1,file={vars_}",
            "-cdrom", iso, "-boot", "d", "-device", "virtio-vga", "-device", "qemu-xhci", "-device", "usb-tablet"]
    if os.access("/dev/kvm", os.W_OK):
        args = ["-enable-kvm", "-cpu", "host"] + args
    if disk:
        d = os.path.join(work, "disk.raw")
        it.sh(["truncate", "-s", "24G", d])
        args += ["-drive", f"file={d},format=raw,if=virtio"]
    args += ["-netdev", "user,id=n0", "-device", "virtio-net-pci,netdev=n0"] if net else ["-nic", "none"]
    vm = it.VM(name, args, out)
    res = []
    try:
        vm.wait(150)
        vm.shot("bienvenue")
        res.append(("installateur démarré (page Bienvenue)", vm.page == 0, ""))
        if name == "nodisk":
            vm.click(*NEXT); vm.wait(6); vm.shot("apres-suivant")
            res.append(("sans disque : l'installation reste bloquée sur Bienvenue (contrôle conservé)", vm.page == 0, ""))
        else:
            for target in ("Emplacement", "Clavier", "Partitions"):
                vm.click(*NEXT); vm.wait(8); vm.shot(target.lower())
                res.append((f"page « {target} » atteinte" + (" sans Internet" if not net else ""), vm.page == it.PAGES.index(target), ""))
            if name == "manualcal":
                vm.wait(5); vm.click(*MANUAL); vm.wait(3)
                vm.click(*NEXT); vm.wait(10); vm.shot("editeur")
                vm.click(332, 657); vm.wait(4); vm.shot("dialogue-nouvelle-table")
                vm.key("ret"); vm.wait(4); vm.shot("table-creee")
                vm.click(260, 199); vm.wait(2); vm.shot("ligne-choisie"); vm.click(1003, 657); vm.wait(4); vm.shot("dialogue-creer")
                vm.click(470, 130); vm.key("ctrl", "q"); vm.key("home"); vm.key("shift", "end"); vm.type("512"); vm.wait(1); vm.shot("taille-512")
                vm.click(457, 239); vm.wait(2); vm.key("down"); vm.key("down"); vm.key("down"); vm.key("ret"); vm.wait(2); vm.shot("fat32-choisi")
                vm.click(700, 328); vm.wait(2)
                for i in range(3, 8):
                    vm.key("down"); vm.wait(1); vm.shot(f"montage-down{i}")
                res.append(("calibrage éditeur manuel (captures)", vm.alive(), ""))
            if name == "manual":
                vm.wait(5); vm.click(*MANUAL); vm.wait(4); vm.shot("manuel-choisi")
                vm.click(*NEXT); vm.wait(10); vm.shot("editeur-manuel")
                res.append(("éditeur de partitions manuel affiché sans plantage (à vérifier sur la capture)", vm.alive(), ""))
    finally:
        vm.stop()
    return res


def main():
    iso, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    lines, bad = ["# Scénarios de l'installateur\n"], 0
    for name, disk, net in (("nodisk", False, True), ("offline", True, False), ("nat", True, True), ("manual", True, True), ("manualcal", True, True)):
        lines.append(f"\n## {name} (disque={'oui' if disk else 'non'}, réseau={'NAT' if net else 'aucun'})\n")
        try:
            res = run(name, iso, out, disk, net)
        except Exception as e:  # noqa: BLE001
            res = [(f"exception : {e}", False, "")]
        for label, ok, extra in res:
            lines.append(f"- {'OK   ' if ok else 'ECHEC'} {label} {extra}\n")
            bad += 0 if ok else 1
        subprocess.run(["bash", "-c", f"rm -rf '{out}/work-{name}'"], check=False)
    open(os.path.join(out, "scenarios-report.md"), "w").write("".join(lines))
    print("".join(lines))
    sys.exit(1 if bad else 0)


main()
