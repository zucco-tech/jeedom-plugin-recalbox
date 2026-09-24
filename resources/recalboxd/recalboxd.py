#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Démon du plugin Recalbox.

Chaque console est tenue par un thread qui garde une connexion SSH ouverte
avec elle. Deux sources d'information, complémentaires :

  - un relevé périodique (par défaut toutes les 10 s) : une seule commande
    shell rapporte d'un coup l'état du frontend (/tmp/es_state.inf), la
    température, la charge, la mémoire, le disque, le volume et la version ;
  - le bus MQTT de la console, écouté directement quand il accepte les
    connexions distantes — c'est le cas des Recalbox récentes ;
  - à défaut, un relais posé sur la console, qui écoute le bus en local
    d'EmulationStation et poste chaque événement à Jeedom au moment où il
    arrive. Mosquitto n'écoute que sur 127.0.0.1 côté Recalbox : c'est
    pourquoi le relais doit vivre là-bas, et pas ici.

Deux canaux avec Jeedom, tous deux en local :
  - Jeedom -> démon : une socket TCP sur 127.0.0.1, une ligne JSON par ordre ;
  - démon -> Jeedom : un POST JSON sur core/php/jeerecalbox.php.

Le démon ne décide rien : il traduit. Les consoles, leurs adresses et leurs
commandes appartiennent à Jeedom.
"""

import argparse
import base64
import datetime
import json
import logging
import os
import queue
import random
import re
import shlex
import signal
import socket
import socketserver
import sys
import threading
import time
import urllib.request

from xml.sax.saxutils import unescape

import paramiko

import bus as bus_mqtt

log = logging.getLogger('recalbox')

REGROUPEMENT = 0.25       # secondes d'attente avant de poster un paquet
DELAI_SSH = 8             # ouverture de connexion
DELAI_COMMANDE = 20       # exécution d'une commande de relevé
ATTENTE_RECONNEXION = (5, 10, 30, 60)

# Le relais note son numéro de processus là : c'est la façon sûre de l'arrêter
# sur un système où pkill peut manquer.
PID_RELAIS = '/tmp/jeedom-recalbox.pid'

CHEMIN_HOTES = None       # fichier des empreintes SSH, fixé au démarrage
CHEMIN_ROMS = '/recalbox/share/roms'
# Les LEDs des boutons d'une carte All-in-One. La LED d'état et celle de
# test appartiennent à la carte, pas au joueur : on n'y touche pas.
LEDS = '/sys/class/leds/aio_p*_* /sys/class/leds/aio_hotkey_*'
PALETTE_AIO = '/recalbox/scripts/recalbox_allinone_rgb.sh'
CHEMIN_RELAIS = '/recalbox/share/userscripts/jeedom-recalbox(permanent).sh'
CONF_RECALBOX = '/recalbox/share/system/recalbox.conf'

# Les seuils évitent de réveiller Jeedom pour un centième de degré ou un
# pour-cent de charge : sur un relevé toutes les 10 s, ça compte.
SEUIL_TEMP = 0.5
SEUIL_POURCENT = 2.0

# État du frontend tel qu'il s'écrit dans es_state.inf, traduit pour l'humain.
ETATS = {
    # « En jeu » et non « Jeu en cours » : ce dernier nomme déjà un groupe et
    # une commande, et un catalogue de traduction range ses chaînes par
    # fichier — le même texte n'y a qu'un seul sens.
    'playing': 'En jeu',
    'demo': 'Démonstration',
    'selected': 'Menus',
}


def paquet_magique(mac):
    """Le paquet qui réveille une machine : six octets à 0xFF, puis seize
    fois son adresse matérielle."""
    propre = ''.join(c for c in str(mac or '') if c in '0123456789abcdefABCDEF')
    if len(propre) != 12:
        raise RuntimeError('adresse MAC attendue, par exemple 00:11:22:33:44:55')
    octets = bytes.fromhex(propre)
    return b'\xff' * 6 + octets * 16


def reveiller(mac, diffusion='255.255.255.255'):
    """
    Envoie le paquet magique, sur les deux ports d'usage.

    Une console éteinte n'a pas d'adresse IP : on s'adresse à tout le
    réseau, et c'est sa carte qui reconnaît la sienne dans le paquet.
    """
    paquet = paquet_magique(mac)
    prise = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    prise.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    try:
        for port in (9, 7):
            prise.sendto(paquet, (diffusion, port))
    finally:
        prise.close()
    return 'réveil envoyé à %s' % mac


def signature_de(config):
    """Les réglages qui, en changeant, imposent de refaire la connexion."""
    return (str(config.get('hote') or '').strip(),
            int(config.get('port') or 22),
            str(config.get('utilisateur') or 'root'),
            str(config.get('motdepasse') or ''),
            str(config.get('cle') or '').strip(),
            max(5, int(config.get('intervalle') or 10)),
            max(5, int(config.get('intervalle_repos') or 0)),
            str(config.get('mac') or '').strip(),
            str(config.get('roms') or '').strip().rstrip('/'),
            bool(int(config.get('relais') or 0)),
            str(config.get('jeton') or ''),
            str(config.get('name') or ''))


def nombre(valeur, defaut=None):
    try:
        return float(str(valeur).strip())
    except (TypeError, ValueError):
        return defaut


# Les blocs shell des ordres LEDs, tenus à part pour rester lisibles.
ORDRE_LEDS_ALLUMER = r"""
        n=0
        for L in %(leds)s; do
            [ -w "$L/brightness" ] || continue
            echo %(v)d > "$L/brightness"
            n=$((n + 1))
        done
        [ "$n" = "0" ] && { echo "aucune LED pilotable sur cette borne"; exit 1; }
        echo "$n LEDs à %(p)d %%"
"""

ORDRE_LEDS_COULEUR = r"""
        n=0
        for L in %(leds)s; do
            [ -w "$L/multi_intensity" ] || continue
            # Chaque LED publie dans multi_index l'ordre où multi_intensity
            # attend ses composantes. Le pilote All-in-One d'origine annonce
            # « red green blue » alors que ses WS2812B sont câblées vert,
            # rouge, bleu : cette annonce-là est connue pour mentir, et le
            # panneau de la borne applique déjà la correction mesurée. Sans
            # elle, une demande de vert allume du rouge.
            ordre=$(cat "$L/multi_index" 2>/dev/null | tr -d '\r')
            case "$ordre" in
                "red green blue"|"") sortie="%(v)d %(r)d %(b)d" ;;
                *)
                    sortie=""
                    for nom in $ordre; do
                        case "$nom" in
                            red)   sortie="$sortie %(r)d" ;;
                            green) sortie="$sortie %(v)d" ;;
                            blue)  sortie="$sortie %(b)d" ;;
                            *)     sortie=""; break ;;
                        esac
                    done
                    [ -z "$sortie" ] && sortie="%(v)d %(r)d %(b)d"
                    ;;
            esac
            echo "$sortie" > "$L/multi_intensity"
            [ "$(cat "$L/brightness")" = "0" ] && echo 255 > "$L/brightness"
            n=$((n + 1))
        done
        [ "$n" = "0" ] && { echo "aucune LED pilotable sur cette borne"; exit 1; }
        echo "$n LEDs en %(r)d %(v)d %(b)d"
"""

ORDRE_LEDS_SYSTEME = r"""
        [ -x %(script)s ] || { echo "cette borne n'a pas le script des couleurs"; exit 1; }
        %(script)s %(sys)s >/dev/null 2>&1
        echo "couleurs de %(sys)s"
"""

ORDRE_LEDS_CLIGNOTER = r"""
        etats=""
        for L in %(leds)s; do
            [ -w "$L/brightness" ] || continue
            etats="$etats $L:$(cat "$L/brightness")"
        done
        [ -z "$etats" ] && { echo "aucune LED pilotable sur cette borne"; exit 1; }
        i=0
        while [ $i -lt %(n)d ]; do
            for L in %(leds)s; do [ -w "$L/brightness" ] && echo 255 > "$L/brightness"; done
            sleep 0.2
            for L in %(leds)s; do [ -w "$L/brightness" ] && echo 0 > "$L/brightness"; done
            sleep 0.2
            i=$((i + 1))
        done
        # On rend aux LEDs l'état où on les a trouvées.
        for e in $etats; do
            echo "${e#*:}" > "${e%%:*}/brightness"
        done
        echo "%(n)d clignotements"
