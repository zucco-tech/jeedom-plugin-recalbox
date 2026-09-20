#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
recalbox-events — ce que Recalbox fait, dit au réseau local.

EmulationStation publie ses événements sur un bus MQTT qui n'écoute que sur
127.0.0.1, et son état tient dans un fichier de la ram-disk. Tout cela est
parfait pour un script posé sur la machine, et hors de portée d'une
domotique installée ailleurs : chacune finit par poser son propre bout de
script dans /recalbox/share/userscripts, avec ses jetons en clair dans un
dossier partagé en Samba.

Ce service expose la même chose proprement, sur le réseau, pour n'importe
quel client — Jeedom, Home Assistant, Domoticz, un écran d'appoint :

    GET  /api/state             l'état du frontend et de la machine
    GET  /api/events            le même flux d'événements, en SSE
    POST /api/action/<nom>      les quelques actions sûres, nommées

Il est éteint par défaut. Dans recalbox.conf :

    system.events.enabled=1     ; allume le service
    system.events.port=1339     ; facultatif
    system.events.token=…       ; écrit au premier démarrage s'il manque

Chaque appel porte le jeton, en en-tête « Authorization: Bearer … » ou en
paramètre « token ». Sans jeton valide, rien n'est servi.

Écrit en bibliothèque standard seulement : Recalbox embarque Python 3, pas
de quoi installer des paquets.
"""

import json
import os
import queue
import re
import secrets
import shutil
import signal
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CONF = '/recalbox/share/system/recalbox.conf'
ETAT = '/tmp/es_state.inf'
VERSION = '/recalbox/recalbox.version'
SWISSKNIFE = '/recalbox/scripts/recalbox-es-swissknife'
CONFIG_SH = '/recalbox/scripts/recalbox-config.sh'
TOPICS = ('Recalbox/EmulationStation/Event', '/Recalbox/EmulationStation/Event')

PORT_DEFAUT = 1339


# ---------------------------------------------------------------------------
# recalbox.conf
# ---------------------------------------------------------------------------

def conf_lire(cle, defaut=None):
    try:
        with open(CONF, 'r', encoding='utf-8', errors='replace') as f:
            for ligne in f:
                ligne = ligne.strip()
                if ligne.startswith('#') or '=' not in ligne:
                    continue
                nom, _, valeur = ligne.partition('=')
                if nom.strip() == cle:
                    return valeur.strip()
    except OSError:
        pass
    return defaut


def conf_ecrire(cle, valeur):
    """Ajoute ou remplace une clé, en gardant le reste du fichier tel quel."""
    try:
        with open(CONF, 'r', encoding='utf-8', errors='replace') as f:
            lignes = f.readlines()
    except OSError:
        lignes = []
    motif = re.compile(r'^\s*' + re.escape(cle) + r'\s*=')
    remplacee = False
    for i, ligne in enumerate(lignes):
        if motif.match(ligne):
            lignes[i] = '%s=%s\n' % (cle, valeur)
            remplacee = True
            break
    if not remplacee:
        if lignes and not lignes[-1].endswith('\n'):
            lignes.append('\n')
        lignes.append('%s=%s\n' % (cle, valeur))
    with open(CONF + '.tmp', 'w', encoding='utf-8') as f:
        f.writelines(lignes)
    os.replace(CONF + '.tmp', CONF)


def jeton():
    """Le jeton du service, créé au premier démarrage s'il n'existe pas."""
    valeur = conf_lire('system.events.token', '')
    if not valeur or len(valeur) < 24:
        valeur = secrets.token_hex(20)
        conf_ecrire('system.events.token', valeur)
    return valeur


# ---------------------------------------------------------------------------
# L'état
# ---------------------------------------------------------------------------

def lire_es_state():
    """Le fichier d'état du frontend, en dictionnaire."""
    etat = {}
    try:
        with open(ETAT, 'r', encoding='utf-8', errors='replace') as f:
            for ligne in f:
                ligne = ligne.strip()
                if not ligne or ligne.startswith('#') or '=' not in ligne:
                    continue
                cle, _, valeur = ligne.partition('=')
                etat[cle.strip()] = valeur.strip()
    except OSError:
        pass
    return etat


