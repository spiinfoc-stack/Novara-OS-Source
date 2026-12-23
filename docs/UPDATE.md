# Novara Update (OTA) — mises à jour sans réinstallation

**Statut : implémenté, non validé** (la CI doit d'abord publier une première mise à jour signée et un test réel doit l'appliquer).

## Fonctionnement
1. Chaque push sur `main` dont **tous** les tests CI réussissent publie l'ISO (pré-version `belgrade-1.0-beta-<sha7>`) **et** trois fichiers : `novara-update-b<N>.tar.gz`, `.manifest.json`, `.manifest.json.sig`.
2. `N` (numéro de build) = nombre de commits ayant modifié `build/`, `overlay/`, `installer/`, `po/`. Il est écrit dans `/usr/share/novara/build-info.json` à la fabrication de l'ISO (date et commit inclus).
3. Au login (après ~90 s) `novara-update-check` fait **une requête GET** vers l'API GitHub Releases et notifie si un build plus récent existe. Rien n'est envoyé. Désactivable : `auto_check_novara_updates` dans `~/.config/novara/settings.json`. Application **Mises à jour** : boutons « Rechercher / Installer / Annuler la dernière mise à jour de Novara ».
4. L'installation passe par `pkexec novara-admin-helper ota-apply` (authentification administrateur) qui vérifie **avant toute écriture** : signature Ed25519 du manifeste (clé publique `/usr/share/novara/update-pubkey.pem`, jamais remplaçable par OTA), SHA-256 de l'archive et de chaque fichier, build strictement plus récent, `min_base_build`, chemins limités aux composants Novara (liste blanche, pas de `..`, pas de lien symbolique, pas de setuid). Les fichiers remplacés sont sauvegardés dans `/var/lib/novara/ota/` ; `ota-rollback` les restaure.
5. Canaux : `beta` (toutes les publications) et `stable` (publications non marquées pré-version).

## Ce que l'OTA ne change pas (nécessite l'ISO)
Paquets Debian, noyau, Calamares, thème Plasma `org.novara.desktop` généré au build, `/etc/skel`, `/etc/sddm.conf.d`. Si une version l'exige, le manifeste porte `min_base_build` et l'application demande de réinstaller.

## Mise en place indispensable (une seule fois)
La clé privée de signature n'est **pas** dans le dépôt. Ajouter le secret GitHub **`NOVARA_UPDATE_SIGNING_KEY`** (contenu PEM de la clé privée Ed25519 dont la partie publique est `overlay/usr/share/novara/update-pubkey.pem`). Sans ce secret, la CI **ne publie aucune mise à jour OTA** (jamais de mise à jour non signée) et l'ISO continue d'être publiée normalement.

## Limites
Non testé : application réelle d'une mise à jour publiée sur une installation, redémarrage de plasmashell après mise à jour, canaux « security ». Les fichiers Python déjà chargés ne changent qu'après réouverture des applications.
