"""La liste des commandes de la documentation, fabriquée depuis le code.

    python3 tests/outil_commandes.py      réécrit le bloc des deux docs

Écrite à la main, cette liste a pris vingt commandes de retard en deux
jours. Elle se fabrique désormais depuis les constantes de la classe, et
tests/test_doc.py vérifie qu'elle est à jour : une commande ajoutée sans
description fait échouer le contrôle.

Chaque commande porte aussi ce qu'on sait d'elle — vue fonctionner sur une
borne réelle, seulement contre une imitation, ou pas encore essayée. Une
documentation qui laisse croire qu'une action est validée, alors qu'elle n'a
jamais été envoyée à une console, trompe celui qui la lit.
"""
import io
import json
import os
import re

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLASSE = os.path.join(RACINE, 'core', 'class', 'recalbox.class.php')
CATALOGUE = os.path.join(RACINE, 'core', 'i18n', 'en_US.json')
DEBUT, FIN = '<!-- commandes:debut -->', '<!-- commandes:fin -->'

# Ce qu'on sait de chaque commande. Tenir cette table à jour avec
# docs/essais.md : c'est elle qui s'affiche dans la documentation.
REEL, IMITATION, PAS_ESSAYEE, MATERIEL = 'reel', 'imitation', 'non', 'materiel'
EPROUVE = {
    'manettes_batterie': MATERIEL, 'manettes_batterie_detail': MATERIEL,
    'luminosite': MATERIEL, 'duree_partie': IMITATION,
    'partie_description': IMITATION, 'partie_terminee': IMITATION,
    'rafraichir': PAS_ESSAYEE, 'quitter_jeu': PAS_ESSAYEE,
    'lancer_jeu': IMITATION, 'jeu_hasard': IMITATION, 'arreter': PAS_ESSAYEE,
    # Un Raspberry Pi coupe sa carte réseau une fois éteint : pas de réveil.
    'redemarrer': PAS_ESSAYEE, 'allumer': MATERIEL,
    'redemarrer_frontend': PAS_ESSAYEE, 'volume_regler': IMITATION,
    'lancer_kodi': MATERIEL, 'ecran_on': MATERIEL, 'ecran_off': MATERIEL,
    'luminosite_regler': MATERIEL, 'leds_on': PAS_ESSAYEE,
    'leds_off': PAS_ESSAYEE, 'leds_regler': PAS_ESSAYEE,
    'leds_couleur': PAS_ESSAYEE, 'leds_systeme': PAS_ESSAYEE,
    'leds_clignoter': PAS_ESSAYEE, 'commande': IMITATION,
}
LIBELLES_EPREUVE = {
    'fr_FR': {REEL: 'oui', IMITATION: 'sur une imitation', PAS_ESSAYEE: 'pas encore',
              MATERIEL: 'matériel absent'},
    'en_US': {REEL: 'yes', IMITATION: 'on a fake console', PAS_ESSAYEE: 'not yet',
              MATERIEL: 'hardware missing'},
}

