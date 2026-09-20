# Plugin Recalbox

Pilotez et surveillez vos consoles [Recalbox](https://www.recalbox.com/) depuis
Jeedom, sans passer par Internet : tout se joue en SSH sur le réseau local.

![Tuile Recalbox](../images/tuile.png)

*La tuile d'une borne d'arcade sur le dashboard : le jeu sélectionné et sa
boîte, le volume, la musique des menus, le challenge Recalbox en cours et son
podium, les défis, la carte détectée, les touches à leurs couleurs réelles, et
les mesures en pied.*

- **Ce qui se passe sur la console** : le système et le jeu en cours, sa
  boîte, son genre, son éditeur, l'émulateur, la musique des menus, l'état du
  frontend, la veille — et le jeu auquel on joue vraiment, distinct de celui
  que le frontend fait défiler.
- **L'état de la machine** : température, charge CPU, mémoire, espace libre,
  temps de fonctionnement, version de Recalbox, adresse IP, et ce que le
  Raspberry Pi dit de son alimentation.
- **Le matériel de la borne** : la carte reconnue, les manettes et leur
  niveau de batterie, les LEDs des boutons à leurs couleurs réelles.
- **Les compétitions** : les challenges Recalbox avec le podium, et les défis
  RetroAchievements.
- **Ce que Jeedom peut lui demander** : éteindre, allumer par le réseau,
  redémarrer, quitter le jeu, redémarrer le frontend, lancer Kodi, régler le
  volume, piloter les LEDs, lancer un jeu — ou un jeu au hasard.
- **En temps réel** : Jeedom écoute le bus d'EmulationStation et sait dès
  qu'un jeu démarre ou s'arrête, sans attendre le relevé suivant.

# Prérequis

- Une Recalbox 9.x. Les versions 8.x fonctionnent également ; les différences
  portent sur des commandes système dont le plugin a des replis.
- **Le SSH activé sur la console** : menu `RÉGLAGES RÉSEAU` d'EmulationStation.
- Le mot de passe du compte `root` de la console : `recalboxroot` par défaut,
  ou celui affiché dans ce même menu si vous l'avez changé.

Les dépendances (Python et paramiko) sont installées par Jeedom depuis la page
du plugin.

# Configuration du plugin

Deux réglages, déjà devinés par Jeedom. Vous n'y touchez que si votre
installation est particulière.

- **Port des ordres** : le port sur lequel le démon écoute Jeedom, sur
  `127.0.0.1` uniquement. À changer si ce port est déjà pris.
- **Adresse de Jeedom vue des consoles** : le relais posé sur chaque console
  appelle Jeedom par le réseau ; une adresse en `127.0.0.1` ne mène nulle part
  depuis une Recalbox. Renseignez-la si Jeedom tourne dans un conteneur ou
  derrière un port publié.

# Ajouter une console

Ouvrez la page du plugin. S'il n'y a encore aucune console, la **détection
automatique** part toute seule. Elle interroge d'abord le réseau en mDNS, puis
balaie les adresses du réseau local : une machine est retenue si elle ouvre le
SSH et que son gestionnaire web se présente comme une Recalbox. Comptez une
dizaine de secondes.

Cochez celles à ajouter, indiquez le mot de passe SSH, et validez.

Le balayage fait le gros du travail : une Recalbox, telle qu'elle sort, ne
publie rien en mDNS. Vous pouvez aussi lancer **Balayer la plage** sur une
autre plage que celle du serveur, ou créer une console à la main avec
**Ajouter**.

# Configuration d'une console

Quatre réglages suffisent :

| Réglage | Rôle |
| --- | --- |
| Adresse | IP ou nom réseau de la console |
| Mot de passe | Celui du compte `root`, stocké chiffré |
| Relevé toutes les | Intervalle entre deux relevés complets, 10 s par défaut |
| Événements en temps réel | Écoute le bus d'événements de la console |

**Tester la connexion** dit ce que le plugin trouve au bout : version de
Recalbox, et par quel chemin les événements arriveront — directement depuis le
bus de la console, ou par un relais posé là-bas, auquel cas il vérifie aussi
que mosquitto et de quoi rappeler Jeedom sont présents. Il dit enfin si
l'outil d'arrêt propre est disponible.

Les **réglages avancés** contiennent ce qu'on ne touche presque jamais : port
SSH, utilisateur, clé privée, et les groupes de commandes. Trois s'y ajoutent
au besoin :

- **Relevé au repos** : quand aucun jeu ne tourne, la console n'a rien
  d'urgent à dire. Un relevé toutes les 30 s au repos et toutes les 10 s en
  jeu la sollicite moins sans rien perdre de vue.
- **Réveil par le réseau** : l'adresse matérielle de la console. Renseignée,
  elle fait apparaître la commande **Allumer**, qui envoie un paquet magique
  sur le réseau — une console éteinte n'a plus d'adresse IP, c'est sa carte
  réseau qui répond. Un Raspberry Pi ne sait pas se réveiller ainsi ; une
  machine x86 le sait souvent, si son BIOS l'autorise.
- **Dossier des jeux** : pour une borne qui range ses ROMs ailleurs, sur un
  disque externe ou un partage.

## Les groupes de commandes

Un équipement peut créer une trentaine de commandes. Les groupes décident de
ce qui s'affiche :

| Groupe | Contenu | Par défaut |
| --- | --- | --- |
| Jeu en cours | Jeu, système, émulateur, jaquette, quitter, lancer un jeu | coché |
| Mesures système | Température, CPU, mémoire, disque, version, adresse | coché |
| Contrôle | Éteindre, redémarrer, relancer le frontend, volume | coché |
| Matériel de la borne | Carte, LEDs, manettes, machine, niveau de patron | coché |
| LEDs de la borne | Allumer, éteindre, couleur, clignotement | décoché |
| Défis RetroAchievements | Points, classement, derniers défis | décoché |
| Challenges Recalbox | Le challenge en cours, le temps restant, notre rang, le podium | décoché |
| Kodi | Lancer Kodi | décoché |
| Écran piloté | Luminosité, allumer et éteindre l'écran | décoché |
| Commande SSH | Exécute sur la console le texte qu'on lui passe | décoché |

Décocher un groupe **masque** ses commandes sans les supprimer : leur
historique et les scénarios qui s'en servent restent intacts, et les recocher
les fait réapparaître telles quelles.

# Les commandes

## Informations

| Commande | Ce qu'elle dit |
| --- | --- |
| En ligne | La console répond en SSH |
| État | Menus, En jeu, Démonstration, Veille, Kodi, Frontend arrêté, Hors ligne |
| Jeu en cours | Binaire, pratique pour un scénario |
| Jeu, Système, Émulateur, Core, Chemin du jeu | Ce qui est lancé ou sélectionné |
| Jaquette | La boîte du jeu, affichée sur le dashboard |
| Développeur, Éditeur, Genre, Région, Nombre de joueurs, Favori | Ce que le frontend dit du jeu |
| Jeu de la partie | Le jeu auquel on joue **vraiment**, figé sur la dernière partie. « Jeu » suit la sélection, qui défile toute seule dans les menus |
| Description du jeu | Le synopsis, lu dans le gamelist au début de la partie ; il s'affiche au survol de la boîte sur la tuile |
| Clip du jeu | Le chemin de la vidéo d'aperçu sur la console ; le plugin ne la rapatrie pas |
| Dernière capture d'écran | Le chemin de la dernière capture, dans `/recalbox/share/screenshots` |
| Dernier événement | Le dernier événement du frontend (`rungame`, `endgame`, `sleep`…) |
| Durée de la partie | Mesurée entre le début et la fin, historisée : Jeedom en fait des statistiques |
| Frontend actif | EmulationStation tourne |
| Température, Charge CPU, Mémoire utilisée | L'état de la machine |
| Espace libre, Disque utilisé | Sur le partage `/recalbox/share` |
| Temps de fonctionnement, Version Recalbox, Nom réseau, Adresse IP | |
| Volume, Musique du menu, Volume de la musique | Tels que Recalbox les a enregistrés |
| Musique en cours | Le morceau joué dans les menus, titre et artiste |
| Carte | La carte de la borne, reconnue à ce qu'elle expose : All-in-One, RGB Dual, JAMMA, JVS |
| LEDs pilotables, Manettes branchées, Détail des manettes, Machine | Ce que la borne a sous le capot |
| Alimentation | Ce que le Raspberry Pi dit de son courant : la panne la plus courante d'une borne |
| Challenge en cours, Jeu du challenge | Ce que Recalbox propose en ce moment |
| Temps restant du challenge | « 6 heures », « 3 jours », « terminé » |
| Rang au challenge, Score au challenge, GGs du challenge | Où nous en sommes, historisés |
| Joueurs classés, Résumé du challenge, Tête du classement | Cent joueurs au classement, les cinq premiers |
| Batterie des manettes, Détail des batteries | Le niveau des manettes sans fil ; le plus bas, et le détail. Vide s'il n'y en a pas |
| Réseau, Branche de mise à jour | Ethernet gigabit, Wi-Fi et son SSID ; stable, beta ou alpha |
| Systèmes installés, Jeux dans la ludothèque | Comptés une fois par heure |
| Patron | La saveur de la clé de soutien, sans la clé elle-même |
| Luminosité | Groupe « écran piloté » |

## Actions

| Commande | Ce qu'elle fait |
| --- | --- |
| Rafraîchir | Force un relevé immédiat |
| Éteindre / Redémarrer | Arrête l'émulateur en cours, puis coupe ou redémarre |
| Allumer | Réveille la console par le réseau, si son adresse matérielle est renseignée |
| Quitter le jeu | Ferme l'émulateur et revient aux menus |
| Redémarrer le frontend | Relance EmulationStation |
| Lancer Kodi | Si Kodi est installé sur la console |
| Régler le volume | Curseur 0–100, appliqué tout de suite et conservé |
| Lancer un jeu | Titre = le système, message = le chemin du jeu |
| Lancer un jeu au hasard | Message vide : sur toute la ludothèque. Message = un système : dedans |
| Commande SSH | Une commande shell de votre choix, dans le message |
| Allumer / Éteindre l'écran, Régler la luminosité | Groupe « écran piloté » |
| Allumer / Éteindre les LEDs, Régler leur luminosité | Groupe « LEDs de la borne » |
| Couleur des LEDs | Une couleur unie, en `#FF0000` ou en `255 0 0`, dans le message |
| Couleurs d'une console | Le nom d'un système dans le message : les boutons reprennent ses couleurs |
| Faire clignoter les LEDs | Trois clignotements, puis les LEDs reprennent leur état |

# Lancer un jeu depuis un scénario

La commande **Lancer un jeu** est de type *message* : le **titre** porte le
système (`snes`, `megadrive`…), le **message** porte le chemin du jeu.
L'onglet **Jeux** de la console liste ce qu'elle contient et copie le chemin
d'un clic.

Le plugin appelle le lanceur de Recalbox directement, comme le fait
EmulationStation. Le frontend n'en est pas averti : il reprendra la main quand
l'émulateur se fermera. Si un jeu tourne déjà, il est arrêté d'abord.

**Lancer un jeu au hasard** ne demande rien : la borne choisit. Un message
vide tire un système parmi ceux qui ont une ludothèque, puis un jeu dedans ;
un message qui porte un nom de système (`snes`, `fbneo`…) tire dans celui-là.

# Les challenges Recalbox

Recalbox organise des challenges : un jeu, des règles, une date de fin, et
un classement mondial. La borne en garde trois fichiers dans
`/recalbox/share/system/challenges` :

| Fichier | Ce qu'il contient |
| --- | --- |
| `current.json` | le challenge en cours : nom, jeu, système, fin, et le classement des cent premiers |
| `standing.json` | notre place : `rank`, `ggs` |
| `moves.json` | les mouvements de chacun au classement |

Le plugin les lit **toutes les cinq minutes** — un challenge ne bouge pas
plus vite. `current.json` pèse une quarantaine de kilo-octets, presque
entièrement le code des règles : seul ce qui s'affiche est rapatrié.

La tuile montre le challenge en cours, le temps qu'il reste et les trois
premiers du classement ; le résumé dit où vous en êtes, ou « Pas encore
joué ».

Ne pas confondre avec les **défis RetroAchievements**, qui sont un autre
groupe : ceux-là se lisent sur le site de RetroAchievements avec une clé
d'API, et suivent un compte, pas une borne.

# Les LEDs de la borne

Une carte **All-in-One** éclaire chaque bouton d'une LED RGB. Le plugin les
reconnaît — il en compte 36 sur une borne à deux joueurs — et sait les
piloter : allumage, extinction, luminosité, couleur unie, clignotement, ou
les couleurs qu'une console donnerait à ses boutons.

La tuile du dashboard montre l'état réel de chaque touche, disposée comme sur
le panneau : le stick, les six boutons en deux rangées décalées, et les touches
de service au-dessus, pour chaque joueur. Recalbox les teint
aux couleurs de la console émulée — on voit donc la borne changer de robe en
passant d'un système à l'autre.

Deux choses à savoir. Recalbox reprend la main sur les LEDs à chaque
changement de jeu ou de système : une couleur posée depuis Jeedom tient
jusque-là. Et les deux LEDs de service de la carte — l'état et le test — ne
sont pas touchées ; seuls les boutons des joueurs et les hotkeys le sont.

Un scénario peut donc faire clignoter la borne quand la machine à laver a
fini, ou la teindre en rouge quand une caméra détecte quelqu'un.

# Les défis

Recalbox sait jouer avec [RetroAchievements](https://retroachievements.org/) :
la console garde le pseudo du joueur, et les succès vivent sur le site.

Pour que le plugin les lise, collez dans sa configuration la **clé d'API** de
votre compte — elle se trouve dans les paramètres du compte, sur le site. Elle
est rangée chiffrée, et ne quitte jamais votre Jeedom autrement que pour
interroger RetroAchievements.

Le plugin remonte alors les points, le classement, les défis obtenus
aujourd'hui, le dernier en date, la progression du jeu en cours et ce que le
site dit du joueur. Tout cela se relit au quart d'heure, et à la demande avec
**Relire les défis**.

Sans clé, le groupe reste sans effet : le pseudo et l'état du compte, eux, se
lisent quand même sur la console.

# Les événements en temps réel

Sans eux, un jeu lancé n'apparaît dans Jeedom qu'au relevé suivant. Avec eux,
c'est immédiat.

EmulationStation publie chacun de ses événements — `rungame`, `endgame`,
`sleep`, `shutdown`… — sur un bus MQTT. Le plugin s'y prend de deux façons,
et choisit tout seul.

## Jeedom s'abonne directement

Sur les Recalbox récentes, ce bus accepte les connexions venues du réseau.
Jeedom s'y abonne alors lui-même : **rien n'est déposé sur la console**, rien
à relancer, rien à entretenir. Le journal du démon le dit :

```
Borne arcade : bus de la console à l'écoute
```

Le même bus publie aussi la température et la charge de la machine, chaque
seconde. Le plugin en retient une toutes les quinze secondes — deux fois plus
souvent que ses propres relevés, et sans ouvrir de session SSH.

## À défaut, un relais sur la console

Si le bus ne répond qu'en local — [ce que documente le wiki de
Recalbox](https://wiki.recalbox.com/en/advanced-usage/scripts-on-emulationstation-events)
— le plugin dépose sur la console un script d'une cinquantaine de lignes,
`/recalbox/share/userscripts/jeedom-recalbox(permanent).sh`, qui écoute le bus
sur place et appelle Jeedom à chaque événement. Le `(permanent)` de son nom
demande au frontend de le relancer à chaque démarrage.

Ce script porte un **jeton propre à cette console**, pas la clé d'API du
plugin : le dossier `/recalbox/share` est partagé en Samba sans mot de passe,
et ce qui s'y trouve est lisible de tout le réseau. Le jeton n'autorise qu'une
chose, annoncer les événements de cette console.

Le plugin retire ce script de lui-même dès qu'il peut se passer de lui. Le
bouton **Réinstaller** le réécrit et le relance sans attendre. Décochez
**Événements en temps réel** si vous préférez que Jeedom s'en tienne à ses
relevés : le script est alors retiré, lui aussi.

# Sécurité

- Le mot de passe SSH est **chiffré** dans la base de Jeedom.
- L'**empreinte SSH** de chaque console est retenue à la première connexion.
  Si elle change, le plugin s'arrête et le dit : soit la console a été
  réinstallée — le bouton **Oublier l'empreinte** repart d'une page blanche —,
  soit quelqu'un répond à sa place.
- La commande **Commande SSH** exécute sur la console le texte qu'on lui
  passe. Elle n'est créée que si vous cochez son groupe.

# La page Santé

`Analyse → Santé` donne l'état du plugin en une page : dépendances, démon,
adresse de Jeedom vue des consoles, puis une ligne par console — en ligne ou
non, version de Recalbox, carte détectée, heure du dernier relevé — et une
ligne pour son relais d'événements. Chaque manquement est accompagné de ce
qu'il faut faire.

# Exemples de scénarios

**Éteindre la borne oubliée.** Déclencheur : l'heure, à minuit. Condition :
`Jeu en cours == 0`. Action : `Éteindre`. La borne ne passe pas la nuit
allumée dans les menus.

**Tamiser la pièce quand un jeu démarre.** Déclencheur : la commande
`Jeu en cours` passe à 1. Actions : baisser l'éclairage, allumer le bandeau
LED derrière l'écran. Le retour aux menus fait l'inverse.

**Prévenir sur la borne.** Action : `Faire clignoter les LEDs`, depuis
n'importe quel scénario — la machine à laver qui finit, quelqu'un à la porte.
Les touches reprennent ensuite leurs couleurs.

**Surveiller la chauffe.** Déclencheur : `Température > 80`. Action : une
notification. La courbe de la tuile montre déjà la tendance ; le scénario
prévient quand vous ne regardez pas.

**Lancer le jeu du soir.** Action : `Lancer un jeu`, titre `snes`, message le
chemin de la ROM — l'onglet Jeux le copie d'un clic.

**La surprise du samedi.** Déclencheur : une heure. Actions : `Allumer` la
borne, attendre qu'elle réponde, puis `Lancer un jeu au hasard` avec un
message vide. Personne ne sait ce qui va s'afficher.

**Prévenir d'une manette à plat.** Déclencheur : `Batterie des manettes < 15`.
Action : une notification avec `Détail des batteries`, qui dit laquelle.

**Surveiller l'alimentation.** Déclencheur : `Alimentation` contient
`Alerte`. Une borne qui redémarre sans raison est presque toujours une borne
mal alimentée : le Raspberry Pi le sait, et le dit avant la panne.

**Suivre un challenge.** Déclencheur : `Rang au challenge` change. Action :
une notification avec `Résumé du challenge`. La commande est historisée : on
voit sa progression sur la durée du challenge.

**Annoncer la partie.** Déclencheur : `Jeu de la partie` change. Action :
une notification avec `Description du jeu`. Contrairement à `Jeu`, cette
commande ne bouge pas quand quelqu'un fait défiler les menus : elle ne
change qu'au lancement d'une vraie partie, et une démonstration n'en est pas
une.

**Tenir le compte des parties.** La commande `Durée de la partie` est
historisée : les statistiques de Jeedom disent combien de temps la borne a
servi cette semaine, et sur quels jeux.

# Ce qui est vérifié, et ce qui ne l'est pas

Le plugin est développé contre une borne d'arcade réelle : Recalbox 11 sur
Raspberry Pi 5, carte All-in-One deux joueurs, 164 systèmes, 83 706 jeux.
Le partage est net : **les lectures ont été vues fonctionner sur cette
borne, les actions presque pas.** Les premières s'observent sans rien
déranger ; les secondes coupent un jeu, éteignent une borne ou changent les
couleurs d'un panneau, et n'ont pas été lancées sur une machine en service.

## Vu fonctionner sur la borne

Détection des consoles, relevés et reconnexion, jeu et jaquette de boîte,
genre, éditeur, description, jeu de la partie, température et charge,
alimentation du Pi, réseau, manettes branchées, comptage de la ludothèque,
couleurs réelles des touches, musique des menus, challenges Recalbox, défis
RetroAchievements, événements pris directement sur le bus, retrait du relais
devenu inutile, tuile du dashboard, page Santé, et la mise à jour du plugin
depuis GitHub.

## Pas encore essayé sur une borne

Toutes les actions qui agissent : lancer un jeu ou un jeu au hasard, quitter
le jeu, relancer le frontend, éteindre, redémarrer, réveiller par le réseau,
régler le volume, piloter les LEDs. Certaines sont éprouvées de bout en bout
contre une fausse console dans Docker — lancement de jeu, volume, commande
SSH, relais d'événements —, ce qui vérifie le code mais pas le
comportement d'une vraie borne.

S'y ajoutent trois cas qui demandent un matériel que la borne d'essai n'a
pas : **le niveau de batterie des manettes** (borne entièrement filaire),
**Kodi** (désactivé) et **le pilotage de l'écran** (pas de rétroéclairage).

La liste complète, et une séance d'essai de dix minutes pour lever ces
points, sont dans [le document d'essais](../essais.md).

## Pas encore fait

Le netplay (les clés de configuration disent que la fonction est active, pas
qu'une partie tourne — il faudrait croiser le processus de RetroArch avec
ses connexions), la liste des manettes Bluetooth appairées, la dernière
capture d'écran affichée comme image, le clip vidéo dans la tuile, et
l'écriture de réglages dans `recalbox.conf`. Le détail et les raisons sont
dans [le carnet d'évolutions](../evolutions.md).

# Foire aux questions

## La console reste hors ligne

Vérifiez que le SSH est activé dans EmulationStation, puis utilisez *Tester la
connexion*. Le journal `recalbox_daemon` donne le détail des tentatives.

## Les jeux n'apparaissent pas en temps réel

Le test de connexion dit si `mosquitto_sub` et `curl` ou `wget` sont présents
sur la console. Sans eux, le relais ne peut pas fonctionner.

## Une action ne fait rien

Les outils système de Recalbox changent d'une version à l'autre. La commande
*Commande SSH* permet de faire exécuter l'équivalent exact sur votre version.

## La console change d'adresse toute seule

En DHCP, un bail qui expire suffit. Le plugin la reconnaît à son nom, corrige
l'équipement et vous le signale. Déclarer la console par son nom
(`recalbox`) plutôt que par son adresse évite la question.
