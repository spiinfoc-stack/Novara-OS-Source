# Récupération

- **Le système ne démarre plus** : démarrer sur la clé Novara (mode live), ouvrir un terminal, monter la racine installée, `chroot`, puis `update-grub` et `grub-install`.
- **Une mise à jour casse un paquet** : `sudo apt-get install -f` puis `sudo dpkg --configure -a`.
- **Retour au thème par défaut** : supprimer `~/.config/novara/first-login-done` et rouvrir la session pour réappliquer la disposition Novara ; ou `plasma-apply-colorscheme BreezeDark`.
- **Dock invisible** : `rm ~/.config/novara/dock.conf ~/.config/novara/first-login-done` puis se reconnecter.
- **Écran de connexion cassé** : à la console (Ctrl+Alt+F3), `sudo rm /etc/sddm.conf.d/10-novara.conf` puis `sudo systemctl restart sddm`.
- **Pare-feu bloquant** : `sudo ufw status verbose`, `sudo ufw disable` en dernier recours seulement.
