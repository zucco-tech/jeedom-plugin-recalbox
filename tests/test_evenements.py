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

print()
print('Échecs : %d' % rates)
sys.exit(1 if rates else 0)
