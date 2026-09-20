import base64, os, sys, threading
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'resources', 'recalboxd'))
import recalboxd as R

ES = """System=Super Nintendo
SystemId=snes
Game=Super Mario World
GamePath=/recalbox/share/roms/snes/smw.smc
ImagePath=/recalbox/share/roms/snes/media/images/smw.png
State=playing
Action=rungame
Emulator=libretro
Core=snes9x
IsFolder=0
"""
b64 = base64.b64encode(ES.encode()).decode()

RELEVE = """version=9.2.3
hostname=RECALBOX
uptime=12345.67
cpustat=cpu  1000 0 500 8000 500 0 0 0 0 0
meminfo=2000000 1200000 
disk=30000000 10000000 20000000
temp=48123
volume=75
musique=1
ip=192.168.1.30
frontend=1
emulateur_actif=1
kodi=0
relais=1
etat=""" + b64

c = R.Console.__new__(R.Console)
c.etiquette = 'test'; c.cpu_precedent = None; c.precedent = {}
# Sans bus à l'écoute, le relevé reste la seule source des mesures.
c.bus = None
envoyes = []
class FauxJeedom:
    def signaler(self, eq, v): envoyes.append((eq, v))
c.jeedom = FauxJeedom(); c.eq_id = 7

brut = R.lire_collecte(RELEVE)
v = c._traduire(brut)
print('--- premier relevé ---')
for k in sorted(v): print('  %-18s %s' % (k, v[k]))

attendu = {
    'etat': 'Jeu en cours', 'jeu_en_cours': 1, 'frontend': 1,
    'jeu': 'Super Mario World', 'systeme': 'Super Nintendo', 'systeme_id': 'snes',
    'emulateur': 'libretro', 'core': 'snes9x',
    'chemin_rom': '/recalbox/share/roms/snes/smw.smc',
    'image': '/recalbox/share/roms/snes/media/images/smw.png',
    'temperature': 48.1, 'memoire': 40.0, 'disque_utilise': 33.3,
    'disque_libre': 19.1, 'volume': 75, 'musique': 1, 'version': '9.2.3',
    'hostname': 'RECALBOX', 'ip': '192.168.1.30', 'uptime': 12345,
}
for k, val in attendu.items():
    assert v.get(k) == val, 'attendu %s=%r, obtenu %r' % (k, val, v.get(k))
assert 'cpu' not in v, 'pas de charge CPU au premier relevé'

# deuxième relevé : la charge CPU se calcule, le seuil filtre la température
RELEVE2 = RELEVE.replace('cpustat=cpu  1000 0 500 8000 500 0 0 0 0 0',
                         'cpustat=cpu  1400 0 700 8300 600 0 0 0 0 0')
RELEVE2 = RELEVE2.replace('temp=48123', 'temp=48222')
v2 = c._traduire(R.lire_collecte(RELEVE2))
print('--- second relevé ---')
print('  cpu =', v2.get('cpu'), ' temperature =', v2.get('temperature'))
assert v2['cpu'] == 60.0, v2['cpu']

c._changer(v); c._changer(v2)
paquets = [p for p in envoyes if p[1]]
print('--- envois à Jeedom ---')
for eq, vals in paquets: print('  ', sorted(vals))
assert 'temperature' not in paquets[1][1], 'un dixième de degré ne doit rien envoyer'
assert paquets[1][1].get('cpu') == 60.0

# frontend arrêté, console en veille, Kodi
for cas, attendu_etat in (({'frontend': '0', 'kodi': '0'}, 'Frontend arrêté'),
                          ({'frontend': '1', 'kodi': '1'}, 'Kodi'),
                          ({'frontend': '1', 'kodi': '0', 'etat': base64.b64encode(
                              b'State=selected\nAction=sleep\n').decode()}, 'Veille'),
                          ({'frontend': '1', 'kodi': '0', 'emulateur_actif': '0',
                            'etat': base64.b64encode(b'State=selected\nAction=gamelistbrowsing\n').decode()}, 'Menus')):
    b = dict(brut); b.update(cas)
    obtenu = c._traduire(b)['etat']
    assert obtenu == attendu_etat, '%s -> %s (attendu %s)' % (cas, obtenu, attendu_etat)
    print('  état %-18s ok' % attendu_etat)

# le lancement d'un jeu : chemin relatif, système déduit
cmd = R.ordre_lancer_jeu('', 'snes/Super Mario World.smc')
assert "-system snes" in cmd and "'/recalbox/share/roms/snes/Super Mario World.smc'" in cmd, cmd
piege = R.ordre_lancer_jeu('snes', '/recalbox/share/roms/snes/$(reboot).smc')
assert "'/recalbox/share/roms/snes/$(reboot).smc'" in piege and 'sh -c \"' not in piege and 'echo \"jeu introuvable : ' not in piege, piege
print('--- lancement ---\n  système déduit et chemin cité correctement')
try:
    R.ordre_lancer_jeu('', '')
    raise SystemExit('un lancement sans jeu aurait dû être refusé')
except RuntimeError as e:
    print('  refus attendu :', e)

print('\nTous les contrôles passent.')