def premier_nombre(chemin, division=1.0):
    try:
        with open(chemin, 'r') as f:
            return round(float(f.read().split()[0]) / division, 1)
    except (OSError, ValueError, IndexError):
        return None


def processus_actifs(*motifs):
    """Les motifs présents dans les lignes de commande, lues dans /proc."""
    trouves = {m: False for m in motifs}
    for entree in os.listdir('/proc'):
        if not entree.isdigit():
            continue
        try:
            with open('/proc/%s/cmdline' % entree, 'rb') as f:
                ligne = f.read().replace(b'\0', b' ').decode('utf-8', 'replace')
        except OSError:
            continue
        for motif in motifs:
            if motif in ligne:
                trouves[motif] = True
    return trouves


def systeme():
    """Ce que la machine dit d'elle-même."""
    infos = {}
    try:
        with open(VERSION, 'r') as f:
            infos['version'] = f.readline().strip()
    except OSError:
        pass
    infos['uptime'] = premier_nombre('/proc/uptime')
    infos['temperature'] = premier_nombre('/sys/class/thermal/thermal_zone0/temp', 1000.0)
    try:
        total = dispo = None
        with open('/proc/meminfo', 'r') as f:
            for ligne in f:
                if ligne.startswith('MemTotal:'):
                    total = float(ligne.split()[1])
                elif ligne.startswith('MemAvailable:'):
                    dispo = float(ligne.split()[1])
        if total and dispo is not None:
            infos['memoire'] = round(100.0 * (total - dispo) / total, 1)
    except (OSError, ValueError, IndexError):
        pass
    try:
        st = os.statvfs('/recalbox/share')
        infos['disque_libre_go'] = round(st.f_bavail * st.f_frsize / 1073741824.0, 1)
        if st.f_blocks:
            infos['disque_utilise'] = round(100.0 * (st.f_blocks - st.f_bfree) / st.f_blocks, 1)
    except OSError:
        pass
    volume = conf_lire('audio.volume')
    if volume is not None and volume.isdigit():
        infos['volume'] = int(volume)
    actifs = processus_actifs('emulationstation', 'emulatorlauncher', 'kodi')
    infos['frontend'] = actifs['emulationstation']
    infos['jeu_en_cours'] = actifs['emulatorlauncher']
    infos['kodi'] = actifs['kodi']
    return infos


def etat_complet():
    return {'frontend': lire_es_state(), 'system': systeme(), 'time': int(time.time())}


# ---------------------------------------------------------------------------
# Le bus d'événements
# ---------------------------------------------------------------------------

class Diffusion:
    """Un abonnement à mosquitto, partagé par tous les clients connectés."""

    def __init__(self):
        self.abonnes = set()
        self.verrou = threading.Lock()
        self.dernier = None
        threading.Thread(target=self._boucle, daemon=True, name='mqtt').start()

    def abonner(self):
        fil = queue.Queue(maxsize=64)
        with self.verrou:
            self.abonnes.add(fil)
        return fil

    def desabonner(self, fil):
        with self.verrou:
            self.abonnes.discard(fil)

    def _diffuser(self, message):
        self.dernier = message
        with self.verrou:
            abonnes = list(self.abonnes)
        for fil in abonnes:
            try:
                fil.put_nowait(message)
            except queue.Full:
                # Un client qui ne lit plus ne retient pas les autres.
                self.desabonner(fil)

    def _boucle(self):
        if shutil.which('mosquitto_sub') is None:
            sys.stderr.write('mosquitto_sub introuvable : pas de flux d\'événements\n')
            return
        commande = ['mosquitto_sub', '-h', '127.0.0.1', '-p', '1883', '-q', '0']
        for topic in TOPICS:
            commande += ['-t', topic]
        while True:
            try:
                proc = subprocess.Popen(commande, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, text=True)
                for ligne in proc.stdout:
                    evenement = ligne.strip()
                    if not evenement:
                        continue
                    self._diffuser({'event': evenement, 'state': etat_complet()})
            except Exception as exc:
                sys.stderr.write('bus d\'événements : %s\n' % exc)
            time.sleep(5)


