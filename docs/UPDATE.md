# Novara Update (OTA) — mises à jour sans réinstallation

**Statut** : application, retour arrière, refus d'un lot falsifié, conservation des données et chiffrement AES-256-GCM **vérifiés dans une VM installée** (run CI du 24/12/2026, clés jetables). Canaux, rotation/révocation de clés, anti-rejeu et éditions : testés unitairement, test VM en attente. **Aucune mise à jour réelle n'a encore été publiée** : les secrets GitHub `NOVARA_UPDATE_SIGNING_KEY` et `NOVARA_UPDATE_ENC_KEY` doivent d'abord être ajoutés.

## Fonctionnement
1. Chaque push sur `main` dont **tous** les tests CI réussissent publie l'ISO (pré-version `belgrade-1.0-beta-<sha7>`) **et** trois fichiers : `novara-update-b<N>.tar.gz`, `.manifest.json`, `.manifest.json.sig`.
2. `N` (numéro de build) = nombre de commits ayant modifié `build/`, `overlay/`, `installer/`, `po/`. Il est écrit dans `/usr/share/novara/build-info.json` à la fabrication de l'ISO (date et commit inclus).
3. Au login (après ~90 s) `novara-update-check` fait **une requête GET** vers l'API GitHub Releases et notifie si un build plus récent existe. Rien n'est envoyé. Désactivable : `auto_check_novara_updates` dans `~/.config/novara/settings.json`. Application **Mises à jour** : boutons « Rechercher / Installer / Annuler la dernière mise à jour de Novara ».
4. L'installation passe par `pkexec novara-admin-helper ota-apply` (authentification administrateur) qui vérifie **avant toute écriture** : signature Ed25519 du manifeste (clé publique `/usr/share/novara/update-pubkey.pem`, jamais remplaçable par OTA), SHA-256 de l'archive et de chaque fichier, build strictement plus récent, `min_base_build`, chemins limités aux composants Novara (liste blanche, pas de `..`, pas de lien symbolique, pas de setuid). Les fichiers remplacés sont sauvegardés dans `/var/lib/novara/ota/` ; `ota-rollback` les restaure.
5. Canaux : `beta` (toutes les publications), `stable` (publications validées, correctifs de sécurité inclus) et `security` (étiquette `novara-security-…`, correctifs de sécurité seuls). Choix dans Novara Update ; le canal du manifeste est signé et revérifié à l'installation.
6. Les notes de version et l'historique des mises à jour appliquées sont consultables dans Novara Update.
7. Cryptographie, rotation/révocation, limites : **`docs/SECURITY.md`**. Publication officielle : `docs/PUBLISHER.md` et `docs/SERVER.md`.

## Ce que l'OTA ne change pas (nécessite l'ISO)
Paquets Debian, noyau, Calamares, thème Plasma `org.novara.desktop` généré au build, `/etc/skel`, `/etc/sddm.conf.d`. Si une version l'exige, le manifeste porte `min_base_build` et l'application demande de réinstaller.

## Mise en place indispensable (une seule fois)
La clé privée de signature n'est **pas** dans le dépôt. Ajouter les secrets GitHub **`NOVARA_UPDATE_SIGNING_KEY`** et **`NOVARA_UPDATE_ENC_KEY`** (64 caractères hexa, chiffrement AES-256-GCM ; **pas un secret contre un détenteur d'ISO**, voir `docs/SECURITY.md`). Signature :  (contenu PEM de la clé privée Ed25519 dont la partie publique est `overlay/usr/share/novara/update-pubkey.pem`). Sans ce secret, la CI **ne publie aucune mise à jour OTA** (jamais de mise à jour non signée) et l'ISO continue d'être publiée normalement.

## Limites
Non testé : application réelle d'une mise à jour publiée sur une installation, redémarrage de plasmashell après mise à jour, canaux « security ». Les fichiers Python déjà chargés ne changent qu'après réouverture des applications.
