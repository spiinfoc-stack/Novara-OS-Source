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