# ---------------------------------------------------------------------------
# Les actions
# ---------------------------------------------------------------------------

def _swissknife(option):
    if os.access(SWISSKNIFE, os.X_OK):
        subprocess.Popen([SWISSKNIFE, option], stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL)
        return True
    return False


def action_quitter_jeu():
    if not _swissknife('--emukill'):
        subprocess.call(['pkill', '-f', '[e]mulatorlauncher'])
    return 'jeu arrêté'


def action_arreter():
    if not _swissknife('--shutdown'):
        subprocess.Popen(['shutdown', '-h', 'now'])
    return 'extinction demandée'


def action_redemarrer():
    _swissknife('--emukill')
    subprocess.call(['sync'])
    subprocess.Popen(['reboot'])
    return 'redémarrage demandé'


def action_redemarrer_frontend():
    for nom in sorted(os.listdir('/etc/init.d')):
        if 'emulationstation' in nom:
            subprocess.Popen(['/etc/init.d/' + nom, 'restart'],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return 'frontend relancé'
    subprocess.call(['pkill', 'emulationstation'])
    return 'frontend arrêté, le superviseur le relance'


def action_volume(corps):
    valeur = corps.get('value')
    try:
        valeur = max(0, min(100, int(valeur)))
    except (TypeError, ValueError):
        raise ValueError('value attendu entre 0 et 100')
    if os.access(CONFIG_SH, os.X_OK):
        subprocess.call([CONFIG_SH, 'volume', str(valeur)],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for mixeur in ('Master', 'PCM'):
        if subprocess.call(['amixer', 'set', mixeur, '%d%%' % valeur],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0:
            break
    conf_ecrire('audio.volume', valeur)
    return 'volume à %d %%' % valeur


def action_lancer_jeu(corps):
    """
    Lance un jeu comme le frontend le ferait, par le lanceur de Recalbox.

    Le chemin doit rester sous le partage : cette interface ne sert pas à
    exécuter ce qui traîne sur la machine.
    """
    systeme_jeu = str(corps.get('system') or '').strip()
    rom = str(corps.get('rom') or '').strip()
    if not rom:
        raise ValueError('rom attendu')
    if not rom.startswith('/'):
        rom = '/recalbox/share/roms/' + rom.lstrip('/')
    rom = os.path.realpath(rom)
    if not rom.startswith('/recalbox/share/roms/'):
        raise ValueError('le jeu doit être sous /recalbox/share/roms')
    if not os.path.isfile(rom):
        raise ValueError('jeu introuvable')
    if not systeme_jeu:
        reste = rom[len('/recalbox/share/roms/'):]
        systeme_jeu = reste.split('/')[0] if '/' in reste else ''
    if not re.fullmatch(r'[a-z0-9_\-]{1,32}', systeme_jeu or ''):
        raise ValueError('système invalide')

    lanceur = shutil.which('emulatorlauncher')
    commande = [lanceur] if lanceur else None
    if commande is None:
        import glob
        for motif in ('/usr/lib/python*/site-packages/configgen/emulatorlauncher.py',
                      '/usr/bin/emulatorlauncher.py'):
            trouves = glob.glob(motif)
            if trouves:
                commande = ['python3', trouves[0]]
                break
    if commande is None:
        raise ValueError('lanceur de jeux introuvable')

    _swissknife('--emukill')
    subprocess.Popen(commande + ['-system', systeme_jeu, '-rom', rom],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True)
    return 'lancement de %s' % os.path.basename(rom)


ACTIONS = {
    'quit-game': lambda corps: action_quitter_jeu(),
    'shutdown': lambda corps: action_arreter(),
    'reboot': lambda corps: action_redemarrer(),
    'restart-frontend': lambda corps: action_redemarrer_frontend(),
    'volume': action_volume,
    'launch': action_lancer_jeu,
}


# ---------------------------------------------------------------------------
# Le serveur
# ---------------------------------------------------------------------------

class Service(BaseHTTPRequestHandler):
    server_version = 'recalbox-events/1.0'
    protocol_version = 'HTTP/1.1'
    diffusion = None
    secret = ''

    def log_message(self, format, *args):
        pass

    # -- outils --------------------------------------------------------

    def _autorise(self):
        entete = self.headers.get('Authorization', '')
        presente = entete[7:].strip() if entete.startswith('Bearer ') else ''
        if not presente and '?' in self.path:
            for morceau in self.path.split('?', 1)[1].split('&'):
                cle, _, valeur = morceau.partition('=')
                if cle == 'token':
                    presente = valeur
        return secrets.compare_digest(presente, self.secret)

    def _json(self, code, charge):
        corps = json.dumps(charge, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(corps)))
        self.end_headers()
        self.wfile.write(corps)

    def _chemin(self):
        return self.path.split('?', 1)[0].rstrip('/') or '/'

    # -- routes --------------------------------------------------------

    def do_GET(self):
        chemin = self._chemin()
        if chemin == '/api/ping':
            return self._json(200, {'service': 'recalbox-events', 'version': '1.0'})
        if not self._autorise():
            return self._json(401, {'error': 'jeton invalide'})
        if chemin == '/api/state':
            return self._json(200, etat_complet())
        if chemin == '/api/events':
            return self._sse()
        return self._json(404, {'error': 'route inconnue'})

    def do_POST(self):
        chemin = self._chemin()
        if not self._autorise():
            return self._json(401, {'error': 'jeton invalide'})
        if not chemin.startswith('/api/action/'):
            return self._json(404, {'error': 'route inconnue'})
        nom = chemin[len('/api/action/'):]
        if nom not in ACTIONS:
            return self._json(404, {'error': 'action inconnue', 'actions': sorted(ACTIONS)})
        longueur = int(self.headers.get('Content-Length') or 0)
        corps = {}
        if longueur:
            try:
                corps = json.loads(self.rfile.read(longueur).decode('utf-8'))
            except ValueError:
                return self._json(400, {'error': 'corps JSON illisible'})
        try:
            return self._json(200, {'result': ACTIONS[nom](corps)})
        except ValueError as exc:
            return self._json(400, {'error': str(exc)})
        except Exception as exc:
            return self._json(500, {'error': str(exc)})

    def _sse(self):
        """Le flux d'événements, tenu ouvert, avec un battement pour que les
        coupures se voient des deux côtés."""
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream; charset=utf-8')
        self.send_header('Cache-Control', 'no-cache')
        self.send_header('Connection', 'keep-alive')
        self.end_headers()
        fil = self.diffusion.abonner()
        try:
            self.wfile.write(b': bienvenue\n\n')
            self.wfile.flush()
            while True:
                try:
                    message = fil.get(timeout=20)
                    charge = json.dumps(message, ensure_ascii=False)
                    self.wfile.write(('event: %s\ndata: %s\n\n'
                                      % (message['event'], charge)).encode('utf-8'))
                except queue.Empty:
                    self.wfile.write(b': battement\n\n')
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            self.diffusion.desabonner(fil)


def main():
    if conf_lire('system.events.enabled', '0') not in ('1', 'true', 'True'):
        sys.stderr.write('system.events.enabled absent de recalbox.conf : rien à faire\n')
        return 0
    port = conf_lire('system.events.port', str(PORT_DEFAUT))
    port = int(port) if port.isdigit() else PORT_DEFAUT

    Service.secret = jeton()
    Service.diffusion = Diffusion()
    serveur = ThreadingHTTPServer(('0.0.0.0', port), Service)
    serveur.daemon_threads = True

    def arret(signum, frame):
        threading.Thread(target=serveur.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, arret)
    signal.signal(signal.SIGINT, arret)
    sys.stderr.write('recalbox-events écoute sur 0.0.0.0:%d\n' % port)
    serveur.serve_forever()
    return 0


if __name__ == '__main__':
    sys.exit(main())
