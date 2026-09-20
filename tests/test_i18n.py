"""Vérifie que tout ce qui s'affiche est traduisible, et traduit.

    python3 tests/test_i18n.py            dit ce qui manque
    python3 tests/test_i18n.py --liste    les sort une par ligne, à traduire

Jeedom traduit deux sortes de chaînes : celles que le PHP passe à __(), et
celles que les gabarits entourent de doubles accolades. Le catalogue les
range par fichier. Une chaîne oubliée ne casse rien — elle s'affiche en
français dans une interface anglaise, ce qui se voit surtout chez les
autres.
"""
import io
import json
import os
import re
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATALOGUE = os.path.join(RACINE, 'core', 'i18n', 'en_US.json')

# Là où Jeedom cherche des chaînes à traduire.
DOSSIERS = ('core', 'desktop', 'mobile', 'plugin_info')
EXTENSIONS = ('.php', '.js', '.html')

# __('…', __FILE__) : la chaîne peut porter des apostrophes échappées.
APPEL = re.compile(r"__\(\s*'((?:[^'\\]|\\.)*)'\s*,", re.S)
ACCOLADES = re.compile(r'\{\{(.+?)\}\}', re.S)

# Les noms des commandes et des groupes vivent dans des constantes, et ne
# passent par __() qu'au moment de créer la commande : aucune extraction
# ne les verrait dans un appel littéral.
CONSTANTES = re.compile(
    r"const (?:INFOS|ACTIONS|GROUPES) = array\((.*?)\n    \);", re.S)
LIBELLE = re.compile(r"=>\s*array\(\s*'((?:[^'\\]|\\.)*)'")

# LIBELLES liste les mots que le démon fabrique et que traduireValeur()
# repasse un à un dans __() : des chaînes nues, sans clé devant.
MOTS = re.compile(r"const LIBELLES = array\((.*?)\n    \);", re.S)
LITTERALE = re.compile(r"'((?:[^'\\]|\\.)*)'")


def fichiers():
    for dossier in DOSSIERS:
        chemin = os.path.join(RACINE, dossier)
        for base, _, noms in os.walk(chemin):
            for nom in sorted(noms):
                if nom.endswith(EXTENSIONS):
                    complet = os.path.join(base, nom)
                    yield complet, 'plugins/recalbox/' + os.path.relpath(complet, RACINE)


def sans_echappement(texte):
    """Le texte tel qu'il s'affichera : le catalogue ne garde pas les
    antislashs que PHP et JavaScript mettent devant leurs apostrophes."""
    return texte.replace("\\'", "'").replace('\\\\', '\\')


def chaines(contenu):
    """Les chaînes traduisibles d'un fichier, dans l'ordre où elles viennent."""
    trouvees = []
    for brut in APPEL.findall(contenu):
        trouvees.append(sans_echappement(brut))
    for brut in ACCOLADES.findall(contenu):
        texte = sans_echappement(brut.strip())
        # « {{…}} » sert aussi aux gabarits de Jeedom : #id#, $variable…
        if texte and not texte.startswith(('#', '$')):
            trouvees.append(texte)
    for bloc in CONSTANTES.findall(contenu):
        for brut in LIBELLE.findall(bloc):
            trouvees.append(sans_echappement(brut))
    for bloc in MOTS.findall(contenu):
        for brut in LITTERALE.findall(bloc):
            trouvees.append(sans_echappement(brut))
    vues, uniques = set(), []
    for texte in trouvees:
        if texte not in vues:
            vues.add(texte)
            uniques.append(texte)
    return uniques


def controler():
    catalogue = json.load(io.open(CATALOGUE, encoding='utf-8'))
    manquantes = []
    inutiles = []
    total = 0
    for complet, cle in fichiers():
        attendues = chaines(io.open(complet, encoding='utf-8').read())
        connues = catalogue.get(cle, {})
        total += len(attendues)
        for texte in attendues:
            if not connues.get(texte):
                manquantes.append((cle, texte))
        for texte in connues:
            if texte not in attendues:
                inutiles.append((cle, texte))

    if '--liste' in sys.argv:
        for _, texte in manquantes:
            print(texte)
        sys.exit(0)

    print('%d chaînes à traduire, %d au catalogue' % (total, total - len(manquantes)))
    if manquantes:
        print()
        print('Manquantes :')
        for cle, texte in manquantes:
            print('  %-58s %s' % (os.path.basename(cle), texte[:90]))
    if inutiles:
        print()
        print('Au catalogue mais plus dans le code (%d) :' % len(inutiles))
        for cle, texte in inutiles[:10]:
            print('  %-58s %s' % (os.path.basename(cle), texte[:90]))

    print()
    if manquantes:
        print('Échecs : %d chaîne(s) sans traduction' % len(manquantes))
        sys.exit(1)
    print('Tous les contrôles passent.')


if __name__ == '__main__':
    controler()
