"""Relevé complet contre une fausse console : SSH, shell BusyBox-compatible,
traduction, envoi à Jeedom, listes de jeux, relais et ordres."""
import base64, json, os, signal, socket, subprocess, sys, threading, time
from http.server import BaseHTTPRequestHandler, HTTPServer

SP = os.path.dirname(os.path.abspath(__file__))
DEMON = os.path.join(SP, '..', 'resources', 'recalboxd', 'recalboxd.py')
PORT, HTTP, CLE = 55932, 8901, 'cle-de-test'
recus = []

class Recepteur(BaseHTTPRequestHandler):
    def do_POST(self):
        recus.append(json.loads(self.rfile.read(int(self.headers['Content-Length']))))
        self.send_response(200); self.end_headers(); self.wfile.write(b'ok')
    def log_message(self, *a): pass

threading.Thread(target=HTTPServer(('0.0.0.0', HTTP), Recepteur).serve_forever, daemon=True).start()

# Un lanceur de jeux qui note ce qu'on lui demande, et qui dure le temps
# qu'on le voie tourner. Le vrai fait pareil, en plus long.
# Un lanceur laissé par un essai précédent tourne peut-être encore, et on ne
# réécrit pas un fichier en cours d'exécution. Ce pkill voyage seul : la
# classe de caractères l'empêche de se reconnaître, mais le nom écrit en
# clair ailleurs sur la même ligne le ferait tuer son propre shell.
subprocess.run(['docker', 'exec', 'faux-recalbox', 'sh', '-c',
                "pkill -f '[e]mulatorlauncher'; exit 0"], check=True)
subprocess.run(['docker', 'exec', '-i', 'faux-recalbox', 'sh', '-c',
                'rm -f /usr/bin/emulatorlauncher; cat > /usr/bin/emulatorlauncher; '
                'chmod +x /usr/bin/emulatorlauncher'],
               input='#!/bin/sh\necho "$@" > /tmp/jeedom-recalbox-args.log\nsleep 300\n',
               text=True, check=True)

# la fausse console garde l'état d'un essai précédent : on la remet à neuf
subprocess.run(['docker', 'exec', 'faux-recalbox', 'sh', '-c',
    "printf 'audio.volume=75\\naudio.bgmusic=1\\n' > /recalbox/share/system/recalbox.conf; "
    'rm -f /recalbox/share/userscripts/* /tmp/jeedom-recalbox-lancement.log '
    '/tmp/jeedom-recalbox-args.log; '
    "printf 'System=Super Nintendo\\nSystemId=snes\\nGame=Super Mario World\\n"
    "GamePath=/recalbox/share/roms/snes/smw.smc\\n"
    "ImagePath=/recalbox/share/roms/snes/media/smw.png\\n"
    "State=playing\\nAction=rungame\\nEmulator=libretro\\nCore=snes9x\\n' > /tmp/es_state.inf"],
    check=True)
for faux in ('emulationstation', 'emulatorlauncher'):
    dedans = subprocess.run(['docker', 'exec', 'faux-recalbox', 'sh', '-c',
        'cat /proc/[0-9]*/cmdline 2>/dev/null | tr "\\0" "\\n" '
        '| grep -c "[%s]%s" || true' % (faux[0], faux[1:])],
        capture_output=True, text=True).stdout.strip()
    if dedans == '0':
        subprocess.run(['docker', 'exec', '-d', 'faux-recalbox', '/usr/bin/' + faux, '3600'])
