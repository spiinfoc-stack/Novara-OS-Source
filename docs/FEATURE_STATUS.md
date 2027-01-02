# État des fonctionnalités

Légende : ✅ vérifié par un test exécuté (CI GitHub Actions) · 🟡 écrit, non vérifié en conditions réelles · ❌ non implémenté

Les builds et tests tournent à chaque push sur GitHub Actions (`.github/workflows/build-iso.yml`).
Les journaux et captures du dernier run sont publiés sur la branche `ci-logs` ; l'ISO est téléversée comme artefact du run.

## Résultats réels (dernier run complet)

| Fonctionnalité | État | Preuve |
|---|---|---|
| Téléchargement + signature GPG + SHA-256 de la base Kubuntu 24.04.5 | ✅ | `10-fetch-base.log` |
| Extraction, personnalisation en chroot, installation des paquets | ✅ | `chroot-setup.log` |
| Reconstruction de l'ISO hybride (BIOS + UEFI) de 5,3 Go | ✅ | contrôles de `60-verify.sh` (10/10) |
| SHA-256 généré | ✅ | `Novara-OS-Belgrade-amd64.iso.sha256` (change à chaque build : l'ISO n'est pas bit-à-bit reproductible) |
| Démarrage UEFI dans QEMU (GRUB, noyau, écran d'accueil) | ✅ | `docs/test-results/qemu-uefi-welcome-screen.png` |
| Bouton « Try » -> session Plasma live | ✅ | `docs/test-results/qemu-live-desktop.png` |
| Thème Novara dans la session live : fond bordeaux/violet, schéma de couleurs, icônes N, lanceur « Installer Novara OS » | ✅ | capture du bureau |
| Barre du haut + dock appliqués par `novara-first-login` | ✅ | capture du bureau (dock pleine largeur, pas flottant) |
| Logique des applications (sysinfo, updater, store, controls) | ✅ | 22 tests unitaires |
| Les 5 fenêtres Qt s'ouvrent (hors écran) | ✅ | `tests/ui-smoke.py` |
| Contrôles statiques, shellcheck (erreurs) | ✅ | CI |
| **Installation complète en VM (M2)** : l'installateur Novara démarre seul en plein écran, parcours Bienvenue→Résumé piloté par clics, effacement du disque virtuel, création du compte, copie du système (≈ 10 min), redémarrage | ✅ | `docs/test-results/install-report.md`, `install-10-page-resume.png` |
| Premier démarrage du disque installé SANS l'ISO : écran de connexion Novara (SDDM), connexion avec le compte créé, bureau Novara (barre haute, dock, application Bienvenue) | ✅ | `firstboot-01-01-ecran-de-connexion.png`, `firstboot-03-03-bureau-stabilise.png` |
| Contrôles du disque installé (monté en lecture seule sur l'hôte) : partitions EFI+ext4, os-release Belgrade, mot de passe haché, pas de mot de passe root, groupe sudo, UFW actif, SDDM Novara, GRUB « Novara OS », chargeur EFI, installateur retiré, première session exécutée | ✅ | `install-report.md` (26/26) |
| Splash Plymouth Novara à l'arrêt du système live | ✅ | `docs/test-results/install-17-apres-termine.png` |

## Non vérifié ou limité

| Fonctionnalité | État | Détail |
|---|---|---|
| Écran d'accueil du live (« Try/Install Kubuntu ») | ❌ | Reste aux couleurs de Kubuntu (composant de la base) |
| Splash Plymouth Novara au démarrage **live** | ❌ | Un initrd régénéré empêchait le démarrage : l'initrd d'origine est conservé. Le thème est installé pour le système **installé** (non testé) |
| Installation sur disque avec Calamares | 🟡 | Branding écrit ; installation non testée. À faire en VM (`tests/vm/install-test.md`) |
| Premier démarrage après installation | 🟡 | Non testé |
| Thème SDDM Novara | 🟡 | Non vu : la session live démarre sans écran de connexion |
| Démarrage BIOS (legacy) | 🟡 | Entrée El Torito présente, démarrage non testé |
| Novara Welcome / Control Center / Updater / Store / System Info dans une vraie session | 🟡 | Interfaces testées hors écran ; actions système (Wi-Fi, volume, apt) non testées en session |
| Identifiants `kcm_*` du Centre de contrôle | 🟡 | À valider en session |
| Dock flottant / auto-hide | 🟡 | Le dock est appliqué mais pas flottant dans Plasma 5.27 |
| Pare-feu UFW actif au premier démarrage | 🟡 | Configuré, non vérifié |
| Mesure de la RAM au repos | ❌ | Non mesurée |
| Icônes d'applications personnalisées (hors logo) | ❌ | |
| Traductions anglaises | ❌ | Interfaces en français uniquement |

## Bugs connus

- L'application d'accueil KDE s'ouvre en plus de « Bienvenue dans Novara ».
- Le dock est pleine largeur (l'option `floating` n'existe pas dans l'API de script de Plasma 5.27).

## Dernier ISO construit en CI

- Taille : 5 283 561 472 octets (5,3 Go)
- SHA-256 : `79565046e8ef51d4b6088b2f78e91c9c1ac72dd1639f60356a0c6c9748b6bc96` (run GitHub Actions 50676707580, commit 4962c39)
- Téléchargement : onglet Actions du dépôt, artefact `Novara-OS-Belgrade-amd64` (conservé 14 jours)


## Limites constatées pendant M2 (honnêteté)

- Le partitionnement automatique utilise **99 %** de l'espace pour la racine : avec 100 %, `sfdisk --append` (kpmcore/Calamares 3.3.5) refuse la partition sur un disque virtio. ~1 % du disque reste non alloué.
- Chiffrement LUKS automatique désactivé (non testé). Partitionnement manuel, BIOS (non UEFI), installation hors ligne : non testés.
- L'icône du bureau live s'appelle encore « Installer Novara OS 24.04 LTS » (reste de Kubuntu), la page « Customize » de la barre latérale n'est pas traduite, les boutons Debug/À propos sont visibles.
- Test de mot de passe : seul un compte jetable `testnovara` existe dans le test, jamais dans le produit.

## M3 : installateur sobre, applications, thèmes, notifications (CI du 22/12/2026, commit c91cfae)

Vérifié en CI (QEMU/UEFI, voir `docs/test-results/`) :
- Nouvel installateur (barre latérale QML à progression, diaporama encadré) : affiché et navigable ; installation complète + redémarrage + première connexion OK ; 25/25 contrôles disque.
- Test fonctionnel dans la VM installée : 76 contrôles réussis / 2 échecs (`systemd-running` : état « starting » car mesuré pendant le démarrage ; `http-ubuntu-archive` : échec de la requête Python, corrigé par un nouveau contrôle avec journal d'erreur). 13 applications ouvertes, 4 niveaux de notification, 9 thèmes appliqués, polkit/helper, FR, audio (périphérique + pipewire).
- Scénarios installateur (`docs/test-results/installer-scenarios.md`) : sans disque → installation **bloquée** (contrôle conservé, c'est le message « pas de partition / espace insuffisant » vu en capture : la VM du test de démarrage n'a volontairement aucun disque) ; disque vierge 24 Gio détecté (vda) ; **hors ligne** → navigation jusqu'à Partitions possible (Internet n'est qu'un avertissement) ; NAT OK ; éditeur manuel affiché (capture, installation manuelle complète non testée).
- Mesures VM (pas des machines réelles) : `vm-measures.json`. La comparaison Équilibré/Performances de ce run était faussée (applications ouvertes) ; corrigée dans le script, à re-mesurer.

Corrections en cours de validation : texte des prérequis illisible (sombre sur sombre), fond blanc autour du diaporama, GRUB masqué (démarrage direct, Échap affiche le menu).

## Phase 3 (non validé)
Voir docs/PHASE3.md : chaque ligne passera à « vérifié » uniquement avec un test CI réel.

## Cahier des charges du 25/12/2026 — état réel (honnête)

Légende identique. « Unitaire » = test exécuté localement (105 tests) ; « CI » = en attente du run `e350f46`+ suivants.

| Fonctionnalité | État | Preuve / limite |
|---|---|---|
| Canaux BETA / STABLE / SECURITY (publication et client) | 🟡 | Unitaire (règles, filtrage des publications, refus à l'installation) ; test VM de bout en bout en CI |
| Rotation et révocation de clés, anti-rejeu, expiration, édition ciblée | 🟡 | Unitaire (10 tests) ; **pas de rotation réellement exercée sur un parc** |
| Noyau du Publisher (13 étapes, tout ou rien, clé chiffrée, historique) | 🟡 | Unitaire (18 tests) + bloc VM `server-*` en CI |
| Interface Novara Update Publisher | 🟡 | Test de clics réels (CI) + capture VM ; en attente du run |
| Envoi réel vers GitHub depuis le Server | 🟡 | Test CI avec le jeton du dépôt (publication de test supprimée) ; en attente du run ; jamais fait depuis la machine Server réelle |
| Clé de signature non exportable / jeton matériel | ❌ | Non garanti sans matériel ; chiffrement par phrase secrète seulement |
| Édition Server installable (`server/install-server-edition.sh`) | 🟡 | Bloc VM en CI ; jamais essayée sur machine réelle |
| Chiffrement par destinataire (vraie confidentialité) | ❌ | Non implémenté ; la clé AES commune n'est pas un secret (`docs/SECURITY.md`) |
| Contrôle automatique des références Kubuntu/KDE/Ubuntu visibles | 🟡 | `tools/check_branding.py` + test unitaire (sources) + contrôles VM GRUB/issue/Plymouth/menu |
| Sélecteur de canal, notes de version, historique dans Novara Update | 🟡 | Écrit ; non ouvert localement ; ui-smoke CI |

## Notifications (26/12/2026) — état honnête
Implémenté : trait de fermeture discret ; 20 s à l'écran puis historique ; `urgent` 60 s, `critical` jusqu'à action ; historique persistant (`~/.local/share/novara/notifications.jsonl`), sans doublon (compteur ×N) ; fermer à l'écran ne supprime rien ; suppression unitaire et « Tout effacer » avec confirmation (Quick Settings et fenêtre Notifications) ; pastille blanche à chiffre noir sur le bouton du Centre de contrôle (fichier d'état dans `$XDG_RUNTIME_DIR/novara-notif` surveillé par le shell, relevé de secours toutes les 3 s) ; les notifications attendent tant que le menu Démarrer ou les Quick Settings sont ouverts ; clic sur une notification = ouvre l'application d'origine (liste blanche Novara) ; un son par niveau (réglage « Jouer un son »).
Testé en CI (VM installée) : niveaux, maintien pendant menu/Quick Settings (avec captures), disparition à 20 s avec conservation, doublons, compteur, fermeture par clic réel sur le trait, durée choisie, animations/suppression/confirmation (Qt hors écran), persistance au redémarrage du service ET après un vrai redémarrage de la VM (pastille « 3 » et historique visibles).
Non vérifié : le son n'est pas audible dans la VM (on vérifie fichiers, lecteur, commande par niveau) ; le clic sur une notification d'une application tierce (ex. Discord) n'est pas testé ; l'API « notifications des applications avec consentement » reste à faire.

## Barre des tâches à quatre capsules, Centre de contrôle, notifications (lot 27/12)

| Élément | État | Vérification |
|---|---|---|
| Quatre capsules flottantes (Novara / Applications / Système / Informations) | Écrit, **non vérifié tant que la CI n'a pas produit de captures** | Contrôles guest `taskbar-four-capsules`, applets présentes ; captures à relire |
| Flottement | Émulé par des marges transparentes dans le thème Plasma (Plasma 5.27 n'a pas de panneau flottant natif) | Capture |
| Flou réel | Dépend du matériel ; non visible en VM | Non testable en VM |
| Réglages (disposition, position, emplacements, libellé, date, hauteur) | Écrits ; validés par tests unitaires | Tests unitaires ; interaction réelle à vérifier en CI |
| Centre de contrôle refait | Écrit ; comportements de notifications conservés | Test offscreen `notif-ui-behaviour` + captures |
| Notification épurée (app · heure, trait de temps restant) | Écrit | Captures |
| Anti-spam (plus de 5 notifications/10 s par application → historique seul, un résumé ; critique jamais limité ; désactivable dans Novara Security et Notifications) | Unitaire validé ; test guest ajouté | Tests unitaires + `notif-antispam-*` |
| Tout testé sur matériel réel | **Non** | — |

## Trois dispositions de barre au choix (28/12)

| Élément | État | Vérification |
|---|---|---|
| Quatre capsules flottantes (défaut), une barre flottante, barre compacte flottante alignée à droite (style ChromeOS) | Implémentées | Mesure automatique sur fond uni (capsules, écarts, marges, coins, traits) en CI |
| Section « Barre des tâches » des Réglages : cartes d'aperçu, sélection, application immédiate | Implémentée | Test hors écran (`taskbar-panel-ui`) + capture de la fenêtre réelle ; changement réel via le même code (`switch-*`) |
| Réglages propres à chaque disposition (taille, arrangement, emplacements, libellé, date) | Implémentés, conservés au changement | Tests unitaires |
| Applications épinglées conservées (y compris épinglées par clic droit) | Implémentées | Test guest `switch-*-pinned-kept` |
| Teste sur matériel réel / petits écrans | **Non** | — |

## 28/12 — Fiabilité du changement de disposition de la barre
- `taskbar.apply()` vérifie le résultat (shell qui répond + nombre de panneaux attendu, stable) avant de le déclarer réussi.
- Échec : restauration automatique de la dernière disposition fonctionnelle (`taskbar-lastgood.json`), à défaut barre droite ; épinglages conservés ; la sélection des Réglages suit la disposition réellement affichée.
- Plantage en cours de changement : marqueur `taskbar-pending.json` ; `novara-shell-guard` (démarrage de session) relance plasmashell s'il a disparu et termine la restauration.
- Journal : `~/.cache/novara-shell.log` (changements, échecs, restaurations), `~/.cache/novara-plasmashell.log` (sortie d'un shell relancé).
- Tests VM : 12 changements successifs, échec simulé, shell tué puis relancé (garde et apply). Non testé : matériel réel.

### Récupération de plasmashell (29–31/12)
- Constat VM : après `kill -9`, ni le gestionnaire de session ni systemd ne relancent plasmashell dans cette installation.
- `novara-shell-guard` (autostart) reste actif toute la session : plasmashell absent plus de 6 s → relance contrôlée (verrou unique, 5 relances max / 10 min) → si le shell ne répond pas, récupération complète (dernière configuration vérifiée `~/.config/novara/lastgood/`, à défaut configuration des panneaux écartée en `.broken`) → retour à la dernière disposition vérifiée si la disposition affichée diffère. Épinglages et réglages jamais supprimés.
- L'état du shell se lit sans appel de méthode D-Bus (un appel peut provoquer l'activation automatique de plasmashell par le bus).
- Preuves attendues : tests VM `taskbar-kill9-*`, `taskbar-guard-concurrent-one-shell`, `taskbar-corrupted-config-recovered` (non réalisés tant que le run n'est pas vert).

## Troisième disposition « Right-aligned bar » et capsules toujours flottantes (02/01/2027)
- « Straight bar » (pleine largeur, collée au bord) est remplacée par « Right-aligned bar » : une barre flottante compacte alignée à droite (logo + recherche, applications épinglées, système, date/heure), même thème, mêmes réglages, même récupération (un seul panneau). État : code écrit, tests unitaires OK, validation VM en cours.
- Cause des capsules « collées » : Plasma 5.27 retire le flottement d'un panneau dès qu'une fenêtre visible chevauche sa zone (`screenCovered` dans `views/Panel.qml`). Correctif appliqué à la construction (`build/lib/patch-panel-floating.py`, détournement dpkg). Limite : en transparence « Adaptative », la barre ne devient plus opaque sous une fenêtre.