"""


# ---------------------------------------------------------------------------
# Le relevé : une seule commande, tout ce qui change
# ---------------------------------------------------------------------------

# Écrit en shell POSIX strict : Recalbox tourne sur BusyBox, où ni pgrep -f ni
# les options longues de ps ne sont garanties — et là où ps vient de procps,
# `ps` sans option ne montre que le terminal courant, c'est-à-dire rien en
# SSH. On lit donc les lignes de commande dans /proc, en une fois, et on y
# cherche des motifs. Les crochets ([e]mulationstation) empêchent le grep de
# se trouver lui-même.
# Compter les jeux demande de lire toutes les gamelists : plusieurs secondes
# sur une ludothèque fournie. On ne le fait pas à chaque relevé.
LUDOTHEQUE = r'''
echo "systemes=$(ls -1 @ROMS@ 2>/dev/null | wc -l)"
echo "jeux=$(grep -ch "<game" @ROMS@/*/gamelist.xml 2>/dev/null | awk '{t+=$1} END {print t+0}')"
'''


# Le challenge Recalbox en cours. La borne en garde trois fichiers dans
# share/system/challenges : current.json le décrit (nom, jeu, fin,
# classement des cent premiers) et standing.json dit où nous en sommes.
# Le premier pèse une quarantaine de kilo-octets, presque entièrement du
# code de règles : on ne rapatrie que ce qui s'affiche, et on le demande
# toutes les cinq minutes — un challenge ne bouge pas plus vite.
CHALLENGE = r'''
python3 - <<'__JEEDOM_PY'
import json

dossier = '/recalbox/share/system/challenges'
try:
    courant = json.load(open(dossier + '/current.json'))
except Exception:
    raise SystemExit(0)
try:
    nous = json.load(open(dossier + '/standing.json'))
except Exception:
    nous = {}

classement = courant.get('leaderboard') or []
rang = int(nous.get('rank') or 0)
notre = classement[rang - 1] if 1 <= rang <= len(classement) else {}
print(json.dumps({
    'id': courant.get('id') or '',
    'nom': courant.get('name') or '',
    'jeu': ((courant.get('roms') or [{}])[0] or {}).get('name') or '',
    'systeme': courant.get('system') or '',
    'fin': courant.get('end') or '',
    'joueurs': len(classement),
    'rang': rang,
    'ggs': int(nous.get('ggs') or 0),
    'score': int(notre.get('score') or 0),
    'top': [{'r': i + 1,
             'p': (e.get('nickname') or 'anonyme'),
             's': int(e.get('score') or 0)}
            for i, e in enumerate(classement[:5])],
}, separators=(',', ':')))
__JEEDOM_PY
'''


# La description d'un jeu ne vit que dans le gamelist de son système, et
# ces fichiers se comptent en méga-octets sur les grosses ludothèques : on
# s'arrête au jeu trouvé plutôt que de tout charger, et on ne demande la
# fiche qu'au début d'une vraie partie.
FICHE = r'''
python3 - <<'__JEEDOM_PY'
import json
import os
import xml.etree.ElementTree as ET

rom = os.environ.get('JEEDOM_ROM') or ''
liste = os.environ.get('JEEDOM_LISTE') or ''
cherche = os.path.basename(rom)
if not cherche or not os.path.exists(liste):
    raise SystemExit(0)

try:
    for _, jeu in ET.iterparse(liste):
        if jeu.tag != 'game':
            continue
        chemin = (jeu.findtext('path') or '').strip()
        if os.path.basename(chemin) != cherche:
            jeu.clear()
            continue
        def champ(nom, taille):
            return ' '.join((jeu.findtext(nom) or '').split())[:taille]
        print(json.dumps({'desc': champ('desc', 1500),
                          'date': champ('releasedate', 20),
                          'note': champ('rating', 10)}))
        break
except Exception:
    pass
__JEEDOM_PY
'''


LOGO = r'''
SYS=${JEEDOM_SYSTEME}
CONF=/recalbox/share/system/recalbox.conf
lire() { sed -n "s/^$1=//p" "$CONF" 2>/dev/null | tail -1 | tr -d '\r'; }
THEME=$(lire 'emulationstation\.theme\.folder'); [ -n "$THEME" ] || THEME=recalbox-next
REGION=$(lire 'emulationstation\.theme\.region'); [ -n "$REGION" ] || REGION=eu
LANGUE=$(lire 'system\.language'); LANGUE=$(echo "${LANGUE%%_*}" | tr 'A-Z' 'a-z')
[ -n "$LANGUE" ] || LANGUE=en
BASES="/recalbox/share/themes
/recalbox/share/system/.emulationstation/themes
@THEMES@"

# D'abord ce que le thème dessine : le logo du système, puis la console
# elle-même — déclinée par région et par langue, comme le frontend le fait.
# C'est ce qu'on reconnaît d'un système physique.
for BASE in $BASES; do
  A="$BASE/$THEME/data/arts/systems_assets"
  [ -d "$A" ] || continue
  for N in "$SYS-logo-$LANGUE.svg" "$SYS-logo.svg" "$SYS-$REGION-console.svg" \
           "$SYS-console.svg" "$SYS-$REGION-game.svg" "$SYS-game.svg"; do
    if [ -f "$A/$N" ]; then echo "$A/$N"; exit 0; fi
  done
done

# À défaut, les logos que Recalbox tient à part : trois cent seize systèmes,
# fabricants d'arcade et systèmes virtuels compris, là où un thème n'en
# dessine qu'une poignée.
if [ -f "@LOGOS@$SYS.svg" ]; then
  echo "@LOGOS@$SYS.svg"; exit 0
fi

# En dernier ressort, l'icône du carrousel : petite et monochrome, mais mieux
# qu'une place vide.
for BASE in $BASES; do
  A="$BASE/$THEME/data/arts/systems_assets"
  [ -d "$A" ] || continue
  if [ -f "$A/$SYS-icon_filled.svg" ]; then echo "$A/$SYS-icon_filled.svg"; exit 0; fi
  PREMIER=$(ls "$A" 2>/dev/null | grep "^$SYS-" | head -1)
  if [ -n "$PREMIER" ]; then echo "$A/$PREMIER"; exit 0; fi
done
'''


COLLECTE = r'''
PS=$(cat /proc/[0-9]*/cmdline 2>/dev/null | tr '\0' '\n' | grep -v __jeedom)
__jeedom_presence() { echo "$PS" | grep -c "$1" ; }
b64() { if command -v base64 >/dev/null 2>&1; then base64; else openssl enc -base64; fi }
echo "version=$(head -1 /recalbox/recalbox.version 2>/dev/null)"
echo "arch=$(head -1 /recalbox/recalbox.arch 2>/dev/null)"
echo "hostname=$(hostname 2>/dev/null)"
echo "uptime=$(cut -d' ' -f1 /proc/uptime 2>/dev/null)"
echo "cpustat=$(head -1 /proc/stat 2>/dev/null)"
echo "meminfo=$(awk '/^MemTotal:|^MemAvailable:/{printf "%s ", $2}' /proc/meminfo 2>/dev/null)"
echo "disk=$(df -k /recalbox/share 2>/dev/null | tail -1 | awk '{print $2" "$3" "$4}')"
echo "temp=$(cat /sys/class/thermal/thermal_zone0/temp 2>/dev/null)"
echo "volume=$(grep -E '^[ ]*audio\.volume[ ]*=' @CONF@ 2>/dev/null | head -1 | cut -d= -f2 \
    | tr -d ' ')"
echo "musique=$(grep -E '^[ ]*audio\.bgmusic[ ]*=' @CONF@ 2>/dev/null | head -1 | cut -d= -f2 \
    | tr -d ' ')"
echo "ip=$(ip -4 addr show scope global 2>/dev/null | awk '/inet /{print $2}' | cut -d/ -f1 \
    | head -1)"
echo "frontend=$(__jeedom_presence '[e]mulationstation')"
echo "emulateur_actif=$(__jeedom_presence '[e]mulatorlauncher')"
echo "kodi=$(__jeedom_presence '[k]odi')"
echo "relais=$(__jeedom_presence '[j]eedom-recalbox')"
BL=$(ls /sys/class/backlight 2>/dev/null | head -1)
if [ -n "$BL" ]; then
  echo "luminosite=$(cat /sys/class/backlight/$BL/brightness 2>/dev/null)"
  echo "luminosite_max=$(cat /sys/class/backlight/$BL/max_brightness 2>/dev/null)"
fi
# Le matériel : la carte de la borne se reconnaît à ce qu'elle expose.
CARTE=""
LEDS=$(ls /sys/class/leds 2>/dev/null | grep -c '^aio_')
[ "$LEDS" -gt 0 ] && CARTE="All-in-One"
[ -z "$CARTE" ] && ls /proc/device-tree 2>/dev/null | grep -qi rgbdual && CARTE="RGB Dual"
[ -z "$CARTE" ] && ls /proc/device-tree 2>/dev/null | grep -qi jamma && CARTE="JAMMA"
[ -z "$CARTE" ] && ls /dev/ 2>/dev/null | grep -qi jvs && CARTE="JVS"
echo "carte=$CARTE"
echo "leds_luminosite=$(cat /sys/class/leds/aio_p1_b1_1/brightness 2>/dev/null)"
echo "leds_index=$(cat /sys/class/leds/aio_p1_b1_1/multi_index 2>/dev/null)"
# La musique en cours. EmulationStation la joue lui-même, sans l'annoncer :
# mais il tient son fichier ouvert, et ce fichier porte ses étiquettes.
MUS=""
for p in /proc/[0-9]*; do
    grep -qa emulationstation "$p/cmdline" 2>/dev/null || continue
    M=$(ls -l "$p/fd" 2>/dev/null \
        | grep -oE "/[^ ]*\.(mp3|ogg|flac|wav)|/[^ ]*\.music/\.cache/[a-f0-9]+" \
        | head -1)
    [ -n "$M" ] && MUS="$M" && break
done
echo "musique_fichier=$MUS"
[ -n "$MUS" ] && echo "musique_tag=$(tail -c 128 "$MUS" 2>/dev/null | b64 | tr -d '\n')"
# Les étiquettes de tête, elles, sont là dès les premiers octets : un morceau
# encore en cours de téléchargement n'a pas encore sa fin.
[ -n "$MUS" ] && echo "musique_tete=$(head -c 1400 "$MUS" 2>/dev/null | b64 | tr -d '\n')"
# La playlist distante nomme ses fichiers d'après le md5 que sa liste
# annonce : l'entrée correspondante porte le titre, l'artiste et l'album,
# là où le fichier lui-même n'a parfois aucune étiquette de titre.
case "$MUS" in
  */.cache/*)
    LISTE="${MUS%/.cache/*}/.list"
    [ -f "$LISTE" ] && echo "musique_liste=$(tr '\n' ' ' < "$LISTE" | sed 's/},{/}\n{/g' \
        | grep -F "\"${MUS##*/}\"" | head -1 | b64 | tr -d '\n')"
    ;;
esac
# Toutes les LEDs d'un coup : un seul grep plutôt que trois lectures
# par bouton, et les retours à la ligne aplatis pour tenir sur une ligne.
echo "leds_etat=$(grep -H '' /sys/class/leds/aio_*/brightness \
    /sys/class/leds/aio_*/multi_intensity 2>/dev/null \
    | tr '\n' ';')"
# Le compte RetroAchievements de la console. Son mot de passe reste
# chez elle : le plugin n'en a pas besoin et ne le lit pas.
echo "ra_actif=$(grep -E '^[ ]*global\.retroachievements[ ]*=' @CONF@ 2>/dev/null | head -1 \
    | cut -d= -f2 | tr -d ' ')"
echo "ra_pseudo=$(grep -E '^[ ]*global\.retroachievements\.username[ ]*=' @CONF@ 2>/dev/null \
    | head -1 | cut -d= -f2 | tr -d ' ')"
echo "ra_hardcore=$(grep -E '^[ ]*global\.retroachievements\.hardcore[ ]*=' @CONF@ 2>/dev/null \
    | head -1 | cut -d= -f2 | tr -d ' ')"
echo "leds=$LEDS"
echo "manettes=$(ls /dev/input/js* 2>/dev/null | wc -l)"
# La dernière capture d'écran. Les dossiers partagés se remplissent de
# fichiers qui n'en sont pas — vignettes Synology, Thumbs.db — d'où le
# filtre sur l'extension.
echo "capture=$(ls -t /recalbox/share/screenshots/*.png \
    /recalbox/share/screenshots/*.jpg 2>/dev/null \
    | head -1)"
# Le nom des manettes : « AllInOneP1 », « 8BitDo SN30 Pro »… Le bouton
# d'alimentation et les prises HDMI sont aussi des entrées : on les écarte.
# Les manettes sans fil annoncent leur niveau comme une batterie, avec
# « scope=Device » : c'est ce qui les distingue de la batterie d'un
# portable, sur les Recalbox installées sur PC.
for b in /sys/class/power_supply/*; do
    [ -d "$b" ] || continue
    [ "$(cat "$b/scope" 2>/dev/null)" = "Device" ] || continue
    echo "batterie=$(basename "$b")|$(cat "$b/capacity" 2>/dev/null) \
|$(cat "$b/status" 2>/dev/null)|$(cat "$b/model_name" 2>/dev/null)"
done
echo "manettes_noms=$(grep -E '^N: Name' /proc/bus/input/devices 2>/dev/null | cut -d'"' -f2 \
    | grep -viE 'hdmi|pwr_button|power button|headset|gpio' | tr '\n' '|')"
# L'alimentation du Pi. Le bit 0 dit « sous-tension maintenant », le bit 1
# « bridé par la chaleur », et les bits 16-17 gardent la trace des
# incidents depuis le démarrage. C'est la panne la plus courante d'une
# borne, et la plus difficile à voir de loin.
echo "throttled=$(vcgencmd get_throttled 2>/dev/null | cut -d= -f2)"
echo "reseau=$(ip -o -4 route get 1.1.1.1 2>/dev/null | grep -oE 'dev [a-z0-9]+' | cut -d' ' -f2)"
echo "reseau_debit=$(cat /sys/class/net/$(ip -o -4 route get 1.1.1.1 2>/dev/null \
    | grep -oE 'dev [a-z0-9]+' | cut -d' ' -f2)/speed 2>/dev/null)"
echo "ssid=$(iwgetid -r 2>/dev/null)"
echo "maj_branche=$(grep -E '^[ ]*updates\.type[ ]*=' @CONF@ 2>/dev/null | head -1 \
    | cut -d= -f2 | tr -d ' ')"
echo "maj_active=$(grep -E '^[ ]*updates\.enabled[ ]*=' @CONF@ 2>/dev/null | head -1 \
    | cut -d= -f2 | tr -d ' ')"
echo "modele=$(tr -d '\0' < /proc/device-tree/model 2>/dev/null)"
# Le niveau de patron tient dans la saveur de la clé ; la clé elle-même n'a
# rien à faire dans Jeedom.
echo "patron=$(grep -oE 'PATRON-FLAVOR-[A-Z0-9-]+' @CONF@ 2>/dev/null | head -1 \
    | sed 's/PATRON-FLAVOR-//')"
echo "musique_volume=$(grep -E '^[ ]*audio\.music\.volume[ ]*=' @CONF@ 2>/dev/null | head -1 \
    | cut -d= -f2 | tr -d ' ')"
echo "etat=$(b64 < /tmp/es_state.inf 2>/dev/null | tr -d '\n')"
'''.replace('@CONF@', CONF_RECALBOX)


# Le bouton n du joueur est la LED b<n>, tout simplement : c'est ce que dit le
# câblage d'une carte All-in-One, mesuré code par code — le bouton qui envoie
# 304 (le premier) allume aio_p1_b1, celui qui envoie 305 allume b2, etc.
#
# Le script de palette de Recalbox, lui, écrit ses couleurs dans l'ordre
# « 3 4 5 1 2 6 » : c'est sa façon de ranger la palette, pas le câblage de la
# carte. Suivre cet ordre à la lecture décalerait les touches.
# Le sujet s'écrit sans barre oblique initiale, mais la documentation de
# Recalbox en montre une : on écoute les deux, un abonnement de plus ne coûte
# rien et aucun événement ne se perd.
# Combien de fiches de jeu garder en mémoire : une ludothèque en compte des
# dizaines de milliers, mais le défilement des clips repasse sur les mêmes.
MEMOIRE_FICHES = 300

# Recalbox tient trois cent seize logos, fabricants d'arcade et systèmes
# virtuels compris. Les garder tous en mémoire coûte quelques kilo-octets et
# épargne autant d'allers-retours ; la marge couvre les thèmes plus fournis.
MEMOIRE_LOGOS = 500

# Les logos des systèmes vivent hors du partage — dans le dossier que le
# frontend interroge, et dans les thèmes livrés avec Recalbox : le relais doit
# pouvoir lire les deux.
LOGOS_RECALBOX = '/recalbox/system/resources/logos/'
THEMES_INSTALLES = '/recalbox/share_init/system/.emulationstation/themes/'

# Ce qu'un événement du frontend renseigne à lui seul.
CHAMPS_DU_JEU = ('etat', 'jeu_en_cours', 'jeu', 'systeme', 'systeme_id',
                 'emulateur', 'core', 'chemin_rom', 'image', 'jeu_developpeur',
                 'jeu_editeur', 'jeu_genre', 'jeu_region', 'jeu_joueurs',
                 'jeu_favori', 'jeu_video')

ETATS_ANNONCES = {
    'shutdown': {'etat': 'Extinction'},
    'reboot': {'etat': 'Redémarrage'},
    'quit': {'etat': 'Frontend arrêté'},
    'sleep': {'etat': 'Veille'},
}

SUJETS = ('Recalbox/EmulationStation/EventJson',
          'Recalbox/EmulationStation/Event', '/Recalbox/EmulationStation/Event',
          'Recalbox/WebAPI/SystemInfo')

# Ce que l'action annonce de l'état du frontend, quand celui-ci ne le dit
# pas lui-même : le JSON du bus donne l'action, pas l'état.
ETAT_SELON_ACTION = {
    'rungame': 'playing',
    'rundemo': 'demo',
    'endgame': 'selected',
    'enddemo': 'selected',
    'gamelistbrowsing': 'selected',
    'startgameclip': 'selected',
    'stopgameclip': 'selected',
    'systembrowsing': 'selected',
    'start': 'selected',
    'wakeup': 'selected',
}

# Le bus publie ses mesures chaque seconde : Jeedom n'a pas besoin de les
# recevoir à ce rythme, et son historique encore moins. On n'en retient
# qu'une toutes les quinze secondes — deux fois plus souvent que le relevé
# par SSH, et la température d'une machine ne saute pas en quinze secondes.
REPOS_MESURES = 15

ORDRE_BOUTONS = ('b1', 'b2', 'b3', 'b4', 'b5', 'b6', 'select', 'start')


COMPOSANTES = ('red', 'green', 'blue')


def ordre_composantes(annonce):
    """Dans quel ordre lire multi_intensity.

    Le pilote All-in-One d'origine annonce « red green blue » alors que ses
    WS2812B sont câblées vert, rouge, bleu : l'annonce est connue pour
    mentir, et le panneau de la borne applique déjà cette correction
    (userscripts/panneau-allinone/couleurs.py). On fait de même — sans quoi
    un bouton rouge s'afficherait vert.

    Un pilote corrigé annonce « green red blue » : on le croit, et le
    résultat est le même.
    """
    noms = (annonce or '').split()
    if sorted(noms) != sorted(COMPOSANTES) or tuple(noms) == COMPOSANTES:
        return (1, 0, 2)
    return tuple(COMPOSANTES.index(nom) for nom in noms)


def _texte_id3v2(bloc, cadre):
    """Le contenu d'un cadre ID3v2 (TIT2, TPE1…), ou une chaîne vide.

    On avance de cadre en cadre depuis l'en-tête : quatre lettres, la
    taille, deux drapeaux, puis le texte, précédé de son encodage.
    """
    if len(bloc) < 20 or bloc[:3] != b'ID3':
        return ''
    version = bloc[3]
    position = 10
    while position + 10 <= len(bloc):
        nom = bloc[position:position + 4]
        if not nom.isalnum():
            return ''
        octets = bloc[position + 4:position + 8]
        if version >= 4:
            # Tailles « synchsafe » : sept bits utiles par octet.
            taille = 0
            for octet in octets:
                taille = (taille << 7) | (octet & 0x7F)
        else:
            taille = int.from_bytes(octets, 'big')
        debut = position + 10
        if taille <= 0 or debut + taille > len(bloc):
            return ''
        if nom == cadre:
            donnees = bloc[debut:debut + taille]
            encodage = donnees[0] if donnees else 0
            texte = donnees[1:]
            if encodage == 1:
                valeur = texte.decode('utf-16', 'replace')
            elif encodage == 2:
                valeur = texte.decode('utf-16-be', 'replace')
            elif encodage == 3:
                valeur = texte.decode('utf-8', 'replace')
            else:
                valeur = texte.decode('latin-1', 'replace')
            return valeur.split('\x00')[0].strip()
        position = debut + taille
    return ''


def _titre_liste(entree_b64):
    """Le morceau tel que la liste de lecture le décrit.

    Recalbox met sa playlist en cache sous le md5 que sa liste annonce ;
    l'entrée dit le titre et l'artiste, même quand le fichier n'a pas
    d'étiquette de titre. Les titres y sont souvent numérotés et préfixés
    du nom de l'artiste : « 16 Cartridge 1987 - Balrog Theme » devient
    « Balrog Theme — Cartridge 1987 ».
    """
    if not entree_b64:
        return ''
    try:
        entree = json.loads(base64.b64decode(entree_b64).decode('utf-8', 'replace'))
    except Exception:
        return ''
    titre = (entree.get('name') or '').strip()
    artiste = (entree.get('artist') or '').strip()
    if not titre:
        return artiste
    titre = re.sub(r'^\d{1,3}[\s.\-_]+', '', titre)
    if artiste:
        titre = re.sub(r'^' + re.escape(artiste) + r'\s*[-–—]\s*', '', titre)
    titre = titre.strip(' -–—')
    if not titre:
        return artiste
    if artiste and artiste.lower() not in titre.lower():
        return titre + ' — ' + artiste
    return titre


def musique_en_cours(tag_b64, chemin='', tete_b64='', liste_b64=''):
    """
    Le titre joué, lu dans les étiquettes du fichier.

    Un MP3 porte souvent un bloc ID3v1 dans ses cent vingt-huit derniers
    octets : « TAG », puis le titre, l'artiste et l'album sur trente
    caractères chacun. Faute d'étiquette, le nom du fichier fait l'affaire —
    sauf pour la playlist distante, dont les fichiers sont nommés par un
    hachage qui ne dirait rien à personne.
    """
    # La liste de lecture d'abord : c'est la seule source qui nomme à coup
    # sûr un morceau de la playlist distante.
    depuis_liste = _titre_liste(liste_b64)
    if depuis_liste:
        return depuis_liste

    # Puis les étiquettes de tête : un morceau en cours de téléchargement
    # n'a pas encore sa fin, et donc pas d'ID3v1.
    if tete_b64:
        try:
            tete = base64.b64decode(tete_b64)
        except Exception:
            tete = b''
        titre = _texte_id3v2(tete, b'TIT2')
        artiste = _texte_id3v2(tete, b'TPE1')
        if titre:
            return titre + (' — ' + artiste if artiste else '')
        if artiste:
            return artiste

    if tag_b64:
        try:
            brut = base64.b64decode(tag_b64)
        except Exception:
            brut = b''
        if len(brut) >= 128 and brut[-128:-125] == b'TAG':
            bloc = brut[-128:]

            def champ(debut, longueur):
                valeur = bloc[debut:debut + longueur]
                valeur = valeur.split(b'\x00')[0]
                return valeur.decode('utf-8', 'replace').strip()

            titre, artiste = champ(3, 30), champ(33, 30)
            if titre:
                return titre + (' — ' + artiste if artiste else '')
    nom = os.path.basename(chemin or '')
    if nom and not re.fullmatch(r'[0-9a-f]{16,}', nom):
        return os.path.splitext(nom)[0]
    return ''


# Ce que le Pi met dans get_throttled : les bits bas disent l'instant, les
# bits hauts gardent la trace depuis le démarrage.
ENNUIS = ((0, 'sous-tension'), (1, 'bridé par la chaleur'),
          (2, 'fréquence limitée'), (3, 'trop chaud'))


def etat_alimentation(brut):
    """Ce que vaut l'alimentation, en français.

    Une borne qui redémarre sans raison est presque toujours une borne mal
    alimentée : le Pi le sait et le dit, encore faut-il le lui demander.
    """
    brut = (brut or '').strip()
    if not brut:
        return ''
    try:
        drapeaux = int(brut, 16)
    except ValueError:
        return ''
    if drapeaux == 0:
        return 'Correcte'
    maintenant = [texte for bit, texte in ENNUIS if drapeaux & (1 << bit)]
    if maintenant:
        return 'Alerte : ' + ', '.join(maintenant)
    autrefois = [texte for bit, texte in ENNUIS if drapeaux & (1 << (bit + 16))]
    if autrefois:
        return 'Correcte, mais a déjà été ' + autrefois[0] + ' depuis le démarrage'
    return 'Correcte'


def etat_batteries(lignes):
    """Ce que disent les manettes sans fil de leur niveau.

    Une ligne par batterie : nom|niveau|état|modèle. On retient le plus bas
    — c'est celui-là qui coupera la partie — et on nomme les manettes en
    peine, s'il y en a.
    """
    niveaux = []
    for ligne in lignes:
        morceaux = (ligne or '').split('|')
        if len(morceaux) < 2:
            continue
        niveau = nombre(morceaux[1])
        if niveau is None:
            continue
        nom = (morceaux[3] if len(morceaux) > 3 else '').strip() or morceaux[0].strip()
        charge = (morceaux[2] if len(morceaux) > 2 else '').strip().lower() == 'charging'
        niveaux.append((int(niveau), nom, charge))
    if not niveaux:
        # Pas de manette sans fil : la commande reste vide, ce qui se
        # comprend mieux qu'un zéro.
        return {}
    niveaux.sort()
    detail = ', '.join('%s %d %%%s' % (nom, niveau, ' (en charge)' if charge else '')
                       for niveau, nom, charge in niveaux)
    return {'manettes_batterie': niveaux[0][0], 'manettes_batterie_detail': detail}


FICHE_VIDE = {'jeu_description': '', 'jeu_annee': 0, 'jeu_note': 0}


def lire_fiche(sortie):
    """Ce que le gamelist dit d'un jeu, prêt pour Jeedom.

    La date s'y écrit « 19870101T000000 » et la note entre 0 et 1 : on en
    tire une année, et une note sur cinq comme en affichent les frontends.
    """
    ligne = (sortie or '').strip().splitlines()
    ligne = ligne[-1] if ligne else ''
    try:
        brut = json.loads(ligne) if ligne.startswith('{') else {}
    except ValueError:
        brut = {}
    fiche = dict(FICHE_VIDE)
    fiche['jeu_description'] = brut.get('desc') or ''
    annee = re.match(r'(\d{4})', brut.get('date') or '')
    if annee and 1950 < int(annee.group(1)) < 2100:
        fiche['jeu_annee'] = int(annee.group(1))
    note = nombre(brut.get('note'))
    if note is not None and 0 <= note <= 1:
        fiche['jeu_note'] = round(note * 5, 1)
    return fiche


def heure_locale(instant):
    """Un instant, écrit comme Jeedom écrit ses dates."""
    return datetime.datetime.fromtimestamp(instant).strftime('%Y-%m-%d %H:%M:%S')


def duree_lisible(secondes):
    """Un délai dit comme on le dirait : « 6 heures », « 3 jours »."""
    secondes = int(secondes)
    if secondes <= 0:
        return 'terminé'
    if secondes < 3600:
        minutes = max(1, secondes // 60)
        return '%d minute%s' % (minutes, 's' if minutes > 1 else '')
    if secondes < 86400:
        heures = secondes // 3600
        return '%d heure%s' % (heures, 's' if heures > 1 else '')
    jours = secondes // 86400
    return '%d jour%s' % (jours, 's' if jours > 1 else '')


def lire_challenge(sortie, maintenant=None):
    """Le challenge Recalbox, prêt pour Jeedom.

    La borne donne une date de fin en temps universel et un classement de
    cent joueurs ; on en tire ce qui s'affiche — le temps qu'il reste, où
    nous en sommes, et les premiers du classement.
    """
    ligne = (sortie or '').strip().splitlines()
    ligne = ligne[-1] if ligne else ''
    if not ligne.startswith('{'):
        return {}
    try:
        brut = json.loads(ligne)
    except ValueError:
        return {}
    if not brut.get('nom'):
        return {}

    joueurs, rang = int(brut.get('joueurs') or 0), int(brut.get('rang') or 0)
    valeurs = {
        'challenge_nom': brut.get('nom') or '',
        'challenge_jeu': brut.get('jeu') or '',
        'challenge_joueurs': joueurs,
        'challenge_rang': rang,
        'challenge_score': int(brut.get('score') or 0),
        'challenge_ggs': int(brut.get('ggs') or 0),
        'challenge_top': json.dumps(brut.get('top') or [], separators=(',', ':')),
    }

    fin = brut.get('fin') or ''
    if fin:
        try:
            # « 2026-09-20T21:59:00.000Z » : du temps universel, que Python
            # d'avant 3.11 ne lit pas avec son Z.
            quand = datetime.datetime.strptime(fin[:19], '%Y-%m-%dT%H:%M:%S')
            quand = quand.replace(tzinfo=datetime.timezone.utc)
            reste = (quand - (maintenant or datetime.datetime.now(datetime.timezone.utc)))
            valeurs['challenge_restant'] = duree_lisible(reste.total_seconds())
        except ValueError:
            valeurs['challenge_restant'] = ''

    if rang <= 0:
        valeurs['challenge_resume'] = 'Pas encore joué'
    else:
        # « #12 » plutôt que « 12e » : un ordinal ne se traduit pas en
        # remplaçant des mots, et le croisillon se lit dans toutes les
        # langues.
        valeurs['challenge_resume'] = '#%d sur %d, %s points' % (
            rang, joueurs,
            '{:,}'.format(valeurs['challenge_score']).replace(',', ' '))
    return valeurs


def lire_genre(brut):
    """Le genre du jeu, débarrassé de ses redites.

    Le frontend le donne du plus large au plus précis, virgule après
    virgule : « Action,Sport / Multisports,Sport ». On garde les termes qui
    apportent quelque chose.
    """
    morceaux = [m.strip() for m in (brut or '').split(',') if m.strip()]
    gardes = []
    for morceau in morceaux:
        if any(morceau.lower() in autre.lower() for autre in morceaux if autre != morceau):
            continue
        if morceau not in gardes:
            gardes.append(morceau)
    return ' · '.join(gardes)


def couleurs_leds(brut, annonce=None):
    """
    La couleur de chaque touche, telle qu'elle éclaire vraiment.

    Une LED de la carte porte sa teinte dans multi_intensity et son allumage
    dans brightness : une belle couleur à luminosité zéro reste éteinte. On
    multiplie donc l'une par l'autre.

    Les boutons portent deux LEDs, de même couleur : on n'en garde qu'une.
    """
    lignes = {}
    for entree in (brut or '').split(';'):
        chemin, _, valeur = entree.partition(':')
        if not chemin.startswith('/sys/class/leds/'):
            continue
        morceaux = chemin[len('/sys/class/leds/'):].split('/')
        if len(morceaux) != 2:
            continue
        lignes.setdefault(morceaux[0], {})[morceaux[1]] = valeur.strip()

    ordre = ordre_composantes(annonce)

    def couleur(nom):
        """La teinte de la touche, ou « off » si elle est éteinte.

        On ne multiplie pas la teinte par la luminosité : une LED à moitié
        allumée deviendrait une pastille presque noire, illisible. La
        teinte se montre telle quelle, et l'extinction se dit à part."""
        led = lignes.get(nom)
        if not led:
            return None
        try:
            allumee = int(led.get('brightness', '0')) > 0
            rvb = [int(c) for c in led.get('multi_intensity', '').split()]
        except ValueError:
            return None
        if len(rvb) != 3:
            return None
        if not allumee:
            return 'off'
        rouge, vert, bleu = (rvb[ordre[0]], rvb[ordre[1]], rvb[ordre[2]])
        return '#%02x%02x%02x' % tuple(max(0, min(255, c)) for c in (rouge, vert, bleu))

    touches = {}
    for joueur in ('1', '2'):
        rangee = []
        for bouton in ORDRE_BOUTONS:
            trouvee = couleur('aio_p%s_%s_1' % (joueur, bouton))
            if trouvee is not None:
                rangee.append(trouvee)
        if rangee:
            touches['p' + joueur] = rangee
    hotkey = couleur('aio_hotkey_1')
    if hotkey is not None:
        touches['hk'] = hotkey
    return touches


