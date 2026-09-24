"""Éprouve la lecture des touches d'une carte All-in-One.

    python3 tests/test_touches.py

Trois pièges, tous rencontrés sur une vraie borne :

  - la carte annonce « red green blue » alors qu'elle câble vert, rouge,
    bleu : un bouton rouge se lisait vert ;
  - une LED à mi-luminosité ne doit pas devenir une pastille noire ;
  - le bouton n est la LED b<n>, et non l'ordre dans lequel le script de
    palette de Recalbox range ses couleurs.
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


def carte(**boutons):
    """Fabrique un relevé de LEDs : bouton='intensité@luminosité'."""
    morceaux = []
    for nom, valeur in boutons.items():
        intensite, _, luminosite = valeur.partition('@')
        morceaux.append('/sys/class/leds/aio_%s/brightness:%s' % (nom, luminosite or '255'))
        morceaux.append('/sys/class/leds/aio_%s/multi_intensity:%s' % (nom, intensite))
    return ';'.join(morceaux) + ';'


print('-- la couleur annoncée ment --')
# Le panneau écrit « 0 255 0 » pour allumer un bouton en rouge : les LEDs
# sont câblées vert, rouge, bleu.
lu = R.couleurs_leds(carte(p1_b1_1='0 255 0'), 'red green blue')
verifie(lu.get('p1', [''])[0] == '#ff0000', 'annoncée « red green blue » : lue en rouge')
lu = R.couleurs_leds(carte(p1_b1_1='0 255 0'), 'green red blue')
verifie(lu.get('p1', [''])[0] == '#ff0000', 'annoncée « green red blue » : même résultat')
lu = R.couleurs_leds(carte(p1_b1_1='0 0 255'), 'red green blue')
verifie(lu.get('p1', [''])[0] == '#0000ff', 'le bleu reste bleu')
lu = R.couleurs_leds(carte(p1_b1_1='255 255 0'), 'red green blue')
verifie(lu.get('p1', [''])[0] == '#ffff00', 'le jaune reste jaune')

print('\n-- l\'allumage --')
lu = R.couleurs_leds(carte(p1_b1_1='0 255 0@0'), 'red green blue')
verifie(lu.get('p1', [''])[0] == 'off', 'luminosité nulle : la touche est éteinte')
lu = R.couleurs_leds(carte(p1_b1_1='0 255 0@128'), 'red green blue')
verifie(lu.get('p1', [''])[0] == '#ff0000',
        'à mi-luminosité, la teinte reste lisible (et non presque noire)')

print('\n-- l\'ordre des boutons --')
palette = dict(('p1_b%d_1' % n, '0 %d 0' % (40 * n)) for n in range(1, 7))
lu = R.couleurs_leds(carte(**palette), 'red green blue')['p1']
verifie(lu[0] == '#280000' and lu[5] == '#f00000',
        'le bouton n est la LED b<n>, dans l\'ordre')
verifie(len(lu) == 6, 'sans select ni start, six touches seulement')

print('\n-- les deux postes et les touches de service --')
lu = R.couleurs_leds(carte(p1_b1_1='0 255 0', p2_b1_1='0 0 255',
                           p1_select_1='170 170 170', p1_start_1='170 170 170@0',
                           hotkey_1='255 255 255'), 'red green blue')
verifie(lu['p1'][0] == '#ff0000' and lu['p2'][0] == '#0000ff', 'chaque poste a ses couleurs')
verifie(lu['p1'][1] == '#aaaaaa', 'select prend sa place après les boutons')
verifie(lu['p1'][2] == 'off', 'start éteint reste éteint')
verifie(lu.get('hk') == '#ffffff', 'la hotkey est à part')

print('\n-- une borne sans carte --')
verifie(R.couleurs_leds('') == {}, 'aucune LED : rien à montrer')
verifie(R.couleurs_leds(None) == {}, 'aucun relevé : rien à montrer')
verifie(R.couleurs_leds(carte(p1_b1_1='pas des nombres'), 'red green blue') == {},
        'valeurs illisibles : rien à montrer')

print('\n-- écrire une couleur, dans l’ordre où le matériel l’attend --')
# La lecture corrige déjà l’annonce menteuse du pilote ; l’écriture doit le
# faire aussi, sans quoi demander du vert allume du rouge. Mesuré sur la
# borne le 12 septembre 2026, et c’est ce que fait son propre panneau.
vert = R.ordre_leds_couleur('#00ff00')
verifie('"red green blue"|"") sortie="255 0 0"' in vert,
        'un pilote qui annonce « red green blue » reçoit le vert en tête')
rouge = R.ordre_leds_couleur('#ff0000')
verifie('"red green blue"|"") sortie="0 255 0"' in rouge,
        'et le rouge en deuxième position')
bleu = R.ordre_leds_couleur('0 0 255')
verifie('"red green blue"|"") sortie="0 0 255"' in bleu,
        'le bleu ne bouge pas, et « 0 0 255 » se lit comme « #0000ff »')
verifie('green) sortie="$sortie 255"' in vert,
        'un pilote qui annonce un autre ordre est cru sur parole')
verifie(R.ordre_leds_couleur('#00ff00').count('%') == 0,
        'le bloc ne garde aucun gabarit non rempli')
for mauvais in ('', 'bleu', '1 2', '1 2 3 4'):
    try:
        R.ordre_leds_couleur(mauvais)
        verifie(False, 'une couleur illisible doit être refusée : %r' % mauvais)
    except RuntimeError:
        verifie(True, 'couleur refusée : %r' % (mauvais or 'vide'))

print('\n' + ('%d contrôle(s) en échec' % rates if rates else 'Tous les contrôles passent.'))
sys.exit(1 if rates else 0)
