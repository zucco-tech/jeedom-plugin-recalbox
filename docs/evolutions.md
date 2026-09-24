# Ce que la borne sait encore dire

Inventaire des évolutions possibles du plugin, établi en interrogeant une
borne réelle — Recalbox 11.0-patron-1-alpha-3.3, carte All-in-One, 164
systèmes, 83 706 jeux. Chaque piste indique d'où vient l'information et ce
qu'elle coûte.

Ce document n'est pas la documentation du plugin : c'est le carnet de ce
qui reste à prendre. La documentation publiée vit dans `fr_FR/` et
`en_US/`.

---

## Fait

Ce qui est passé du carnet au plugin, le 20 septembre 2026.

### Le jeu, en entier — fait

`Developer`, `Publisher`, `Players`, `Genre`, `Region`, `Favorite` sont
devenus des commandes ; la tuile montre le genre et le nombre de joueurs, et
affiche `BoxPath` — la boîte — plutôt que la capture d'écran.

### La santé de l'alimentation — fait

`vcgencmd get_throttled` est lu à chaque relevé et traduit : « Correcte »,
« Alerte : sous-tension », « Correcte, mais a déjà été bridé par la chaleur
depuis le démarrage ». La tuile n'affiche cette ligne, en rouge, que lorsque
ça va mal.

### Le nom des manettes, le réseau, la branche, la ludothèque — fait

`AllInOneP1, AllInOneP2` ; « Ethernet gigabit » ; « Alpha » ; 164 systèmes et
83 706 jeux, recomptés une fois par heure — lire toutes les gamelists prend
plusieurs secondes et un jeu ne s'ajoute pas tout seul.

### Les challenges Recalbox — fait, et refait

Première tentative : lire `challenges.lastannounced` dans `recalbox.conf`.
**C'était faux.** Cette clé dit le dernier challenge *annoncé* à l'écran, pas
celui qui court : la borne d'essai y affichait `2026-08-blazstar-t1` alors
que le challenge en cours était `2026-09-zevent-bladebuster-t1`. La commande
a été retirée.

La vraie source est `/recalbox/share/system/challenges` : `current.json`
décrit le challenge et classe cent joueurs, `standing.json` dit notre rang et
nos GGs, `moves.json` garde les mouvements au classement. Le plugin en tire
neuf commandes et une ligne de tuile avec le podium, relues toutes les cinq
minutes.

### Parler MQTT directement — fait

Jeedom s'abonne au bus de la console, ne dépose plus rien là-bas, et retire
le relais qu'il y avait posé. Le sujet `Recalbox/EmulationStation/EventJson`
porte tout l'état du jeu : un événement suffit, sans aller relire
`/tmp/es_state.inf`. `Recalbox/WebAPI/SystemInfo` donne température et charge,
dont on retient une mesure toutes les quinze secondes.

### Un jeu au hasard — fait

Une action `jeu_hasard` : elle tire un système parmi ceux qui ont une
gamelist, puis un jeu dans celle-là, et le lance. Avec un système en
paramètre, elle tire dedans. Le tirage se fait côté Jeedom — le shell de
Recalbox n'a pas toujours de quoi tirer au sort.

### Le niveau des manettes sans fil — fait, non vérifié en réel

Les manettes sans fil s'annoncent dans `/sys/class/power_supply` avec
`scope=Device` — ce qui les distingue de la batterie d'un portable, sur les
Recalbox installées sur PC. Le plugin retient le niveau le plus bas, et
nomme chaque manette dans une commande de détail.

**Non vérifié sur une vraie manette** : la borne d'essai est entièrement
filaire, `/sys/class/power_supply` y est vide et aucun appairage Bluetooth
n'y figure. Le comportement à vide, lui, est éprouvé : la commande reste
vide plutôt que d'afficher un zéro trompeur.

### Le temps de jeu — fait

Recalbox 11 ne tient plus `<playcount>` ni `<lastplayed>` dans ses gamelists
— aucun des 164 systèmes n'en porte. Mais le frontend annonce le début et la
fin de chaque partie : le plugin regarde l'heure. La durée part dans une
commande historisée, et Jeedom en fait ses statistiques. Une partie de moins
de trente secondes n'en est pas une.

### La fiche du jeu, et le jeu joué — fait

`Description du jeu` vient du gamelist du système, lu au début d'une partie
— l'arrêt au jeu trouvé met six dixièmes de seconde sur un gamelist de dix
méga-octets. `Jeu de la partie` ne bouge qu'au lancement d'une vraie partie,
là où `Jeu` suit la sélection et change à chaque clip que le frontend fait
défiler.

### La musique en cours — fait

Le cache de la playlist nomme ses fichiers d'après le `md5` que la liste
annonce : l'entrée correspondante donne le titre et l'artiste. À défaut, les
étiquettes ID3 du fichier, de tête puis de fin.

---

## Ce que l'écoute directe du bus a changé

La borne fait tourner un broker MQTT qui **écoute sur toutes ses
interfaces** — vérifié le 20 septembre 2026 :