def absolu(chemin, systeme, racine=None):
    """
    Un chemin de gamelist, ramené à son adresse réelle.

    Ils s'y écrivent relativement au dossier du système, tantôt avec « ./ »,
    tantôt sans — et parfois en absolu.
    """
    chemin = (chemin or '').strip()
    if not chemin or chemin.startswith('/'):
        return chemin
    if chemin.startswith('./'):
        chemin = chemin[2:]
    return '%s/%s/%s' % (racine or CHEMIN_ROMS, systeme, chemin)


# Ce qui peut revenir plusieurs fois dans un relevé, et se range en liste :
# une console peut avoir plusieurs manettes sans fil.
CLES_MULTIPLES = {'batterie': 'batteries'}


def lire_collecte(sortie):
    """Les lignes clé=valeur du relevé, en dictionnaire."""
    brut = {}
    for ligne in sortie.splitlines():
        if '=' not in ligne:
            continue
        cle, _, valeur = ligne.partition('=')
        cle, valeur = cle.strip(), valeur.strip()
        if cle in CLES_MULTIPLES:
            brut.setdefault(CLES_MULTIPLES[cle], []).append(valeur)
        else:
            brut[cle] = valeur
    return brut


def etat_selon_json(charge):
    """L'événement JSON du bus, rendu sous la forme du fichier d'état.

    Le frontend publie deux fois le même événement : un mot seul sur
    « …/Event », et tout ce qu'il sait sur « …/EventJson ». Le second dit
    le jeu, son système, ses médias et ses métadonnées — de quoi se passer
    d'aller relire /tmp/es_state.inf sur la console.

    On le ramène aux clés du fichier d'état pour n'avoir qu'une seule
    traduction à entretenir.
    """
    try:
        donnees = json.loads(charge)
    except (ValueError, TypeError):
        return {}
    if not isinstance(donnees, dict):
        return {}
    action = str(donnees.get('Action') or '')
    systeme = donnees.get('System') or {}
    jeu = donnees.get('Game') or {}
    emulateur = jeu.get('SelectedEmulator') or systeme.get('DefaultEmulator') or {}

    etat = {'Action': action, 'State': ETAT_SELON_ACTION.get(action, 'selected')}
    for cle, valeur in (
            ('ActionData', donnees.get('Parameter')),
            ('System', systeme.get('System')),
            ('SystemId', systeme.get('SystemId')),
            ('Emulator', emulateur.get('Emulator')),
            ('Core', emulateur.get('Core')),
            ('Game', jeu.get('Game')),
            ('GamePath', jeu.get('GamePath')),
            ('ImagePath', jeu.get('ImagePath')),
            ('BoxPath', jeu.get('BoxPath')),
            ('VideoPath', jeu.get('VideoPath')),
            ('Developer', jeu.get('Developer')),
            ('Publisher', jeu.get('Publisher')),
            ('Players', jeu.get('Players')),
            ('Region', jeu.get('Region')),
            ('Genre', jeu.get('Genre')),
            ('Favorite', jeu.get('Favorite')),
            ('IsFolder', jeu.get('IsFolder'))):
        if valeur is None:
            continue
        if isinstance(valeur, bool):
            valeur = '1' if valeur else '0'
        etat[cle] = str(valeur)
    return etat