time.sleep(1)
subprocess.run(['pkill', '-f', '[r]ecalboxd[.]py'])   # un démon d'un essai précédent tiendrait le port
time.sleep(1)
pid = os.path.join(SP, 'demon2.pid')
proc = subprocess.Popen([sys.executable, DEMON,
    '--socketport', str(PORT), '--callback', 'http://127.0.0.1:%d/cb' % HTTP,
    '--callbacklan', 'http://172.17.0.1:%d/cb' % HTTP, '--apikey', CLE, '--pid', pid,
    '--loglevel', 'debug'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

def ordre(charge):
    charge = dict(charge); charge['apikey'] = CLE
    s = socket.create_connection(('127.0.0.1', PORT), 5); s.settimeout(60)
    s.sendall((json.dumps(charge) + '\n').encode())
    r = json.loads(s.makefile().readline()); s.close()
    return r

def fini(test=lambda: True, delai=25):
    fin = time.time() + delai
    while time.time() < fin:
        if test(): return True
        time.sleep(0.3)
    return False

def valeurs():
    v = {}
    for p in recus:
        for e in p.get('events', []):
            v.setdefault(e['eqId'], {}).update(e['values'])
    return v

for _ in range(40):
    try:
        if ordre({'action': 'ping'})['ok']: break
    except OSError: time.sleep(0.25)
else:
    proc.kill(); sys.exit('démon injoignable\n' + proc.stdout.read())

assert ordre({'action': 'consoles', 'liste': [{'id': 3, 'name': 'Salon',
    'hote': '127.0.0.1', 'port': 12222, 'utilisateur': 'root',
    'motdepasse': 'recalboxroot', 'intervalle': 5, 'relais': 1,
    'jeton': 'jeton-de-test-0123456789abcdef'}]})['ok']

assert fini(lambda: valeurs().get(3, {}).get('version')), 'aucun relevé reçu : %s' % recus
v = valeurs()[3]
print('--- relevé de la console ---')
for k in sorted(v): print('  %-18s %r' % (k, v[k]))

attendu = {'en_ligne': 1, 'etat': 'Jeu en cours', 'jeu_en_cours': 1,
           'jeu': 'Super Mario World', 'systeme': 'Super Nintendo',
           'systeme_id': 'snes', 'emulateur': 'libretro', 'core': 'snes9x',
           'chemin_rom': '/recalbox/share/roms/snes/smw.smc',
           'image': '/recalbox/share/roms/snes/media/smw.png',
           'version': '9.2.3-Pulstar', 'volume': 75, 'musique': 1}
for k, attendue in attendu.items():
    assert v.get(k) == attendue, 'attendu %s=%r, obtenu %r' % (k, attendue, v.get(k))
for k in ('memoire', 'disque_utilise', 'disque_libre', 'uptime', 'hostname'):
    assert k in v, 'mesure absente : %s' % k
print('valeurs attendues      : ok')

# les systèmes et les jeux, lus sur la console
s = ordre({'action': 'systemes', 'eqId': 3})
assert s['ok'] and s['resultat'] == [{'id': 'snes', 'jeux': 2}], s
print('systèmes               : ok (%s)' % s['resultat'])

j = ordre({'action': 'jeux', 'eqId': 3, 'systeme': 'snes'})
assert j['ok'] and len(j['resultat']) == 2, j
premier = j['resultat'][0]
assert premier['nom'] == 'Super Mario World', premier
assert premier['chemin'] == '/recalbox/share/roms/snes/smw.smc', premier
assert premier['favori'] is True, premier
assert j['resultat'][1]['nom'] == 'Zelda & Co', j['resultat']
print('jeux (XML, esperluette): ok')

# Les gamelists écrivent leurs chemins relativement au dossier du système,
# avec ou sans « ./ » : les deux doivent mener au même endroit.
assert premier['image'] == '/recalbox/share/roms/snes/media/images/smw.png', premier
autre = [x for x in j['resultat'] if x['nom'] == 'Zelda & Co'][0]
assert autre['chemin'] == '/recalbox/share/roms/snes/zelda & co.smc', autre
assert autre['image'] == '/recalbox/share/roms/snes/media/images/zelda.png', autre
print('chemins relatifs      : ok (avec et sans « ./ »)')

f = ordre({'action': 'jeux', 'eqId': 3, 'systeme': 'snes', 'filtre': 'zel'})
assert len(f['resultat']) == 1, f
print('filtre sur le nom      : ok')

# la jaquette, rapatriée en SFTP, et un chemin hors du partage refusé
img = ordre({'action': 'image', 'eqId': 3, 'chemin': '/recalbox/share/roms/snes/media/smw.png'})
assert img['ok'] and base64.b64decode(img['resultat']) == b'PNGFAKE', img
assert not ordre({'action': 'image', 'eqId': 3, 'chemin': '/etc/shadow'})['ok']
print('jaquette + garde-fou   : ok')

# le relais : déposé, exécutable, avec l'adresse vue des consoles
depose = subprocess.run(['docker', 'exec', 'faux-recalbox', 'sh', '-c',
    'ls -l "/recalbox/share/userscripts/jeedom-recalbox(permanent).sh" && '
    'grep -E "^(URL|EQID|TOKEN)=" "/recalbox/share/userscripts/jeedom-recalbox(permanent).sh"'],
    capture_output=True, text=True).stdout
assert 'rwxr-xr-x' in depose and "EQID='3'" in depose and '172.17.0.1' in depose, depose
assert 'apikey' not in depose.lower(), "la clé d'API ne doit pas figurer sur la console"
assert "TOKEN='jeton-de-test-0123456789abcdef'" in depose, depose
print('relais déposé          : ok')

# le relais, lancé par le démon, annonce l'état de la console à Jeedom
def annonce():
    return [p for p in recus if p.get('event') == 'relais']
assert fini(annonce, 20), 'le relais n\'a pas appelé Jeedom : %s' % recus[-3:]
a = annonce()[0]
assert a['token'] == 'jeton-de-test-0123456789abcdef' and a['eqId'] == 3, a
assert 'apikey' not in a, "le relais ne connaît pas la clé d'API" 
assert b'State=playing' in base64.b64decode(a['state']), a
print('relais : appel à Jeedom: ok (état transmis)')

# un ordre qui aboutit, et un autre qui échoue proprement
r = ordre({'action': 'executer', 'eqId': 3, 'ordre': 'volume_regler', 'valeur': 42})
assert r['ok'], r
conf = subprocess.run(['docker', 'exec', 'faux-recalbox', 'cat',
                       '/recalbox/share/system/recalbox.conf'], capture_output=True, text=True).stdout
assert 'audio.volume=42' in conf, conf
print('volume réglé et gardé  : ok')

# le conteneur a un /usr/bin/emulatorlauncher factice : le plugin doit le
# trouver et l'appeler avec le système et le chemin complet
r = ordre({'action': 'executer', 'eqId': 3, 'ordre': 'lancer_jeu',
           'valeur': {'title': 'snes', 'message': 'snes/smw.smc'}})
assert r['ok'], r
time.sleep(1)
trace = subprocess.run(['docker', 'exec', 'faux-recalbox', 'cat',
                        '/tmp/jeedom-recalbox-args.log'], capture_output=True, text=True).stdout
assert '-system snes' in trace and 'smw.smc' in trace, trace
print('lancement d\'un jeu    : ok (%s)' % trace.strip())

r = ordre({'action': 'executer', 'eqId': 3, 'ordre': 'lancer_jeu',
           'valeur': {'title': 'snes', 'message': 'snes/absent.smc'}})
assert not r['ok'] and 'introuvable' in r['erreur'], r
print('jeu introuvable        : ok (%s)' % r['erreur'])

r = ordre({'action': 'executer', 'eqId': 3, 'ordre': 'lancer_jeu',
           'valeur': {'title': '', 'message': ''}})
assert not r['ok'], r
print('lancement sans jeu     : ok')

r = ordre({'action': 'executer', 'eqId': 3, 'ordre': 'commande',
           'valeur': {'message': 'echo bonjour; hostname'}})
assert r['ok'] and 'bonjour' in r['resultat'], r
print('commande libre         : ok')

# un jeu au hasard : la console n'a qu'un système et deux jeux, le tirage
# doit tomber sur l'un des deux et le lanceur être appelé
subprocess.run(['docker', 'exec', 'faux-recalbox', 'sh', '-c',
    'rm -f /tmp/jeedom-recalbox-args.log; exit 0'], check=True)
r = ordre({'action': 'executer', 'eqId': 3, 'ordre': 'jeu_hasard', 'valeur': {'message': ''}})
assert r['ok'], r
time.sleep(1)
trace = subprocess.run(['docker', 'exec', 'faux-recalbox', 'sh', '-c',
    'cat /tmp/jeedom-recalbox-args.log 2>/dev/null'],
    capture_output=True, text=True).stdout
assert '-system snes' in trace and ('smw.smc' in trace or 'zelda' in trace), trace
print('jeu au hasard          : ok (%s)' % trace.strip().split('-rom ')[-1])

r = ordre({'action': 'executer', 'eqId': 3, 'ordre': 'jeu_hasard', 'valeur': {'message': 'megadrive'}})
assert not r['ok'] and 'aucun jeu' in r['erreur'], r
print('hasard, système vide : ok (%s)' % r['erreur'])

# un événement du frontend, comme le relais l'enverrait : le frontend a
# d'abord réécrit son fichier d'état et fermé l'émulateur, puis publié
etat_texte = (b'System=Megadrive\nSystemId=megadrive\nGame=Sonic\n'
              b'State=selected\nAction=endgame\n')
subprocess.run(['docker', 'exec', 'faux-recalbox', 'sh', '-c',
    "printf '%s' > /tmp/es_state.inf; pkill -f '[e]mulatorlauncher'; exit 0"
    % etat_texte.decode().replace('\n', '\\n')], check=True)
etat = base64.b64encode(etat_texte).decode()
assert ordre({'action': 'evenement', 'eqId': 3, 'event': 'endgame', 'state': etat})['ok']
# Un relevé parti avant le pkill peut arriver après l'événement : on attend
# que tout se soit posé, pas l'instant qui suit l'annonce.
assert fini(lambda: valeurs()[3].get('dernier_evenement') == 'endgame'
                    and valeurs()[3].get('etat') == 'Menus'
                    and valeurs()[3].get('jeu_en_cours') == 0)
v = valeurs()[3]
assert v['etat'] == 'Menus' and v['jeu_en_cours'] == 0 and v['jeu'] == 'Sonic', v
print('événement du frontend  : ok')

# retrait du relais, comme à la suppression d'un équipement
assert ordre({'action': 'executer', 'eqId': 3, 'ordre': 'retirer_relais'})['ok']
reste = subprocess.run(['docker', 'exec', 'faux-recalbox', 'sh', '-c',
    'ls /recalbox/share/userscripts/ | wc -l'], capture_output=True, text=True).stdout.strip()
assert reste == '0', 'le relais aurait dû être retiré (%s)' % reste
print('relais retiré          : ok')

empreintes = os.path.join(SP, 'known_hosts')
assert os.path.exists(empreintes) and os.path.getsize(empreintes) > 0, 'empreinte SSH non retenue'
r = ordre({'action': 'executer', 'eqId': 3, 'ordre': 'oublier_cle'})
assert r['ok'] and 'oublié' in r['resultat'], r
print('empreinte ssh retenue  : ok (puis oubliée)')

proc.send_signal(signal.SIGTERM); proc.wait(timeout=15)
print('\nTous les contrôles passent.')
