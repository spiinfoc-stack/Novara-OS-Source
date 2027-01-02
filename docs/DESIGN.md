# Novara OS — système de design (Belgrade)

Référence commune de la barre (4 capsules), du Centre de contrôle (Quick Settings), des notifications et du menu Démarrer.

## Principes
- **Mat, pas brillant** : verre translucide sombre (opacité 0,74), bord blanc à 14 %, aucun dégradé criard.
- **Épuré** : une information = une ligne ; pas de bordure sur les éléments au repos ; l'accent de couleur n'apparaît que pour l'état actif.
- **Cohérent** : mêmes rayons, mêmes espacements, mêmes icônes partout.
- **Adaptatif** : la couleur de fond des capsules suit la teinte du fond d'écran (Paramètres > Apparence).

## Grille et rayons
- Unité : 8 px. Espacements : 4 / 8 / 12 / 16 / 24.
- Capsule de barre : hauteur 48 px (réglable 40–64), coins de 20 px (quasi pilule), espace flottant de 10 px ajouté par Plasma (10 px sous la capsule, 20 px entre deux capsules). Dispositions de secours : une seule barre flottante, ou barre compacte flottante alignée à droite (style ChromeOS, plus jamais pleine largeur).
- Cartes et fenêtres flottantes : rayon 20 px ; tuiles et boutons : 14 px ; pastilles : cercle.

## Couleurs (issues du thème actif)
- Fond de verre : `Window.BackgroundNormal` du schéma de couleurs, opacité 0,74.
- Texte : `#f6e9f0` ; texte secondaire : 60 % d'opacité.
- Accent : celui du thème (bordeaux `#c01445` par défaut) ; états : succès `#2e9e5b`, avertissement `#f57c00`, urgence `#d32f2f`, critique `#b71c1c`, info `#7a8aa0`.
- Pastille de notifications : disque blanc, chiffre noir, uniquement s'il y a au moins une notification.

## Typographie
Inter (repli : police système). Corps 13 px, titres de carte 14 px semi-gras, petites légendes 11 px. Pas de majuscules forcées.

## Mouvement
Entrée : fondu 200 ms + glissement 36 px (courbe OutCubic). Sortie : fondu 160 ms. Appui : échelle 0,92 en 120 ms. Tout est coupé si « Animations » est désactivé (profil Performances/Économie).

## Barre : quatre capsules indépendantes
1. **Novara** : logo (ouvre le menu Démarrer) et recherche.
2. **Applications** : épinglées + ouvertes, indicateur d'activité sous l'icône, glisser pour réordonner.
3. **Système** : réseau/Wi‑Fi, Bluetooth, volume, batterie, bouton Quick Settings.
4. **Informations** : disposition du clavier, notifications (pastille du nombre), date `jj/mm/aaaa` et heure en gras.
Disposition « répartie » (Novara à gauche, Applications au centre, Système + Informations à droite) ou « groupée » (les quatre au centre). Mode compact automatique sous 1100 px de large (recherche réduite à l'icône).

## Centre de contrôle (Quick Settings)
Une colonne de 384 px : en-tête (date, bouton Réglages, verrouiller, éteindre) → grille de 4 tuiles rondes (Wi‑Fi, Bluetooth, Ne pas déranger, Éclairage nocturne) → curseurs Son et Luminosité → profil de performance → carte Notifications (liste, ×, Tout effacer avec confirmation). Aucune bordure au repos ; l'état actif colore la tuile.

## Notifications
Carte de 360 px : pastille d'application et d'urgence à gauche, application + heure en légende, titre, texte (3 lignes max), trait de fermeture discret en haut à droite. Pas de bordure colorée épaisse ; le niveau se lit par la pastille et un fin liseré. Anti-spam : au-delà de 5 notifications d'une même application en 10 s, les suivantes vont directement dans l'historique et un résumé unique est affiché ; désactivable dans Novara Security.


## Capsules flottantes : méthode retenue (27/12)
Plasma 5.27 gère nativement les panneaux flottants : clé `floating=1` dans `plasmashellrc`, `[PlasmaViews][Panel <id>]`, écrite par `novara.taskbar.enable_floating()` après la création des quatre panneaux. Le thème `novara` fournit les éléments `floating-*` (capsule sans marge, coins de 24 px) et `floating-hint-*-margin` (10 px : espace entre la capsule et l'écran, ajouté par Plasma). La hauteur du panneau est celle de la capsule ; Plasma ajoute l'espace flottant autour.
Les traits de bord (arcs, filets blancs) sont supprimés du thème : ils créaient des traits parasites aux jointures dans le rendu réel de Plasma (mesure : 270 pixels anormaux contre 38).
Limites connues de Plasma 5.27 : pas d'ombre portée pour un panneau flottant ; le panneau se « dé-flotte » quand une fenêtre est maximisée.
Contrôle automatique : `tests/vm/guest/novara-vmtest.sh` (`capsule_check`) affiche un fond uni, mesure les quatre capsules (écarts, marges gauche/droite/bas, coins) et compare à des seuils.
