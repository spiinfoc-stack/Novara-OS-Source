# Phase 3 — Identité visuelle, démarrage, optimisation (état honnête)

Statut : **code écrit, non validé**. Rien ci-dessous n'est déclaré fonctionnel tant que la CI (installation réelle automatique + manuelle, tests invité, captures) ne l'a pas prouvé. Les résultats seront ajoutés ici avec la publication de la bêta.

| Chantier | Implémentation | Preuve attendue (CI) |
|---|---|---|
| Thème Plasma `org.novara.desktop` (dérivé de Breeze) : splash noir + N + indicateur, plus de « Plasma made by KDE », horloge de verrouillage agrandie | `build/lib/chroot-setup.sh` | checks `laf-*`, capture `lockscreen` |
| Écran de connexion SDDM style Windows 11 (horloge géante, mot de passe après interaction) | `overlay/usr/share/sddm/themes/novara/Main.qml` | capture de l'écran de connexion, login réel de l'installation |
| Seuls les vrais comptes à la connexion | `zz-novara.conf` : UID 1000–59999, shells nologin masqués | `sddm-real-users-only` |
| Photo de profil et nom affiché | `accounts_core`, helper `user-photo`/`user-realname`, UI Gestion des utilisateurs | `photo-*`, `display-name-*` |
| Barre des tâches Windows 11 | `novara-layout.js`, plasmoïde `org.novara.searchbar`, onglet Barre des tâches | `taskbar-*`, capture `taskbar` |
| Teinte adaptative au fond d'écran (thème Liquid Glass) | `tint.py` (schéma de couleurs « Novara-Adaptive ») | unitaire |
| Trois profils + détection matérielle | `themes.profile_commands`, `hwdetect.py` | `profile-*`, `hwdetect-run` |
| Novara Debug | `DebugWindow`, `debug_core`, `novara-debug-verify` | `debug-*`, `app-debug` |
| Discover masqué (menus + notifieur) | `chroot-setup.sh` | `discover-hidden` |

## Code d'accès de Novara Debug — choix de sécurité
Le code fourni par l'équipe n'est **ni écrit dans le dépôt, ni stocké sous forme de hash** : une empreinte de 6 chiffres dans une ISO publique se casse en quelques secondes. Aucun code n'est livré ; au premier lancement, Novara Debug demande d'en définir un (authentification administrateur via polkit), stocké salé (scrypt) dans `/etc/novara/debug-pin` (0600, root). Vérification par `pkexec /usr/libexec/novara-debug-verify`, blocage après 5 échecs (30 s doublées, max 1 h). Le code est un garde-fou d'usage ; la vraie protection reste polkit + droits Linux. Les actions sensibles exigent une authentification administrateur distincte ; le mode par défaut est en lecture seule ; les actions sont journalisées (`~/.local/share/novara/debug-actions.log`).

## Limites connues (non testées / non démontrées)
- Verrouillage : le patch de l'horloge (`scale: 1.6`) dépend de la structure QML de Breeze 5.27 ; vérifier la capture.
- Opacité du panneau : propriété de script Plasma non garantie (enveloppée dans try/catch).
- Aucun gain de performance entre profils démontré à ce jour ; seules les mesures réelles du test invité seront publiées.
- Plymouth, GRUB, écrans d'arrêt/redémarrage : captures à ajouter. Matériel réel, BIOS, Wi-Fi : non testés.

## Ajouts du 23/12/2026
- Diaporama d'installation : mention « Basé sur Ubuntu, KDE Plasma et Calamares » retirée (le crédit GPL reste dans « À propos » de Calamares) ; contrôle statique `test-repo.sh` + guest.
- Installation plein écran : Calamares d'Ubuntu reconstruit avec un patch (`installer/calamares-patch/apply.sh`) qui masque la barre latérale et la navigation pendant l'étape d'installation ; le diaporama remplit l'écran ; reste la barre de progression avec pourcentage (étiquette et bouton de journal masqués). **Vérification : captures `install-13..15` de la CI.**
- Clavier visuel : bouton retiré de l'écran de verrouillage et remplacé par un bouton Accessibilité (clavier visuel disponible, **désactivé par défaut**). Écran de connexion SDDM : pas de clavier visuel (non prévu dans ce thème).
- Novara Update : voir docs/UPDATE.md.