def lire_es_state(b64):
    """Le fichier d'état du frontend, encodé en base64 par le relevé."""
    if not b64:
        return {}
    try:
        texte = base64.b64decode(b64).decode('utf-8', 'replace')
    except Exception:
        return {}
    etat = {}
    for ligne in texte.splitlines():
        ligne = ligne.strip()
        if not ligne or ligne.startswith('#') or '=' not in ligne:
            continue
        cle, _, valeur = ligne.partition('=')
        etat[cle.strip()] = valeur.strip()
    return etat


# ---------------------------------------------------------------------------
# Les ordres, écrits une fois pour toutes
# ---------------------------------------------------------------------------

# Recalbox fournit recalbox-es-swissknife, qui arrête proprement l'émulateur
# puis le frontend avant de couper la machine — c'est lui qu'on préfère. Les
# replis servent aux variantes où il n'existe pas (ou plus) : mieux vaut un
# arrêt brutal qu'une commande qui ne fait rien.
SWISSKNIFE = '/recalbox/scripts/recalbox-es-swissknife'

ORDRES = {
    'arreter': '''
        if [ -x %(sk)s ]; then %(sk)s --shutdown & exit 0; fi
        (shutdown -h now || poweroff || halt) >/dev/null 2>&1 &
    ''',
    'redemarrer': '''
        if [ -x %(sk)s ]; then %(sk)s --emukill >/dev/null 2>&1; fi
        sync
        (reboot || shutdown -r now) >/dev/null 2>&1 &
    ''',
    'quitter_jeu': '''
        if [ -x %(sk)s ]; then %(sk)s --emukill; fi
        pkill -f '[e]mulatorlauncher'
        pkill retroarch
        # Kodi n'est pas un émulateur : le lanceur de Recalbox ne l'arrête
        # pas. Sans cette ligne, une borne partie sur Kodi n'en revient que
        # manette en main. Un SIGTERM le referme proprement, et le frontend,
        # resté derrière, reprend la main tout seul.
        pkill -TERM -x kodi.bin
        # N'avoir rien à arrêter n'est pas un échec : pkill sort en 1 quand il
        # ne tue personne, et l'ordre serait rapporté comme une erreur.
        exit 0
    ''',
    'redemarrer_frontend': '''
        SVC=$(ls /etc/init.d/S*emulationstation* 2>/dev/null | head -1)
        if [ -n "$SVC" ] && [ -x "$SVC" ]; then
            ("$SVC" restart >/dev/null 2>&1 &)
            exit 0
        fi
        pkill emulationstation
        exit 0
    ''',
    'lancer_kodi': '''
        if [ -x %(sk)s ] && %(sk)s --kodi >/dev/null 2>&1; then exit 0; fi
        (kodi-standalone || kodi) >/dev/null 2>&1 &
    ''',
}


def ordre_volume(valeur):
    """Le volume, réglé à chaud et écrit dans recalbox.conf pour qu'il survive
    au redémarrage (c'est là que le frontend le relit)."""
    v = max(0, min(100, int(valeur)))
    return '''
        V=%(v)d
        if [ -x /recalbox/scripts/recalbox-config.sh ]; then
            /recalbox/scripts/recalbox-config.sh volume $V >/dev/null 2>&1
        fi
        amixer -M set Master $V%% >/dev/null 2>&1 \
            || amixer set Master $V%% >/dev/null 2>&1 \
            || amixer set PCM $V%% >/dev/null 2>&1 || true
        if grep -qE '^[ ]*audio\\.volume[ ]*=' %(conf)s 2>/dev/null; then
            sed -i "s/^[ ]*audio\\.volume[ ]*=.*/audio.volume=$V/" %(conf)s
        else
            echo "audio.volume=$V" >> %(conf)s
        fi
    ''' % {'v': v, 'conf': CONF_RECALBOX}


def ordre_luminosite(valeur):
    """Luminosité en pour-cent, convertie dans l'échelle du rétroéclairage."""
    v = max(0, min(100, int(valeur)))
    return '''
        BL=$(ls /sys/class/backlight 2>/dev/null | head -1)
        [ -z "$BL" ] && echo "aucun rétroéclairage pilotable" && exit 1
        MAX=$(cat /sys/class/backlight/$BL/max_brightness)
        echo $(( %(v)d * MAX / 100 )) > /sys/class/backlight/$BL/brightness
    ''' % {'v': v}


def ordre_ecran(allume):
    """Allumage ou extinction de l'écran : rétroéclairage d'abord, HDMI ensuite.

    Toutes les bornes n'ont ni l'un ni l'autre : un Raspberry Pi 5 ne
    connaît plus « vcgencmd display_power », et une borne d'arcade n'a pas
    de rétroéclairage pilotable. Le dire vaut mieux que de rapporter un
    succès qui n'a rien éteint — c'est déjà ce que fait le réglage de la
    luminosité.
    """
    return '''
        fait=0
        BL=$(ls /sys/class/backlight 2>/dev/null | head -1)
        if [ -n "$BL" ] && echo %(bl)d > "/sys/class/backlight/$BL/bl_power" 2>/dev/null; then
            fait=1
        fi
        if command -v vcgencmd >/dev/null 2>&1; then
            # La commande répond « display_power=1 » quand elle est servie,
            # et une erreur quand le micrologiciel ne la connaît pas.
            reponse=$(vcgencmd display_power %(on)d 2>&1)
            case "$reponse" in *display_power=*) fait=1 ;; esac
        fi
        [ "$fait" = "1" ] || { echo "cette borne n'a pas d'écran pilotable"; exit 1; }
        exit 0
    ''' % {'bl': 0 if allume else 4, 'on': 1 if allume else 0}


def ordre_leds_allumer(pourcent):
    """Allume les LEDs des boutons, ou les éteint quand on passe zéro."""
    valeur = max(0, min(255, int(round(float(pourcent) * 255 / 100))))
    return ORDRE_LEDS_ALLUMER % {'leds': LEDS, 'v': valeur, 'p': int(pourcent)}


def ordre_leds_couleur(couleur):
    """
    Une couleur unie sur tous les boutons.

    Les LEDs sont des RGB : leur teinte tient dans multi_intensity, et
    brightness décide si elles s'allument. Une couleur sans lumière ne se
    verrait pas, alors on les rallume au passage.
    """
    texte = str(couleur or '').strip().lstrip('#')
    if len(texte) == 3:
        texte = ''.join(c * 2 for c in texte)
    rvb = None
    if len(texte) == 6:
        try:
            rvb = [int(texte[i:i + 2], 16) for i in (0, 2, 4)]
        except ValueError:
            rvb = None
    if rvb is None:
        morceaux = str(couleur or '').replace(',', ' ').split()
        if len(morceaux) != 3:
            raise RuntimeError('couleur attendue en #RRGGBB ou « 255 0 0 »')
        try:
            rvb = [max(0, min(255, int(m))) for m in morceaux]
        except ValueError:
            raise RuntimeError('couleur illisible : %s' % couleur)
    return ORDRE_LEDS_COULEUR % {'leds': LEDS, 'r': rvb[0], 'v': rvb[1], 'b': rvb[2]}


def ordre_leds_systeme(systeme):
    """Rend aux boutons les couleurs d'une console, par le script de Recalbox."""
    nom = str(systeme or '').strip().lower()
    if not nom or not nom.replace('-', '').replace('_', '').isalnum():
        raise RuntimeError('système attendu, par exemple « snes » ou « neogeo »')
    return ORDRE_LEDS_SYSTEME % {'script': PALETTE_AIO, 'sys': shlex.quote(nom)}


def ordre_leds_clignoter(fois=3):
    """Un clignotement, pour qu'un scénario se voie depuis l'autre bout de la
    pièce. Les LEDs retrouvent ensuite l'état où on les a prises."""
    fois = max(1, min(10, int(fois or 3)))
    return ORDRE_LEDS_CLIGNOTER % {'leds': LEDS, 'n': fois}


def chemins_gamelist(contenu):
    """Les chemins de ROMs d'un gamelist, tels qu'on peut les tirer au sort.

    On ne garde que les fichiers : un gamelist décrit aussi ses dossiers,
    et lancer un dossier ne mène nulle part. Les noms de jeux passent par
    le XML — « Astérix & Obélix » s'y écrit avec une entité.
    """
    chemins = []
    for brut in re.findall(r'<path>(.*?)</path>', contenu or '', re.S):
        chemin = unescape(brut).strip()
        if not chemin or '.' not in os.path.basename(chemin):
            continue
        chemins.append(chemin)
    return chemins


def ordre_lancer_jeu(systeme, rom, racine=None):
    """
    Lance un jeu sans passer par le frontend : on arrête ce qui tourne, puis
    on appelle le lanceur de Recalbox (emulatorlauncher), celui-là même
    qu'EmulationStation utilise. Son chemin change d'une version de Python à
    l'autre, d'où la recherche.

    Le frontend n'est pas prévenu, et c'est la limite de l'exercice : sur
    Recalbox 11 il garde l'écran, l'émulateur lancé dans son dos ne l'obtient
    pas et ressort aussitôt. On ne peut pas le lui demander non plus — ses
    sujets MQTT n'émettent que des événements, et son API n'a pas de route de
    lancement. L'ordre échoue alors franchement, plutôt que d'annoncer un
    lancement qui n'a pas eu lieu.
    """
    if not rom:
        raise RuntimeError('aucun jeu indiqué')
    racine = racine or CHEMIN_ROMS
    rom = rom.strip()
    if not rom.startswith('/'):
        rom = racine + '/' + rom.lstrip('/')
    if not systeme:
        # « snes/Super Mario.smc » : le système est le dossier sous roms/.
        reste = rom[len(racine):].strip('/') if rom.startswith(racine) else ''
        systeme = reste.split('/')[0] if '/' in reste else ''
    if not systeme:
        raise RuntimeError('système introuvable pour : %s' % rom)
    return r'''
        [ -f %(rom)s ] || { echo "jeu introuvable"; exit 1; }
        if [ -x %(sk)s ]; then %(sk)s --emukill >/dev/null 2>&1; fi
        LANCEUR=$(command -v emulatorlauncher 2>/dev/null)
        if [ -z "$LANCEUR" ]; then
            for f in /usr/lib/python*/site-packages/configgen/emulatorlauncher.py \
                     /usr/lib/python*/site-packages/configgen/emulatorlauncher.pyc \
                     /usr/bin/emulatorlauncher.py; do
                [ -f "$f" ] && LANCEUR="python3 $f" && break
            done
        fi
        [ -z "$LANCEUR" ] && { echo "lanceur de jeux introuvable"; exit 1; }

        # Recalbox 11 réclame l'émulateur et son core, en plus du système et
        # du jeu : sans eux le lanceur répond son mode d'emploi et rien ne
        # démarre. Le choix de l'utilisateur, dans recalbox.conf, passe
        # d'abord ; à défaut on demande au frontend, qui tient la liste des
        # systèmes et de leurs émulateurs.
        CONF=/recalbox/share/system/recalbox.conf
        EMU=$(sed -n "s/^%(sys_brut)s\.emulator=//p" "$CONF" 2>/dev/null | tail -1 | tr -d '\r')
        CORE=$(sed -n "s/^%(sys_brut)s\.core=//p" "$CONF" 2>/dev/null | tail -1 | tr -d '\r')
        if { [ -z "$EMU" ] || [ -z "$CORE" ]; } && command -v python3 >/dev/null 2>&1; then
            DEFAUTS=$(JEEDOM_SYS=%(sys)s python3 - <<'__JEEDOM_PY'
import json
import os
import urllib.request

voulu = os.environ.get('JEEDOM_SYS') or ''
try:
    with urllib.request.urlopen('http://127.0.0.1:81/api/systems', timeout=4) as reponse:
        systemes = json.loads(reponse.read().decode('utf-8', 'replace')).get('systems') or []
except Exception:
    systemes = []
for systeme in systemes:
    if systeme.get('name') != voulu:
        continue
    for choix in (systeme.get('emulators') or []):
        if choix.get('emulator') and choix.get('core'):
            print(choix['emulator'] + ' ' + choix['core'])
            break
    break
__JEEDOM_PY
)
            [ -z "$EMU" ] && EMU=$(echo "$DEFAUTS" | cut -d' ' -f1)
            [ -z "$CORE" ] && CORE=$(echo "$DEFAUTS" | cut -d' ' -f2)
        fi
        # Ces deux-là voyagent sans guillemets vers le lanceur : on n'y
        # laisse passer que ce qu'un nom d'émulateur contient.
        case "$EMU$CORE" in *[!A-Za-z0-9_.+-]*) EMU=""; CORE="" ;; esac
        # Recalbox 9 et 10 se contentaient du système et du jeu : on ne les
        # prive pas de lancement faute d'avoir trouvé l'émulateur. Si le
        # lanceur en exige un, il le dira, et on le rapportera.
        SUPPL=""
        [ -n "$EMU" ] && [ -n "$CORE" ] && SUPPL="-emulator $EMU -core $CORE"

        command -v setsid >/dev/null 2>&1 && DETACHE=setsid || DETACHE=
        : > /tmp/jeedom-recalbox-lancement.log
        # Pas de sh -c ici : le chemin du jeu vient de l'utilisateur, et une
        # seconde traversée du shell y ferait vivre un $(...) ou un backtick.
        nohup $DETACHE $LANCEUR -system %(sys)s -rom %(rom)s $SUPPL \
            >/tmp/jeedom-recalbox-lancement.log 2>&1 &
        # Le lanceur rend la main aussitôt : on lui laisse le temps
        # d'échouer, plutôt que d'annoncer un lancement qui n'a pas eu lieu.
        # Un jeu qui démarre vraiment ne laisse pas de code de sortie ; un
        # émulateur qui n'obtient pas l'écran en laisse un tout de suite.
        sleep 3
        ECHEC=$(grep -E "^(Error:|Process exitcode: [1-9])" \
                     /tmp/jeedom-recalbox-lancement.log 2>/dev/null | tail -1)
        if [ -n "$ECHEC" ]; then
            echo "le lanceur a échoué : $ECHEC"
            exit 1
        fi
        echo "lancement demandé${SUPPL:+ : $EMU/$CORE}"
    ''' % {'sk': SWISSKNIFE, 'sys': shlex.quote(systeme), 'sys_brut': systeme,
           'rom': shlex.quote(rom)}