# Ce que dit ou fait chaque commande.
DESCRIPTIONS = {
    'en_ligne': ('La console répond en SSH', 'The console answers over SSH'),
    'etat': ('Menus, En jeu, Démonstration, Veille, Kodi, Frontend arrêté, Hors ligne',
             'Menus, Playing, Demo, Sleeping, Kodi, Frontend stopped, Offline'),
    'rafraichir': ('Force un relevé immédiat', 'Forces an immediate poll'),
    'jeu_en_cours': ('Binaire : une partie tourne. La valeur stable pour un scénario',
                     'Binary: a game is running. The stable value for a scenario'),
    'jeu': ('Le jeu sélectionné — il suit les clips que le frontend fait défiler',
            'The selected game — it follows the clips the frontend scrolls through'),
    'systeme': ('Le nom du système', 'The system name'),
    'systeme_id': ('Son identifiant : `snes`, `fbneo`…', 'Its id: `snes`, `fbneo`…'),
    'systeme_logo': ('Le logo du système, affiché sur la tuile quand aucun jeu '
                     'n’est sélectionné', 'The system logo, shown on the tile when no '
                     'game is selected'),
    'emulateur': ("L'émulateur", 'The emulator'),
    'core': ('Le core libretro', 'The libretro core'),
    'chemin_rom': ('Le chemin du jeu sur la console', "The game's path on the console"),
    'image': ('La boîte du jeu, affichée sur la tuile', "The game's box art, shown on the tile"),
    'jeu_developpeur': ('Qui a développé le jeu', 'Who developed the game'),
    'jeu_editeur': ("Qui l'a édité", 'Who published it'),
    'jeu_genre': ('Son genre, débarrassé des redites', 'Its genre, without repeats'),
    'jeu_region': ('Ses régions', 'Its regions'),
    'jeu_joueurs': ('Combien de joueurs', 'How many players'),
    'jeu_favori': ('Binaire : le jeu est en favori', 'Binary: the game is a favourite'),
    'jeu_partie': ('Le jeu auquel on joue **vraiment**, figé sur la dernière partie',
                   'The game actually **played**, frozen on the last session'),
    'jeu_description': ('Le synopsis du jeu affiché, lu dans son gamelist',
                        'The displayed game\'s synopsis, read from its gamelist'),
    'jeu_annee': ('Son année de sortie', 'Its release year'),
    'jeu_note': ('Sa note, sur cinq', 'Its rating, out of five'),
    'partie_description': ('Le synopsis du jeu de la dernière partie, figé avec elle',
                           'The synopsis of the last session\'s game, frozen with it'),
    'partie_terminee': ('Une ligne par partie finie, historisée : jeu, système, début, fin, minutes — de quoi tenir un palmarès',
                        'One line per finished session, logged: game, system, start, end, minutes — enough for a leaderboard'),
    'jeu_video': ("Le chemin du clip d'aperçu — le plugin ne le rapatrie pas",
                  "The preview clip's path — the plugin does not fetch it"),
    'capture': ("Le chemin de la dernière capture d'écran", "The latest screenshot's path"),
    'dernier_evenement': ('Le dernier événement du frontend : `rungame`, `endgame`…',
                          "The frontend's last event: `rungame`, `endgame`…"),
    'duree_partie': ('La durée de la dernière partie, en minutes, historisée',
                     "The last session's length, in minutes, logged"),
    'frontend': ('Binaire : EmulationStation tourne', 'Binary: EmulationStation is running'),
    'quitter_jeu': ('Ferme le jeu en cours', 'Closes the running game'),
    'lancer_jeu': ('Titre = le système, message = le chemin du jeu',
                   "Title = the system, message = the game's path"),
    'jeu_hasard': ('Message vide : toute la ludothèque ; message = un système : dedans',
                   'Empty message: the whole library; message = a system: within it'),
    'temperature': ('Température du processeur', 'CPU temperature'),
    'cpu': ('Charge du processeur', 'CPU load'),
    'memoire': ('Mémoire utilisée', 'Memory used'),
    'disque_libre': ('Espace libre sur le partage', 'Free space on the share'),
    'disque_utilise': ('Part du partage occupée', 'Share of the disk in use'),
    'uptime': ('Depuis quand la console tourne', 'How long the console has been up'),
    'version': ('La version de Recalbox', 'The Recalbox version'),
    'hostname': ('Le nom réseau de la console', "The console's network name"),
    'ip': ("L'adresse de la console", "The console's address"),
    'volume': ('Le volume général', 'The main volume'),
    'musique': ('Binaire : la musique des menus est activée', 'Binary: menu music is on'),
    'musique_volume': ('Le volume de la musique des menus', 'The menu music volume'),
    'musique_titre': ('Le morceau joué dans les menus, titre et artiste',
                      'The track playing in the menus, title and artist'),
    'luminosite': ("La luminosité de l'écran, s'il est piloté", "Screen brightness, if driven"),
    'arreter': ('Éteint la console proprement', 'Shuts the console down cleanly'),
    'redemarrer': ('Redémarre la console', 'Reboots the console'),
    'allumer': ("Réveil par le réseau. N'existe que si l'adresse MAC est renseignée",
                'Wake on LAN. Only exists when the MAC address is set'),
    'redemarrer_frontend': ('Relance EmulationStation', 'Restarts EmulationStation'),
    'volume_regler': ('Règle le volume général', 'Sets the main volume'),
    'carte': ('La carte reconnue : All-in-One, RGB Dual, JAMMA, JVS',
              'The detected board: All-in-One, RGB Dual, JAMMA, JVS'),
    'leds': ('Combien de LEDs le plugin peut piloter', 'How many LEDs the plugin can drive'),
    'manettes': ('Combien de manettes sont branchées', 'How many gamepads are plugged in'),
    'manettes_noms': ('Leurs noms', 'Their names'),
    'manettes_batterie': ('Le niveau le plus bas des manettes sans fil ; vide s’il n’y en a pas',
                          'The lowest wireless gamepad level; empty when there are none'),
    'manettes_batterie_detail': ('Chaque manette sans fil et son niveau',
                                 'Each wireless gamepad and its level'),
    'alimentation': ('Ce que le Raspberry Pi dit de son courant', 'What the Pi says about its power'),
    'reseau': ('Ethernet gigabit, Wi-Fi et son SSID…', 'Gigabit Ethernet, Wi-Fi and its SSID…'),
    'maj_branche': ('La branche de mise à jour de Recalbox', "Recalbox's update branch"),
    'systemes': ('Systèmes installés, comptés une fois par heure', 'Systems installed, counted hourly'),
    'jeux': ('Jeux de la ludothèque, comptés une fois par heure', 'Games in the library, counted hourly'),
    'modele': ('La machine', 'The machine'),
    'patron': ('Le niveau de soutien Patreon, sans la clé', 'The Patreon tier, without the key'),
    'lancer_kodi': ('Lance Kodi', 'Launches Kodi'),
    'ecran_on': ("Allume l'écran", 'Turns the screen on'),
    'ecran_off': ("Éteint l'écran", 'Turns the screen off'),
    'luminosite_regler': ("Règle la luminosité de l'écran", 'Sets the screen brightness'),
    'leds_luminosite': ('La luminosité des boutons', 'Button brightness'),
    'leds_couleurs': ('Les couleurs réelles de chaque touche, pour la tuile',
                      'The real colour of each key, for the tile'),
    'leds_on': ('Allume les boutons', 'Turns the buttons on'),
    'leds_off': ('Éteint les boutons', 'Turns the buttons off'),
    'leds_regler': ('Règle leur luminosité', 'Sets their brightness'),
    'leds_couleur': ('Une couleur unie : `#RRGGBB` ou `255 0 0`',
                     'A single colour: `#RRGGBB` or `255 0 0`'),
    'leds_systeme': ('Rend au panneau les couleurs du système — à lancer après un essai',
                     'Gives the panel back its system colours — run it after a test'),
    'leds_clignoter': ('Fait clignoter les boutons', 'Makes the buttons blink'),
    'ra_pseudo': ('Le compte RetroAchievements de la console', "The console's RetroAchievements account"),
    'ra_actif': ('Binaire : les défis sont activés', 'Binary: achievements are enabled'),
    'ra_hardcore': ('Binaire : mode hardcore', 'Binary: hardcore mode'),
    'ra_points': ('Les points du compte', "The account's points"),
    'ra_rang': ('Son classement', 'Its ranking'),
    'ra_succes_jour': ('Les succès obtenus aujourd’hui', 'Achievements unlocked today'),
    'ra_dernier': ('Le dernier succès obtenu', 'The latest achievement'),
    'ra_progression': ('La progression sur le jeu en cours', 'Progress on the current game'),
    'ra_statut': ('Ce que RetroAchievements dit de la partie', 'What RetroAchievements says about the session'),
    'ra_rafraichir': ('Relit le compte sur RetroAchievements', 'Reads the account from RetroAchievements again'),
    'challenge_nom': ('Le challenge Recalbox qui court', 'The running Recalbox challenge'),
    'challenge_jeu': ('Son jeu', 'Its game'),
    'challenge_restant': ('Le temps qu’il reste', 'The time left'),
    'challenge_rang': ('Votre rang, historisé', 'Your rank, logged'),
    'challenge_score': ('Votre score, historisé', 'Your score, logged'),
    'challenge_ggs': ('Vos GGs', 'Your GGs'),
    'challenge_joueurs': ('Combien de joueurs classés', 'How many players are ranked'),
    'challenge_resume': ('« Pas encore joué », ou votre place', '"Not played yet", or your place'),
    'challenge_top': ('Les cinq premiers, pour le podium de la tuile',
                      'The top five, for the podium on the tile'),
    'commande': ('Exécute sur la console le texte passé en message',
                 'Runs the message text on the console'),
}

