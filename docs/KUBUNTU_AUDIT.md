# Audit des références Kubuntu (22/12/2026)

Source : sortie du test fonctionnel dans la VM installée (`guest-serial.log`, ligne « INFO traces Kubuntu restantes »), commit f356cd9.

## Visible par l'utilisateur
| Zone | État vérifié |
|---|---|
| Entrées de menu (Name/Comment/GenericName) | Aucune mention (contrôle `no-kubuntu-in-visible-menus` : réussi) |
| `/etc/os-release` NAME / PRETTY_NAME | Novara OS Belgrade (contrôle réussi) |
| Installateur (toutes pages, barre latérale, diaporama, titre) | Aucune mention sur les captures CI |
| Écran de connexion, bureau installé | Marque Novara sur les captures |
| Session live (« Essayer ») | Non audité visuellement : à vérifier (fond d'écran/thème live) |

## Traces techniques restantes — décision
| Fichier | Nature | Décision |
|---|---|---|
| `/etc/dbus-1/system.d/org.kubuntu.qaptworker3.conf` | Politique D-Bus du service d'installation de paquets | **Conserver** (nom d'interface technique ; le renommer casserait le service) |
| `/etc/X11/Xsession.d/70xdg-kubuntu-dir`, `/etc/xdg/plasma-workspace/env/env.sh`, `/etc/sddm.conf.d/default.conf` | Variables/chemins de session | **Conserver** (non visibles) |
| `/usr/share/plasma/layout-templates/org.kubuntu.desktop.defaultPanel/` | Identifiant de modèle de panneau | **Conserver** (identifiant) |
| `/etc/xdg/kickoffrc`, `/etc/xdg/kcm-about-distrorc`, `/etc/kde4rc` | Réglages KDE (pied de page du lanceur, page « À propos de ce système ») | **À examiner** : peut afficher un nom/logo de distribution ; vérifier par capture avant de modifier |
| `/etc/apparmor.d/abstractions/*` | Profils AppArmor | **Conserver** (sécurité) |
| `/etc/init.d/sddm`, `/etc/grub.d/*`, `/etc/apt/sources.list.d/ubuntu.sources` | Commentaires/chemins Ubuntu | **Conserver** (licences, dépôts officiels) |

Règle : on ne renomme jamais un identifiant technique (D-Bus, AppArmor, layout, dépôts) ; on ne supprime pas les mentions de licence. Seules les chaînes affichées sont candidates.

## Prochaine étape
Capturer « Informations sur le système » (kcm-about-distro) et le pied de page du lanceur dans la VM installée ; si Kubuntu y apparaît, surcharger `kcm-about-distrorc` / `kickoffrc` dans l'overlay.

# Partitionnement manuel : sécurité pour un débutant

Constats sur les captures CI :
- La page Partitions propose « Effacer le disque » (choix par défaut) avec sélecteur de périphérique ; en manuel, l'éditeur affiche périphérique, taille et type de table.
- Avant toute écriture, la page **Résumé** liste les opérations (ex. création d'une table de partitions sur le disque choisi) : c'est le dernier point de contrôle avant « Installer ».
- L'installateur n'écrit rien sur disque avant le bouton « Installer ».

Limites à corriger/documenter (non encore faites) :
1. Le périphérique n'est identifié que par son nom (`/dev/vda`) et sa taille : ajouter dans le guide d'installation de comparer taille et modèle.
2. Ajouter un texte d'aide FR/EN en page Partitions : « Effacer le disque supprime TOUT le contenu du disque choisi ».
3. Le disque contenant l'ISO (clé USB) peut apparaître dans la liste : à tester avec un second disque USB virtuel.
