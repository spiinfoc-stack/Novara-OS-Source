"""Test de l'interface réelle de Novara Update Publisher : vrais clics (QTest) sur les vrais boutons, vraie fenêtre Qt (hors écran).

  QT_QPA_PLATFORM=offscreen python3 tests/publisher-gui-test.py <dossier-captures> [--gh]

Sans --gh : l'envoi se fait vers un dépôt local simulé. Avec --gh : envoi RÉEL vers GitHub (GH_TOKEN requis) d'une publication de test
signée par une clé jetable (étiquette belgrade-beta-b8xxxxxx, version 0.0.1-citest), relue depuis GitHub puis supprimée.
Seule la vérification « compte administrateur » est neutralisée (pas de session sudo en CI) ; tout le reste est le code réel.
"""
import functools
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("XDG_CONFIG_HOME", tempfile.mkdtemp())
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "overlay", "usr", "lib", "python3", "dist-packages"))

from PyQt5.QtCore import Qt  # noqa: E402
from PyQt5.QtTest import QTest  # noqa: E402
from PyQt5.QtWidgets import QApplication  # noqa: E402

import novara  # noqa: E402
from novara import ota_core, publisher_core as pc, ui  # noqa: E402

novara.__path__.append(os.path.join(HERE, "..", "server", "usr", "lib", "python3", "dist-packages", "novara"))
from novara import publisher_ui  # noqa: E402

shots = sys.argv[1]
real_gh = "--gh" in sys.argv
os.makedirs(shots, exist_ok=True)
PASS = "phrase-secrete-gui-test-1"
tmp = tempfile.mkdtemp()
failures = []


def check(name, cond, detail=""):
    print(("OK    " if cond else "ECHEC ") + name + (f" : {detail}" if detail and not cond else ""))
    if not cond:
        failures.append(name)


ota_core.edition = lambda *a, **k: "server"
pc.History = functools.partial(pc.History, os.path.join(tmp, "srv"))
pc.KeyStore = functools.partial(pc.KeyStore, os.path.join(tmp, "keys"))
publisher_ui.Publisher._need_admin = lambda self: True
answers: list[str] = []
msgs: list[tuple[str, str]] = []
publisher_ui.QInputDialog.getText = staticmethod(lambda *a, **k: (answers.pop(0) if answers else "", True))
publisher_ui.QMessageBox.information = staticmethod(lambda *a, **k: msgs.append(("info", str(a[2]))))
publisher_ui.QMessageBox.warning = staticmethod(lambda *a, **k: msgs.append(("warn", str(a[2]))))

app = QApplication(sys.argv)
ui.apply_look(app)
win = publisher_ui.Publisher()
win.setAttribute(Qt.WA_TranslucentBackground, False)   # hors écran il n'y a pas de compositeur : fond sombre explicite pour des captures lisibles
win.setStyleSheet(win.styleSheet() + " #root { background: #1b0d16; }")
win.resize(1000, 760)
win.show()


def pump(seconds=0.5):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.02)


def wait_idle(timeout=180):
    end = time.time() + timeout
    while time.time() < end:
        pump(0.2)
        if win.pub_btn.isEnabled() and win.dry_btn.isEnabled():
            return True
    return False


def shot(name):
    pump(0.3)
    win.grab().save(os.path.join(shots, f"publisher-gui-{name}.png"))


tabs = win.findChild(publisher_ui.QTabWidget)
pump(1)
shot("01-vue-ensemble-sans-cle")
check("fenêtre ouverte, bouton clé actif", win.keygen_btn.isEnabled() and not win.backup_btn.isEnabled())

# --- création de la clé par un vrai clic
answers[:] = [PASS, PASS]
QTest.mouseClick(win.keygen_btn, Qt.LeftButton)
pump(2)
ks = win.keys.status()
check("clic « Créer la clé » : clé chiffrée créée", ks["present"] and ks["encrypted"], str(ks))
check("message de confirmation affiché", any("Key created" in m or "Clé créée" in m for _t, m in msgs), str(msgs))
shot("02-vue-ensemble-avec-cle")

# --- formulaire
src = os.path.join(tmp, "src")
os.makedirs(os.path.join(src, "usr/share/novara"))
open(os.path.join(src, "usr/share/novara/gui-test.txt"), "w").write("publié par le test d'interface")
build = 8_000_000 + int(os.environ.get("GITHUB_RUN_NUMBER", "1")) if real_gh else 1100
tabs.setCurrentIndex(1)
win.src.setText(src)
win.version.setText("0.0.1-citest" if real_gh else "1.1.0")
win.build.setValue(build)
win.channel.setCurrentIndex(win.channel.findData("beta"))
win.title_e.setText("Essai automatique de l'interface Publisher")
win.desc.setPlainText("Publication de test, supprimée aussitôt.")
win.news.setPlainText("Nouveauté A\nNouveauté B")
win.fixes.setPlainText("Correction 1")
win.known.setPlainText("Aucun")
pump(0.5)
shot("03-formulaire-rempli")

# --- le canal security exige une gravité
win.channel.setCurrentIndex(win.channel.findData("security"))
check("canal security : le choix de gravité s'active", win.severity.isEnabled())
win.channel.setCurrentIndex(win.channel.findData("beta"))
check("canal beta : gravité désactivée", not win.severity.isEnabled())

