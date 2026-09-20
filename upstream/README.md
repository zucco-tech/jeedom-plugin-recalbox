# recalbox-events — proposition pour Recalbox

Un service optionnel qui expose au réseau local ce que Recalbox sait déjà de
lui-même : les événements de son frontend, son état, et quelques actions.

Ce dossier n'est pas installé par le plugin Jeedom. C'est une proposition à
porter dans Recalbox, que le plugin saura utiliser si elle existe.

## Le problème qu'il règle

EmulationStation publie chaque événement sur un bus MQTT, et écrit son état
dans `/tmp/es_state.inf`. Deux mécanismes très bien faits — et strictement
locaux : [mosquitto n'écoute que sur
127.0.0.1](https://wiki.recalbox.com/en/advanced-usage/scripts-on-emulationstation-events).

Une domotique installée ailleurs n'a donc aucun point d'entrée. Chacune
résout ça à sa façon : un script déposé dans `/recalbox/share/userscripts`,
qui rappelle un serveur avec un jeton écrit en clair — dans un dossier que
Recalbox partage en Samba sans mot de passe. Multiplié par le nombre de
domotiques, cela fait autant de bouts de scripts non maintenus sur les
machines des utilisateurs.

`recalbox-events` remplace tout cela par une interface, éteinte par défaut.

## Ce qu'il expose

| Route | Méthode | Réponse |
| --- | --- | --- |
| `/api/ping` | GET | Le nom et la version du service. Seule route sans jeton, pour qu'un client sache s'il a affaire à une Recalbox. |
| `/api/state` | GET | L'état du frontend (le contenu de `es_state.inf`) et de la machine : version, uptime, température, mémoire, disque, volume, frontend et émulateur actifs. |
| `/api/events` | GET | Le flux des événements du frontend, en `text/event-stream`. Chaque message porte l'événement et l'état au moment où il s'est produit. Un battement toutes les 20 s. |
| `/api/action/<nom>` | POST | Une action nommée. |

Actions : `quit-game`, `shutdown`, `reboot`, `restart-frontend`,
`volume` (`{"value": 0-100}`), `launch` (`{"system": "snes", "rom": "…"}`).

La liste est fermée : le service n'exécute pas de commande arbitraire, et
`launch` refuse tout chemin qui ne mène pas sous `/recalbox/share/roms`.

## Activation

Dans `recalbox.conf` :

```ini
system.events.enabled=1
system.events.port=1339      ; facultatif
system.events.token=         ; écrit au premier démarrage s'il manque
```

Rien n'écoute tant que `enabled` ne vaut pas 1. Le jeton est tiré au sort au
premier démarrage et rangé dans `recalbox.conf`, aux côtés des autres
réglages — pas dans le partage réseau. Chaque appel le présente, en en-tête
`Authorization: Bearer …` ou en paramètre `token`.

## Intégration

Deux fichiers, sans dépendance — Recalbox embarque déjà Python 3 et
`mosquitto_sub` :

```
recalbox-events.py   →  /usr/bin/recalbox-events.py
S32events            →  /etc/init.d/S32events
```

Côté buildroot, cela tient dans un paquet `recalbox-events` du même genre
que les autres scripts du système, avec ses deux fichiers dans le fsoverlay.
Le service s'arrête de lui-même si le réglage est absent, il ne coûte donc
rien aux installations qui ne s'en servent pas.

## Ce qui reste à trancher avec le projet

- **Le nom des réglages.** `system.events.*` suit `system.api.*` de l'ancienne
  API REST. À confirmer.
- **Le port.** 1339 est libre à côté du 1337 historique.
- **L'étendue des actions.** Ce qui est proposé ici est le strict nécessaire
  d'une domotique. Éteindre et redémarrer sont déjà offerts par le web
  manager ; `launch` est le seul ajout qui touche au frontend.
- **L'annonce sur le réseau.** Publier le service en mDNS
  (`_recalbox-events._tcp`) permettrait aux clients de le trouver sans que
  l'utilisateur saisisse une adresse. Facile à ajouter si Avahi est présent.
- **HTTPS.** Le service est en clair sur le réseau local, comme le web
  manager. Un jeton qui circule en clair reste un jeton exposé à qui écoute
  le réseau.

## Essayer

```bash
sudo python3 recalbox-events.py          # avec system.events.enabled=1
curl -s localhost:1339/api/ping
curl -s -H "Authorization: Bearer $TOKEN" localhost:1339/api/state | jq
curl -sN -H "Authorization: Bearer $TOKEN" localhost:1339/api/events
curl -s -X POST -H "Authorization: Bearer $TOKEN" -d '{"value":40}' \
     localhost:1339/api/action/volume
```

`tests/test_events_api.py`, dans le plugin, éprouve tout cela contre une
fausse console en conteneur.
