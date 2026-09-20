"""Éprouve la lecture du challenge Recalbox.

    python3 tests/test_challenge.py

La borne garde trois fichiers dans share/system/challenges : current.json
décrit le challenge et le classement des cent premiers, standing.json dit
où nous en sommes. Le relevé n'en rapatrie que ce qui s'affiche — le
reste de current.json, quarante kilo-octets, est le code des règles.

Le relevé ci-dessous a la forme de ce qu'une borne réelle publie, le
20 septembre 2026 ; les pseudonymes du classement sont inventés.
"""
import datetime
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


REEL = json.dumps({
    "id": "2026-09-zevent-bladebuster-t1",
    "nom": "Z EVENT - Blade Buster",
    "jeu": "BladeBuster (High Level Challenge)",
    "systeme": "nes",
    "fin": "2026-09-20T21:59:00.000Z",
    "joueurs": 100, "rang": 0, "ggs": 0, "score": 0,
    "top": [{"r": 1, "p": "Pixelle", "s": 620100},
            {"r": 2, "p": "Kanabo", "s": 618600},
            {"r": 3, "p": "Vif-Argent", "s": 613900},
            {"r": 4, "p": "Tonnerre", "s": 608700},
            {"r": 5, "p": "Mélodie Vasseur", "s": 606500}]})

MIDI = datetime.datetime(2026, 9, 20, 15, 59, tzinfo=datetime.timezone.utc)

print('-- le challenge en cours --')
v = R.lire_challenge(REEL, MIDI)
verifie(v.get('challenge_nom') == 'Z EVENT - Blade Buster', 'son nom')
verifie(v.get('challenge_jeu') == 'BladeBuster (High Level Challenge)', 'son jeu')
verifie(v.get('challenge_joueurs') == 100, 'le nombre de joueurs classés')
verifie(v.get('challenge_restant') == '6 heures',
        'le temps qu’il reste, compté depuis une fin en temps universel')
verifie(v.get('challenge_resume') == 'Pas encore joué',
        'sans rang, on n’a pas encore joué')
verifie(json.loads(v.get('challenge_top'))[0]['p'] == 'Pixelle',
        'la tête du classement voyage en JSON, pour la tuile')

print('-- quand on est classé --')
brut = json.loads(REEL)
brut.update({'rang': 12, 'score': 481200, 'ggs': 7})
v = R.lire_challenge(json.dumps(brut), MIDI)
verifie(v.get('challenge_resume') == '#12 sur 100, 481 200 points',
        'le résumé dit où l’on en est, et les milliers se lisent')
verifie(v.get('challenge_rang') == 12 and v.get('challenge_ggs') == 7,
        'rang et GGs sont des nombres')
brut['rang'] = 1
verifie(R.lire_challenge(json.dumps(brut), MIDI)['challenge_resume'].startswith('#1 '),
        'le rang s’écrit sans ordinal : « 12e » ne se traduirait pas')

print('-- le temps restant --')
for secondes, attendu in ((0, 'terminé'), (-60, 'terminé'), (30, '1 minute'),
                          (3599, '59 minutes'), (3600, '1 heure'),
                          (86399, '23 heures'), (86400, '1 jour'),
                          (300000, '3 jours')):
    verifie(R.duree_lisible(secondes) == attendu,
            '%-7s → %s' % (secondes, attendu))

print('-- ce qui ne se lit pas --')
verifie(R.lire_challenge('') == {}, 'un relevé vide')
verifie(R.lire_challenge('python3: not found') == {}, 'une console sans python3')
verifie(R.lire_challenge('{pas du json}') == {}, 'une charge abîmée')
verifie(R.lire_challenge('{"nom":""}') == {}, 'un challenge sans nom n’en est pas un')
sans_fin = json.loads(REEL)
sans_fin['fin'] = 'pas une date'
verifie(R.lire_challenge(json.dumps(sans_fin), MIDI).get('challenge_restant') == '',
        'une date de fin illisible ne dit rien, et ne casse rien')
verifie(R.lire_challenge('bavardage\n' + REEL, MIDI).get('challenge_nom')
        == 'Z EVENT - Blade Buster',
        'un shell bavard ne gêne pas : seule la dernière ligne compte')

print()
print('Échecs : %d' % rates)
sys.exit(1 if rates else 0)
