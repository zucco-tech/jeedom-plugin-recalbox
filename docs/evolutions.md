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

### Le défi Recalbox du mois — fait

`challenges.lastannounced=2026-08-blazstar-t1` devient « Blazstar — août 2026
(palier 1) ».

### Parler MQTT directement — fait

Jeedom s'abonne au bus de la console, ne dépose plus rien là-bas, et retire
le relais qu'il y avait posé. Le sujet `Recalbox/EmulationStation/EventJson`
porte tout l'état du jeu : un événement suffit, sans aller relire
`/tmp/es_state.inf`. `Recalbox/WebAPI/SystemInfo` donne température et charge,
dont on retient une mesure toutes les quinze secondes.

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