# ---------------------------------------------------------------------------
# Jeedom
# ---------------------------------------------------------------------------

class Jeedom:
    """Regroupe les changements et les poste par paquets.

    Un relevé change souvent plusieurs valeurs à la fois, et un événement du
    frontend en entraîne d'autres dans la foulée : on attend un quart de
    seconde pour les envoyer ensemble plutôt qu'en rafale."""

    def __init__(self, url, apikey):
        self.url = url
        self.apikey = apikey
        self.file = queue.Queue()
        self.dernier_refus = 0
        threading.Thread(target=self._boucle, daemon=True, name='envoi').start()

    def signaler(self, eq_id, valeurs):
        if valeurs:
            self.file.put((eq_id, valeurs))

    def _refus(self, retour):
        """Jeedom a répondu autre chose que « ok » : ce n'est pas passager.

        Une clé d'API régénérée pendant que le démon tourne le laisse poster
        dans le vide indéfiniment, et le plugin paraît mort sans que rien ne
        le dise. On le journalise en erreur — un avertissement ne se voit pas
        au niveau par défaut — mais une fois par minute seulement, sans quoi
        le journal ne contiendrait plus que cela.
        """
        maintenant = time.time()
        if maintenant - self.dernier_refus < 60:
            return
        self.dernier_refus = maintenant
        if 'autoris' in retour.lower():
            log.error("Jeedom refuse la clé d'API du démon : elle a sans doute été "
                      "régénérée depuis son démarrage. Relancez le démon depuis la "
                      "page du plugin.")
        else:
            log.error('Jeedom a refusé les valeurs : %s', retour)

    def _boucle(self):
        while True:
            eq_id, valeurs = self.file.get()
            paquet = {eq_id: dict(valeurs)}
            time.sleep(REGROUPEMENT)
            while not self.file.empty():
                autre_id, autres = self.file.get_nowait()
                paquet.setdefault(autre_id, {}).update(autres)
            corps = json.dumps({
                'apikey': self.apikey,
                'events': [{'eqId': k, 'values': v} for k, v in paquet.items()],
            }).encode('utf-8')
            try:
                req = urllib.request.Request(
                    self.url, data=corps, headers={'Content-Type': 'application/json'})
                with urllib.request.urlopen(req, timeout=10) as rep:
                    retour = rep.read(200).decode('utf-8', 'replace').strip()
                if retour != 'ok':
                    self._refus(retour)
                else:
                    if self.dernier_refus:
                        log.info('Jeedom accepte de nouveau les valeurs')
                        self.dernier_refus = 0
                    log.debug('envoyé à Jeedom : %s', paquet)
            except Exception as exc:
                log.error('impossible de joindre Jeedom (%s) : %s', self.url, exc)


# ---------------------------------------------------------------------------
# Une console
# ---------------------------------------------------------------------------

# Ce qu'une connexion SSH qui n'aboutit pas doit dire à l'utilisateur.
# Les bibliothèques répondent en anglais et par codes — « Authentication
# failed. », « [Errno -2] Name or service not known ». Sur la page d'un
# plugin, ce n'est pas une réponse : on nomme ce qui manque et où le
# corriger. Ces phrases voyagent telles quelles jusqu'à Jeedom, qui sait les
# traduire.
ECHEC_EMPREINTE = ("L'empreinte SSH de la console a changé. Si elle a été "
                   "réinstallée, utilisez « Oublier l'empreinte » ; sinon, "
                   "quelqu'un répond à sa place.")
ECHEC_MOTDEPASSE = ("Mot de passe refusé par la console. Celui du compte root "
                    "s'affiche dans RÉGLAGES RÉSEAU, sur la console.")
ECHEC_NOM = ("Ce nom est introuvable sur le réseau. Vérifiez son orthographe, "
             "ou indiquez l'adresse IP de la console.")
ECHEC_INJOIGNABLE = ("Aucune réponse sur le port SSH. La console est éteinte, "
                     "ou son SSH n'est pas activé : RÉGLAGES RÉSEAU, sur la "
                     "console.")


class EchecConnexion(RuntimeError):
    """Un échec de connexion, avec de quoi le redire dans une autre langue.

    Le message part en français — c'est celui du journal du démon — et le
    code voyage à côté, pour que Jeedom puisse afficher le sien.
    """

    def __init__(self, code, message):
        RuntimeError.__init__(self, message)
        self.code = code


def message_connexion(exc):
    """La raison d'un échec de connexion : un code, et la phrase qui va avec."""
    if isinstance(exc, paramiko.BadHostKeyException):
        return 'ssh_empreinte', ECHEC_EMPREINTE
    if isinstance(exc, paramiko.AuthenticationException):
        return 'ssh_motdepasse', ECHEC_MOTDEPASSE
    texte = str(exc)
    if isinstance(exc, socket.gaierror) or 'Name or service not known' in texte \
            or 'Temporary failure in name resolution' in texte:
        return 'ssh_nom', ECHEC_NOM
    if isinstance(exc, (socket.timeout, ConnectionRefusedError, OSError)) \
            or 'timed out' in texte or 'Unable to connect' in texte:
        return 'ssh_injoignable', ECHEC_INJOIGNABLE
    return '', texte


