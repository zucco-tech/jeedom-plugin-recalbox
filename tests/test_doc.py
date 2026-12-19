"""Vérifie que la documentation tient debout, et que le Market y trouvera son compte.

    python3 tests/test_doc.py

Le Market Jeedom publie la documentation depuis docs/fr_FR/index.md, tous
les jours à midi cinq, et attend un changelog à la racine du dépôt. Rien de
tout cela n'échoue bruyamment quand c'est absent ou périmé : une doc
manquante s'affiche vide, un changelog en retard ne dit rien. D'où ces
contrôles.
"""
import io
import json
import os
import re
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(RACINE)
sys.path.insert(0, os.path.join(RACINE, 'tests'))
import outil_changelog
import outil_commandes

rates = 0


def verifie(condition, texte):
    global rates
    print(('  ok   ' if condition else '  RATÉ ') + texte)
    if not condition:
        rates += 1


def lire(chemin):
    return io.open(chemin, encoding='utf-8').read()


info = json.load(io.open('plugin_info/info.json', encoding='utf-8'))
version = info['version']

print('-- ce que le Market vient chercher --')
verifie(os.path.exists('changelog.md'), 'un changelog à la racine du dépôt')
verifie(lire('changelog.md') == outil_changelog.fabriquer(),
        'et il dit la même chose que docs/fr_FR/changelog.md '
        '(sinon : python3 tests/outil_changelog.py)')
for langue in info['language']:
    verifie(os.path.exists('docs/%s/index.md' % langue),
            'la documentation en %s, là où le robot la lit' % langue)
    verifie(os.path.exists('docs/%s/changelog.md' % langue),
            'son journal des versions en %s' % langue)
verifie(os.path.exists('LICENSE'), 'la licence, que le Market demande')
verifie(info.get('licence', '') != '' and info.get('author', '') != '',
        'la licence et l’auteur déclarés dans info.json')

print('-- la version --')
for chemin in ('docs/fr_FR/changelog.md', 'docs/en_US/changelog.md'):
    verifie(re.search(r'^## %s\s*$' % re.escape(version), lire(chemin), re.M) is not None,
            '%s a bien une entrée pour la version %s' % (os.path.basename(chemin), version))

print('-- les liens que le Market publiera --')
for cle in ('documentation', 'changelog'):
    url = info.get(cle, '')
    verifie('#language#' in url, '%s : l’URL porte le marqueur de langue' % cle)
    for langue in info['language']:
        chemin = re.sub(r'^https://github\.com/[^/]+/[^/]+/blob/[^/]+/', '',
                        url.replace('#language#', langue))
        verifie(os.path.exists(chemin),
                '%s existe pour %s' % (chemin, langue))

print('-- les images de la documentation --')
for langue in info['language']:
    chemin = 'docs/%s/index.md' % langue
    dossier = os.path.dirname(chemin)
    for lien in re.findall(r'!\[[^\]]*\]\(([^)]+)\)', lire(chemin)):
        if lien.startswith('http'):
            continue
        verifie(os.path.exists(os.path.normpath(os.path.join(dossier, lien))),
                'l’image %s de la doc %s est bien là' % (lien, langue))

print('-- la documentation dit ce qu’elle doit --')
for langue, attendu in (('fr_FR', ('# Prérequis', 'Ce qui est vérifié')),
                        ('en_US', ('# Requirements', 'What is verified'))):
    texte = lire('docs/%s/index.md' % langue)
    for titre in attendu:
        verifie(titre in texte, '%s : la section « %s »' % (langue, titre))

print('-- la liste des commandes --')
verifie(outil_commandes.manquantes() == [],
        'chaque commande du code a sa description (sinon : outil_commandes.py)')
for langue in info['language']:
    texte = lire('docs/%s/index.md' % langue)
    bloc = texte.split(outil_commandes.DEBUT, 1)[-1].split(outil_commandes.FIN, 1)[0]
    verifie(outil_commandes.DEBUT + bloc + outil_commandes.FIN == outil_commandes.fabriquer(langue),
            '%s : la liste est à jour (sinon : python3 tests/outil_commandes.py)' % langue)

print('-- les deux langues disent la même chose --')
titres = {l: re.findall(r'^# .+$', lire('docs/%s/index.md' % l), re.M) for l in info['language']}
verifie(len(set(len(t) for t in titres.values())) == 1,
        'autant de sections dans chaque langue (%s)' % ', '.join(
            '%s : %d' % (l, len(t)) for l, t in titres.items()))

print('-- rien de personnel --')
for langue in info['language']:
    texte = lire('docs/%s/index.md' % langue)
    # Une adresse MAC n'a rien à faire dans la documentation : celle d'une
    # console se lit sur la console, la doc dit seulement où.
    verifie(re.search(r'\b([0-9a-f]{2}:){5}[0-9a-f]{2}\b', texte, re.I) is None,
            '%s : aucune adresse MAC' % langue)
    verifie(re.search(r'192\.168\.1\.(50|100|27|200)\b', texte) is None,
            '%s : aucune adresse de la maison' % langue)
for chemin in ('docs/essais.md', 'docs/evolutions.md', 'README.md'):
    texte = lire(chemin)
    # Aucune adresse matérielle, et aucune adresse privée hors les exemples
    # que la documentation assume : .10 pour Jeedom, .30 pour une console.
    verifie(re.search(r'([0-9a-f]{2}:){5}[0-9a-f]{2}', texte, re.I) is None,
            '%s : aucune adresse matérielle' % chemin)
    adresses = set(re.findall(r'192\.168\.\d+\.\d+', texte)) - {'192.168.1.10', '192.168.1.30'}
    verifie(not adresses,
            '%s : aucune adresse privée en dehors des exemples (%s)'
            % (chemin, ', '.join(sorted(adresses)) or 'aucune'))

print('-- la dépendance Python --')
# Jeedom lit la version comme un minimum pour vérifier, mais installe
# EXACTEMENT celle-là sur une machine neuve. Épinglée trop bas, elle arrive
# cassée : paramiko 2.9.0 ne s'importe plus avec une cryptography récente, et
# c'est ce qu'une installation fraîche a reçu le 21 septembre 2026. D'où un
# plancher récent, et ce contrôle.
paquets = json.load(io.open('plugin_info/packages.json', encoding='utf-8'))
version = (paquets.get('pip3', {}).get('paramiko') or {}).get('version', '')
verifie(version != '', 'paramiko a une version minimale déclarée')
verifie(not re.search(r'[<>=]', version),
        'sans opérateur : Jeedom ne sait pas vérifier « >= », il accepterait tout')
majeur = tuple(int(x) for x in re.findall(r'\d+', version)[:2]) if version else (0, 0)
verifie(majeur >= (3, 4),
        'au moins 3.4 : en dessous, une installation neuve reçoit un paramiko qui ne '
        's’importe plus')

print()
print('Échecs : %d' % rates)
sys.exit(1 if rates else 0)
