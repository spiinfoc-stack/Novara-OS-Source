#!/usr/bin/env bash
# Novara OS : patch de Calamares 3.3.x (sources Ubuntu). Pendant l'étape d'installation (ExecutionViewStep),
# masque la barre latérale et la barre de navigation : le diaporama occupe tout l'écran, seule reste la barre de progression.
# Usage : apply.sh <répertoire des sources de calamares>. Échoue bruyamment si le code amont a changé.
set -euo pipefail
SRC="${1:?répertoire des sources}"
W="$(find "${SRC}" -name CalamaresWindow.cpp | head -1)"
E="$(find "${SRC}" -name ExecutionViewStep.cpp | head -1)"
[[ -f "${W}" && -f "${E}" ]] || { echo "sources introuvables" >&2; exit 1; }
python3 - "${W}" "${E}" <<'PY'
import sys
w, e = sys.argv[1:3]
s = open(w, encoding="utf-8").read()
inc = '#include "ViewManager.h"\n'
assert inc in s
s = s.replace(inc, inc + '#include "viewpages/ExecutionViewStep.h"\n', 1)
anchor = "    baseWidget->setLayout( mainLayout );\n"
assert anchor in s
hook = anchor + '''
    // Novara : plein écran pendant l'installation (barre latérale et navigation masquées).
    {
        QPointer< QWidget > novaraSide( sideBox );
        QPointer< QWidget > novaraNav( navigation );
        Calamares::ViewManager* novaraVm = m_viewManager;
        connect( novaraVm,
                 &Calamares::ViewManager::currentStepChanged,
                 this,
                 [ novaraVm, novaraSide, novaraNav ]()
                 {
                     const bool installing = dynamic_cast< Calamares::ExecutionViewStep* >( novaraVm->currentStep() ) != nullptr;
                     if ( novaraSide )
                     {
                         novaraSide->setVisible( !installing );
                     }
                     if ( novaraNav )
                     {
                         novaraNav->setVisible( !installing );
                     }
                 } );
    }
'''
s = s.replace(anchor, hook, 1)
if "#include <QPointer>" not in s:
    s = s.replace("#include <QQmlContext>", "#include <QPointer>\n#include <QQmlContext>", 1)
open(w, "w", encoding="utf-8").write(s)
t = open(e, encoding="utf-8").read()
a1 = "    bottomLayout->addWidget( m_label );\n"
a2 = "    barLayout->addWidget( toolBar );\n"
assert a1 in t and a2 in t
t = t.replace(a1, a1 + "    m_label->hide();\n", 1).replace(a2, a2 + "    toolBar->hide();\n", 1)
open(e, "w", encoding="utf-8").write(t)
print("patch Novara appliqué")
PY