class Console:
    """Un thread, une console, une connexion SSH tenue ouverte."""

    def __init__(self, eq_id, config, jeedom, relais_modele, callback, apikey):
        self.eq_id = int(eq_id)
        self.nom = str(config.get('name') or '')
        self.etiquette = self.nom or 'console %s' % eq_id
        self.hote = str(config.get('hote') or '').strip()
        self.port = int(config.get('port') or 22)
        self.utilisateur = str(config.get('utilisateur') or 'root')
        self.motdepasse = str(config.get('motdepasse') or '')
        self.cle = str(config.get('cle') or '').strip()
        self.intervalle = max(5, int(config.get('intervalle') or 10))
        # Au repos, la console n'a rien d'urgent à dire : on l'interroge moins
        # souvent, et on retrouve la cadence vive dès qu'un jeu démarre.
        self.intervalle_repos = max(self.intervalle, int(config.get('intervalle_repos') or 0))
        self.mac = str(config.get('mac') or '').strip()
        # Une borne peut ranger ses jeux ailleurs : sur un disque, un partage.
        self.roms = str(config.get('roms') or '').strip().rstrip('/') or CHEMIN_ROMS
        # Quand recompter les jeux : tout de suite à la première session.
        self.compte_ludotheque = 0
        # Le challenge se relit toutes les cinq minutes.
        self.lecture_challenge = 0
        # Le bus de la console, quand elle le laisse écouter de loin.
        self.bus = None
        self.evenement_bus = None
        self.bus_bavard = False
        # Le début de la partie en cours, pour en donner la durée à la fin.
        self.debut_partie = None
        self.partie_en_cours = None
        # Les fiches déjà lues, et celle du jeu affiché en ce moment.
        self.fiches = {}
        self.fiche_affichee = None
        self.logos = {}
        self.logo_affiche = None
        self.relais_en_place = None
        self.mesures_bus = 0.0
        self.en_jeu = False
        self.relais_voulu = bool(int(config.get('relais') or 0))
        self.jeton = str(config.get('jeton') or '')
        self.jeedom = jeedom
        self.relais_modele = relais_modele
        self.callback = callback
        self.apikey = apikey

        self.client = None
        self.verrou = threading.Lock()      # une commande SSH à la fois
        self.fin = threading.Event()
        self.reveil = threading.Event()     # relevé immédiat après un ordre
        self.precedent = {}                 # dernières valeurs envoyées
        self.cpu_precedent = None           # (total, inactif) du dernier relevé
        self.fil = threading.Thread(target=self._boucle, daemon=True,
                                    name='console-%d' % self.eq_id)
        self.fil.start()

    def signature(self):
        return (self.hote, self.port, self.utilisateur, self.motdepasse, self.cle,
                self.intervalle, self.intervalle_repos, self.mac,
                '' if self.roms == CHEMIN_ROMS else self.roms,
                self.relais_voulu, self.jeton, self.nom)

    def tout_redire(self):
        """Oublie ce qu'on a déjà envoyé, pour tout renvoyer au prochain relevé.

        Jeedom vient de sauvegarder l'équipement : il peut avoir de nouvelles
        commandes, qui attendraient sans cela qu'une valeur change pour être
        renseignées — une couleur de touche stable n'arriverait jamais."""
        self.precedent = {}
        self.reveil.set()

    def arreter(self):
        self.fin.set()
        self.reveil.set()
        self.arreter_bus()
        self._fermer()

    def _fermer(self):
        client, self.client = self.client, None
        if client is not None:
            try:
                client.close()
            except Exception:
                pass

    # -- connexion ---------------------------------------------------------

    def _connecter(self):
        client = paramiko.SSHClient()
        # Première rencontre : on retient l'empreinte de la console. Ensuite,
        # si elle change, paramiko refuse la connexion — quelqu'un s'est mis
        # au milieu, ou la console a été réinstallée. Dans ce dernier cas,
        # « oublier l'empreinte » repart d'une page blanche.
        if CHEMIN_HOTES:
            try:
                client.load_host_keys(CHEMIN_HOTES)
            except IOError as exc:
                log.warning('empreintes SSH illisibles (%s) : %s', CHEMIN_HOTES, exc)
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        parametres = {
            'hostname': self.hote,
            'port': self.port,
            'username': self.utilisateur,
            'timeout': DELAI_SSH,
            'banner_timeout': DELAI_SSH,
            'auth_timeout': DELAI_SSH,
            'allow_agent': False,
            'look_for_keys': False,
        }
        if self.cle:
            parametres['key_filename'] = self.cle
            if self.motdepasse:
                parametres['passphrase'] = self.motdepasse
        else:
            parametres['password'] = self.motdepasse
        try:
            client.connect(**parametres)
        except Exception as exc:
            # On garde la raison d'origine dans le journal, et on ne rend à
            # l'appelant que la phrase qu'il peut montrer.
            log.debug('%s : connexion refusée (%s)', self.etiquette, exc)
            code, phrase = message_connexion(exc)
            raise EchecConnexion(code, phrase)
        transport = client.get_transport()
        if transport is not None:
            # Sans battement, une coupure réseau ne se voit qu'au relevé suivant,
            # et la socket peut rester ouverte sans rien porter.
            transport.set_keepalive(15)
        self.client = client
        log.info('%s : connecté en SSH (%s@%s:%d)', self.etiquette,
                 self.utilisateur, self.hote, self.port)

    def executer_shell(self, commande, timeout=DELAI_COMMANDE):
        """Exécute une commande sur la console et renvoie (code, sortie)."""
        with self.verrou:
            client = self.client
            if client is None:
                raise RuntimeError('console hors ligne')
            entree, sortie, erreur = client.exec_command(commande, timeout=timeout)
            texte = sortie.read().decode('utf-8', 'replace')
            details = erreur.read().decode('utf-8', 'replace')
            code = sortie.channel.recv_exit_status()
        if details.strip():
            log.debug('%s : sortie d\'erreur — %s', self.etiquette, details.strip()[:500])
        return code, (texte + details) if code != 0 else texte

    # -- relevé ------------------------------------------------------------

    def _boucle(self):
        attente = 0
        while not self.fin.is_set():
            try:
                self._connecter()
                attente = 0
                self._changer({'en_ligne': 1})
                self._session()
            except paramiko.BadHostKeyException as exc:
                log.error("%s : l'empreinte SSH de la console a changé. Si vous venez de la "
                          "réinstaller, utilisez « oublier l'empreinte » ; sinon, quelqu'un "
                          "répond à sa place. (%s)", self.etiquette, exc)
            except Exception as exc:
                log.warning('%s : %s', self.etiquette, exc)
            finally:
                self._fermer()
            if self.fin.is_set():
                break
            self._hors_ligne()
            delai = ATTENTE_RECONNEXION[min(attente, len(ATTENTE_RECONNEXION) - 1)]
            attente += 1
            self.reveil.wait(delai)
            self.reveil.clear()

    def _session(self):
        """Relevés en boucle, tant que la connexion tient."""
        self._ecouter_bus()
        self._regler_relais()
        self.compte_ludotheque = 0
        self.lecture_challenge = 0
        while not self.fin.is_set():
            code, sortie = self.executer_shell(COLLECTE)
            if code != 0 and not sortie.strip():
                raise RuntimeError('relevé sans réponse')
            brut = lire_collecte(sortie)
            # La ludothèque se compte à la première connexion, puis une fois
            # par heure : lire cent soixante gamelists prend du temps, et un
            # jeu ne s'ajoute pas tout seul entre deux relevés.
            if time.time() >= self.lecture_challenge:
                self._lire_challenge()
                self.lecture_challenge = time.time() + 300

            if time.time() >= self.compte_ludotheque:
                code_l, sortie_l = self.executer_shell(
                    LUDOTHEQUE.replace('@ROMS@', self.roms), timeout=120)
                if code_l == 0:
                    brut.update(lire_collecte(sortie_l))
                self.compte_ludotheque = time.time() + 3600
            valeurs = self._traduire(brut)
            self._suivre_la_fiche(valeurs, lire_es_state(brut.get('etat', '')))
            self._suivre_le_logo(valeurs)
            self.en_jeu = valeurs.get('jeu_en_cours') == 1
            attendu = self.evenement_bus
            if attendu:
                self.evenement_bus = None
                valeurs['dernier_evenement'] = attendu
                valeurs.update(ETATS_ANNONCES.get(attendu, {}))
            self._changer(valeurs)
            self._regler_relais(brut)
            self.reveil.wait(self.intervalle if self.en_jeu else self.intervalle_repos)
            self.reveil.clear()

    def arreter_bus(self):
        if self.bus is not None:
            self.bus.arreter()
            self.bus = None

    def _hors_ligne(self):
        """Une console éteinte ne garde pas l'affichage de sa dernière partie."""
        self.cpu_precedent = None
        self.logo_affiche = None
        self._changer({
            'en_ligne': 0,
            'etat': 'Hors ligne',
            'jeu_en_cours': 0,
            'frontend': 0,
            'jeu': '',
            'systeme': '',
            'systeme_id': '',
            'systeme_logo': '',
            'emulateur': '',
            'core': '',
            'chemin_rom': '',
            'image': '',
            'jeu_developpeur': '',
            'jeu_editeur': '',
            'jeu_genre': '',
            'jeu_region': '',
            'jeu_joueurs': 0,
            'jeu_favori': 0,
            'jeu_video': '',
        })

    def _traduire(self, brut, etat_es=None):
        """Du relevé brut aux valeurs que Jeedom affiche.

        L'état du frontend vient du fichier relevé sur la console, ou tout
        fait du bus quand celui-ci le publie en JSON.
        """
        valeurs = {'en_ligne': 1}
        if etat_es is None:
            etat_es = lire_es_state(brut.get('etat', ''))

        frontend = nombre(brut.get('frontend'), 0) or 0
        kodi = nombre(brut.get('kodi'), 0) or 0
        emulateur_actif = nombre(brut.get('emulateur_actif'), 0) or 0
        action = (etat_es.get('Action') or '').lower()
        etat_brut = (etat_es.get('State') or '').lower()

        if kodi > 0:
            etat = 'Kodi'
        elif frontend < 1:
            etat = 'Frontend arrêté'
        elif action == 'sleep':
            etat = 'Veille'
        elif etat_brut in ETATS:
            etat = ETATS[etat_brut]
        elif emulateur_actif > 0:
            etat = ETATS['playing']
        else:
            etat = 'Menus'

        valeurs['etat'] = etat
        valeurs['frontend'] = 1 if frontend > 0 else 0
        valeurs['jeu_en_cours'] = 1 if (etat_brut == 'playing' or emulateur_actif > 0) else 0
        valeurs['jeu'] = etat_es.get('Game', '')
        valeurs['systeme'] = etat_es.get('System', '')
        valeurs['systeme_id'] = etat_es.get('SystemId', '')
        valeurs['emulateur'] = etat_es.get('Emulator', '')
        valeurs['core'] = etat_es.get('Core', '')
        valeurs['chemin_rom'] = etat_es.get('GamePath', '')
        # La boîte plutôt que la capture : c'est ce qu'on reconnaît d'un jeu.
        valeurs['image'] = (etat_es.get('BoxPath', '') or etat_es.get('ImagePath', '')
                            or etat_es.get('ThumbnailPath', ''))
        valeurs['jeu_developpeur'] = etat_es.get('Developer', '')
        valeurs['jeu_editeur'] = etat_es.get('Publisher', '')
        valeurs['jeu_genre'] = lire_genre(etat_es.get('Genre', ''))
        # « eu,us » se lit mal : on l'écrit comme on le dirait.
        regions = [r.strip().upper() for r in (etat_es.get('Region') or '').split(',') if r.strip()]
        valeurs['jeu_region'] = ' · '.join(regions)
        joueurs = nombre(etat_es.get('Players'))
        valeurs['jeu_joueurs'] = int(joueurs) if joueurs is not None else 0
        valeurs['jeu_favori'] = 1 if (etat_es.get('Favorite') or '0').strip() == '1' else 0
        valeurs['jeu_video'] = etat_es.get('VideoPath', '')

        for cle, logical in (('version', 'version'), ('hostname', 'hostname'), ('ip', 'ip'),
                             ('carte', 'carte'), ('modele', 'modele')):
            if brut.get(cle):
                valeurs[logical] = brut[cle]

        # Une borne sans carte ni manette répondrait 0 : la valeur compte.
        for cle in ('leds', 'manettes'):
            nombre_lu = nombre(brut.get(cle))
            if nombre_lu is not None:
                valeurs[cle] = int(nombre_lu)

        valeurs.update(etat_batteries(brut.get('batteries') or []))

        if brut.get('capture') is not None:
            valeurs['capture'] = brut['capture'].strip()

        if brut.get('manettes_noms') is not None:
            noms = [n.strip() for n in brut['manettes_noms'].split('|') if n.strip()]
            valeurs['manettes_noms'] = ', '.join(noms)

        if brut.get('throttled') is not None:
            valeurs['alimentation'] = etat_alimentation(brut['throttled'])

        if brut.get('reseau') is not None:
            interface = brut['reseau'].strip()
            debit = nombre(brut.get('reseau_debit'))
            ssid = (brut.get('ssid') or '').strip()
            if not interface:
                lecture = ''
            elif ssid:
                lecture = 'Wi-Fi (%s)' % ssid
            elif interface.startswith('wl'):
                lecture = 'Wi-Fi'
            elif debit and debit >= 1000:
                lecture = 'Ethernet gigabit'
            elif debit:
                lecture = 'Ethernet %d Mb/s' % int(debit)
            else:
                lecture = 'Ethernet'
            valeurs['reseau'] = lecture

        if brut.get('maj_branche') is not None:
            branche = brut['maj_branche'].strip()
            actives = (brut.get('maj_active') or '1').strip() != '0'
            valeurs['maj_branche'] = (branche.title() if branche else '') + \
                ('' if actives else ' (désactivées)')

        for cle in ('systemes', 'jeux'):
            compte = nombre(brut.get(cle))
            if compte is not None:
                valeurs[cle] = int(compte)

        if brut.get('patron') is not None:
            saveur = brut['patron'].strip()
            valeurs['patron'] = saveur.replace('-', ' ').title() if saveur else ''

        volume_musique = nombre(brut.get('musique_volume'))
        if volume_musique is not None:
            valeurs['musique_volume'] = int(volume_musique)

        uptime = nombre(brut.get('uptime'))
        if uptime is not None:
            valeurs['uptime'] = int(uptime)

        temp = nombre(brut.get('temp'))
        if temp is not None:
            # Le noyau écrit des millidegrés ; certaines cartes, des degrés.
            valeurs['temperature'] = round(temp / 1000.0 if temp > 200 else temp, 1)

        cpu = self._charge_cpu(brut.get('cpustat', ''))
        if cpu is not None:
            valeurs['cpu'] = cpu

        morceaux = brut.get('meminfo', '').split()
        if len(morceaux) >= 2:
            total, dispo = nombre(morceaux[0]), nombre(morceaux[1])
            if total and dispo is not None:
                valeurs['memoire'] = round(100.0 * (total - dispo) / total, 1)

        morceaux = brut.get('disk', '').split()
        if len(morceaux) >= 3:
            total, utilise, libre = (nombre(m) for m in morceaux[:3])
            if total:
                valeurs['disque_utilise'] = round(100.0 * utilise / total, 1)
                valeurs['disque_libre'] = round(libre / 1048576.0, 1)

        volume = nombre(brut.get('volume'))
        if volume is not None:
            valeurs['volume'] = int(volume)
        if brut.get('musique') != '':
            valeurs['musique'] = 1 if brut.get('musique') in ('1', 'true', 'True') else 0

        if brut.get('ra_pseudo') is not None:
            valeurs['ra_pseudo'] = brut['ra_pseudo']
        if brut.get('ra_actif') is not None:
            valeurs['ra_actif'] = 1 if brut['ra_actif'] in ('1', 'true', 'True') else 0
        if brut.get('ra_hardcore') is not None:
            valeurs['ra_hardcore'] = 1 if brut['ra_hardcore'] in ('1', 'true', 'True') else 0

        if brut.get('musique_fichier') is not None:
            valeurs['musique_titre'] = musique_en_cours(brut.get('musique_tag'),
                                                        brut.get('musique_fichier'),
                                                        brut.get('musique_tete'),
                                                        brut.get('musique_liste'))

        touches = couleurs_leds(brut.get('leds_etat'), brut.get('leds_index'))
        if touches:
            valeurs['leds_couleurs'] = json.dumps(touches, separators=(',', ':'))

        leds_lum = nombre(brut.get('leds_luminosite'))
        if leds_lum is not None:
            valeurs['leds_luminosite'] = int(round(leds_lum * 100 / 255))

        lum, lum_max = nombre(brut.get('luminosite')), nombre(brut.get('luminosite_max'))
        if lum is not None and lum_max:
            valeurs['luminosite'] = int(round(100.0 * lum / lum_max))

        # Le bus publie température et charge à la seconde : quand il est à
        # l'écoute, le relevé n'a pas à les redire — deux sources pour une
        # même courbe la feraient osciller sans rien apprendre.
        if self.bus is not None and self.bus.connecte:
            valeurs.pop('temperature', None)
            valeurs.pop('cpu', None)

        return valeurs

    def _charge_cpu(self, ligne):
        """Charge instantanée, calculée entre deux relevés à partir de /proc/stat."""
        morceaux = ligne.split()
        if len(morceaux) < 5 or not morceaux[0].startswith('cpu'):
            return None
        try:
            chiffres = [int(m) for m in morceaux[1:]]
        except ValueError:
            return None
        total = sum(chiffres)
        inactif = chiffres[3] + (chiffres[4] if len(chiffres) > 4 else 0)
        precedent, self.cpu_precedent = self.cpu_precedent, (total, inactif)
        if precedent is None:
            return None
        dt, di = total - precedent[0], inactif - precedent[1]
        if dt <= 0:
            return None
        return round(max(0.0, min(100.0, 100.0 * (dt - di) / dt)), 1)

    def _changer(self, valeurs):
        """N'envoie que ce qui a bougé, et pas pour trois fois rien."""
        a_envoyer = {}
        for logical, valeur in valeurs.items():
            ancienne = self.precedent.get(logical)
            if ancienne is not None and isinstance(valeur, float):
                seuil = SEUIL_TEMP if logical == 'temperature' else SEUIL_POURCENT
                if abs(valeur - ancienne) < seuil:
                    continue
            elif ancienne == valeur:
                continue
            self.precedent[logical] = valeur
            a_envoyer[logical] = valeur
        self.jeedom.signaler(self.eq_id, a_envoyer)

    def _tirer_un_jeu(self, systeme=''):
        """Un jeu au hasard, sur un système donné ou sur toute la ludothèque.

        Le tirage se fait ici et non sur la console : le shell de Recalbox
        n'a pas toujours de quoi tirer au sort, et rapatrier la liste des
        chemins d'un système coûte moins qu'il n'y paraît.
        """
        systeme = (systeme or '').strip().strip('/')
        if '/' in systeme or '..' in systeme:
            raise RuntimeError('système invalide')
        if systeme:
            liste = '%s/%s/gamelist.xml' % (self.roms, systeme)
        else:
            code, sortie = self.executer_shell(
                'ls -1 %s/*/gamelist.xml 2>/dev/null' % shlex.quote(self.roms), timeout=30)
            listes = [ligne.strip() for ligne in sortie.splitlines()
                      if ligne.strip().endswith('.xml')]
            if not listes:
                raise RuntimeError('aucune ludothèque trouvée sur la console')
            liste = random.choice(listes)
            systeme = liste.split('/')[-2]

        code, sortie = self.executer_shell(
            "grep -o '<path>[^<]*</path>' %s 2>/dev/null" % shlex.quote(liste), timeout=30)
        chemins = chemins_gamelist(sortie)
        if not chemins:
            raise RuntimeError('aucun jeu dans %s' % systeme)
        return systeme, absolu(random.choice(chemins), systeme, self.roms)

    def _lire_challenge(self):
        """Le challenge en cours, tel que la borne le garde."""
        try:
            code, sortie = self.executer_shell(CHALLENGE, timeout=30)
        except Exception as exc:
            log.debug('%s : challenge — %s', self.etiquette, exc)
            return
        valeurs = lire_challenge(sortie)
        if valeurs:
            self._changer(valeurs)

    # -- le chronomètre ----------------------------------------------------

    def _fiche_du_jeu(self, etat_es):
        """La description du jeu affiché, lue dans son gamelist.

        Le frontend fait défiler ses clips et change de jeu toutes les trente
        secondes : chaque fiche lue est gardée en mémoire, et un jeu qui
        repasse ne coûte plus rien. La lecture elle-même s'arrête au jeu
        trouvé — six dixièmes de seconde sur un gamelist de dix méga-octets.
        """
        rom = (etat_es.get('GamePath') or '').strip()
        systeme = (etat_es.get('SystemId') or '').strip()
        if not rom or not systeme or '/' in systeme:
            return dict(FICHE_VIDE)
        if rom in self.fiches:
            return dict(self.fiches[rom])
        liste = '%s/%s/gamelist.xml' % (self.roms, systeme)
        # Par l'environnement, et non recopiés dans le code : un titre de
        # jeu porte des apostrophes, des parenthèses et des esperluettes.
        commande = 'export JEEDOM_ROM=%s JEEDOM_LISTE=%s\n%s' % (
            shlex.quote(rom), shlex.quote(liste), FICHE)
        try:
            code, sortie = self.executer_shell(commande, timeout=60)
        except Exception as exc:
            log.debug('%s : fiche du jeu — %s', self.etiquette, exc)
            return {}
        fiche = lire_fiche(sortie)
        if len(self.fiches) >= MEMOIRE_FICHES:
            # La plus ancienne s'en va : un dictionnaire garde l'ordre.
            self.fiches.pop(next(iter(self.fiches)))
        self.fiches[rom] = fiche
        return dict(fiche)

    def _chronometre(self, nom, etat_es=None):
        """Ce que l'événement apprend sur la durée de la partie.

        La borne ne tient plus de statistiques de jeu — Recalbox 11 a
        cessé d'écrire `playcount` dans ses gamelists. Mais elle annonce le
        début et la fin de chaque partie : il suffit de regarder l'heure.
        Jeedom historise le reste.
        """
        # Une démonstration n'est pas une partie : le frontend en lance tout
        # seul, et les compter remplirait le palmarès de jeux que personne
        # n'a touchés.
        if nom == 'rungame':
            etat_es = etat_es or {}
            self.debut_partie = time.time()
            self.partie_en_cours = {'jeu': etat_es.get('Game', ''),
                                    'systeme': etat_es.get('System', ''),
                                    'systeme_id': etat_es.get('SystemId', '')}
            return {}
        if nom in ('endgame', 'shutdown', 'reboot', 'quit'):
            debut, self.debut_partie = self.debut_partie, None
            partie, self.partie_en_cours = self.partie_en_cours, None
            if debut is None:
                return {}
            fin = time.time()
            minutes = round((fin - debut) / 60.0, 1)
            # Une partie d'une poignée de secondes, c'est un jeu lancé puis
            # quitté aussitôt : la compter fausserait les moyennes.
            if minutes < 0.5:
                return {}
            # Une ligne par partie dans l'historique de Jeedom : de quoi tenir
            # un palmarès — quel jeu, quand, combien de temps — sans rien
            # garder ailleurs.
            releve = dict(partie or {})
            releve.update({'debut': heure_locale(debut), 'fin': heure_locale(fin),
                           'minutes': minutes})
            return {'duree_partie': minutes,
                    'partie_terminee': json.dumps(releve, ensure_ascii=False,
                                                  separators=(',', ':'))}
        return {}

    def _logo_du_systeme(self, systeme_id):
        """Le logo du système affiché, cherché sur la console.

        Le carrousel des menus et les systèmes virtuels — Favoris, Tous les
        jeux, Derniers joués — n'ont pas de jaquette à montrer : c'est leur
        logo qu'on attend à la place. Il vient du thème, sous un nom qui
        dépend du système, de la région et de la langue, ou du dossier de
        logos de Recalbox quand le thème ne dessine pas ce système-là.

        Renvoie le chemin trouvé, une chaîne vide si ce système n'a pas de
        logo, ou None si la console n'a pas répondu — le premier cas se
        retient, le second se redemandera.
        """
        systeme = (systeme_id or '').strip()
        # Le nom part dans un shell — protégé par shlex.quote, mais on refuse
        # tout de même ce qu'un identifiant de système ne porte jamais : une
        # barre oblique, une espace, un caractère de commande. Certains en
        # portent d'autres — « arcade-manufacturer-data—east » a un tiret
        # cadratin —, et les écarter leur coûterait leur logo.
        if not systeme or len(systeme) > 64 or re.search(r'[\s/\\\x00-\x1f]', systeme):
            return ''
        if systeme in self.logos:
            return self.logos[systeme]
        bloc = LOGO.replace('@LOGOS@', LOGOS_RECALBOX) \
                   .replace('@THEMES@', THEMES_INSTALLES.rstrip('/'))
        commande = 'export JEEDOM_SYSTEME=%s\n%s' % (shlex.quote(systeme), bloc)
        try:
            code, sortie = self.executer_shell(commande, timeout=30)
        except Exception as exc:
            log.debug('%s : logo du système — %s', self.etiquette, exc)
            return None
        if code != 0:
            return None
        chemin = (sortie or '').strip().split('\n')[0].strip()
        if not chemin.startswith('/'):
            chemin = ''
        if len(self.logos) >= MEMOIRE_LOGOS:
            self.logos.pop(next(iter(self.logos)))
        self.logos[systeme] = chemin
        return chemin

    def _suivre_le_logo(self, valeurs):
        """Le logo suit le système affiché, et ne se cherche qu'au changement."""
        systeme = valeurs.get('systeme_id')
        if systeme is None or systeme == self.logo_affiche:
            return
        logo = self._logo_du_systeme(systeme)
        if logo is None:
            # La console n'a pas répondu : ne pas figer là-dessus, le relevé
            # suivant redemandera.
            return
        self.logo_affiche = systeme
        valeurs['systeme_logo'] = logo

    def _suivre_la_fiche(self, valeurs, etat_es):
        """La description suit le jeu que la tuile montre.

        On ne relit la fiche que lorsque le jeu change : entre deux clips,
        le relevé repasse sans rien demander au gamelist.
        """
        chemin = valeurs.get('chemin_rom', '')
        if chemin == self.fiche_affichee:
            return
        self.fiche_affichee = chemin
        valeurs.update(self._fiche_du_jeu(etat_es))

    def _partie_commencee(self, etat_es):
        """Ce qu'un début de partie apprend, au-delà du chronomètre.

        « Jeu » suit la sélection : dans les menus, il change à chaque clip
        que le frontend fait défiler. « Jeu de la partie » ne bouge que
        lorsqu'on joue pour de bon, et reste ensuite sur la dernière partie
        — c'est celui qu'on veut voir dans un historique ou une
        notification. Une démonstration n'en est pas une.
        """
        fiche = self._fiche_du_jeu(etat_es).get('jeu_description', '')  # figée
        return {'jeu_partie': (etat_es.get('Game') or '').strip(),
                'partie_description': fiche}

    # -- le bus de la console ----------------------------------------------

    def _ecouter_bus(self):
        """S'abonne au bus MQTT de la console, s'il se laisse écouter.

        Les Recalbox récentes ouvrent leur bus sur le réseau : Jeedom peut
        alors entendre les événements du frontend sans que le plugin ait à
        déposer quoi que ce soit sur la console.
        """
        if self.bus is not None or not self.relais_voulu:
            return
        self.bus = bus_mqtt.Bus(self.hote, SUJETS, self._message_bus,
                                self._lien_bus, identite='jeedom-recalbox-%s' % self.eq_id,
                                etiquette=self.etiquette)
        self.bus.start()
        # On lui laisse le temps de se présenter : sans quoi on poserait un
        # relais pour le retirer trois secondes plus tard.
        fin = time.time() + 4
        while time.time() < fin and not self.bus.connecte:
            time.sleep(0.2)

    def _message_bus(self, sujet, charge):
        """Ce que le bus annonce : un événement du frontend, ou des mesures."""
        if sujet.endswith('EventJson'):
            self.bus_bavard = True
            self._evenement_du_bus(etat_selon_json(charge))
        elif sujet.endswith('EmulationStation/Event'):
            # Le même événement arrive en deux exemplaires, un mot seul et
            # sa version détaillée : inutile de traiter les deux.
            if self.bus_bavard:
                return
            nom = (charge or '').strip()
            if nom:
                # Le relevé qui suit lira le fichier d'état : l'événement
                # seul ne dit pas quel jeu démarre.
                self.evenement_bus = nom
                self.reveil.set()
        elif sujet.endswith('WebAPI/SystemInfo'):
            self._mesures_du_bus(charge)

    def _evenement_du_bus(self, etat_es):
        """Un événement détaillé : le jeu change dans Jeedom sans attendre.

        Le relevé suivant est tout de même demandé — les couleurs des
        touches changent d'un jeu à l'autre, et elles se lisent sur la
        console.
        """
        nom = etat_es.get('Action', '')
        if not nom:
            return
        log.debug('%s : événement %s (%s)', self.etiquette, nom,
                  etat_es.get('Game', ''))
        valeurs = {'dernier_evenement': nom}
        brut = {'frontend': '1', 'kodi': '0',
                'emulateur_actif': '1' if etat_es.get('State') == 'playing' else '0'}
        traduit = self._traduire(brut, etat_es)
        if etat_es.get('Game') or etat_es.get('GamePath'):
            for cle in CHAMPS_DU_JEU:
                valeurs[cle] = traduit.get(cle, '')
        else:
            # Le carrousel des systèmes n'annonce que son action : ni jeu, ni
            # jaquette. Le survol des menus alterne les deux annonces, et
            # réécrire les champs du jeu avec ce vide effacerait la boîte que
            # l'annonce précédente venait d'afficher.
            valeurs['etat'] = traduit.get('etat', '')
            valeurs['jeu_en_cours'] = traduit.get('jeu_en_cours', 0)
            # Le système survolé voyage dans le paramètre de l'événement.
            survole = etat_es.get('System') or etat_es.get('ActionData') or ''
            if survole:
                valeurs['systeme'] = survole
        valeurs.update(ETATS_ANNONCES.get(nom, {}))
        valeurs.update(self._chronometre(nom, etat_es))
        if nom == 'rungame':
            valeurs.update(self._partie_commencee(etat_es))
        self._changer(valeurs)
        self.reveil.set()

    def _lien_bus(self, connecte):
        if connecte:
            log.info('%s : bus de la console à l\'écoute', self.etiquette)
        else:
            log.info('%s : bus de la console hors de portée', self.etiquette)
        self.reveil.set()

    def _mesures_du_bus(self, charge):
        """Température et charge, telles que la console les publie.

        Chaque seconde, ce qui est bien plus que ce dont Jeedom a besoin :
        on ne retient que ce qui a bougé.
        """
        try:
            donnees = json.loads(charge)
        except ValueError:
            return
        temperatures = (donnees.get('temperature') or {}).get('temperatures') or []
        temperature = nombre(temperatures[0]) if temperatures else None
        coeurs = [nombre((c.get('consumption') or [None])[0])
                  for c in (donnees.get('cpus') or {}).values()]
        coeurs = [c for c in coeurs if c is not None]
        cpu = round(sum(coeurs) / len(coeurs), 1) if coeurs else None

        maintenant = time.time()
        if maintenant - self.mesures_bus < REPOS_MESURES:
            return

        valeurs = {}
        if temperature is not None:
            valeurs['temperature'] = round(temperature, 1)
        if cpu is not None:
            valeurs['cpu'] = cpu
        if valeurs:
            self.mesures_bus = maintenant
            self._changer(valeurs)

    # -- le relais posé sur la console -------------------------------------

    def _regler_relais(self, brut=None):
        """Le relais n'a de raison d'être que si le bus reste hors de portée.

        Ce fichier-là appartient au plugin : il le pose quand il en a besoin,
        et le retire quand il n'en a plus. Rien d'autre sur la console n'est
        touché.
        """
        direct = self.bus is not None and self.bus.connecte
        voulu = self.relais_voulu and not direct
        if voulu != self.relais_en_place:
            if voulu:
                self._poser_relais()
            else:
                self._supprimer_relais()
                if direct:
                    log.info('%s : événements pris directement sur le bus, '
                             'le relais est retiré', self.etiquette)
            self.relais_en_place = voulu
        elif voulu and brut is not None and brut.get('relais', '0') == '0':
            # Le frontend a redémarré, ou quelqu'un a tué le script.
            self._lancer_relais()

    # -- le relais posé sur la console -------------------------------------

    def _contenu_relais(self):
        return (self.relais_modele
                .replace('@URL@', self.callback)
                .replace('@TOKEN@', self.jeton)
                .replace('@EQID@', str(self.eq_id)))

    def _arreter_relais(self):
        """Arrête le relais en deux temps, et en deux commandes.

        D'abord par le numéro de processus qu'il note en démarrant. Ensuite
        au motif, pour le cas où ce fichier aurait disparu — et ces deux
        ordres ne peuvent pas voyager ensemble : `pkill -f` lit les lignes de
        commande, il trouverait le nom du relais dans celle du shell qui
        l'exécute et tuerait son propre porteur. D'où aussi la classe de
        caractères dans le motif, qui l'empêche de se reconnaître."""
        self.executer_shell('kill "$(cat %s 2>/dev/null)" 2>/dev/null; exit 0' % PID_RELAIS)
        self.executer_shell("pkill -f 'jeedom-reca[l]box' >/dev/null 2>&1; exit 0")

    def _supprimer_relais(self):
        self._arreter_relais()
        self.executer_shell('rm -f %s; exit 0' % shlex.quote(CHEMIN_RELAIS))

    def _poser_relais(self):
        """Dépose (ou retire) le script qui écoute le bus MQTT de la console.

        Il est nommé « (permanent) » : le frontend le relance de lui-même à
        chaque démarrage. On l'écrit seulement s'il a changé, pour ne pas
        user la carte SD à chaque reconnexion."""
        try:
            if not self.relais_voulu:
                self._supprimer_relais()
                return
            voulu = self._contenu_relais()
            with self.verrou:
                if self.client is None:
                    return
                sftp = self.client.open_sftp()
                try:
                    try:
                        with sftp.open(CHEMIN_RELAIS, 'r') as f:
                            actuel = f.read().decode('utf-8', 'replace')
                    except IOError:
                        actuel = ''
                    if actuel != voulu:
                        with sftp.open(CHEMIN_RELAIS, 'w') as f:
                            f.write(voulu)
                        sftp.chmod(CHEMIN_RELAIS, 0o755)
                        log.info('%s : relais d\'événements installé', self.etiquette)
                        change = True
                    else:
                        change = False
                finally:
                    sftp.close()
            if change:
                self._arreter_relais()
            self._lancer_relais()
        except Exception as exc:
            log.warning('%s : relais d\'événements — %s', self.etiquette, exc)

    def _lancer_relais(self):
        """Le frontend ne lance les scripts permanents qu'à son démarrage : on
        n'attend pas le prochain pour que les événements remontent."""
        self.executer_shell(
            'cat /proc/[0-9]*/cmdline 2>/dev/null | tr "\\0" "\\n" '
            '| grep -v __jeedom | grep -q "[j]eedom-recalbox" && exit 0; '
            'command -v setsid >/dev/null 2>&1 && DETACHE=setsid || DETACHE=; '
            'nohup $DETACHE sh %s >/dev/null 2>&1 & exit 0' % shlex.quote(CHEMIN_RELAIS))
        log.info('%s : relais d\'événements lancé', self.etiquette)

    # -- ce qui arrive du relais ------------------------------------------

    def evenement(self, nom, etat_b64):
        """Un événement du frontend, posté par le relais à travers Jeedom."""
        etat_es = lire_es_state(etat_b64)
        log.debug('%s : événement %s (%s)', self.etiquette, nom, etat_es.get('State', ''))
        valeurs = {'dernier_evenement': nom}
        if etat_es:
            brut = {'etat': etat_b64, 'frontend': '1',
                    'emulateur_actif': '1' if etat_es.get('State') == 'playing' else '0',
                    'kodi': '0'}
            traduit = self._traduire(brut)
            for cle in CHAMPS_DU_JEU:
                valeurs[cle] = traduit.get(cle, '')
        valeurs.update(ETATS_ANNONCES.get(nom, {}))
        valeurs.update(self._chronometre(nom, etat_es))
        if nom == 'rungame':
            valeurs.update(self._partie_commencee(etat_es))
        self._changer(valeurs)
        # Températures et charge suivent le jeu qui démarre : on ne les laisse
        # pas vieillir jusqu'au relevé suivant.
        self.reveil.set()

    # -- ordres ------------------------------------------------------------

    def executer(self, action, valeur=None):
        if action == 'oublier_cle':
            return oublier_empreinte(self.hote, self.port)
        if action == 'allumer':
            # Une console éteinte n'a pas de connexion SSH : cet ordre-là ne
            # passe pas par elle, mais par sa carte réseau.
            if not self.mac:
                raise RuntimeError('aucune adresse MAC : le réveil par le réseau '
                                   'demande de la renseigner')
            resultat = reveiller(self.mac)
            self.reveil.set()
            return resultat
        if self.client is None:
            raise RuntimeError('%s : console hors ligne' % self.etiquette)

        if action == 'rafraichir':
            self.reveil.set()
            return 'relevé demandé'
        if action == 'oublier_cle':
            return oublier_empreinte(self.hote, self.port)
        if action == 'retirer_relais':
            self.relais_voulu = False
            self._supprimer_relais()
            return 'relais retiré'
        if action in ORDRES:
            commande = ORDRES[action] % {'sk': SWISSKNIFE}
        elif action == 'volume_regler':
            commande = ordre_volume(nombre(valeur, 50))
        elif action == 'luminosite_regler':
            commande = ordre_luminosite(nombre(valeur, 100))
        elif action == 'leds_on':
            commande = ordre_leds_allumer(100)
        elif action == 'leds_off':
            commande = ordre_leds_allumer(0)
        elif action == 'leds_regler':
            commande = ordre_leds_allumer(nombre(valeur, 100))
        elif action == 'leds_couleur':
            commande = ordre_leds_couleur((valeur or {}).get('message', ''))
        elif action == 'leds_systeme':
            commande = ordre_leds_systeme((valeur or {}).get('message', ''))
        elif action == 'leds_clignoter':
            commande = ordre_leds_clignoter(3)
        elif action in ('ecran_on', 'ecran_off'):
            commande = ordre_ecran(action == 'ecran_on')
        elif action == 'jeu_hasard':
            systeme, rom = self._tirer_un_jeu((valeur or {}).get('message', ''))
            commande = ordre_lancer_jeu(systeme, rom, self.roms)
        elif action == 'lancer_jeu':
            titre, message = (valeur or {}).get('title', ''), (valeur or {}).get('message', '')
            commande = ordre_lancer_jeu(titre.strip(), message.strip(), self.roms)
        elif action == 'commande':
            commande = (valeur or {}).get('message', '').strip()
            if not commande:
                raise RuntimeError('commande vide')
        else:
            raise RuntimeError('ordre inconnu : %s' % action)

        try:
            code, sortie = self.executer_shell(commande)
        except Exception:
            # Couper le courant coupe aussi la session SSH : ce n'est pas une
            # panne, c'est l'ordre qui a été exécuté.
            if action in ('arreter', 'redemarrer'):
                log.info('%s : %s — la session SSH s\'est refermée, c\'est attendu',
                         self.etiquette, action)
                self.reveil.set()
                return 'ordre envoyé'
            raise
        sortie = sortie.strip()
        if code != 0:
            raise RuntimeError(sortie or ('code de retour %d' % code))
        log.info('%s : %s — %s', self.etiquette, action, sortie or 'fait')
        self.reveil.set()
        return sortie or 'fait'


