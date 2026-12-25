# État du projet — Novara OS Belgrade

Mis à jour le 22/12/2026 (commit 9c965be, run CI 51035716537). Seuls les résultats de tests réellement exécutés en CI sont indiqués.

## Phase 1 — Installateur : TERMINÉE (avec exceptions listées)
Preuves : `docs/test-results/phase1/`.

| Exigence | Résultat |
|---|---|
| Identité sombre Novara, barre latérale de progression, diaporama encadré | Vérifié sur captures |
| Installation automatique complète + redémarrage sans ISO + première connexion | 111 contrôles OK, 0 échec |
| Installation manuelle (GPT, EFI FAT32 /boot/efi + indicateur amorçage, racine ext4 /) + redémarrage + première connexion | 111 contrôles OK, 0 échec |
| Disque vierge détecté, sans disque (blocage conservé), hors ligne, NAT, éditeur manuel | 15 OK, 0 échec |
| Tests dans le système installé (réseau, son, mises à jour, notifications, 9 thèmes, 13 applications, polkit, FR) | 81/81 |
| Crédits « Novara Développement Team » | Diapositive d'installation, À propos, Bienvenue |
| Aucune mention visible de Kubuntu dans les menus et os-release | Vérifié (voir `KUBUNTU_AUDIT.md`) |

Exceptions et limites connues (non masquées) :
- Le bouton « À propos » de Calamares conserve son texte d'origine (attribution GPL) : les crédits Novara n'y figurent pas.
- Non testé : BIOS Legacy, matériel réel, LUKS, disque USB contenant l'ISO, Wi-Fi/Bluetooth.
- Le test d'installation manuelle a été cherché par calibrage de coordonnées : un changement de mise en page de l'installateur exige de recalibrer.
- Texte de prérequis : Calamares le dessine en noir ; la liste a donc un fond clair.
- Certaines chaînes du Résumé Calamares restent en anglais (traductions amont incomplètes).
- Icône du lanceur (haut-gauche) : à vérifier (peut rester un symbole KDE générique).
- Mesures VM (pas du matériel réel) : écran de connexion ≈ 9,4 s, mémoire utilisée ≈ 1,2–1,4 Gio au repos. La comparaison Équilibré/Performances (1356 vs 1333 Mio) est dans le bruit de mesure : aucun gain démontré.

## Phase 2 — Novara Update : à démarrer
Plan : dépôt APT signé (clé GPG de signature dans les secrets GitHub, jamais dans le dépôt), canaux beta/stable/security, paquet `novara-*` versionné, publication via GitHub Pages, test de migration depuis cette ISO.

## Versions
- ISO de référence de l'utilisateur : ancienne version fonctionnelle (conservée, non remplacée).
- Pré-release beta : publiée par le workflow uniquement si tous les tests ci-dessus passent ; jamais marquée « stable ».

## Phase 3 — en cours (non validée)
Thème Plasma/lock/splash Novara, SDDM Windows 11, comptes et photos, barre des tâches, profils auto, Novara Debug : implémentés, **non prouvés** tant que la CI n'a pas passé. Voir docs/PHASE3.md.

## 25/12/2026 — Server / Publisher / sécurité des mises à jour
Voir `docs/SECURITY.md`, `docs/SERVER.md`, `docs/PUBLISHER.md`. Écrits et testés unitairement ; la validation CI est en attente. Aucune publication d'ISO ni d'OTA n'a été faite depuis `5f78ace`.
