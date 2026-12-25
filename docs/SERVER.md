# Novara OS Server — édition de publication

**Statut : écrite, testée unitairement (105 tests) ; test de bout en bout dans la VM d'installation ajouté à la CI (en attente de résultat). Jamais essayée sur une vraie machine.**

Édition **confidentielle**, réservée à l'ordinateur officiel qui signe et publie les mises à jour. Elle n'est **pas** distribuée comme ISO : c'est un Novara OS Desktop normal sur lequel on ajoute le dossier `server/` du dépôt.

## Installation
1. Installer Novara OS Desktop sur la machine officielle (ISO publique, compte administrateur).
2. Cloner le dépôt, puis : `sudo server/install-server-edition.sh <compte-administrateur>` (le compte doit être dans le groupe `sudo`).
3. Se connecter à GitHub : `gh auth login` (compte propriétaire du dépôt).
4. Créer la clé : `novara-publisher-cli keygen` (phrase secrète de 12 caractères minimum). Sauvegarder : `novara-publisher-cli backup /media/…`.
5. Pour que les ordinateurs Desktop acceptent cette clé : `novara-publisher-cli pubkey` et remplacer `overlay/usr/share/novara/update-pubkey.pem` pour la prochaine ISO ; migration des systèmes existants : `docs/UPDATE.md`.
6. **Récupération** : `novara-publisher-cli restore <dossier-de-sauvegarde>` sur une machine neuve (vérifie les sommes, exige une clé chiffrée, n'écrase jamais) ; la phrase secrète reste indispensable. Si la sauvegarde ET la phrase sont perdues : rotation par une clé de secours, sinon réinstallation.

Ce que fait le script : copie `usr/` et `etc/` du dossier `server/`, crée `/var/lib/novara-server` (0700) et écrit `/etc/novara/edition` = `server`. Il ne crée aucune clé et ne contient aucun secret.

## Contenu de l'édition
`novara-publisher` (interface), `novara-publisher-cli` (ligne de commande, utilisée aussi par les tests), `novara.publisher_ui`, entrée de menu. Le noyau `novara.publisher_core` est du code sans secret, présent partout, mais le CLI et l'interface **refusent de démarrer** si l'édition n'est pas `server`, et le pipeline refuse de publier.

## Mesures de protection
Authentification administrateur (groupe sudo), clé chiffrée par phrase secrète, journalisation (`/var/lib/novara-server/history.jsonl`, échecs compris), vérification avant publication, essai à blanc, interdiction de rétrogradation, saisie du numéro de version pour confirmer. Limites : `docs/SECURITY.md`.
