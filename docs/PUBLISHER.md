# Novara Update Publisher

**Statut : noyau et pipeline testés unitairement (20 tests). Interface PyQt5 : test automatique par de vrais clics (`tests/publisher-gui-test.py`, fenêtre réelle hors écran) et capture dans la VM installée, en CI. Envoi réel vers GitHub : test CI avec le jeton du dépôt (publication de test signée par une clé jetable, relue puis supprimée). Résultats : voir le rapport de test ; rien n'est présumé acquis avant le run.**

Disponible uniquement sur l'édition Server (`docs/SERVER.md`).

## Écrans
- **Vue d'ensemble** : build Novara courant, dernière version publiée, nombre de publications (et d'échecs), état et identifiant de la clé, connexion GitHub ; créer/sauvegarder la clé.
- **Nouvelle mise à jour** : dossier des fichiers, version (`1.1.0`), build, canal (BETA / STABLE PUBLIC / SECURITY avec gravité), titre, description, nouveautés, corrections, problèmes connus, instructions, chiffrement optionnel ; boutons « Vérifier seulement » et « Publier la mise à jour » ; progression par étape.
- **Historique** : publications et échecs.

## Pipeline (13 étapes, tout ou rien)
1 fichiers (chemins autorisés, pas de lien symbolique, **refus si une clé privée est détectée**) · 2 compatibilité (version valide, build supérieur au dernier publié, gravité obligatoire pour security, éditions) · 3 tests (commande fournie) · 4 archive · 5 manifeste · 6 SHA-256 · 7 chiffrement (option) · 8 signature Ed25519 · 9 vérification finale : signature **et application à blanc avec le code des clients**, puis retour arrière, dans un dossier temporaire · 10 confirmation (saisie du numéro de version) · 11 envoi : brouillon GitHub, contrôle des fichiers, puis publication ; en cas d'échec le brouillon est supprimé · 12 notes de version · 13 historique.
Une étape qui échoue arrête tout : rien n'est publié, l'échec est journalisé.

## Canaux et étiquettes
BETA → `belgrade-beta-b<build>` (pré-version) ; STABLE → `belgrade-b<build>` ; SECURITY → `novara-security-b<build>` avec la gravité dans les notes et le manifeste. Les clients choisissent leur canal dans Novara Update (règles dans `docs/SECURITY.md`).

## Exemple (ligne de commande)
```
novara-publisher-cli publish spec.json --dry-run          # vérifie tout sans rien envoyer
novara-publisher-cli publish spec.json                    # demande la phrase secrète, puis la confirmation
```
`spec.json` : `{"source_dir":"/chemin","version":"1.1.0","build":1100,"channel":"beta","title":"Novara OS Belgrade 1.1 Beta","description":"…"}`.