# ---------------------------------------------------------------------------
# Le parc
# ---------------------------------------------------------------------------

class Parc:
    def __init__(self, jeedom, relais_modele, callback_lan, apikey):
        self.jeedom = jeedom
        self.relais_modele = relais_modele
        self.callback_lan = callback_lan
        self.apikey = apikey
        self.consoles = {}
        self.verrou = threading.Lock()

    def definir(self, liste):
        voulues = {}
        for entree in liste:
            if not str(entree.get('hote', '')).strip():
                continue
            voulues[int(entree['id'])] = entree
        with self.verrou:
            for eq_id in list(self.consoles):
                console = self.consoles[eq_id]
                # On ne rouvre une connexion que si un réglage qui compte a
                # changé : sauver un équipement ne doit pas couper sa console.
                if eq_id in voulues and console.signature() == signature_de(voulues[eq_id]):
                    console.tout_redire()
                    continue
                console.arreter()
                del self.consoles[eq_id]
                if eq_id not in voulues:
                    self.jeedom.signaler(eq_id, {'en_ligne': 0})
            for eq_id, entree in voulues.items():
                if eq_id not in self.consoles:
                    self.consoles[eq_id] = Console(
                        eq_id, entree, self.jeedom, self.relais_modele,
                        self.callback_lan, self.apikey)
            noms = ', '.join(c.nom or str(i) for i, c in self.consoles.items())
            log.info('parc : %s', noms or 'vide')

    def console(self, eq_id):
        console = self.consoles.get(int(eq_id))
        if console is None:
            raise RuntimeError('console %s inconnue du démon' % eq_id)
        return console

    def executer(self, eq_id, action, valeur):
        return self.console(eq_id).executer(action, valeur)

    def evenement(self, eq_id, nom, etat):
        self.console(eq_id).evenement(nom, etat)

    def systemes(self, eq_id):
        """Les systèmes installés, avec le nombre de jeux répertoriés."""
        console = self.console(eq_id)
        code, sortie = console.executer_shell('''
            for d in %s/*/; do
                [ -d "$d" ] || continue
                s=$(basename "$d")
                n=0
                # <game> ou <game id="…"> — mais pas <gameList>, et plusieurs
                # balises peuvent tenir sur une même ligne.
                [ -f "$d/gamelist.xml" ] && n=$(grep -o "<game[ >]" "$d/gamelist.xml" 2>/dev/null \
                    | wc -l)
                echo "$s|$n"
            done
        ''' % console.roms, timeout=60)
        systemes = []
        for ligne in sortie.splitlines():
            if '|' in ligne:
                nom, _, compte = ligne.partition('|')
                systemes.append({'id': nom.strip(), 'jeux': int(nombre(compte, 0) or 0)})
        return sorted(systemes, key=lambda s: s['id'])

    def jeux(self, eq_id, systeme, filtre='', limite=300):
        """
        Les jeux d'un système, lus dans son gamelist.xml. Le fichier est
        rapatrié puis analysé ici : un parseur XML vaut mieux qu'un sed sur
        des noms de jeux pleins d'apostrophes et d'accents.
        """
        import xml.etree.ElementTree as ET

        console = self.console(eq_id)
        systeme = str(systeme).strip().strip('/')
        if not systeme or '/' in systeme:
            raise RuntimeError('système invalide')
        chemin = '%s/%s/gamelist.xml' % (console.roms, systeme)
        with console.verrou:
            if console.client is None:
                raise RuntimeError('console hors ligne')
            sftp = console.client.open_sftp()
            try:
                with sftp.open(chemin, 'r') as f:
                    contenu = f.read()
            finally:
                sftp.close()
        racine = ET.fromstring(contenu)
        filtre = filtre.lower().strip()
        jeux = []
        for jeu in racine.iter('game'):
            chemin_rom = (jeu.findtext('path') or '').strip()
            if not chemin_rom:
                continue
            chemin_rom = absolu(chemin_rom, systeme, console.roms)
            nom = (jeu.findtext('name') or os.path.basename(chemin_rom)).strip()
            if filtre and filtre not in nom.lower():
                continue
            image = absolu((jeu.findtext('image') or jeu.findtext('thumbnail') or '').strip(),
                           systeme, console.roms)
            jeux.append({'nom': nom, 'chemin': chemin_rom, 'image': image,
                         'favori': (jeu.findtext('favorite') or '').lower() == 'true'})
            if len(jeux) >= limite:
                break
        return sorted(jeux, key=lambda j: j['nom'].lower())

    def image(self, eq_id, chemin, limite=4 * 1024 * 1024):
        """
        Une jaquette, lue sur la console et renvoyée en base64.

        Le chemin vient du fichier d'état du frontend, mais il traverse
        Jeedom : on n'ouvre que ce qui est sous le partage de Recalbox — ou
        sous les thèmes, d'où viennent les logos des systèmes —, pour qu'un
        ordre malvenu ne puisse pas se faire lire /etc/shadow.
        """
        console = self.console(eq_id)
        chemin = str(chemin or '')
        permis = ('/recalbox/share/', LOGOS_RECALBOX, THEMES_INSTALLES,
                  console.roms.rstrip('/') + '/')
        if not chemin.startswith(permis) or '/..' in chemin:
            raise RuntimeError('chemin d\'image refusé : %s' % chemin)
        with console.verrou:
            if console.client is None:
                raise RuntimeError('console hors ligne')
            sftp = console.client.open_sftp()
            try:
                if sftp.stat(chemin).st_size > limite:
                    raise RuntimeError('image trop lourde')
                with sftp.open(chemin, 'r') as f:
                    octets = f.read(limite)
            finally:
                sftp.close()
        return base64.b64encode(octets).decode('ascii')

    def tout_arreter(self):
        for console in self.consoles.values():
            console.arreter()


