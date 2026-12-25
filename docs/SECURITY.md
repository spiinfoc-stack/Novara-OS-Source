# Sécurité de Novara OS — mises à jour, clés, limites

Ce document décrit ce qui est **garanti**, ce qui ne l'est **pas**, et ce qui est **testé**. Rien n'y est présenté comme acquis sans test.

## 1. Séparation Desktop / Server

| | Novara OS Desktop (ISO publiques) | Novara OS Server (une seule machine) |
|---|---|---|
| Clé privée de signature | **jamais** (vérifié : test unitaire sur les sources, contrôle par empreinte dans la VM installée, balayage des journaux et artefacts en CI) | oui, chiffrée sur disque, créée sur place |
| Clé publique de signature | oui (`/usr/share/novara/update-pubkey.pem`) | oui |
| Novara Update Publisher | **absent** (dossier `server/`, non copié dans l'ISO ; test unitaire) | présent |
| Réception et installation de mises à jour signées | oui | oui |

L'édition Server s'installe par-dessus un Desktop avec `server/install-server-edition.sh` (voir `docs/SERVER.md`). Le fichier `/etc/novara/edition` ne peut pas être modifié par une mise à jour OTA.

## 2. Ce que vérifie un client avant d'écrire un seul fichier
Dans cet ordre, via `ota_core.validate` puis `apply_bundle` (tout est refusé avant toute écriture) :
1. **Signature Ed25519** du manifeste par une clé de confiance non révoquée (clé de l'ISO ou clé de rotation acceptée).
2. `key_id` du manifeste = clé qui a réellement signé.
3. **Canal** : beta reçoit tout ; stable reçoit stable + security ; security ne reçoit que security.
4. **Édition** ciblée (`editions`).
5. Build non révoqué (`revoke_builds`) ; **expiration** (`expires_at`) ; **rejeu** (`issued_at` ne peut pas reculer par rapport à la dernière mise à jour acceptée ; une date dans le futur est refusée).
6. **Rétrogradation** : build strictement supérieur au build installé ; `min_base_build`.
7. SHA-256 de l'archive et de chaque fichier ; chemins limités à une liste blanche Novara, sans `..`, sans lien symbolique, sans setuid ; la clé publique, la clé de chiffrement, le PIN de Novara Debug et le fichier d'édition ne sont **jamais** remplaçables.
8. Archive chiffrée : déchiffrement authentifié (échec si un seul bit est modifié) ; un système qui possède une clé de chiffrement refuse une archive en clair (anti-rétrogradation du chiffrement).

Retour arrière : les fichiers remplacés sont sauvegardés ; les **révocations de clés et de builds sont définitives** (un retour arrière ne les annule pas).

## 3. Rotation et révocation de clés
- Une mise à jour signée par une clé de confiance peut apporter `new_trusted_keys` (identifiant = 16 premiers caractères hexa du SHA-256 du PEM, vérifié) : la nouvelle clé est ajoutée à l'état de confiance local (`/var/lib/novara/ota/trust.json`).
- Elle peut aussi révoquer des clés (`revoke_keys`) ou des builds (`revoke_builds`). Une clé révoquée ne valide plus rien, même pour un build plus récent.
- Procédure en cas de compromission de la clé officielle : signer **avec une autre clé de confiance déjà déployée** un lot qui révoque l'ancienne. **Limite honnête** : si la seule clé de confiance d'un parc est compromise, aucune révocation distante n'est possible ; il faut réinstaller depuis une nouvelle ISO contenant la nouvelle clé publique. C'est pourquoi il faut prévoir **une seconde clé de secours hors ligne** et la déclarer en rotation *avant* d'en avoir besoin.

## 4. Chiffrement AES-256-GCM : ce qu'il apporte et ce qu'il n'apporte pas
- Format : `NOVARAENC1` + nonce aléatoire de 12 octets + texte chiffré/étiquette ; données associées `novara-ota-payload`. Testé : 500 nonces tous différents, détection d'un bit modifié, refus avec une mauvaise clé.
- **Limite fondamentale** : la clé de chiffrement est la même sur tous les systèmes qui l'embarquent (elle est dans l'ISO). Ce n'est donc **pas un secret** : toute personne qui possède l'ISO peut déchiffrer les mises à jour. Le chiffrement masque seulement le contenu à quelqu'un qui lit le dépôt ou le téléchargement sans posséder d'ISO.
- **L'authenticité repose uniquement sur la signature Ed25519**, jamais sur le chiffrement.
- Une vraie confidentialité par destinataire exigerait une clé par appareil ou par groupe (chiffrement hybride avec la clé publique de chaque destinataire). Ce n'est **pas implémenté** ; il est documenté ici pour ne pas être confondu avec la garantie actuelle.
- Le chiffrement est une option par publication (case dans le Publisher). Sur un système dont l'ISO contient la clé, les lots en clair sont refusés : une publication du Server vers ces systèmes doit donc être chiffrée.

## 5. Protection de la clé de signature (Server)
- Clé Ed25519 au format PKCS#8 **chiffrée** (AES-256) par une phrase secrète de 12 caractères minimum ; fichier en `0600`, dossier en `0700`, propriété du compte administrateur.
- Aucune phrase secrète en argument de commande ni en variable d'environnement : saisie masquée ou entrée standard.
- Elle n'est jamais écrasée par une nouvelle génération.
- **Limite honnête** : « non exportable » n'est **pas** garanti. Sans jeton matériel (YubiKey/TPM), quelqu'un qui obtient le fichier ET la phrase secrète obtient la clé. Recommandation : clé de secours sur support hors ligne, et idéalement jeton matériel (non implémenté).
- Sauvegarde : `backup` copie la clé **toujours chiffrée** avec somme de contrôle. Récupération : restaurer les deux fichiers dans `/var/lib/novara-server/keys` (0700, 0600) ; sans la phrase secrète, la clé est perdue et il faut une rotation via la clé de secours.
- Une seule machine n'est pas suffisante pour la sécurité : conserver la sauvegarde chiffrée **et** la phrase secrète dans deux endroits différents.

## 6. Ce qui n'est pas couvert
Compromission de la machine Server pendant que la phrase secrète est saisie ; compromission du compte GitHub (un attaquant peut supprimer des publications mais **ne peut pas signer** un lot valide) ; mises à jour du système de base (paquets Ubuntu, avec leurs propres signatures APT, qui restent actives indépendamment de Novara Update).