```
tcp  0  0 0.0.0.0:1883  0.0.0.0:*  LISTEN
```

Une connexion depuis Jeedom est acceptée sans mot de passe. Trois sujets
servent :

| Sujet | Ce qu'il donne |
|---|---|
| `Recalbox/EmulationStation/EventJson` | tout l'état du jeu à chaque événement |
| `Recalbox/EmulationStation/Event` | le même événement, réduit à un mot — le repli |
| `Recalbox/WebAPI/SystemInfo` | température et charge par cœur, chaque seconde |

Le relais déposé sur la console n'a plus de raison d'être : le plugin le
retire de lui-même, et ne le repose que si le bus reste hors de portée.

`memory.free` et `memory.available` valent souvent 0 dans `SystemInfo` : ce
champ-là n'est pas fiable, la mémoire continue d'être lue par SSH. Le SSH
reste de toute façon nécessaire pour agir — éteindre, lancer un jeu, piloter
les LEDs — et pour tout ce que le bus ne publie pas.

Le frontend n'écoute rien sur ce bus : il ne fait qu'y annoncer. Aucun ordre
ne passe par là, tout ordre reste du SSH.

---

## Le manager web répond, lui aussi

Découvert le 20 septembre 2026 en lisant les scripts qui pilotaient la borne
avant le plugin : le **manager web de Recalbox**, sur le port 81, sert une
route `/api/status` qui rend exactement le même JSON que le sujet MQTT
`EventJson` — l'état du frontend, le jeu, ses médias, ses métadonnées.

```
$ curl -s http://<console>:81/api/status
{"Action":"startgameclip","System":{"System":"Game Boy","SystemId":"gb",…},
 "Game":{"Game":"Looney Tunes","BoxPath":"…","Developer":"Sunsoft",…}}
```

Huit millisecondes, sans SSH, sans MQTT. À ne pas confondre avec l'API que
`system.api.enabled` commande : celle-ci vaut `0` sur la borne d'essai et la
route répond quand même. C'est le manager (`system.manager.enabled=1`,
version 2) qui la sert.

`/api/systems` répond aussi — 182 Ko décrivant tous les systèmes *supportés*,
avec leur nom complet, leur fabricant et leur date de sortie. Rien sur ce qui
est réellement installé ni sur le nombre de jeux : le comptage continue de
passer par les gamelists.

### Ce que cela permettrait

**Ne plus jamais rien déposer sur une console.** Aujourd'hui, quand le bus
MQTT d'une console n'écoute qu'en local, le plugin y pose un relais. Avec
cette route, il pourrait à la place interroger `/api/status` toutes les deux
secondes : le relais disparaîtrait dans tous les cas, et non plus seulement
sur les Recalbox récentes.

L'ordre deviendrait : le bus quand il répond — c'est du push, rien ne le
vaut —, sinon cette route, et le relais seulement si les deux se taisent.

Reste à savoir depuis quelle version de Recalbox la route existe, ce qui ne
se vérifie pas sur une seule borne.

## Pour plus tard

### Le clip vidéo du jeu

Écarté. `VideoPath` est exposé comme commande — un Jeedom qui monte le
partage Samba de la borne peut s'en servir — mais la tuile ne le montrera
pas : un clip pèse plusieurs mégaoctets, il passerait par le proxy SSH en
base64, et le frontend change de jeu toutes les trente secondes quand ses
clips défilent. Le coût serait permanent pour un agrément de quelques
secondes.

### Réveiller la borne depuis la tuile — fait

Le bouton « Allumer » n'apparaît que lorsque la borne est hors ligne, et
seulement si une adresse MAC est renseignée : sans elle, le réveil par le
réseau n'irait nulle part.

### Les captures d'écran

`/recalbox/share/screenshots/` : la dernière capture, affichée dans la
tuile ou envoyée par notification, fait une belle preuve de score.

### Les autres réglages pilotables

`recalbox.conf` porte de quoi alimenter une page de réglages entière :
`global.showfps`, `global.rewind`, `global.smooth`, `global.shaders`,
`system.darkmode`, `kodi.enabled`, `system.samba.enabled`,
`system.ssh.enabled`, `system.secondminitft.enabled`, `hyperion.enabled`,
`global.netplay` et son pseudo, `music.remoteplaylist.enable`. Chacun est
une action possible — mais écrire dans `recalbox.conf` depuis Jeedom
demande de la prudence : le fichier est relu par le frontend, et une borne
mal configurée ne démarre plus. À n'ouvrir qu'avec un garde-fou, clé par
clé, jamais en bloc.

### Le netplay

Écarté pour l'instant, faute de pouvoir le vérifier. `global.netplay.active`
vaut 1 en permanence sur la borne d'essai, alors qu'aucune partie n'est en
cours : cette clé dit que la fonction est activée, pas qu'on joue. Le port
`5543` écoute lui aussi en permanence.

