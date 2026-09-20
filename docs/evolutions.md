# Ce que la borne sait encore dire

Inventaire des évolutions possibles du plugin, établi en interrogeant une
borne réelle — Recalbox 11.0-patron-1-alpha-3.3, carte All-in-One, 164
systèmes, 83 706 jeux. Chaque piste indique d'où vient l'information et ce
qu'elle coûte.

Ce document n'est pas la documentation du plugin : c'est le carnet de ce
qui reste à prendre. La documentation publiée vit dans `fr_FR/` et
`en_US/`.

---

## À prendre tout de suite

Des informations déjà relevées, qu'il suffit d'exposer.

### Le jeu, en entier

`/tmp/es_state.inf` livre à chaque changement d'écran bien plus que ce que
le plugin en garde :

| Clé | Exemple | Ce qu'on en ferait |
|---|---|---|
| `Developer` | Probe Entertainment | info `jeu_developpeur` |
| `Publisher` | Acclaim Entertainment | info `jeu_editeur` |
| `Players` | 1 | info `jeu_joueurs` — « à deux ? » en scénario |
| `Genre` / `GenreId` | Beat'em All / 263 | info `jeu_genre` |
| `Region` | eu,us | info `jeu_region` |
| `Favorite` | 0 | info binaire `jeu_favori` |
| `BoxPath` | …/media/boxes/… | jaquette de boîte, plus belle que `ImagePath` |
| `VideoPath` | …/media/videos/… | le clip du jeu, affichable dans la tuile |
| `Adult` | 0 | un scénario « pas ça quand les enfants sont là » |
| `IsFolder` | 0 | distinguer un dossier d'un jeu |
| `Action` | `startgameclip` | ce que fait le frontend à l'instant |

Coût : quelques lignes. Le fichier est déjà lu en entier ; seules les clés
retenues sont publiées.

### La santé de l'alimentation

`vcgencmd get_throttled` répond `0x0` sur une borne saine, et allume ses
bits quand le Pi a manqué de courant ou trop chauffé — la panne la plus
courante d'une borne, et la plus difficile à diagnostiquer de loin.

```
throttled=0x0        # tout va bien
0x50005              # sous-tension, maintenant et depuis le démarrage
```

Info `alimentation` (« correcte », « sous-tension », « bridée par la
chaleur ») et une alerte de scénario qui vaut mieux qu'une borne qui
redémarre sans raison. `vcgencmd measure_volts` complète (0.8487 V ici).

### Le nom des manettes

`/proc/bus/input/devices` nomme ce qui est branché : `AllInOneP1`,
`AllInOneP2`, `pwr_button`. Le plugin n'en compte aujourd'hui que le
nombre. Une info `manettes_noms` dirait laquelle est tombée en panne de
pile.

### La ludothèque en chiffres

`ls /recalbox/share/roms` et un `grep -c '<game'` sur les gamelists : 164
systèmes, 83 706 jeux. Une info `systemes_installes` et `jeux_total`, à
relever une fois par jour — pas à chaque relevé, le compte est long.

### Le défi Recalbox du mois

`challenges.lastannounced=2026-08-blazstar-t1` : Recalbox annonce un défi
mensuel, distinct de RetroAchievements. Le plugin sait déjà lire
`recalbox.conf` ; il manque l'info `defi_du_mois` et son libellé.

### La branche de mise à jour

`updates.enabled=1`, `updates.type=alpha` : dire sur quelle branche tourne
la borne évite bien des surprises. Info `branche_maj`, et une alerte quand
une borne de salon passe en `alpha`.

### Le réseau

`ip link` liste `eth0`/`wlan0`, `/sys/class/net/eth0/speed` donne 1000 —
Ethernet gigabit ici. Infos `reseau_type` et `reseau_debit`, et le SSID
quand la borne est en Wi-Fi (`wifi.enabled`, `wifi.region`).

---

## Le gros morceau : parler MQTT directement

**C'est l'évolution qui change le plugin.**

La borne fait tourner un broker MQTT qui **écoute sur toutes ses
interfaces**, pas seulement en local — vérifié le 20 septembre 2026 :

```
tcp  0  0 0.0.0.0:1883  0.0.0.0:*  LISTEN
```

Une connexion depuis Jeedom est acceptée sans mot de passe, et
l'abonnement à `#` fonctionne. Deux conséquences :

### Plus rien à déposer sur la borne

Aujourd'hui le plugin y installe un relais
(`jeedom-recalbox(permanent).sh`) dont le seul rôle est de réémettre les
événements MQTT vers Jeedom. Si Jeedom s'abonne lui-même, ce relais
disparaît : plus de fichier déposé, plus de jeton à gérer, plus de
question sur ce que le plugin écrit sur une machine qui ne lui appartient
pas. Le relais resterait en repli pour les Recalbox dont le broker n'écoute
qu'en local.

### Des mesures à la seconde, sans SSH

`Recalbox/WebAPI/SystemInfo` est publié **chaque seconde** :

```json
{"timestamp":"2026-09-20T13:01:28.732+0200",
 "cpus":{"0":{"consumption":[6.80]},"1":{"consumption":[1.01]},
         "2":{"consumption":[6.00]},"3":{"consumption":[0.00]}},
 "memory":{"total":4236410880,"free":[0],"available":[0]},
 "temperature":{"unit":"°C","temperatures":[52.90]}}
```

Température et charge par cœur, en direct, sans ouvrir une session SSH
toutes les trente secondes. Les courbes de la tuile y gagneraient une
résolution qu'aucun relevé périodique n'atteindra. À noter : `free` et
`available` valent souvent 0 — ce champ n'est pas fiable, la mémoire
restera lue par SSH.

Le SSH ne disparaît pas pour autant : il reste nécessaire pour agir
(éteindre, lancer un jeu, piloter les LEDs) et pour tout ce que le broker
ne publie pas.

Coût : une implémentation MQTT dans le démon — le protocole tient en deux
cents lignes pour ce qu'on en fait, et évite une dépendance de plus.

---

## Pour plus tard

### Le clip vidéo du jeu

`VideoPath` pointe le clip que le frontend joue lui-même en fond de menu.
La tuile pourrait le montrer à la place de la jaquette figée. Le proxy
d'images du plugin sait déjà servir un fichier de la borne ; il faudrait
lui apprendre le `video/mp4` et le poids qui va avec.

### Les captures d'écran

`/recalbox/share/screenshots/` : la dernière capture, affichée dans la
tuile ou envoyée par notification, fait une belle preuve de score.

### Le temps de jeu

Recalbox 11 ne tient plus `<playcount>` ni `<lastplayed>` dans ses
gamelists — aucun des 164 systèmes n'en porte. Reconstituer les
statistiques demanderait de chronométrer les événements de lancement et de
sortie côté plugin, ce qui est faisable mais n'est plus de la lecture :
c'est un historique à tenir. À peser.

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

`global.netplay.active=1`, un pseudo, un port, un lobby : savoir qu'une
partie en réseau est en cours, et avec qui, est une information de
présence comme une autre.

### Le Bluetooth

`hci0` est là, `controllers.bluetooth.enabled` dit s'il sert. Lister les
manettes appairées, et leur niveau de batterie quand le pilote le
remonte.

---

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
