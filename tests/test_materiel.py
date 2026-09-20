"""Éprouve ce que le plugin lit du matériel de la borne.

    python3 tests/test_materiel.py

Trois lectures qui ne se valident pas sur une borne filaire — d'où ces
contrôles : le niveau des manettes sans fil, l'alimentation du Raspberry
Pi, et le tirage d'un jeu dans un gamelist.
"""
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


print('-- les manettes sans fil --')
verifie(R.etat_batteries([]) == {},
        'sans manette sans fil, rien : une commande vide se comprend mieux qu’un zéro')
seule = R.etat_batteries(['sony_controller_battery_a4|65|Discharging|Wireless Controller'])
verifie(seule.get('manettes_batterie') == 65
        and seule.get('manettes_batterie_detail') == 'Wireless Controller 65 %',
        'une manette : son niveau et son modèle')
deux = R.etat_batteries(['ps|20|Charging|DualSense', 'xb|85|Discharging|Xbox Wireless'])
verifie(deux.get('manettes_batterie') == 20,
        'à plusieurs, c’est la plus basse qui compte — c’est elle qui coupera la partie')
verifie(deux.get('manettes_batterie_detail')
        == 'DualSense 20 % (en charge), Xbox Wireless 85 %',
        'le détail les nomme, et dit celle qui charge')
verifie(R.etat_batteries(['abîmé', 'x||', 'y|pas un nombre|']) == {},
        'des lignes qui ne veulent rien dire ne donnent rien')
verifie(R.etat_batteries(['sans_modele|40|Discharging|'])
        .get('manettes_batterie_detail') == 'sans_modele 40 %',
        'faute de modèle, le nom du périphérique fait l’affaire')

print('-- plusieurs fois la même clé dans un relevé --')
brut = R.lire_collecte('volume=42\nbatterie=a|50|Discharging|M1\nbatterie=b|70|Full|M2')
verifie(brut.get('batteries') == ['a|50|Discharging|M1', 'b|70|Full|M2'],
        'les batteries s’accumulent au lieu de s’écraser')
verifie(brut.get('volume') == '42', 'et le reste du relevé ne change pas')

print('-- l’alimentation du Pi --')
verifie(R.etat_alimentation('0x0') == 'Correcte', 'zéro : tout va bien')
verifie(R.etat_alimentation('0x50005').startswith('Alerte'),
        'sous-tension et fréquence limitée, maintenant')
verifie('déjà' in R.etat_alimentation('0x50000'),
        'les bits hauts ne disent que le passé : l’alerte n’est pas la même')
verifie(R.etat_alimentation('') == '' and R.etat_alimentation('pas un nombre') == '',
        'et ce qui ne se lit pas ne dit rien')

print('-- le tirage d’un jeu --')
XML = '''<gameList>
  <game><path>./smw.smc</path></game>
  <game><path>zelda &amp; co.smc</path></game>
  <folder><path>./Jeux à deux</path></folder>
  <game><path></path></game>
</gameList>'''
verifie(R.chemins_gamelist(XML) == ['./smw.smc', 'zelda & co.smc'],
        'les fichiers seulement, et les entités XML remises en clair')
verifie(R.chemins_gamelist('') == [] and R.chemins_gamelist(None) == [],
        'un gamelist vide ne fait pas tirer dans le vide')

print('-- le genre du jeu --')
verifie(R.lire_genre('Action,Sport / Multisports,Sport') == 'Action · Sport / Multisports',
        'le terme déjà contenu dans un autre est retiré')
verifie(R.lire_genre('Casino,Casino / Machine a sous') == 'Casino / Machine a sous',
        'même quand c’est le premier')
verifie(R.lire_genre('') == '', 'et rien reste rien')

print()
print('Échecs : %d' % rates)
sys.exit(1 if rates else 0)
