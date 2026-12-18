"""Le changelog que le Market attend à la racine, tiré de celui qui fait foi."""
import io
import os

# La racine du dépôt, déduite de l'emplacement de ce fichier : l'outil se
# lance aussi bien depuis la racine que depuis tests/.
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(RACINE, 'docs/fr_FR/changelog.md')
CIBLE = os.path.join(RACINE, 'changelog.md')

ENTETE = """<!-- Ce fichier est fabriqué à partir de docs/fr_FR/changelog.md, qui fait
     foi : c'est celui-là qu'on modifie. tests/test_doc.py vérifie que les
     deux disent la même chose. Le Market Jeedom attend un changelog à la
     racine du dépôt ; la documentation, elle, vit dans docs/. -->

# Journal des versions

La même chose [en anglais](docs/en_US/changelog.md).

"""


def fabriquer():
    source = io.open(SOURCE, encoding='utf-8').read()
    corps = source.split('# Changelog', 1)[1].lstrip('\n')
    return ENTETE + corps


if __name__ == '__main__':
    io.open(CIBLE, 'w', encoding='utf-8').write(fabriquer())
    print('changelog.md écrit : %d octets' % os.path.getsize(CIBLE))
