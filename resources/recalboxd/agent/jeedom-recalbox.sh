#!/bin/sh
# ---------------------------------------------------------------------------
# Relais d'événements Recalbox -> Jeedom
#
# Posé sur la console par le plugin Jeedom « Recalbox », et relancé à chaque
# démarrage du frontend grâce au (permanent) de son nom de fichier.
#
# EmulationStation publie chacun de ses événements (rungame, endgame, sleep,
# shutdown…) sur le bus MQTT local. Ce bus n'écoute que sur 127.0.0.1 : il
# faut donc être ici, sur la console, pour l'entendre. À chaque message, on
# poste l'événement et le fichier d'état du frontend à Jeedom.
#
# Le jeton ci-dessous n'ouvre rien d'autre que l'annonce des événements de
# cette console : ce dossier est partagé sur le réseau par Recalbox, la clé
# d'API de Jeedom n'y a pas sa place.
#
# Écrit en shell POSIX, pour BusyBox. Ne pas modifier : le plugin réécrit ce
# fichier dès qu'il diffère de son modèle.
# ---------------------------------------------------------------------------

URL='@URL@'
TOKEN='@TOKEN@'
EQID='@EQID@'

ETAT=/tmp/es_state.inf
VERROU=/tmp/jeedom-recalbox.pid

# Un seul relais à la fois : le frontend peut relancer les scripts permanents
# alors que le précédent tourne encore.
if [ -f "$VERROU" ]; then
    ancien=$(cat "$VERROU" 2>/dev/null)
    if [ -n "$ancien" ] && [ -d "/proc/$ancien" ] && [ "$ancien" != "$$" ]; then
        exit 0
    fi
fi
echo $$ > "$VERROU"

b64() {
    if command -v base64 >/dev/null 2>&1; then
        base64
    else
        openssl enc -base64
    fi
}

poster() {
    if command -v curl >/dev/null 2>&1; then
        curl -s -m 8 -H 'Content-Type: application/json' -d "$1" "$URL" >/dev/null 2>&1
    else
        wget -q -O /dev/null --timeout=8 --header='Content-Type: application/json' \
            --post-data="$1" "$URL" >/dev/null 2>&1
    fi
}

envoyer() {
    etat=$(b64 < "$ETAT" 2>/dev/null | tr -d '\n')
    poster "{\"token\":\"$TOKEN\",\"eqId\":$EQID,\"event\":\"$1\",\"state\":\"$etat\"}"
}

# Au lancement, on annonce l'état courant : Jeedom n'attend pas le prochain
# événement pour savoir où en est la console.
envoyer "relais"

# Le topic s'écrit sans barre oblique initiale, mais la documentation de
# Recalbox en montre une : on écoute les deux, un abonnement de plus ne coûte
# rien et aucun événement ne se perd.
while true; do
    mosquitto_sub -h 127.0.0.1 -p 1883 -q 0 \
        -t 'Recalbox/EmulationStation/Event' \
        -t '/Recalbox/EmulationStation/Event' 2>/dev/null |
    while read -r evenement; do
        [ -n "$evenement" ] && envoyer "$evenement"
    done
    # Le bus n'est pas encore là (démarrage), ou il est tombé : on repasse.
    sleep 5
done
