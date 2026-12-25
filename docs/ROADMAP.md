# Feuille de route : Novara OS Belgrade (phase 2)

Ce document découpe le cahier des charges de la phase 2 en jalons testables.
Règle : un jalon n'est « terminé » que lorsque son test passe en CI ou en VM.

| Jalon | Contenu | État |
|---|---|---|
| M0 | Base : ISO construite en CI, démarrage UEFI, bureau live thémé (phase 1) | Fait |
| M1 | Nom « Novara OS Belgrade » (ISO, os-release, installateur, artefacts) | En cours |
| M2 | **Installation réelle testée en VM** : démarrage direct sur l'installateur, installation sur disque virtuel, redémarrage, première connexion, bureau installé | **Fait et vérifié en CI** (run 50802543959, commit 4351f69) : installation complète en VM UEFI, redémarrage, première connexion, 26 contrôles objectifs du disque |
| M3 | Installateur 100 % Novara (écran d'accueil sans marque Kubuntu, langue/clavier/réseau/disque/compte), UEFI + BIOS | À faire |
| M4 | Moteur de thèmes (9 thèmes, clair/sombre/auto, accent, transparence, animations, profils Balanced/Performance) appliqué à tout le système | À faire |
| M5 | Centre de contrôle réel (réseau, Bluetooth, son, écran, pare-feu, mises à jour...) via NetworkManager, PipeWire, UPower, systemd, polkit | Partiel (6 sections) |
| M6 | Suite d'applications : Update, Store, System Monitor, Security, Recovery, User Manager, File Manager, Settings, Notifications | Partiel (5 apps) |
| M7 | Outils développeur/admin (services, journaux, matériel, réseau, disques) protégés par polkit | À faire |
| M8 | Notifications (D-Bus, niveaux, historique, Ne pas déranger) | À faire |
| M9 | Internationalisation gettext FR/EN de toutes les applications et de l'installateur | À faire |
| M10 | Mesures de performance en VM (RAM, CPU, démarrage) publiées dans PERFORMANCE.md | À faire |
| M11 | Identité visuelle complète (logos, icônes, fonds d'écran multiples, écrans de connexion/verrouillage) | Partiel (logo et 1 fond) |
| M12 | Documentation complète et rapport de tests publié en artefact | Partiel |

## Limites connues de l'environnement

- GitHub Actions : pas de Wi-Fi ni de Bluetooth réels, pas de matériel d'origine ; ces tests restent manuels.
- Une installation complète pilotée par clics dans QEMU dure plus de 20 minutes par essai : c'est le jalon M2.
- Le mode « liquid glass » dépend de KWin 5.27 : flou et transparence seulement, pas d'effet de verre réel.


## Ordre de priorité (directives du 22/12/2026) — remplace l'ordre des jalons ci-dessus

1. **Phase 1 — Installateur Novara TERMINÉE le 22/12/2026** (voir `PROJECT_STATUS.md` pour les exceptions) : identité sombre validée, FR/EN, disques, partitionnement auto/manuel, UEFI (+ BIOS si possible), hors ligne/NAT, crédits « Novara Développement Team » (diapositive 4 ; l'attribution Calamares/GPL est conservée), suppression des traces visibles de Kubuntu, puis installation VM complète + redémarrage + première connexion.
2. **Phase 2 — Novara Update** : dépôt APT Novara signé, canaux Beta/Stable/Security, application Update (historique, nouveautés, auto-update, redémarrage), migration depuis les bêtas, test de montée de version sans perte de données. Aucune mise à jour non signée.
3. **Dernières traces Kubuntu** (métadonnées, menus, fonds d'écran du live), en conservant licences et attributions.
4. **Phase 3 — Optimisation** : profils Équilibré / Performances / Économie, effets désactivables, mesures réelles seulement.
5. **Phase 4 — Format .novos** : spécification, intégrité, chiffrement authentifié (AES-256-GCM ou ChaCha20-Poly1305), gestion des clés, outil d'inspection ; ne remplace pas les mécanismes Linux ; modèle de menace explicite.
6. **Phase 5 — Applications Novara** (déjà largement amorcées : 13 apps ouvertes et testées en VM).
7. **Outils admin/développeur** (polkit).
8. **Validation globale**, ISO stable de référence conservée.

Règle : une phase n'est validée qu'après tests réels en CI. Rien n'est annoncé terminé sans test.

## Phase 3 (identité, démarrage, optimisation) — EN COURS
Code écrit le 22/12/2026, validation CI en attente. Détail et limites : docs/PHASE3.md.

Novara Update (OTA, build vs publications GitHub, signature Ed25519) : implémenté le 23/12/2026, **en attente de validation** (docs/UPDATE.md).

## Cahier des charges global du 25/12/2026 (ordre de développement)
1. Logo Kubuntu au démarrage / initrd : correctif dans le run en cours (contrôle d'initrd corrigé : modules intégrés au noyau acceptés). 2. Écran de verrouillage : correctif en cours de validation. 3. Taskbar : capsules séparées en cours de validation. 4. Identité visuelle : contrôle automatique ajouté. 5–7. Optimisations, Novara Debug, applications natives : continuent. 8. Novara Update Desktop : canaux, notes, historique ajoutés. 9–11. **Novara OS Server, Publisher, publication signée : noyau, CLI, interface et installateur écrits** (`docs/SERVER.md`, `docs/PUBLISHER.md`). 12. Chaîne complète : bloc de test VM ajouté. 13. **Nouvelle ISO Beta : non publiée tant que tous les tests ne sont pas verts.**
