# Audit de l'édition Server existante (01/01/2027)

But : réutiliser ce qui fonctionne, ne rien casser côté Desktop, avant de construire l'ISO « Novara OS Belgrade — Serveur Confidentiel ».

## Ce qui existe déjà (réutilisé tel quel)
| Élément | Emplacement | État |
|---|---|---|
| Logique de publication (13 étapes, canaux BETA / STABLE PUBLIC / SECURITY, archive + manifeste, SHA-256, signature Ed25519, vérification avant publication, refus de rétrogradation, simulation `--dry-run`, historique) | `overlay/.../novara/publisher_core.py` | testé (tests unitaires + CI) |
| Interface graphique Publisher | `server/usr/lib/python3/dist-packages/novara/publisher_ui.py`, `server/usr/bin/novara-publisher` | clics réels testés hors écran en CI (dépôt simulé) ; envoi GitHub réel testé avec clé jetable |
| CLI | `server/usr/bin/novara-publisher-cli` | testée |
| Clé privée chiffrée (phrase secrète, 0600, sauvegarde chiffrée, restauration sans écrasement) | `publisher_core.KeyStore` | testée |
| Côté client : vérification de signature, rejet de paquet modifié, application, retour arrière | `ota_core.py`, `tests/vm/guest/server-client-check.py` | testé en VM (fixture OTA) |
| Bascule d'édition | `/etc/novara/edition` (`desktop`/`server`), `ota_core.edition()` | testée |
| Installation de l'édition sur un Desktop déjà installé | `server/install-server-edition.sh` | existe ; NON testée en VM |

## Ce qui n'existe pas (à construire)
1. Une chaîne de build « server » : aujourd'hui `build/*.sh` ne produit qu'une ISO Desktop (`config.env`, `40-customize.sh` copie seulement `overlay/`).
2. Identité visuelle Server (fond noir, bordeaux/rouge) : fonds d'écran, Plymouth, SDDM, GRUB, écran d'accueil.
3. Installateur Server (branding Calamares dédié, grand bloc rouge, textes).
4. Création du premier administrateur et de la clé de signature au premier démarrage (aujourd'hui : manuel via `keygen`).
5. Contrôle d'accès administrateur testé (groupe, `pkexec`, droits des fichiers) et tests VM propres au Server.
6. Tests VM « install Server indépendante » et « cycle publier -> mettre à jour sur une VM Desktop ».

## Marques visibles à traiter (déjà partiellement traitées pour Desktop)
`50-repack.sh` et `chroot-setup.sh` remplacent déjà « Kubuntu » par « Novara OS » dans GRUB, Calamares, lanceurs, Plymouth. À reproduire pour Server avec le texte « Serveur Confidentiel ». `ID_LIKE=ubuntu`, `UBUNTU_CODENAME` dans `/etc/os-release` et les mentions légales (`/usr/share/doc/novara-legal/NOTICE`, licences) restent : techniquement et juridiquement nécessaires.

## Plan d'architecture (sans duplication)
- Variable `NOVARA_EDITION=desktop|server` (défaut `desktop` : le build Desktop reste strictement identique).
- `config.env` : nom d'ISO selon l'édition (`Novara-OS-Belgrade-Serveur-Confidentiel-amd64.iso`), produit « Novara OS Belgrade — Serveur Confidentiel ».
- `40-customize.sh` : si `server`, après l'overlay, copier `server/usr` et `server/etc`, écrire `/etc/novara/edition=server`, brancher le thème Server.
- `30-render-branding.sh` : si `server`, SVG depuis `server/branding/` (fond noir, bordeaux/rouge, accueil « Novara OS Belgrade — Serveur Confidentiel »).
- Calamares : `installer/calamares-server/branding/novara-server/` (grand bloc rouge) ; les modules existants sont réutilisés.
- `50-repack.sh` : menu GRUB Server (texte dédié, pas d'entrée « live » inutile à confirmer), volume ISO Server.
- CI : nouveau job séparé `build-server-iso` (ne touche pas les jobs Desktop ; n'envoie aucune release ; artefact de test seulement).

## Règles de sécurité inchangées
- Aucune clé privée dans l'ISO, le dépôt ou la CI : la clé est générée sur la machine Server, chiffrée par phrase secrète.
- L'ISO Desktop ne contient que la clé publique (`update-pubkey.pem`, clé d'essai non fiable tant que l'utilisateur n'a pas fourni la sienne).
- Aucune publication tant que l'utilisateur ne l'a pas autorisée explicitement.
