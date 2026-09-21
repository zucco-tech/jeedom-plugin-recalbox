# Éprouver le plugin sur une borne réelle

Ce document sert à une chose : distinguer ce qu'on a **vu fonctionner** sur
une vraie borne de ce qui n'a été éprouvé que contre une imitation. Il vaut
pour la borne d'essai de septembre 2026 — Recalbox 11 sur Raspberry Pi 5,
carte All-in-One deux joueurs, 164 systèmes, 83 706 jeux.

Le constat tient en une phrase : **les lectures sont éprouvées, les actions
ne le sont presque pas.** Les premières s'observent sans rien déranger ; les
secondes coupent un jeu, éteignent une borne ou changent les couleurs d'un
panneau, et n'ont pas été lancées sur une borne en service.

---

## Ce qui a été vu fonctionner, sur la borne

| Ce qui a été observé | Comment |
| --- | --- |
| Détection de la console, relevés, reconnexion | la borne est suivie depuis le début |
| Jeu, système, émulateur, **jaquette de boîte**, genre, éditeur, développeur, région, joueurs | vus changer au fil des menus |
| Description du jeu, jeu de la partie | fiche lue dans un gamelist de 10 Mo en 0,6 s |
| Température, charge, mémoire, disque, temps de fonctionnement | relevés et courbes de la tuile |
| **Alimentation** (`Correcte`) | lue à chaque relevé |
| Réseau, branche de mise à jour, systèmes et jeux installés | `Ethernet gigabit`, `Alpha`, 164 et 83 706 |
| Manettes branchées et leurs noms | `AllInOneP1, AllInOneP2` |
| **Couleurs des touches** d'une carte All-in-One | corrigées jusqu'à correspondre au panneau réel |
| **Musique des menus** | titres successifs, via la liste de lecture et les étiquettes |
| **Challenges Recalbox** | le challenge en cours, son podium, le temps restant |
| Défis RetroAchievements | compte, points, dernier succès |
| **Événements en temps réel** | pris directement sur le bus, sans rien poser sur la borne |
| Retrait du relais devenu inutile | le fichier et son processus ont disparu de la borne |
| Tuile du dashboard, page Santé | rendues avec les valeurs réelles |
| Mise à jour du plugin depuis GitHub | branche téléchargée, plugin réinstallé, démon relancé |

## Ce qui n'a pas été essayé sur la borne

| | Pourquoi | Où c'est éprouvé |
| --- | --- | --- |
| Lancer un jeu, jeu au hasard | couperait une partie en cours | fausse console Docker |
| Quitter le jeu, relancer le frontend | idem | — |
| Éteindre, redémarrer | coupe la borne | — |
| Réveil par le réseau | **impossible sur cette borne** : un Raspberry Pi coupe sa carte réseau une fois éteint | — |
| Régler le volume | change un réglage de la borne | fausse console Docker |
| Piloter les LEDs (allumer, éteindre, couleur, clignoter) | écrase la palette posée par le panneau de la borne | un essai ancien, avant les corrections de couleurs |
| Kodi | `kodi.enabled=0` sur cette borne | — |
| Écran (allumer, éteindre, luminosité) | pas de rétroéclairage piloté sur cette borne | — |
| Commande SSH libre | — | fausse console Docker |
| Durée d'une partie | mesurée sur un événement annoncé au démon, pas sur une vraie partie | contrôles unitaires |
| Niveau de batterie des manettes | borne entièrement filaire | relevés fabriqués |

---

## Une séance d'essai, dix minutes

À faire devant la borne, du plus anodin au plus dérangeant. Après chaque
étape, la tuile doit suivre en moins de deux secondes — c'est le bus qui
parle, pas le relevé.

### Avant de commencer

Rien à préparer. Le réveil par le réseau ne fait pas partie de cette séance :
la borne d'essai est un Raspberry Pi, qui coupe sa carte réseau une fois
éteint — aucun paquet magique ne le rallumera, quel que soit le plugin. Il
faudra l'éprouver sur une machine x86 dont le BIOS le permet.

### 1. Le volume — sans risque

Régler le volume à 50, puis le remettre où il était. La valeur doit changer
sur la tuile, et le son sur la borne.

### 2. Lancer un jeu

`Lancer un jeu au hasard` avec un message vide. La borne doit quitter les
menus et démarrer un jeu. À observer : `Jeu de la partie` se fige sur ce
jeu-là, `Description du jeu` se remplit, l'état passe à *En jeu*, et les
couleurs des touches changent — chaque jeu a les siennes.

### 3. Quitter le jeu

`Quitter le jeu`. Retour aux menus, et `Durée de la partie` reçoit sa
première vraie mesure.

### 4. Les LEDs — à faire en dernier des essais doux

Dans l'ordre : `Allumer les LEDs`, `Régler la luminosité`, `Couleur`,
`Clignoter`, puis **`Couleurs du système`** pour rendre au panneau sa
palette. C'est cette dernière commande qui remet les choses en place : sans
elle, les boutons gardent la couleur qu'on leur a donnée jusqu'au prochain
jeu.

### 5. Relancer le frontend

`Relancer le frontend`. EmulationStation redémarre ; le plugin doit repasser
par *Frontend arrêté* puis retrouver la borne, et les événements doivent
continuer d'arriver après le redémarrage — c'est là qu'on vérifie que
l'abonnement au bus se rétablit tout seul.

### 6. Éteindre

`Éteindre`. La console doit s'arrêter proprement, et la tuile passer *Hors
ligne* en moins d'un relevé. Rallumez-la ensuite à la main : le plugin doit
la retrouver tout seul, et les événements reprendre sans rien faire.

### Ce qui restera hors de portée

Kodi et le pilotage de l'écran demandent une borne configurée pour, le
niveau de batterie une manette sans fil, et le réveil par le réseau une
machine qui n'est pas un Raspberry Pi. Ces quatre-là resteront non vérifiés
tant qu'une borne ne les présentera pas.
