"""Éprouve la lecture du morceau joué par le frontend.

    python3 tests/test_musique.py

EmulationStation joue sa musique sans l'annoncer nulle part : on la lit
dans le fichier qu'il garde ouvert. Trois sources, dans cet ordre :

  - la liste de lecture, quand le morceau vient de la playlist distante —
    Recalbox met celle-ci en cache sous le md5 que sa liste annonce, et
    l'entrée porte le titre et l'artiste ;

puis, pour la musique rangée sur la borne, les étiquettes du fichier :

  - ID3v2, en tête de fichier, présent dès les premiers octets — donc
    lisible même pendant que la playlist distante se télécharge ;
  - ID3v1, dans les cent vingt-huit derniers octets, qui n'arrive qu'une
    fois le fichier complet.

Faute d'étiquette, le nom du fichier fait l'affaire — sauf pour le cache
de la playlist, dont les fichiers portent un hachage muet.
"""
import base64
import json
import os
import struct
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


def cadre_v3(nom, texte):
    """Un cadre ID3v2.3 : taille sur quatre octets pleins, texte UTF-16."""
    donnees = b'\x01' + texte.encode('utf-16')
    return nom + struct.pack('>I', len(donnees)) + b'\x00\x00' + donnees


def cadre_v4(nom, texte):
    """Un cadre ID3v2.4 : taille « synchsafe », texte UTF-8."""
    donnees = b'\x03' + texte.encode('utf-8')
    taille = bytes(((len(donnees) >> decalage) & 0x7F)
                   for decalage in (21, 14, 7, 0))
    return nom + taille + b'\x00\x00' + donnees


def tete(version, *cadres):
    corps = b''.join(cadres)
    return base64.b64encode(b'ID3' + bytes([version, 0, 0]) + b'\x00\x00\x02\x00' + corps)


def fin(titre, artiste):
    """Un bloc ID3v1 : « TAG », puis trente caractères par champ."""
    bloc = (b'TAG' + titre.encode('latin-1').ljust(30, b'\x00')
            + artiste.encode('latin-1').ljust(30, b'\x00')).ljust(128, b'\x00')
    return base64.b64encode(b'\xff\xfb' * 64 + bloc)


def entree(**champs):
    return base64.b64encode(json.dumps(champs).encode())


print('-- la liste de lecture --')
verifie(R.musique_en_cours('', '', '', entree(name='Ken', artist='retrokid'))
        == 'Ken — retrokid',
        'titre et artiste, tels que la liste les donne')
verifie(R.musique_en_cours('', '', '', entree(
            name='16 Cartridge 1987 - Balrog Theme (Street Fighter 2)',
            artist='Cartridge 1987'))
        == 'Balrog Theme (Street Fighter 2) — Cartridge 1987',
        'le numéro de piste et l’artiste répété en tête sont retirés')
verifie(R.musique_en_cours('', '', '', entree(name='03 - Zelda', artist=''))
        == 'Zelda',
        'sans artiste, le titre nettoyé suffit')
verifie(R.musique_en_cours('', '', '', entree(name='', artist='Cartridge 1987'))
        == 'Cartridge 1987',
        'sans titre, l’artiste vaut mieux que rien')
verifie(R.musique_en_cours(fin('Étiquette', 'du fichier'), '',
                           tete(3, cadre_v3(b'TIT2', 'De la tête')),
                           entree(name='De la liste', artist=''))
        == 'De la liste',
        'la liste prime sur les étiquettes du fichier')
verifie(R.musique_en_cours('', '', '', base64.b64encode(b'pas du json')) == '',
        'une entrée abîmée ne fait pas planter la lecture')

print('-- les étiquettes de tête --')
verifie(R.musique_en_cours('', '', tete(3, cadre_v3(b'TALB', 'HeadBangers'),
                                        cadre_v3(b'TPE1', 'A_Rival'),
                                        cadre_v3(b'TIT2', "Claw's Theme")))
        == "Claw's Theme — A_Rival",
        'ID3v2.3, tailles pleines, UTF-16 : titre et artiste')
verifie(R.musique_en_cours('', '', tete(4, cadre_v4(b'TIT2', 'Chäteau'),
                                        cadre_v4(b'TPE1', 'Zé')))
        == 'Chäteau — Zé',
        'ID3v2.4, tailles synchsafe, UTF-8 : les accents tiennent')
verifie(R.musique_en_cours('', '', tete(3, cadre_v3(b'TIT2', 'Sans artiste')))
        == 'Sans artiste',
        'sans TPE1, le titre suffit')
verifie(R.musique_en_cours('', '', tete(3, cadre_v3(b'TPE1', 'Cartridge 1987')))
        == 'Cartridge 1987',
        'sans TIT2 — cela arrive — l’artiste seul est affiché')

print('-- la tête prime sur la fin --')
verifie(R.musique_en_cours(fin('Vieux titre', 'Vieil artiste'), '',
                           tete(3, cadre_v3(b'TIT2', 'Le bon titre')))
        == 'Le bon titre',
        'une tête lisible l’emporte sur la fin du fichier')

print('-- les étiquettes de fin --')
verifie(R.musique_en_cours(fin('Put Em Up (Punch-Out!!)', 'bLiNd'))
        == 'Put Em Up (Punch-Out!!) — bLiNd',
        'ID3v1 : titre et artiste, sans le remplissage')
verifie(R.musique_en_cours(fin('Seul', '')) == 'Seul',
        'ID3v1 sans artiste')

print('-- faute d’étiquette --')
verifie(R.musique_en_cours('', '/recalbox/share/music/Chrono Trigger.mp3')
        == 'Chrono Trigger',
        'le nom du fichier, sans son extension')
verifie(R.musique_en_cours('', '/overlay/.music/.cache/91cc113da4b36d8bf60d4e31f8560d59')
        == '',
        'un hachage ne dit rien : mieux vaut ne rien dire')
verifie(R.musique_en_cours('', '') == '', 'aucun fichier ouvert : rien')

print('-- des octets qui ne veulent rien dire --')
verifie(R.musique_en_cours('', '', base64.b64encode(b'\xff\xfb' * 200)) == '',
        'un MP3 sans étiquette ne fait pas planter la lecture')
verifie(R.musique_en_cours('pas du base64 !', '') == '',
        'un relevé abîmé non plus')
verifie(R.musique_en_cours('', '', tete(3, b'TIT2' + struct.pack('>I', 9999)
                                        + b'\x00\x00\x01ab')) == '',
        'un cadre plus long que le bloc lu est ignoré')

print()
print('Échecs : %d' % rates)
sys.exit(1 if rates else 0)
