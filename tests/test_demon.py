import json, os, signal, socket, subprocess, sys, threading, time
from http.server import BaseHTTPRequestHandler, HTTPServer

SP = os.path.dirname(os.path.abspath(__file__))
DEMON = os.path.join(SP, '..', 'resources', 'recalboxd', 'recalboxd.py')
PORT, HTTP, CLE = 55931, 8899, 'cle-de-test'
recus = []

class Recepteur(BaseHTTPRequestHandler):
    def do_POST(self):
        corps = self.rfile.read(int(self.headers['Content-Length']))
        recus.append(json.loads(corps))
        self.send_response(200); self.end_headers(); self.wfile.write(b'ok')
    def log_message(self, *a): pass

serveur = HTTPServer(('127.0.0.1', HTTP), Recepteur)
threading.Thread(target=serveur.serve_forever, daemon=True).start()

pid = os.path.join(SP, 'demon.pid')
proc = subprocess.Popen([sys.executable, DEMON,
    '--socketport', str(PORT), '--callback', 'http://127.0.0.1:%d/cb' % HTTP,
    '--callbacklan', 'http://192.168.1.10/cb', '--apikey', CLE, '--pid', pid,
    '--loglevel', 'info'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

def ordre(charge, cle=CLE):
    charge = dict(charge); charge['apikey'] = cle
    s = socket.create_connection(('127.0.0.1', PORT), 5)
    s.settimeout(20)
    s.sendall((json.dumps(charge) + '\n').encode())
    reponse = s.makefile().readline()
    s.close()
    return json.loads(reponse)

for essai in range(40):
    try:
        if ordre({'action': 'ping'})['ok']: break
    except OSError:
        time.sleep(0.25)
else:
    proc.kill(); sys.exit('le démon ne répond pas :\n' + proc.stdout.read())
print('ping                   :', 'ok')
assert os.path.exists(pid), 'fichier de pid écrit'

r = ordre({'action': 'ping'}, cle='mauvaise')
assert r == {'ok': False, 'erreur': 'clé refusée'}, r
print('clé refusée            : ok')

r = ordre({'action': 'inconnue'})
assert not r['ok'] and 'inconnue' in r['erreur'], r
print('action inconnue        : ok')

# une console qui n'existe pas : port fermé, la connexion doit échouer sans
# faire tomber le démon
r = ordre({'action': 'consoles', 'liste': [{'id': 7, 'name': 'Salon',
    'hote': '127.0.0.1', 'port': 47999, 'utilisateur': 'root',
    'motdepasse': 'x', 'intervalle': 5, 'relais': 0}]})
assert r['ok'], r
print('parc accepté           : ok')

r = ordre({'action': 'executer', 'eqId': 7, 'ordre': 'arreter'})
assert not r['ok'] and 'hors ligne' in r['erreur'], r
print('console hors ligne     : ok (%s)' % r['erreur'])

r = ordre({'action': 'executer', 'eqId': 99, 'ordre': 'arreter'})
assert not r['ok'] and 'inconnue' in r['erreur'], r
print('console inconnue       : ok')

r = ordre({'action': 'evenement', 'eqId': 99, 'event': 'rungame', 'state': ''})
assert not r['ok'], r
print('événement sans console : ok')

# retirer la console du parc : Jeedom doit apprendre qu'elle n'est plus suivie
assert ordre({'action': 'consoles', 'liste': []})['ok']
time.sleep(1.5)
valeurs = [v for paquet in recus for e in paquet['events'] for v in [e]]
assert any(e['eqId'] == 7 and e['values'].get('en_ligne') == 0 for e in valeurs), recus
assert all(p['apikey'] == CLE for p in recus), 'la clé accompagne chaque envoi'
print('hors ligne signalé     : ok (%d envoi(s))' % len(recus))

proc.send_signal(signal.SIGTERM)
proc.wait(timeout=10)
assert not os.path.exists(pid), 'le fichier de pid est retiré en partant'
journal = proc.stdout.read()
assert 'démon arrêté' in journal, journal
print('arrêt propre           : ok')
print('\nTous les contrôles passent.')
