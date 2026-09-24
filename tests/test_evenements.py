"""Éprouve la lecture des événements publiés par le frontend.

    python3 tests/test_evenements.py

EmulationStation annonce chaque événement deux fois : un mot seul sur
« Recalbox/EmulationStation/Event », et tout ce qu'il sait du jeu sur
« …/EventJson ». Le second évite d'aller relire /tmp/es_state.inf sur la
console — à condition de le ramener aux mêmes clés que ce fichier.
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                '..', 'resources', 'recalboxd'))
import recalboxd as R

rates = 0


def verifie(condition, texte):
    global rates
    print(('  ok   ' if condition else '  RATÉ ') + texte)
    if not condition:
        rates += 1


# Tel que la borne le publie, le 20 septembre 2026.
REEL = json.dumps({
    "Action": "startgameclip",
    "Parameter": "/recalbox/share/roms/nes/Super Mario Bros. 2 (Europe).nes",
    "Version": "2.0",
    "System": {"System": "Nintendo Entertainment System", "SystemId": "nes",
               "DefaultEmulator": {"Emulator": "libretro", "Core": "nestopia"}},
    "Game": {"Game": "Super Mario Bros. 2",
             "GamePath": "/recalbox/share/roms/nes/Super Mario Bros. 2 (Europe).nes",
             "IsFolder": False,
             "ImagePath": "/recalbox/share/roms/nes/media/images/smb2.png",
             "BoxPath": "/recalbox/share/roms/nes/media/boxes/smb2.png",
             "VideoPath": "/recalbox/share/roms/nes/media/videos/smb2.mp4",
             "Developer": "Nintendo", "Publisher": "Nintendo", "Players": "1",
             "Region": "eu", "Genre": "Plateforme, Plateforme / Run & Jump",
             "GenreId": "257", "Favorite": False, "Hidden": False, "Adult": False,
             "SelectedEmulator": {"Emulator": "libretro", "Core": "nestopia"}}})

print('-- un événement du bus, ramené aux clés du fichier d’état --')
etat = R.etat_selon_json(REEL)
verifie(etat.get('Game') == 'Super Mario Bros. 2'
        and etat.get('SystemId') == 'nes'
        and etat.get('Core') == 'nestopia',
        'le jeu, son système et son core')
verifie(etat.get('BoxPath', '').endswith('boxes/smb2.png'),
        'la boîte, que la tuile préfère à la capture')
verifie(etat.get('Favorite') == '0' and etat.get('IsFolder') == '0',
        'les oui-non deviennent des 1 et des 0')
verifie(etat.get('State') == 'selected',
        'l’action dit l’état : un clip qui démarre, c’est un menu')
verifie(R.etat_selon_json(json.dumps({'Action': 'rungame'})).get('State') == 'playing',
        'et rungame, une partie qui commence')

print('-- ce qui n’a pas de sens --')
verifie(R.etat_selon_json('pas du json') == {}, 'une charge illisible ne donne rien')
verifie(R.etat_selon_json('[1, 2]') == {}, 'ni une charge qui n’est pas un objet')
verifie(R.etat_selon_json('{}').get('Action') == '', 'un objet vide non plus')

print('-- la même traduction que le fichier d’état --')
console = R.Console.__new__(R.Console)
console.etiquette = 'test'
console.cpu_precedent = None
console.precedent = {}
console.bus = None
valeurs = console._traduire({'frontend': '1', 'kodi': '0', 'emulateur_actif': '0'},
                            R.etat_selon_json(REEL))
verifie(valeurs.get('jeu') == 'Super Mario Bros. 2'
        and valeurs.get('systeme_id') == 'nes'
        and valeurs.get('etat') == 'Menus',
        'le jeu et l’état arrivent sans toucher à la console')
verifie(valeurs.get('image', '').endswith('boxes/smb2.png'),
        'la jaquette est celle de la boîte')
verifie(valeurs.get('jeu_genre') == 'Plateforme / Run & Jump',
        'le genre est débarrassé de sa redite')
verifie(valeurs.get('jeu_joueurs') == 1 and valeurs.get('jeu_favori') == 0,
        'joueurs et favori sont des nombres')
verifie(all(cle in valeurs for cle in R.CHAMPS_DU_JEU),
        'tous les champs qu’un événement renseigne sont là')

print('-- le chronomètre des parties --')
import time as _temps

chrono = R.Console.__new__(R.Console)
chrono.debut_partie = None
chrono.partie_en_cours = None
verifie(chrono._chronometre('rungame') == {} and chrono.debut_partie is not None,
        'une partie qui commence lance le chronomètre')
chrono.debut_partie = _temps.time() - 754          # douze minutes et demie
sortie = chrono._chronometre('endgame')
verifie(abs(sortie.get('duree_partie', 0) - 12.6) < 0.2,
        'une partie qui finit donne sa durée en minutes')
verifie(chrono.debut_partie is None, 'et le chronomètre repart de zéro')
chrono.debut_partie = _temps.time() - 4
verifie(chrono._chronometre('endgame') == {},
        'un jeu lancé puis quitté aussitôt n’est pas une partie')
verifie(chrono._chronometre('endgame') == {},
        'une fin sans début ne mesure rien')
chrono.debut_partie = _temps.time() - 600
verifie('duree_partie' in chrono._chronometre('shutdown'),
        'une console éteinte en pleine partie compte quand même')
verifie(chrono._chronometre('startgameclip') == {},
        'un clip qui démarre ne touche pas au chronomètre')

print('-- une démonstration n’est pas une partie --')
chrono.debut_partie = None
verifie(chrono._chronometre('rundemo') == {} and chrono.debut_partie is None,
        'le frontend qui lance une démo ne démarre pas le chronomètre')
verifie(chrono._chronometre('enddemo') == {},
        'et sa fin ne compte rien : le palmarès ne se remplit que de vraies parties')

print('-- chaque partie laisse sa ligne --')
chrono._chronometre('rungame', {'Game': 'Super Mario World', 'System': 'Super Nintendo',
                                'SystemId': 'snes'})
chrono.debut_partie = _temps.time() - 900              # un quart d’heure
sortie = chrono._chronometre('endgame', {})
ligne = json.loads(sortie.get('partie_terminee', '{}'))
verifie(ligne.get('jeu') == 'Super Mario World' and ligne.get('systeme_id') == 'snes',
        'la ligne dit quel jeu, sur quel système')
verifie(abs(ligne.get('minutes', 0) - 15.0) < 0.2 and ligne.get('debut') and ligne.get('fin'),
        'et combien de temps, avec le début et la fin')
verifie(sortie.get('duree_partie') == ligne.get('minutes'),
        'la durée seule reste disponible pour les courbes')
chrono._chronometre('rungame', {'Game': 'Tetris'})
chrono.debut_partie = _temps.time() - 5
verifie('partie_terminee' not in chrono._chronometre('endgame', {}),
        'un jeu quitté aussitôt ne laisse pas de ligne')

print('-- la fiche d’un jeu --')
fiche = R.lire_fiche(json.dumps({'desc': 'Combattez des monstres.', 'date': '19911023T000000',
                                 'note': '0.96'}))
verifie(fiche['jeu_description'] == 'Combattez des monstres.', 'la description')
verifie(fiche['jeu_annee'] == 1991, 'l’année, tirée de « 19911023T000000 »')
verifie(fiche['jeu_note'] == 4.8, 'la note, ramenée de 0,96 à 4,8 sur cinq')
verifie(R.lire_fiche('') == R.FICHE_VIDE and R.lire_fiche('python3: not found') == R.FICHE_VIDE,
        'un gamelist absent, ou une console sans python3, donnent une fiche vide')
verifie(R.lire_fiche(json.dumps({'date': 'inconnue', 'note': '7'}))['jeu_annee'] == 0
        and R.lire_fiche(json.dumps({'note': '7'}))['jeu_note'] == 0,
        'une date ou une note aberrantes ne passent pas')

print('-- les fiches déjà lues ne se relisent pas --')
memoire = R.Console.__new__(R.Console)
memoire.fiches = {'/roms/snes/smw.sfc': dict(fiche)}
memoire.fiche_affichee = None
memoire.executer_shell = lambda *a, **k: (_ for _ in ()).throw(AssertionError('relue'))
verifie(memoire._fiche_du_jeu({'GamePath': '/roms/snes/smw.sfc', 'SystemId': 'snes'})
        ['jeu_annee'] == 1991,
        'un jeu qui repasse dans le défilement sort de la mémoire, sans lire le gamelist')
valeurs = {'chemin_rom': '/roms/snes/smw.sfc'}
memoire._suivre_la_fiche(valeurs, {'GamePath': '/roms/snes/smw.sfc', 'SystemId': 'snes'})
verifie(valeurs.get('jeu_description') == 'Combattez des monstres.',
        'la description suit le jeu que la tuile montre')
valeurs = {'chemin_rom': '/roms/snes/smw.sfc'}
memoire._suivre_la_fiche(valeurs, {'GamePath': '/roms/snes/smw.sfc', 'SystemId': 'snes'})
verifie('jeu_description' not in valeurs,
        'et entre deux clips du même jeu, le relevé ne redemande rien')

print('-- le survol des menus ne doit pas effacer la jaquette --')
# Tel que la borne l’enchaîne : en survolant ses listes, le frontend alterne
# l’annonce du jeu et celle du carrousel, et cette dernière ne dit rien du jeu.
SURVOL_SYSTEME = json.dumps({'Action': 'systembrowsing', 'Parameter': 'Super Nintendo',
                             'Version': '2.0'})

survol = R.Console.__new__(R.Console)
survol.etiquette = 'test'
survol.cpu_precedent = None
survol.precedent = {}
survol.bus = None
survol.debut_partie = None
survol.partie_en_cours = None
survol.fiches = {}
survol.fiche_du_moment = None
survol.reveil = type('R', (), {'set': lambda self: None})()
envoye = []
survol._changer = lambda valeurs: envoye.append(dict(valeurs))
survol._suivre_la_fiche = lambda valeurs, etat_es: None

survol._evenement_du_bus(R.etat_selon_json(REEL))
verifie(envoye[-1].get('jeu') == 'Super Mario Bros. 2'
        and envoye[-1].get('image', '').endswith('boxes/smb2.png'),
        'le jeu survolé donne son nom et sa boîte')

survol._evenement_du_bus(R.etat_selon_json(SURVOL_SYSTEME))
verifie('jeu' not in envoye[-1] and 'image' not in envoye[-1],
        'le carrousel qui suit ne renvoie ni jeu vide ni jaquette vide')
verifie(envoye[-1].get('systeme') == 'Super Nintendo',
        'il dit en revanche quel système est survolé')
verifie(envoye[-1].get('etat') == 'Menus' and envoye[-1].get('jeu_en_cours') == 0,
        'et qu’aucune partie ne tourne')

print('-- le logo du système, quand il n’y a pas de jeu --')
TROUVE = '/recalbox/system/resources/logos/snes.svg'

logo = R.Console.__new__(R.Console)
logo.etiquette = 'test'
logo.logos = {}
logo.logo_affiche = None
appels = []


def faux_shell(commande, timeout=0):
    appels.append(commande)
    return 0, TROUVE + '\n'


logo.executer_shell = faux_shell

verifie(logo._logo_du_systeme('snes') == TROUVE, 'le thème de la console donne le logo')
verifie(logo._logo_du_systeme('snes') == TROUVE and len(appels) == 1,
        'un système déjà vu ne redemande rien')
verifie(logo._logo_du_systeme('favorites') == TROUVE and len(appels) == 2,
        'les systèmes virtuels se cherchent comme les autres')
verifie(logo._logo_du_systeme('arcade-manufacturer-data—east') == TROUVE,
        'un fabricant d’arcade au nom exotique garde le sien')
verifie(logo._logo_du_systeme('../../etc/passwd') == '',
        'un identifiant douteux ne part pas dans un shell')
verifie(logo._logo_du_systeme('a b') == '' and logo._logo_du_systeme('x' * 70) == '',
        'ni une espace, ni un nom à rallonge')
verifie(logo._logo_du_systeme('') == '', 'ni un identifiant vide')

logo.logos = {}
logo.logo_affiche = None
valeurs = {'systeme_id': 'snes'}
logo._suivre_le_logo(valeurs)
verifie(valeurs.get('systeme_logo') == TROUVE, 'le relevé fait suivre le logo au système')
valeurs = {'systeme_id': 'snes'}
logo._suivre_le_logo(valeurs)
verifie('systeme_logo' not in valeurs, 'et ne le renvoie pas tant que le système ne change pas')
valeurs = {'temperature': 50}
logo._suivre_le_logo(valeurs)
verifie('systeme_logo' not in valeurs,
        'un relevé qui ne parle pas du système n’efface pas le logo')

print('-- une console muette ne fige pas le logo --')
muette = R.Console.__new__(R.Console)
muette.etiquette = 'test'
muette.logos = {}
muette.logo_affiche = None
muette.executer_shell = lambda commande, timeout=0: (1, '')
verifie(muette._logo_du_systeme('snes') is None,
        'un shell en échec ne répond pas « pas de logo »')


def shell_casse(commande, timeout=0):
    raise OSError('console hors ligne')


muette.executer_shell = shell_casse
verifie(muette._logo_du_systeme('snes') is None, 'une console injoignable non plus')
valeurs = {'systeme_id': 'snes'}
muette._suivre_le_logo(valeurs)
verifie('systeme_logo' not in valeurs and muette.logo_affiche is None,
        'et le relevé suivant redemandera, au lieu de rester sans logo')
muette.executer_shell = faux_shell
muette._suivre_le_logo(valeurs)
verifie(valeurs.get('systeme_logo') == TROUVE, 'ce qu’il fait dès qu’elle répond')

print()
print('Échecs : %d' % rates)
sys.exit(1 if rates else 0)