SOUS_TYPES = {
    'fr_FR': {'binary': 'binaire', 'numeric': 'nombre', 'string': 'texte',
              'other': 'bouton', 'slider': 'curseur', 'message': 'message', 'color': 'couleur'},
    'en_US': {'binary': 'binary', 'numeric': 'number', 'string': 'text',
              'other': 'button', 'slider': 'slider', 'message': 'message', 'color': 'colour'},
}
TITRES = {
    'fr_FR': ('Toujours présentes', 'Commande', 'Type', 'Ce qu’elle dit, ou fait',
              'Éprouvée sur une borne', 'info', 'action'),
    'en_US': ('Always present', 'Command', 'Type', 'What it says, or does',
              'Tested on a cabinet', 'info', 'action'),
}


def lire_classe():
    """Les groupes et les commandes, dans l'ordre où la classe les déclare."""
    s = io.open(CLASSE, encoding='utf-8').read()
    groupes = re.findall(r"'([a-z]+)'\s*=>\s*array\(\s*'((?:[^'\\]|\\.)*)'",
                         re.search(r'const GROUPES = array\((.*?)\n    \);', s, re.S).group(1))
    commandes = []
    for bloc, type_cmd in (('INFOS', 'info'), ('ACTIONS', 'action')):
        corps = re.search(r'const %s = array\((.*?)\n    \);' % bloc, s, re.S).group(1)
        for logical, reste in re.findall(r"'([a-z0-9_]+)'\s*=>\s*array\((.*?)\),\s*$", corps, re.M):
            morceaux = re.findall(r"'((?:[^'\\]|\\.)*)'", reste)
            nom, sous_type = morceaux[0].replace("\\'", "'"), morceaux[1]
            groupe = morceaux[-1] if morceaux[-1] in dict(groupes) else ''
            commandes.append((logical, type_cmd, nom, sous_type, groupe))
    return [(g, n.replace("\\'", "'")) for g, n in groupes], commandes


