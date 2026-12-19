# Plugin Recalbox

Pilotez et surveillez vos consoles [Recalbox](https://www.recalbox.com/) depuis
Jeedom, sans passer par Internet : tout se joue en SSH sur le réseau local.

![Tuile Recalbox pendant une partie](../images/tuile.png)
![Tuile Recalbox pendant qu’on parcourt les menus](../images/tuile-menus.png)

*La tuile d'une borne d'arcade sur le dashboard : le jeu sélectionné et sa
boîte, le volume, la musique des menus, le challenge Recalbox en cours et son
podium, les défis, la carte détectée, les touches à leurs couleurs réelles, et
les mesures en pied. Tout y est relevé sur une borne réelle, sauf les
pseudonymes du podium et le compte RetroAchievements, inventés.*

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

- **Jeedom 4.4** ou plus récent, en PHP 8.2 ou plus.
- **Le SSH activé sur la console** : menu `RÉGLAGES RÉSEAU` d'EmulationStation.
- Le mot de passe du compte `root` de la console : `recalboxroot` par défaut,
  ou celui affiché dans ce même menu si vous l'avez changé.
- **Recommandé** : que le bus d'événements de la console (port 1883) réponde
  depuis Jeedom. C'est le cas des Recalbox récentes ; sinon le plugin pose
  sur la console un petit relais, qu'il retire dès qu'il peut s'en passer.

Rien d'autre n'est nécessaire : ni partage Samba — le plugin lit les
jaquettes lui-même, par SSH —, ni API web de la console, ni accès à
Internet, sauf pour les défis RetroAchievements.

Les dépendances (Python 3 et paramiko 3.4 ou plus récent) sont installées par
Jeedom, dans un environnement propre au plugin, depuis sa page.

## Compatibilité

| | |
| --- | --- |
| Éprouvé | Recalbox **11.0**, sur **Raspberry Pi 5**, carte All-in-One |
| Devrait fonctionner, non vérifié | Recalbox 9.x et 10.x, autres machines |
| Non vérifié, avec des replis | Recalbox 8.x |

Tout ne dépend pas que de la version : les LEDs demandent une carte
All-in-One, les challenges une version qui les gère, l'alimentation est une
lecture propre au Raspberry Pi, et le réveil par le réseau une machine qui
le permet — ce que **n'est pas un Raspberry Pi**.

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
  réseau qui répond. Elle se lit sur la console même, en SSH :
  `cat /sys/class/net/eth0/address`.

  **Un Raspberry Pi ne sait pas se réveiller ainsi** : éteint, il coupe sa
  carte réseau. Sur un Pi, laissez ce champ vide — la commande n'y servirait
  à rien. Une machine x86 le sait souvent, si son BIOS l'autorise.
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

Toutes les commandes du plugin, par groupe. La dernière colonne dit ce qu'on
sait de chacune : **vue fonctionner sur une borne réelle**, seulement contre
une imitation, pas encore essayée, ou demandant un matériel que la borne
d'essai n'a pas. Le détail est dans [le document d'essais](../essais.md).

Décocher un groupe **masque** ses commandes sans les supprimer : leur
historique et les scénarios qui s'en servent restent intacts.

<!-- commandes:debut -->

### Toujours présentes

| Commande | Type | Ce qu’elle dit, ou fait | Éprouvée sur une borne |
| --- | --- | --- | --- |
| En ligne | info, binaire | La console répond en SSH | oui |
| État | info, texte | Menus, En jeu, Démonstration, Veille, Kodi, Frontend arrêté, Hors ligne | oui |
| Rafraîchir | action, bouton | Force un relevé immédiat | pas encore |

### Jeu en cours

| Commande | Type | Ce qu’elle dit, ou fait | Éprouvée sur une borne |
| --- | --- | --- | --- |
| Jeu en cours | info, binaire | Binaire : une partie tourne. La valeur stable pour un scénario | oui |
| Jeu | info, texte | Le jeu sélectionné — il suit les clips que le frontend fait défiler | oui |
| Système | info, texte | Le nom du système | oui |
| Identifiant système | info, texte | Son identifiant : `snes`, `fbneo`… | oui |
| Logo du système | info, texte | Le logo du système, affiché sur la tuile quand aucun jeu n’est sélectionné | oui |
| Émulateur | info, texte | L'émulateur | oui |
| Core | info, texte | Le core libretro | oui |
| Chemin du jeu | info, texte | Le chemin du jeu sur la console | oui |
| Jaquette | info, texte | La boîte du jeu, affichée sur la tuile | oui |
| Développeur du jeu | info, texte | Qui a développé le jeu | oui |
| Éditeur du jeu | info, texte | Qui l'a édité | oui |
| Genre du jeu | info, texte | Son genre, débarrassé des redites | oui |
| Région du jeu | info, texte | Ses régions | oui |
| Nombre de joueurs | info, nombre | Combien de joueurs | oui |
| Jeu en favori | info, binaire | Binaire : le jeu est en favori | oui |
| Jeu de la partie | info, texte | Le jeu auquel on joue **vraiment**, figé sur la dernière partie | oui |
| Description de la partie | info, texte | Le synopsis du jeu de la dernière partie, figé avec elle | sur une imitation |
| Description du jeu | info, texte | Le synopsis du jeu affiché, lu dans son gamelist | oui |
| Année du jeu | info, nombre | Son année de sortie | oui |
| Note du jeu | info, nombre | Sa note, sur cinq | oui |
| Clip du jeu | info, texte | Le chemin du clip d'aperçu — le plugin ne le rapatrie pas | oui |
| Dernière capture d’écran | info, texte | Le chemin de la dernière capture d'écran | oui |
| Dernier événement | info, texte | Le dernier événement du frontend : `rungame`, `endgame`… | oui |
| Durée de la partie | info, nombre | La durée de la dernière partie, en minutes, historisée | sur une imitation |
| Partie terminée | info, texte | Une ligne par partie finie, historisée : jeu, système, début, fin, minutes — de quoi tenir un palmarès | sur une imitation |
| Frontend actif | info, binaire | Binaire : EmulationStation tourne | oui |
| Quitter le jeu | action, bouton | Ferme le jeu en cours | pas encore |
| Lancer un jeu | action, message | Titre = le système, message = le chemin du jeu | sur une imitation |
| Lancer un jeu au hasard | action, message | Message vide : toute la ludothèque ; message = un système : dedans | sur une imitation |

### Mesures système

| Commande | Type | Ce qu’elle dit, ou fait | Éprouvée sur une borne |
| --- | --- | --- | --- |
| Température | info, nombre | Température du processeur | oui |
| Charge CPU | info, nombre | Charge du processeur | oui |
| Mémoire utilisée | info, nombre | Mémoire utilisée | oui |
| Espace libre | info, nombre | Espace libre sur le partage | oui |
| Disque utilisé | info, nombre | Part du partage occupée | oui |
| Temps de fonctionnement | info, nombre | Depuis quand la console tourne | oui |
| Version Recalbox | info, texte | La version de Recalbox | oui |
| Nom réseau | info, texte | Le nom réseau de la console | oui |
| Adresse IP | info, texte | L'adresse de la console | oui |

### Contrôle

| Commande | Type | Ce qu’elle dit, ou fait | Éprouvée sur une borne |
| --- | --- | --- | --- |
| Volume | info, nombre | Le volume général | oui |
| Musique du menu | info, binaire | Binaire : la musique des menus est activée | oui |
| Volume de la musique | info, nombre | Le volume de la musique des menus | oui |
| Musique en cours | info, texte | Le morceau joué dans les menus, titre et artiste | oui |
| Éteindre | action, bouton | Éteint la console proprement | pas encore |
| Redémarrer | action, bouton | Redémarre la console | pas encore |
| Allumer | action, bouton | Réveil par le réseau. N'existe que si l'adresse MAC est renseignée | matériel absent |
| Redémarrer le frontend | action, bouton | Relance EmulationStation | pas encore |
| Régler le volume | action, curseur | Règle le volume général | sur une imitation |

### Matériel de la borne

| Commande | Type | Ce qu’elle dit, ou fait | Éprouvée sur une borne |
| --- | --- | --- | --- |
| Carte | info, texte | La carte reconnue : All-in-One, RGB Dual, JAMMA, JVS | oui |
| LEDs pilotables | info, nombre | Combien de LEDs le plugin peut piloter | oui |
| Manettes branchées | info, nombre | Combien de manettes sont branchées | oui |
| Détail des manettes | info, texte | Leurs noms | oui |
| Batterie des manettes | info, nombre | Le niveau le plus bas des manettes sans fil ; vide s’il n’y en a pas | matériel absent |
| Détail des batteries | info, texte | Chaque manette sans fil et son niveau | matériel absent |
| Alimentation | info, texte | Ce que le Raspberry Pi dit de son courant | oui |
| Réseau | info, texte | Ethernet gigabit, Wi-Fi et son SSID… | oui |
| Branche de mise à jour | info, texte | La branche de mise à jour de Recalbox | oui |
| Systèmes installés | info, nombre | Systèmes installés, comptés une fois par heure | oui |
| Jeux dans la ludothèque | info, nombre | Jeux de la ludothèque, comptés une fois par heure | oui |
| Machine | info, texte | La machine | oui |
| Patron | info, texte | Le niveau de soutien Patreon, sans la clé | oui |

### LEDs de la borne

| Commande | Type | Ce qu’elle dit, ou fait | Éprouvée sur une borne |
| --- | --- | --- | --- |
| Luminosité des LEDs | info, nombre | La luminosité des boutons | oui |
| Couleurs des touches | info, texte | Les couleurs réelles de chaque touche, pour la tuile | oui |
| Allumer les LEDs | action, bouton | Allume les boutons | pas encore |
| Éteindre les LEDs | action, bouton | Éteint les boutons | pas encore |
| Régler la luminosité des LEDs | action, curseur | Règle leur luminosité | pas encore |
| Couleur des LEDs | action, message | Une couleur unie : `#RRGGBB` ou `255 0 0` | pas encore |
| Couleurs d’une console | action, message | Rend au panneau les couleurs du système — à lancer après un essai | pas encore |
| Faire clignoter les LEDs | action, bouton | Fait clignoter les boutons | pas encore |

### Défis RetroAchievements

| Commande | Type | Ce qu’elle dit, ou fait | Éprouvée sur une borne |
| --- | --- | --- | --- |
| Joueur RetroAchievements | info, texte | Le compte RetroAchievements de la console | oui |
| Défis activés | info, binaire | Binaire : les défis sont activés | oui |
| Mode hardcore | info, binaire | Binaire : mode hardcore | oui |
| Points de défis | info, nombre | Les points du compte | oui |
| Classement | info, nombre | Son classement | oui |
| Défis du jour | info, nombre | Les succès obtenus aujourd’hui | oui |
| Dernier défi | info, texte | Le dernier succès obtenu | oui |
| Défis du jeu | info, nombre | La progression sur le jeu en cours | oui |
| En train de | info, texte | Ce que RetroAchievements dit de la partie | oui |
| Relire les défis | action, bouton | Relit le compte sur RetroAchievements | oui |

### Challenges Recalbox

| Commande | Type | Ce qu’elle dit, ou fait | Éprouvée sur une borne |
| --- | --- | --- | --- |
| Challenge en cours | info, texte | Le challenge Recalbox qui court | oui |
| Jeu du challenge | info, texte | Son jeu | oui |
| Temps restant du challenge | info, texte | Le temps qu’il reste | oui |
| Rang au challenge | info, nombre | Votre rang, historisé | oui |
| Score au challenge | info, nombre | Votre score, historisé | oui |
| GGs du challenge | info, nombre | Vos GGs | oui |
| Joueurs classés | info, nombre | Combien de joueurs classés | oui |
| Résumé du challenge | info, texte | « Pas encore joué », ou votre place | oui |
| Tête du classement | info, texte | Les cinq premiers, pour le podium de la tuile | oui |

### Kodi

| Commande | Type | Ce qu’elle dit, ou fait | Éprouvée sur une borne |
| --- | --- | --- | --- |
| Lancer Kodi | action, bouton | Lance Kodi | matériel absent |

### Écran piloté

| Commande | Type | Ce qu’elle dit, ou fait | Éprouvée sur une borne |
| --- | --- | --- | --- |
| Luminosité | info, nombre | La luminosité de l'écran, s'il est piloté | matériel absent |
| Allumer l’écran | action, bouton | Allume l'écran | matériel absent |
| Éteindre l’écran | action, bouton | Éteint l'écran | matériel absent |
| Régler la luminosité | action, curseur | Règle la luminosité de l'écran | matériel absent |

### Commande SSH

| Commande | Type | Ce qu’elle dit, ou fait | Éprouvée sur une borne |
| --- | --- | --- | --- |
| Commande SSH | action, message | Exécute sur la console le texte passé en message | sur une imitation |

<!-- commandes:fin -->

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

# Les images de la tuile

La tuile montre une image de ce qui est à l'écran : la boîte du jeu pointé,
ou le logo du système quand aucun jeu ne l'est. Les deux vivent sur la
console — le plugin ne va rien chercher sur Internet.

## La boîte du jeu

Chaque annonce du frontend porte le chemin de la boîte du jeu, `BoxPath`, et
à défaut celui de sa capture d'écran. Jeedom n'en reçoit que le chemin, pas
le fichier : quand le navigateur affiche la tuile, il demande l'image à
`core/php/recalbox.image.php`, qui la fait lire par le démon en SFTP et la
dépose dans le dossier temporaire de Jeedom. Douze images par console y
restent, les plus anciennes s'effacent. Comptez une centaine de
millisecondes pour une boîte qu'il faut aller chercher, rien du tout pour
celles qui y sont déjà.

Cliquer sur la boîte ouvre la fiche complète du jeu.

## Le logo du système

Dans le carrousel des menus, et dans les systèmes virtuels — Favoris, Tous
les jeux, Derniers joués, les fabricants d'arcade —, aucun jeu n'est
sélectionné, donc il n'y a pas de boîte à montrer. La tuile affiche alors le
logo du système, là où se trouve d'ordinaire la boîte.

Le plugin le cherche où le frontend le cherche lui-même, dans cet ordre :

1. **Le thème en service**, sous `data/arts/systems_assets` : le logo du
   système, puis l'illustration de la console, déclinée par région et par
   langue comme EmulationStation le fait — `snes-eu-console.svg`,
   `favorites-logo-fr.svg`. C'est ce qu'on reconnaît d'un système physique.
2. **Les logos que Recalbox tient à part**, dans
   `/recalbox/system/resources/logos` : trois cent seize systèmes, là où un
   thème n'en dessine qu'une partie. Sur la quarantaine de fabricants
   d'arcade, `recalbox-next` n'en couvre que six ; les autres viennent de là.
3. **L'icône du carrousel**, faute de mieux.

Le logo n'est cherché qu'au changement de système, puis retenu : parcourir le
carrousel ne coûte qu'une lecture par système, et rien du tout au second
passage.

## Pourquoi un survol annonce deux choses

En parcourant ses listes, le frontend n'émet pas un événement mais deux, en
alternance : `gamelistbrowsing`, qui dit tout du jeu pointé, et
`systembrowsing`, qui ne dit rien de lui. Le plugin ne laisse pas la seconde
effacer ce que la première vient d'apprendre — sans quoi la boîte
disparaîtrait aussitôt affichée. Elle ne sert qu'à suivre le système survolé.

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
genre, éditeur, description, jeu de la partie, logo du système dans les
menus, les systèmes virtuels et les sous-menus d'arcade, température et charge,
alimentation du Pi, réseau, manettes branchées, comptage de la ludothèque,
couleurs réelles des touches, musique des menus, challenges Recalbox, défis
RetroAchievements, événements pris directement sur le bus, retrait du relais
devenu inutile, tuile du dashboard, page Santé, et la mise à jour du plugin
depuis GitHub.

## Les actions, essayées une par une

Elles l'ont été le 24 septembre 2026 sur la borne de développement, une
Recalbox 11 sur Raspberry Pi 5.

| Action | Résultat |
| --- | --- |
| Rafraîchir, Relire les défis | fonctionne |
| Régler le volume | fonctionne, et la valeur relue suit |
| LEDs : allumer, éteindre, luminosité, couleur, couleurs d'une console, clignoter | fonctionnent |
| Commande SSH | fonctionne |
| Lancer Kodi, puis Quitter le jeu | fonctionnent, aller et retour |
| Allumer / Éteindre l'écran, Régler la luminosité | refusent, faute d'écran pilotable sur cette borne |
| **Lancer un jeu, Lancer un jeu au hasard** | **échouent sur Recalbox 11** — voir ci-dessous |

Sur Recalbox 11, le frontend garde l'écran : un émulateur lancé dans son dos
ne l'obtient pas et ressort aussitôt. On ne peut pas non plus demander au
frontend de s'en charger — ses sujets MQTT n'émettent que des événements, et
son API n'a pas de route de lancement. L'ordre échoue donc franchement, en
rapportant ce que le lanceur a dit. Il reste utile sur les Recalbox plus
anciennes, où le lancement direct fonctionnait.

Restent trois actions qu'on ne lance pas à la légère sur une borne en
service — **Éteindre**, **Redémarrer** et **Allumer** par le réseau, ce
dernier hors de portée d'un Raspberry Pi —, et **le niveau de batterie des
manettes**, que la borne d'essai, entièrement filaire, ne peut pas montrer.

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