def oublier_empreinte(hote, port):
    """Retire ce que l'on savait de la console : la prochaine connexion
    apprendra sa nouvelle empreinte."""
    if not CHEMIN_HOTES or not os.path.exists(CHEMIN_HOTES):
        return 'aucune empreinte retenue'
    hotes = paramiko.HostKeys(CHEMIN_HOTES)
    noms = [hote] if int(port) == 22 else ['[%s]:%d' % (hote, int(port))]
    retires = 0
    for nom in noms:
        if hotes.lookup(nom) is not None:
            del hotes[nom]
            retires += 1
    hotes.save(CHEMIN_HOTES)
    return 'empreinte oubliée' if retires else 'aucune empreinte pour cette console'


def tester(config):
    """Ouvre une connexion le temps de dire si elle tient, et ce qu'il y a au bout."""
    console = Console.__new__(Console)
    console.etiquette = 'test'
    console.hote = str(config.get('hote') or '').strip()
    console.port = int(config.get('port') or 22)
    console.utilisateur = str(config.get('utilisateur') or 'root')
    console.motdepasse = str(config.get('motdepasse') or '')
    console.cle = str(config.get('cle') or '').strip()
    console.client = None
    console.verrou = threading.Lock()
    if not console.hote:
        raise RuntimeError('aucune adresse indiquée')
    debut = time.time()
    console._connecter()
    try:
        code, sortie = console.executer_shell(
            'echo "version=$(head -1 /recalbox/recalbox.version 2>/dev/null)"; '
            'echo "hostname=$(hostname)"; '
            'echo "mosquitto=$(command -v mosquitto_sub >/dev/null 2>&1 && echo 1 || echo 0)"; '
            'echo "poste=$(command -v curl >/dev/null 2>&1 && echo curl || '
            '(command -v wget >/dev/null 2>&1 && echo wget || echo aucun))"; '
            'echo "swissknife=$([ -x %s ] && echo 1 || echo 0)"' % SWISSKNIFE, timeout=15)
    finally:
        console._fermer()
    brut = lire_collecte(sortie)
    brut['ms'] = int((time.time() - debut) * 1000)
    brut['recalbox'] = '1' if brut.get('version') else '0'
    brut['bus'] = '1' if bus_joignable(console.hote) else '0'
    return brut


def bus_joignable(hote, port=1883, delai=3):
    """Le bus de la console accepte-t-il une connexion depuis ici ?

    On se présente et on raccroche : c'est la seule façon de savoir si le
    plugin pourra se passer d'un relais sur cette console-là.

    Le nom qu'on se donne est tiré au sort : un courtier MQTT expulse le
    client déjà connecté quand un autre se présente sous le même, et deux
    consoles testées de front se couperaient l'herbe sous le pied.
    """
    essai = bus_mqtt.Bus(hote, (), lambda *_: None, port=port,
                         identite='jeedom-recalbox-essai-%06x' % random.getrandbits(24))
    try:
        essai.prise = socket.create_connection((hote, port), timeout=delai)
        essai.prise.settimeout(delai)
        essai._connecter()
        return True
    except Exception:
        return False
    finally:
        if essai.prise is not None:
            try:
                essai.prise.close()
            except OSError:
                pass


# ---------------------------------------------------------------------------
# Le canal des ordres
# ---------------------------------------------------------------------------

def serveur_ordres(port, apikey, parc):
    class Gestion(socketserver.StreamRequestHandler):
        def handle(self):
            ligne = self.rfile.readline(1048576).decode('utf-8', 'replace').strip()
            try:
                ordre = json.loads(ligne)
                if ordre.get('apikey') != apikey:
                    raise RuntimeError('clé refusée')
                action = ordre.get('action')
                reponse = {'ok': True}
                if action == 'consoles':
                    parc.definir(ordre.get('liste', []))
                elif action == 'executer':
                    reponse['resultat'] = parc.executer(
                        ordre['eqId'], ordre['ordre'], ordre.get('valeur'))
                elif action == 'evenement':
                    parc.evenement(ordre['eqId'], ordre.get('event', ''), ordre.get('state', ''))
                elif action == 'systemes':
                    reponse['resultat'] = parc.systemes(ordre['eqId'])
                elif action == 'jeux':
                    reponse['resultat'] = parc.jeux(
                        ordre['eqId'], ordre.get('systeme', ''), ordre.get('filtre', ''))
                elif action == 'image':
                    reponse['resultat'] = parc.image(ordre['eqId'], ordre.get('chemin', ''))
                elif action == 'relais':
                    parc.console(ordre['eqId'])._poser_relais()
                elif action == 'tester':
                    reponse['resultat'] = tester(ordre.get('console', {}))
                elif action == 'ping':
                    pass
                else:
                    raise RuntimeError('action inconnue : %s' % action)
            except Exception as exc:
                log.warning('ordre refusé : %s', exc)
                reponse = {'ok': False, 'erreur': str(exc)}
                # Certaines raisons ont un nom : Jeedom les dira dans sa langue.
                if getattr(exc, 'code', ''):
                    reponse['code'] = exc.code
            self.wfile.write((json.dumps(reponse) + '\n').encode('utf-8'))

    class Serveur(socketserver.ThreadingTCPServer):
        allow_reuse_address = True
        daemon_threads = True

    serveur = Serveur(('127.0.0.1', port), Gestion)
    threading.Thread(target=serveur.serve_forever, daemon=True, name='ordres').start()
    return serveur


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--socketport', type=int, required=True)
    ap.add_argument('--callback', required=True, help='URL vue depuis le serveur Jeedom')
    ap.add_argument('--callbacklan', required=True, help='URL vue depuis les consoles')
    ap.add_argument('--apikey', required=True)
    ap.add_argument('--pid', required=True)
    ap.add_argument('--loglevel', default='info')
    args = ap.parse_args()

    niveaux = {'debug': logging.DEBUG, 'info': logging.INFO,
               'warning': logging.WARNING, 'error': logging.ERROR}
    logging.basicConfig(
        level=niveaux.get(args.loglevel.lower(), logging.INFO),
        format='[%(asctime)s][%(levelname)s] %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S', stream=sys.stdout)
    logging.getLogger('paramiko').setLevel(logging.WARNING)

    global CHEMIN_HOTES
    CHEMIN_HOTES = os.path.join(os.path.dirname(os.path.abspath(args.pid)), 'known_hosts')
    if not os.path.exists(CHEMIN_HOTES):
        open(CHEMIN_HOTES, 'a').close()
        os.chmod(CHEMIN_HOTES, 0o600)

    modele = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'agent',
                          'jeedom-recalbox.sh')
    with open(modele, 'r', encoding='utf-8') as f:
        relais_modele = f.read()

    jeedom = Jeedom(args.callback, args.apikey)
    parc = Parc(jeedom, relais_modele, args.callbacklan, args.apikey)
    serveur = serveur_ordres(args.socketport, args.apikey, parc)

    with open(args.pid, 'w') as f:
        f.write(str(os.getpid()))
    log.info('démon démarré (pid %d, ordres sur 127.0.0.1:%d)', os.getpid(), args.socketport)

    fin = threading.Event()

    def arret(signum, frame):
        log.info('arrêt demandé (signal %d)', signum)
        fin.set()

    signal.signal(signal.SIGTERM, arret)
    signal.signal(signal.SIGINT, arret)
    fin.wait()

    parc.tout_arreter()
    serveur.shutdown()
    try:
        os.unlink(args.pid)
    except OSError:
        pass
    log.info('démon arrêté')
    return 0


if __name__ == '__main__':
    sys.exit(main())
