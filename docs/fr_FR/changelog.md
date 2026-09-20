# Changelog

## 1.1

- Allumer la console par le réseau, relevé adaptatif au repos, dossier des jeux réglable.
- Page Santé : démon, adresse de rappel, état de chaque console et de son relais.
- Tuile de dashboard : jaquette du jeu, courbes de température et de charge,
  panneau d'arcade aux couleurs réelles des touches, mesures en pied.
- Matériel de la borne : carte, LEDs, manettes, machine, niveau de patron.
- Pilotage des LEDs d'une carte All-in-One.
- Défis RetroAchievements.
- Détection des consoles par balayage et nom NetBIOS, cinq fois plus rapide.
- Corrections venues d'une borne réelle : lecture des couleurs (la carte
  annonce RGB et câble GRB), ordre des boutons, chemins relatifs des
  gamelists, rafraîchissement de la tuile.

## 1.0

Première version.

- Détection des consoles sur le réseau, en mDNS, avec balayage d'une plage en secours.
- Relevé périodique par SSH : état du frontend, jeu et système en cours, émulateur, jaquette, température, charge, mémoire, espace disque, volume, version.
- Événements du frontend en temps réel, par un relais posé sur la console.
- Actions : éteindre, redémarrer, quitter le jeu, relancer le frontend, Kodi, volume, écran, lancer un jeu, commande SSH.
- Commandes réparties en groupes, cochables par console.
- Tuile de dashboard : jeu en cours, jaquette, volume, mesures et boutons.
- Matériel de la borne : carte, LEDs, manettes, machine, niveau de patron.
- Pilotage des LEDs d'une carte All-in-One : allumage, luminosité, couleur, clignotement, couleurs d'une console.
- Défis RetroAchievements : points, classement, défis du jour, dernier défi, progression du jeu.
- Couleurs des touches sur la tuile : une pastille par bouton, joueur par joueur.
- Suivi d'adresse : une console qui change d'adresse est retrouvée par son nom.