def fabriquer(langue):
    groupes, commandes = lire_classe()
    traduction = {}
    if langue == 'en_US':
        traduction = json.load(io.open(CATALOGUE, encoding='utf-8'))[
            'plugins/recalbox/core/class/recalbox.class.php']
    t = TITRES[langue]
    rang = 0 if langue == 'fr_FR' else 1
    lignes = [DEBUT, '']
    for cle, libelle in [('', t[0])] + groupes:
        du_groupe = [c for c in commandes if c[4] == cle]
        if not du_groupe:
            continue
        lignes += ['### ' + traduction.get(libelle, libelle), '',
                   '| %s | %s | %s | %s |' % t[1:5], '| --- | --- | --- | --- |']
        for logical, type_cmd, nom, sous_type, _ in du_groupe:
            genre = t[5] if type_cmd == 'info' else t[6]
            lignes.append('| %s | %s, %s | %s | %s |' % (
                traduction.get(nom, nom), genre, SOUS_TYPES[langue].get(sous_type, sous_type),
                DESCRIPTIONS[logical][rang],
                LIBELLES_EPREUVE[langue][EPROUVE.get(logical, REEL)]))
        lignes.append('')
    lignes.append(FIN)
    return '\n'.join(lignes)


def manquantes():
    """Les commandes du code qui n'ont pas de description."""
    return [c[0] for c in lire_classe()[1] if c[0] not in DESCRIPTIONS]


if __name__ == '__main__':
    absentes = manquantes()
    if absentes:
        raise SystemExit('commandes sans description : ' + ', '.join(absentes))
    for langue in ('fr_FR', 'en_US'):
        chemin = os.path.join(RACINE, 'docs', langue, 'index.md')
        texte = io.open(chemin, encoding='utf-8').read()
        if DEBUT not in texte:
            raise SystemExit('%s : marqueurs %s / %s absents' % (chemin, DEBUT, FIN))
        avant, reste = texte.split(DEBUT, 1)
        apres = reste.split(FIN, 1)[1]
        io.open(chemin, 'w', encoding='utf-8').write(avant + fabriquer(langue) + apres)
        print('%s : liste des commandes réécrite' % langue)
