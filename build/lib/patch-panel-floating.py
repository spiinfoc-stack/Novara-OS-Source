#!/usr/bin/env python3
"""Novara OS : un panneau flottant de Plasma 5.27 perd son flottement dès qu'une fenêtre visible chevauche sa zone
(`screenCovered` = desktop non affiché ET touchingWindow ET mode de visibilité normal, dans views/Panel.qml).
Avec quatre capsules, celles qui se trouvent sous une fenêtre se recollaient au bord de l'écran.
Ce script (exécuté dans le chroot de build) détourne le fichier d'origine (dpkg-divert : les mises à jour du paquet ne l'écrasent pas)
et installe une copie où un panneau FLOTTANT n'est jamais « couvert ». Échoue bruyamment si le code amont a changé."""
import re
import subprocess
import sys

P = "/usr/share/plasma/shells/org.kde.plasma.desktop/contents/views/Panel.qml"
subprocess.run(["dpkg-divert", "--local", "--rename", "--divert", P + ".distrib", "--add", P], check=True)
src = open(P + ".distrib", encoding="utf-8").read()
m = re.search(r"readonly property bool screenCovered:[^\n]*(?:\n[^\n]*?){0,3}?NormalPanel", src)
if not m:
    sys.exit("ERREUR : définition de screenCovered introuvable dans Panel.qml (Plasma a changé)")
block = m.group(0)
if block.count("touchingWindow") != 1:
    sys.exit("ERREUR : screenCovered inattendu : " + block)
new = block.replace("touchingWindow", "(touchingWindow && !floating)")
out = src.replace(block, new, 1)
assert out != src
out = "// Novara OS : un panneau flottant reste flottant sous une fenêtre (voir build/lib/patch-panel-floating.py)\n" + out
open(P, "w", encoding="utf-8").write(out)
print("Panel.qml patché :", new.replace("\n", " "))
