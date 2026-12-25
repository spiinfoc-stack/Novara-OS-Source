# Novara Update (OTA) — mises à jour sans réinstallation

**Statut** : application, retour arrière, refus d'un lot falsifié, conservation des données et chiffrement AES-256-GCM **vérifiés dans une VM installée** (run CI du 24/12/2026, clés jetables). Canaux, rotation/révocation de clés, anti-rejeu et éditions : testés unitairement, test VM en attente. **Aucune mise à jour réelle n'a encore été publiée** : elle ne pourra l'être qu'après création de la clé sur le Server (voir ci-dessous).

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

## Qui signe, et où (décision du 25/12/2026)
**La CI ne signe plus rien et ne publie plus d'OTA.** Elle construit, teste et publie l'ISO ; elle ne possède aucune clé de signature (le secret `NOVARA_UPDATE_SIGNING_KEY` n'est plus utilisé et doit être supprimé des secrets GitHub s'il y a été ajouté). Les mises à jour sont signées **localement** sur l'ordinateur Novara OS Server avec Novara Update Publisher, puis seuls les fichiers et signatures sont envoyés à GitHub (`docs/SERVER.md`, `docs/PUBLISHER.md`).

**Clé de confiance des ISO.** Les ISO contiennent la clé publique `overlay/usr/share/novara/update-pubkey.pem`. Aujourd'hui c'est une clé générée dans l'environnement de développement de Claude puis envoyée par la conversation : **elle doit être considérée comme non fiable**. Procédure :
1. Sur le Server : `novara-publisher-cli keygen`, puis `novara-publisher-cli pubkey > update-pubkey.pem` ; remplacer le fichier du dépôt par celui-ci → toutes les **nouvelles** ISO font confiance à la clé du Server.
2. Ordinateurs déjà installés avec une ancienne ISO : ils ne font confiance qu'à l'ancienne clé publique intégrée à cette ISO.
   - **Migration possible techniquement (testée en unitaire : `test_full_migration_old_key_to_server_key`)** : un lot signé par l'ancienne clé dont le manifeste contient `new_trusted_keys` (clé du Server) et `revoke_keys` (ancienne clé). Après application : la clé du Server est acceptée, l'ancienne est refusée, et la révocation survit à un retour arrière.
   - **Limite honnête** : cette migration exige de signer avec l'ANCIENNE clé privée. Celle-ci n'a été créée que pour la CI (secret GitHub) et n'a jamais été conservée par vous ; la CI ne signe plus. Elle est donc considérée comme non fiable et la migration n'est pas proposée. **Pour tout système installé avec une ISO antérieure à la clé du Server : réinstaller depuis la nouvelle ISO** (qui n'embarque que la clé publique du Server). Les ISO publiées jusqu'ici sont des versions de test.
   - Une ISO réinstallée avec uniquement la clé du Server refuse tout lot signé par l'ancienne clé (testé).
3. Le secret `NOVARA_UPDATE_ENC_KEY` reste facultatif : la clé AES commune n'est pas un secret (`docs/SECURITY.md`).

## Limites
Non testé : application réelle d'une mise à jour publiée sur une installation, redémarrage de plasmashell après mise à jour, canaux « security ». Les fichiers Python déjà chargés ne changent qu'après réouverture des applications.
