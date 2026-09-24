# Recalbox pour Jeedom

Pilotez et surveillez vos consoles [Recalbox](https://www.recalbox.com/) depuis
Jeedom, sans passer par Internet : tout se joue en SSH sur le réseau local.

- **Ce qui se passe sur la console** : le système et le jeu en cours, sa
  boîte, son genre, son éditeur, l'émulateur, la musique des menus, l'état
  du frontend, la veille. Dans les menus, où aucun jeu n'est sélectionné,
  la tuile montre le logo du système parcouru — systèmes virtuels et
  sous-menus d'arcade compris.
- **L'état de la machine** : température, charge CPU, mémoire, espace libre,
  temps de fonctionnement, version de Recalbox, adresse IP, et ce que le
  Raspberry Pi dit de son alimentation — la panne la plus courante d'une
  borne.
- **Le matériel de la borne** : la carte reconnue (All-in-One, RGB Dual,
  JAMMA, JVS), les manettes et leur niveau de batterie, les LEDs des boutons
  à leurs couleurs réelles.
- **Les challenges Recalbox** : celui qui court, le temps qu'il reste, votre
  rang et le podium.
- **Ce que Jeedom peut lui demander** : éteindre, allumer par le réseau,
  redémarrer, quitter le jeu, redémarrer le frontend, lancer Kodi, régler le
  volume, piloter les LEDs, lancer un jeu — ou un jeu au hasard —, ou
  exécuter une commande de votre choix.
- **En temps réel** : Jeedom écoute le bus d'EmulationStation et sait dès
  qu'un jeu démarre ou s'arrête, sans attendre le relevé suivant.

![La tuile d'une borne arcade sur le dashboard Jeedom](docs/images/tuile.png)

## Prérequis

- Jeedom 4.4 ou plus récent.
- Une Recalbox 9.x à 11.x. Les versions 8.x fonctionnent aussi : les
  différences portent sur des commandes système dont le plugin a des replis.
  Le développement se fait contre une borne d'arcade en 11.0.
- **Le SSH activé sur la console** : `RÉGLAGES RÉSEAU` dans EmulationStation.
- Le mot de passe du compte `root` de la console : `recalboxroot` par défaut,
  ou celui affiché dans ce même menu si vous l'avez changé.

Jeedom installe lui-même les dépendances du plugin (Python et
[paramiko](https://www.paramiko.org/), déclarés dans `plugin_info/packages.json`).

## Installation depuis GitHub

Le plugin s'installe et se met à jour depuis ce dépôt, sans passer par le
market.

Dans Jeedom : **Plugins → Gestion des plugins → ➕ → Github**, puis :

| Champ | Valeur |
| --- | --- |
| Utilisateur ou organisation | `zucco-tech` |
| Nom du dépôt | `jeedom-plugin-recalbox` |
| Token | voir ci-dessous — laissez vide si un jeton global est déjà configuré |
| Branche | `stable`, ou `beta` pour recevoir les versions en essai |

Jeedom retient ces champs : le bouton **Mettre à jour** de la page du plugin
va rechercher la branche choisie. Passer de `beta` à `stable` ou l'inverse se
fait en modifiant la source, sans désinstaller.

Après chaque mise à jour, installez les dépendances si la page du plugin le
demande, puis redémarrez le démon.

### Le jeton d'accès

Ce dépôt est privé : sans jeton, Jeedom ne peut ni lire la branche ni
télécharger le plugin. Le symptôme est discret — la version distante
s'affiche `error`, et la mise à jour échoue sur « Erreur lors du
téléchargement - Fichier non créé ».

Si vous avez déjà un jeton pour d'autres plugins privés, il n'y a rien à
créer — mais **vérifiez qu'il couvre ce dépôt-ci** : un jeton *fine-grained*
ne donne accès qu'aux dépôts cochés à sa création, et il faut y ajouter
`jeedom-plugin-recalbox`. Un jeton *classic* avec la portée `repo`, lui,
couvre tous vos dépôts privés d'un coup.

Pour en créer un, sur GitHub : **Settings → Developer settings → Personal
access tokens → Fine-grained tokens → Generate new token**.

| Réglage | Valeur |
| --- | --- |
| Repository access | *Only select repositories* → `jeedom-plugin-recalbox` |
| Repository permissions → Contents | **Read-only** |
| Expiration | ce que vous voulez — le jeton sera à renouveler d'autant |

Rien d'autre : un jeton en lecture sur ce seul dépôt ne donne accès à rien
qui ne soit déjà le plugin.

Deux endroits où le mettre, au choix :

- dans le champ **Token** de la source Github, propre à ce plugin ;
- ou une fois pour toutes dans **Réglages → Système → Configuration →
  Mises à jour / Github**. Les sources sans jeton propre utilisent celui-là,
  ce qui évite de le recopier pour chaque plugin privé.

Un jeton a une date d'expiration : le jour où les mises à jour se remettent
à répondre `error`, c'est en général lui qu'il faut renouveler.

## Mise en route

1. Installez les dépendances depuis la page du plugin, puis démarrez le démon.
2. Ouvrez la page du plugin : s'il n'y a encore aucune console, la **détection
   automatique** part toute seule. Cochez ce qu'elle a trouvé, indiquez le mot
   de passe, ajoutez.
3. **Tester la connexion** dit ce que le plugin trouve au bout : version de
   Recalbox, et par quel chemin les événements arriveront — directement
   depuis le bus de la console, ou par un relais posé là-bas.

### La détection automatique

Une Recalbox s'annonce d'elle-même sur le réseau local, en mDNS — le « .local »
des imprimantes et des NAS. Le plugin pose la question au réseau et les
consoles répondent avec leur nom et leur adresse : c'est immédiat, et rien
n'est balayé.

Si le mDNS ne passe pas (réseau qui filtre le multicast, VLAN séparé, Wi-Fi
avec isolation des clients), le bouton **Balayer la plage** essaie toutes les
adresses d'un /24, une à une, en une vingtaine de secondes : une machine est
retenue si elle ouvre le SSH et que son gestionnaire web se présente comme une
Recalbox. Et vous pouvez toujours saisir l'adresse à la main avec **Ajouter**.

Une fois la console connue, le plugin continue de veiller : si elle tombe hors
ligne et qu'elle réapparaît ailleurs sur le réseau — un bail DHCP qui change,
et l'adresse avec —, il la reconnaît à son nom, corrige l'équipement et vous le
signale. Déclarer la console par son nom (`recalbox`) plutôt que par son
adresse évite d'ailleurs la question.

Un relevé complet a lieu toutes les 10 secondes par défaut (réglable par
console). Baisser ce délai rend l'affichage plus vif ; le monter économise la
console, qui est aussi en train de faire tourner un jeu.

## Les commandes créées

### Informations

| Commande | Ce qu'elle dit |
| --- | --- |
| En ligne | La console répond en SSH |
| État | Menus, Jeu en cours, Démonstration, Veille, Kodi, Frontend arrêté, Hors ligne |
| Jeu en cours | Binaire, pratique pour un scénario |
| Jeu, Système, Émulateur, Core, Chemin du jeu | Ce qui est lancé ou sélectionné |
| Jaquette | L'image du jeu, affichée sur le dashboard |
| Dernier événement | Le dernier événement du frontend (`rungame`, `endgame`, `sleep`…) |
| Frontend actif | EmulationStation tourne |
| Température, Charge CPU, Mémoire utilisée | L'état de la machine |
| Espace libre, Disque utilisé | Sur le partage `/recalbox/share` |
| Temps de fonctionnement, Version Recalbox, Nom réseau, Adresse IP | |
| Volume, Musique du menu | Tels que Recalbox les a enregistrés |
| Luminosité | Seulement si l'option « écran piloté » est cochée |

### Actions

| Commande | Ce qu'elle fait |
| --- | --- |
| Rafraîchir | Force un relevé immédiat |
| Éteindre / Redémarrer | Arrête l'émulateur en cours, puis coupe ou redémarre |
| Quitter le jeu | Ferme l'émulateur et revient aux menus |
| Redémarrer le frontend | Relance EmulationStation |
| Lancer Kodi | Si Kodi est installé sur la console |
| Régler le volume | Curseur 0–100, appliqué tout de suite et conservé |
| Lancer un jeu | Titre = le système, message = le chemin du jeu |
| Commande SSH | Une commande shell de votre choix, dans le message |
| Allumer / Éteindre l'écran, Régler la luminosité | Option « écran piloté » |

### Lancer un jeu depuis un scénario

La commande **Lancer un jeu** est de type *message* : le **titre** porte le
système (`snes`, `megadrive`…), le **message** porte le chemin du jeu. L'onglet
**Jeux** de la console liste ce qu'elle contient et copie le chemin d'un clic.

Le plugin appelle le lanceur de Recalbox directement, comme le fait
EmulationStation. Le frontend n'en est pas averti : il reprendra la main quand
l'émulateur se fermera. Si un jeu tourne déjà, il est arrêté d'abord.

## Le relais d'événements

Sans lui, un jeu lancé n'apparaît dans Jeedom qu'au relevé suivant. Avec lui,
c'est immédiat.

EmulationStation publie chacun de ses événements sur un petit bus MQTT interne
à la console — et [ce bus n'écoute que sur
127.0.0.1](https://wiki.recalbox.com/en/advanced-usage/scripts-on-emulationstation-events).
Impossible de s'y abonner depuis Jeedom : le plugin dépose donc sur la console
un script d'une cinquantaine de lignes,
`/recalbox/share/userscripts/jeedom-recalbox(permanent).sh`, qui écoute le bus
et appelle Jeedom à chaque événement. Le `(permanent)` de son nom demande au
frontend de le relancer à chaque démarrage.

Trois choses à savoir :

- Ce script contient la clé d'API du plugin, en clair, sur la carte SD de la
  console. C'est ce qui lui permet d'être entendu par Jeedom. Elle ne donne
  accès qu'à ce plugin, mais une console prêtée ou revendue doit être nettoyée
  (décochez l'option, ou supprimez l'équipement : le plugin retire le script).
- Il appelle Jeedom par le réseau. Si l'adresse devinée par Jeedom ne convient
  pas (conteneur, port publié), renseignez-la dans la configuration du plugin.
- Le bouton **Réinstaller** le réécrit et le relance sans attendre.

Décochez **Événements en temps réel** si vous préférez ne rien poser sur la
console : le plugin se contentera de ses relevés.

## Dépannage

- **La console reste hors ligne** : vérifiez que le SSH est activé dans
  EmulationStation, puis utilisez *Tester la connexion*. Le journal
  `recalbox_daemon` donne le détail des tentatives.
- **Les jeux n'apparaissent pas en temps réel** : le test de connexion dit si
  `mosquitto_sub` et `curl`/`wget` sont présents sur la console. Sans eux, le
  relais ne peut pas fonctionner.
- **Une action ne fait rien** : les outils système de Recalbox changent d'une
  version à l'autre. La commande *Commande SSH* permet de faire exécuter
  l'équivalent exact sur votre version, et sert de roue de secours.
- **Après une extinction**, la console passe hors ligne : c'est le
  comportement attendu, la session SSH se ferme avec elle.

## Ce que le plugin ne fait pas

- Il ne navigue pas dans les menus d'EmulationStation à la place de
  l'utilisateur : Recalbox n'expose pas de télécommande pour cela.
- Les commandes d'écran et de luminosité dépendent du matériel (rétroéclairage
  exposé par le noyau, `vcgencmd` sur Raspberry Pi). Sur une machine en HDMI,
  laissez l'option décochée.
- Les scrapings, la gestion des ROMs et la configuration fine de la console
  restent l'affaire du gestionnaire web de Recalbox.

## Publication

Deux branches, dans cet ordre :

| Branche | Ce qu'elle porte |
| --- | --- |
| `beta` | Tout y arrive. C'est ici qu'on développe, et c'est ce qu'on installe pour éprouver une version. |
| `stable` | La version de tous les jours. |

Le dépôt est **privé** : ce qui est publié l'est pour qui a reçu un jeton
d'accès, pas pour le tout-venant. Le jour où le plugin est proposé à
Recalbox ou au market Jeedom, cette décision se reprend — d'ici là, `stable`
n'est pas synonyme de public.

Une version passe de l'une à l'autre sans rien réécrire, et dans ce sens-là
seulement :

```bash
# après un essai concluant en bêta, et seulement avec un accord explicite
git checkout stable && git merge --ff-only beta && git push origin stable
```

**`stable` ne s'avance jamais d'initiative**, pas même pour de la
documentation ou des métadonnées : elle attend qu'un essai réel ait eu lieu
sur la branche `beta` et que son auteur le dise. En cas d'urgence non plus :
on explique et on demande. `stable` n'est donc jamais en avance sur `beta`.

Chaque poussée en `beta` s'accompagne de ce qu'il y a à éprouver : ce qui a
changé, ce qu'il faut regarder, ce qui doit se produire. Le document
[docs/essais.md](docs/essais.md) tient la liste de ce qui a été vu
fonctionner sur une borne réelle, et de ce qui ne l'a pas encore été.

Le numéro de version de `plugin_info/info.json` et l'entrée de
`docs/*/changelog.md` sont mis à jour sur `beta` avant la promotion vers
`stable`, jamais après.

Le `changelog.md` de la racine est celui que le Market Jeedom vient lire. Il
se fabrique à partir de `docs/fr_FR/changelog.md`, qui fait foi :

```bash
python3 tests/outil_changelog.py
```

`tests/test_doc.py` vérifie que les deux disent la même chose, que la
documentation existe dans les deux langues, que la version d'`info.json` a
bien son entrée, et que les images de la documentation sont là où elles
prétendent être.

## Licence

GPL-3.0.
