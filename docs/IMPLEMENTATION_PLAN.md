# Plan d'implémentation

| Phase | Contenu | État |
|---|---|---|
| 1 | Audit | Fait (dépôt vide) |
| 2 | Architecture et infrastructure de build | Écrit, **non exécuté** |
| 3 | Système de base | Écrit (config chroot), **non exécuté** |
| 4 | Bureau et identité visuelle | Écrit, **non testé visuellement** |
| 5 | Applications système | Écrit, logique testée par tests unitaires, **interfaces Qt non lancées** |
| 6 | Installateur et démarrage | Branding Calamares + Plymouth + SDDM écrits, **non testés** |
| 7 | Compilation de l'ISO | **À faire sur la machine de build** |
| 8 | Tests automatisés | Tests unitaires/statiques faits ; tests VM écrits, à exécuter |
| 9 | Corrections | À faire après les premiers retours de la phase 7-8 |

## Ordre recommandé pour la suite

1. Phase 7 : `sudo ./build/build-iso.sh` sur une VM Linux (voir `BUILD_REQUIREMENTS.md`). Attendre des échecs : le premier build sert à les trouver.
2. `tests/vm/boot-test.sh dist/*.iso --gui`, puis `tests/vm/install-test.md`.
3. Corriger en priorité : démarrage > installation > thème/dock > applications.
4. Mesurer la RAM au repos et la consigner dans `FEATURE_STATUS.md`.
