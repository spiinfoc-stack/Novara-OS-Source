# Audit du projet

Date : 2026-12-20

## Constat

- Aucun projet antérieur n'a été trouvé : l'espace de travail était vide et aucune pièce jointe n'existait.
- Aucun code, script, logo, image ou document préexistant à préserver.
- Aucune décision d'architecture antérieure : la base par défaut du cahier des charges s'applique.
- Le projet démarre donc de zéro ; l'historique git commence à ce dépôt.

## Inventaire initial

Voir `README.md` pour l'arborescence. Tout le contenu a été créé lors de la session de développement initiale.

## Conflits avec le cahier des charges

| Sujet | Décision | Raison |
|---|---|---|
| « Dock » et « barre du haut » personnalisés | Panneaux Plasma natifs (icontasks flottant + barre supérieure) au lieu d'un nouveau dock en C++/QML | Moins de code, moins de RAM, intégration native ; l'ajout d'un composant sur mesure reste possible en v1.1 |
| « Novara Terminal » | Konsole + profil et couleurs Novara | Le cahier des charges impose un backend éprouvé |
| Base | Remaster de Kubuntu 24.04 plutôt que build depuis zéro (debootstrap/live-build) | Reproductible via checksums, démarrage UEFI/BIOS et Calamares déjà validés par la distribution amont |
| « Liquid Glass » | Flou KWin + panneaux translucides | Pas d'équivalent exact sous Plasma 5.27 ; le rendu réel reste à juger en VM |

## Environnement de développement

La session de développement n'avait ni accès réseau aux serveurs Ubuntu, ni privilèges pour un chroot :
**l'ISO n'a donc jamais été construite**. Seuls les tests unitaires et statiques ont pu être exécutés.
