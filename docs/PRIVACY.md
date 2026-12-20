# Vie privée

- Novara OS n'inclut **aucune télémétrie** ni aucun service de collecte de données ajouté.
- Les applications Novara ne contactent aucun serveur Novara. Les seuls accès réseau sont ceux d'apt (archives Ubuntu) et de Flatpak (Flathub) à votre demande.
- Les mises à jour de sécurité automatiques utilisent les dépôts officiels Ubuntu.
- Le pare-feu UFW bloque les connexions entrantes par défaut.
- Aucun mot de passe n'est stocké dans le système ; le compte est créé à l'installation.
- Les composants hérités de Kubuntu/Ubuntu (par exemple les rapports d'erreurs Ubuntu) doivent être audités sur le système installé : `systemctl list-unit-files --state=enabled`.