# --- essai à blanc (clic)
answers[:] = [PASS]
msgs.clear()
QTest.mouseClick(win.dry_btn, Qt.LeftButton)
check("essai à blanc terminé", wait_idle())
check("essai à blanc : message de réussite", any("Nothing was sent" in m or "Rien n’a été envoyé" in m or "Rien n'a été envoyé" in m for _t, m in msgs), str(msgs))
check("essai à blanc : rien dans l'historique", win.hist.entries() == [])
shot("04-essai-a-blanc")

# --- annulation à la confirmation (mauvais numéro de version tapé)
if real_gh:
    win.uploader_factory = pc.GhUploader
else:
    gh_dir = os.path.join(tmp, "github")
    win.uploader_factory = lambda: pc.DirUploader(gh_dir)
answers[:] = [PASS, "9.9.9"]
msgs.clear()
QTest.mouseClick(win.pub_btn, Qt.LeftButton)
check("annulation : terminée", wait_idle())
check("annulation : échec journalisé à l'étape 10", win.hist.entries() and win.hist.entries()[-1].get("step") == 10, str(win.hist.entries()))
check("annulation : rien publié", win.hist.summary()["count"] == 0)
shot("05-publication-annulee")

# --- publication confirmée
answers[:] = [PASS, win.version.text()]
msgs.clear()
win.steps.clear()
QTest.mouseClick(win.pub_btn, Qt.LeftButton)
check("publication terminée", wait_idle(300))
check("publication : message avec l'adresse", any("published" in m.lower() or "publiée" in m.lower() for _t, m in msgs), str(msgs))
check("publication : 13 étapes réussies", win.bar.value() == 13, str(win.bar.value()))
sm = win.hist.summary()
check("publication : historique à jour", sm["count"] == 1 and sm["last_build"] == build, str(sm))
shot("06-publication-reussie")
tabs.setCurrentIndex(2)
pump(0.5)
check("onglet historique : 2 lignes (échec + réussite)", win.hist_list.count() == 2, str(win.hist_list.count()))
shot("07-historique")

# --- vérification de ce qui a réellement été envoyé
pub_pem = os.path.join(tmp, "pub.pem")
open(pub_pem, "w").write(win.keys.public_pem())
tag = pc.tag_for("beta", build)
if real_gh:
    try:
        rel = json.loads(subprocess.run(["gh", "release", "view", tag, "--json", "assets,isPrerelease,isDraft,body"], capture_output=True, text=True, check=True).stdout)
        names = {a["name"] for a in rel["assets"]}
        check("GitHub : 3 fichiers présents", names == {f"novara-update-b{build}.{x}" for x in ("tar.gz", "manifest.json", "manifest.json.sig")}, str(names))
        check("GitHub : pré-version publiée (pas un brouillon)", rel["isPrerelease"] and not rel["isDraft"])
        check("GitHub : notes de version contiennent les nouveautés", "Nouveauté A" in rel["body"])
        dl = os.path.join(tmp, "dl")
        os.makedirs(dl)
        subprocess.run(["gh", "release", "download", tag, "--dir", dl], check=True, capture_output=True)
        m = open(os.path.join(dl, f"novara-update-b{build}.manifest.json"), "rb").read()
        s = open(os.path.join(dl, f"novara-update-b{build}.manifest.json.sig"), "rb").read()
        check("GitHub : signature relue valide avec la clé publique du Server", ota_core.verify_signature(m, s, pub_pem))
        check("GitHub : manifeste = version et canal saisis", json.loads(m)["version"] == "0.0.1-citest" and json.loads(m)["channel"] == "beta")
    finally:
        r = subprocess.run(["gh", "release", "delete", tag, "--yes", "--cleanup-tag"], capture_output=True, text=True)
        check("GitHub : publication de test supprimée", r.returncode == 0, r.stderr)
else:
    d = os.path.join(tmp, "github", tag)
    check("dépôt simulé : 3 fichiers", sorted(os.listdir(d)) == sorted(["release.json", f"novara-update-b{build}.tar.gz", f"novara-update-b{build}.manifest.json", f"novara-update-b{build}.manifest.json.sig"]), str(os.listdir(d)))
    m = open(os.path.join(d, f"novara-update-b{build}.manifest.json"), "rb").read()
    s = open(os.path.join(d, f"novara-update-b{build}.manifest.json.sig"), "rb").read()
    check("signature relue valide", ota_core.verify_signature(m, s, pub_pem))

# --- sauvegarde de la clé par un vrai clic puis restauration
bk = os.path.join(tmp, "usb")
publisher_ui.QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: bk)
tabs.setCurrentIndex(0)
QTest.mouseClick(win.backup_btn, Qt.LeftButton)
pump(1)
check("clic « Sauvegarder la clé » : copie chiffrée écrite", os.path.isfile(os.path.join(bk, "signing-key.enc.pem")) and "ENCRYPTED" in open(os.path.join(bk, "signing-key.enc.pem")).read(64))
other = pc.KeyStore.func(os.path.join(tmp, "keys-restore"))
check("restauration depuis la sauvegarde", other.restore(bk) == win.keys.key_id())
sig = other.sign(b"x", PASS)
check("la clé restaurée signe comme l'originale", ota_core.verify_signature(b"x", sig, pub_pem))

print(f"{len(failures)} échec(s)")
sys.stdout.flush()
os._exit(1 if failures else 0)