La seule détection qui tiendrait : croiser le PID de RetroArch avec ses
sockets dans `/proc/<pid>/net/tcp`, et ne retenir qu'une connexion établie
hors de la machine. RetroAchievements ouvre lui aussi des connexions, ce qui
demanderait de filtrer sur le port. À écrire le jour où une vraie partie en
réseau pourra servir de témoin.

### Le Bluetooth

`hci0` est là, `controllers.bluetooth.enabled` dit s'il sert. Le niveau de
batterie est fait ; reste la liste des manettes appairées, que
`/var/lib/bluetooth/<carte>/<adresse>/info` donnerait. Vide sur la borne
d'essai, donc rien à éprouver pour l'instant.

---

### Le logo du système — fait le 24 septembre 2026

Venu d'un essai sur la borne : dans les menus, la tuile restait vide. Deux
choses s'y cachaient.

La première est une **mauvaise lecture des annonces du frontend**. En
parcourant une liste, il n'en émet pas une mais deux, en alternance :
`gamelistbrowsing`, qui décrit le jeu pointé, et `systembrowsing`, qui ne
décrit rien. Le démon réécrivait tous les champs du jeu à chaque annonce, si
bien que la seconde effaçait, dans la même seconde, la boîte que la première
venait d'afficher. Le journal le montrait sans ambiguïté :

```
04:54:56  événement gamelistbrowsing (MSU1)
04:54:56  événement systembrowsing ()
04:54:56  événement gamelistbrowsing (MSU1)
```

Une annonce qui ne parle pas d'un jeu ne touche plus aux champs du jeu.

La seconde est qu'**un menu n'a pas de jaquette à montrer** : dans le
carrousel et dans les systèmes virtuels, aucun jeu n'est sélectionné. La
tuile y affiche désormais le logo du système.

Trouver ce logo a demandé de regarder comment le frontend s'y prend. Les
motifs de chemin de son binaire le disent :

```
/recalbox/system/resources/logos/%SYSTEM%.svg
…/data/arts/systems_assets/%SYSTEM%-%REGION%-%FILE%
…/data/arts/systems_assets/%SYSTEM%-%FILE%
```

Le thème passe en premier — c'est l'illustration de la console, celle qu'on
reconnaît d'un système physique — et le dossier de logos de Recalbox comble
ce qu'il laisse vide. Le partage compte : `recalbox-next` ne dessine que six
des quarante fabricants d'arcade, là où le dossier officiel en tient trois
cent seize, systèmes virtuels compris. Une première version prenait les
logos officiels d'abord ; elle couvrait bien les sous-menus d'arcade, mais
remplaçait la SNES dessinée par son logo seul — l'ordre a été inversé.

Le relais d'images a suivi : il sait servir du SVG, et lire hors du partage,
sous `/recalbox/system/resources/logos` et sous les thèmes installés.

---

## Ce que faisaient les scripts d'avant le plugin

Trois scripts pilotaient la borne depuis Jeedom avant que ce plugin existe.
Les relire a servi : c'est de là que viennent les challenges, la description
du jeu et la distinction entre le jeu survolé et le jeu joué. Le reste est
désormais couvert, et deux d'entre eux n'ont plus lieu d'être.

| Script | Ce qu'il faisait | Aujourd'hui |
| --- | --- | --- |
| `recalbox-challenge.php` | les challenges, lus dans `share/system/challenges` | repris, neuf commandes et le podium sur la tuile |
| `recalbox.php` | l'état, le jeu, sa fiche, les mesures | repris en entier, y compris la description et le jeu de la partie |
| `recalbox-sysinfo.sh` | un `mosquitto_sub` par relevé sur `WebAPI/SystemInfo` | le plugin tient une connexion au bus, sans fichier intermédiaire |
| `recalbox-suivi.php` | un appel à `/api/status` toutes les deux secondes, une minute durant, relancé par cron | inutile : les événements arrivent en push |

Ce dernier mérite une note. Son en-tête pose que « la borne ne prévient
personne quand on lance un jeu : ni MQTT (elle n'y publie que sa
température), ni son API (aucun canal d'événements) ». **Ce n'est plus
vrai** : le frontend publie chaque événement sur
`Recalbox/EmulationStation/Event` et, en détail, sur `EventJson`. C'est ce
que le plugin écoute. Interroger la borne toutes les deux secondes n'a donc
plus d'objet — et la borne s'en trouve moins sollicitée.

## Ce qu'on ne fera pas

- **Écrire dans les scripts de la borne.** Le plugin lit ; il ne modifie
  rien de ce qui s'y trouve déjà. Le relais qu'il dépose porte son propre
  nom, et l'évolution MQTT ci-dessus le fera disparaître.
- **Lire les mots de passe.** `recalbox.conf` contient ceux de
  ScreenScraper, de RetroAchievements et la clé de patron. Le plugin lit
  les clés qui l'intéressent, une par une, jamais le fichier en bloc — et
  du niveau de patron il ne garde que la saveur, pas la clé.
- **Activer l'API web de Recalbox.** `system.api.enabled=0` sur la borne
  d'essai : c'est un choix de son propriétaire, pas quelque chose que le
  plugin doit retourner pour se simplifier la vie.
