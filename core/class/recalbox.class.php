<?php
/* This file is part of Jeedom.
 *
 * Jeedom is free software: you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation, either version 3 of the License, or
 * (at your option) any later version.
 *
 * Jeedom is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 * GNU General Public License for more details.
 *
 * You should have received a copy of the GNU General Public License
 * along with Jeedom. If not, see <http://www.gnu.org/licenses/>.
 */

require_once __DIR__ . '/../../../../core/php/core.inc.php';

/**
 * Consoles Recalbox, en local.
 *
 * Le démon Python tient une connexion SSH avec chaque console, relève son
 * état à intervalle régulier et poste les changements sur
 * core/php/jeerecalbox.php. Un petit relais, posé sur la console, écoute le
 * bus MQTT d'EmulationStation et fait remonter les événements du frontend au
 * moment où ils arrivent. Rien ne passe par Internet.
 */
class recalbox extends eqLogic
{
    /* La clé d'API de RetroAchievements est un secret : le coeur la chiffre
       en base dès lors qu'elle est déclarée ici. */
    public static $_encryptConfigKey = array('racle');

    /* Les plugins de la maison se suivent de dix en dix — 55810, 55820,
       55830 — et deux démons ne peuvent pas écouter sur le même port. 55830
       était celui d'Anycubic, déjà en service : Recalbox a pris le suivant. */
    const PORT_DEFAUT = 55840;
    const INTERVALLE_DEFAUT = 10;

    /* Les groupes de commandes.
       clé => [libellé, coché par défaut] */
    const GROUPES = array(
        'jeu'      => array('Jeu en cours', 1),
        'mesures'  => array('Mesures système', 1),
        'controle' => array('Contrôle', 1),
        'materiel' => array('Matériel de la borne', 1),
        'leds'     => array('LEDs de la borne', 0),
        'defis'    => array('Défis RetroAchievements', 0),
        'challenges' => array('Challenges Recalbox', 0),
        'kodi'     => array('Kodi', 0),
        'ecran'    => array('Écran piloté', 0),
        'ssh'      => array('Commande SSH', 0),
    );

    /* Les commandes info.
       logicalId => [nom, sous-type, unité, historisée par défaut, groupe]
       Un groupe vide : la commande est toujours créée. */
    const INFOS = array(
        'en_ligne'          => array('En ligne', 'binary', '', 0, ''),
        'etat'              => array('État', 'string', '', 0, ''),
        'jeu_en_cours'      => array('Jeu en cours', 'binary', '', 0, 'jeu'),
        'jeu'               => array('Jeu', 'string', '', 0, 'jeu'),
        'systeme'           => array('Système', 'string', '', 0, 'jeu'),
        'systeme_id'        => array('Identifiant système', 'string', '', 0, 'jeu'),
        'systeme_logo'      => array('Logo du système', 'string', '', 0, 'jeu'),
        'emulateur'         => array('Émulateur', 'string', '', 0, 'jeu'),
        'core'              => array('Core', 'string', '', 0, 'jeu'),
        'chemin_rom'        => array('Chemin du jeu', 'string', '', 0, 'jeu'),
        'image'             => array('Jaquette', 'string', '', 0, 'jeu'),
        'jeu_developpeur'   => array('Développeur du jeu', 'string', '', 0, 'jeu'),
        'jeu_editeur'       => array('Éditeur du jeu', 'string', '', 0, 'jeu'),
        'jeu_genre'         => array('Genre du jeu', 'string', '', 0, 'jeu'),
        'jeu_region'        => array('Région du jeu', 'string', '', 0, 'jeu'),
        'jeu_joueurs'       => array('Nombre de joueurs', 'numeric', '', 0, 'jeu'),
        'jeu_favori'        => array('Jeu en favori', 'binary', '', 0, 'jeu'),
        'jeu_partie'        => array('Jeu de la partie', 'string', '', 0, 'jeu'),
        'partie_description' => array('Description de la partie', 'string', '', 0, 'jeu'),
        'jeu_description'   => array('Description du jeu', 'string', '', 0, 'jeu'),
        'jeu_annee'         => array('Année du jeu', 'numeric', '', 0, 'jeu'),
        'jeu_note'          => array('Note du jeu', 'numeric', '/5', 0, 'jeu'),
        'jeu_video'         => array('Clip du jeu', 'string', '', 0, 'jeu'),
        'capture'           => array('Dernière capture d’écran', 'string', '', 0, 'jeu'),
        'dernier_evenement' => array('Dernier événement', 'string', '', 0, 'jeu'),
        'duree_partie'      => array('Durée de la partie', 'numeric', 'min', 1, 'jeu'),
        'partie_terminee'   => array('Partie terminée', 'string', '', 1, 'jeu'),
        'frontend'          => array('Frontend actif', 'binary', '', 0, 'jeu'),
        'temperature'       => array('Température', 'numeric', '°C', 1, 'mesures'),
        'cpu'               => array('Charge CPU', 'numeric', '%', 1, 'mesures'),
        'memoire'           => array('Mémoire utilisée', 'numeric', '%', 0, 'mesures'),
        'disque_libre'      => array('Espace libre', 'numeric', 'Go', 0, 'mesures'),
        'disque_utilise'    => array('Disque utilisé', 'numeric', '%', 0, 'mesures'),
        'uptime'            => array('Temps de fonctionnement', 'numeric', 's', 0, 'mesures'),
        'version'           => array('Version Recalbox', 'string', '', 0, 'mesures'),
        'hostname'          => array('Nom réseau', 'string', '', 0, 'mesures'),
        'ip'                => array('Adresse IP', 'string', '', 0, 'mesures'),
        'volume'            => array('Volume', 'numeric', '%', 0, 'controle'),
        'musique'           => array('Musique du menu', 'binary', '', 0, 'controle'),
        'luminosite'        => array('Luminosité', 'numeric', '%', 0, 'ecran'),
        'musique_volume'    => array('Volume de la musique', 'numeric', '%', 0, 'controle'),
        'musique_titre'     => array('Musique en cours', 'string', '', 0, 'controle'),
        'carte'             => array('Carte', 'string', '', 0, 'materiel'),
        'leds'              => array('LEDs pilotables', 'numeric', '', 0, 'materiel'),
        'manettes'          => array('Manettes branchées', 'numeric', '', 0, 'materiel'),
        'manettes_noms'     => array('Détail des manettes', 'string', '', 0, 'materiel'),
        'manettes_batterie' => array('Batterie des manettes', 'numeric', '%', 1, 'materiel'),
        'manettes_batterie_detail' => array('Détail des batteries', 'string', '', 0, 'materiel'),
        'alimentation'      => array('Alimentation', 'string', '', 0, 'materiel'),
        'reseau'            => array('Réseau', 'string', '', 0, 'materiel'),
        'maj_branche'       => array('Branche de mise à jour', 'string', '', 0, 'materiel'),
        'systemes'          => array('Systèmes installés', 'numeric', '', 0, 'materiel'),
        'jeux'              => array('Jeux dans la ludothèque', 'numeric', '', 0, 'materiel'),
        'modele'            => array('Machine', 'string', '', 0, 'materiel'),
        'patron'            => array('Patron', 'string', '', 0, 'materiel'),
        'leds_luminosite'   => array('Luminosité des LEDs', 'numeric', '%', 0, 'leds'),
        'leds_couleurs'     => array('Couleurs des touches', 'string', '', 0, 'leds'),
        'ra_pseudo'         => array('Joueur RetroAchievements', 'string', '', 0, 'defis'),
        'ra_actif'          => array('Défis activés', 'binary', '', 0, 'defis'),
        'ra_hardcore'       => array('Mode hardcore', 'binary', '', 0, 'defis'),
        'ra_points'         => array('Points de défis', 'numeric', '', 1, 'defis'),
        'ra_rang'           => array('Classement', 'numeric', '', 0, 'defis'),
        'ra_succes_jour'    => array('Défis du jour', 'numeric', '', 0, 'defis'),
        'ra_dernier'        => array('Dernier défi', 'string', '', 0, 'defis'),
        'ra_progression'    => array('Défis du jeu', 'numeric', '%', 0, 'defis'),
        'ra_statut'         => array('En train de', 'string', '', 0, 'defis'),
        'challenge_nom'     => array('Challenge en cours', 'string', '', 0, 'challenges'),
        'challenge_jeu'     => array('Jeu du challenge', 'string', '', 0, 'challenges'),
        'challenge_restant' => array('Temps restant du challenge', 'string', '', 0, 'challenges'),
        'challenge_rang'    => array('Rang au challenge', 'numeric', '', 1, 'challenges'),
        'challenge_score'   => array('Score au challenge', 'numeric', '', 1, 'challenges'),
        'challenge_ggs'     => array('GGs du challenge', 'numeric', '', 0, 'challenges'),
        'challenge_joueurs' => array('Joueurs classés', 'numeric', '', 0, 'challenges'),
        'challenge_resume'  => array('Résumé du challenge', 'string', '', 0, 'challenges'),
        'challenge_top'     => array('Tête du classement', 'string', '', 0, 'challenges'),
    );

    /* Les commandes action.
       logicalId => [nom, sous-type, info liée, confirmation, groupe] */
    const ACTIONS = array(
        'rafraichir'          => array('Rafraîchir', 'other', '', 0, ''),
        'quitter_jeu'         => array('Quitter le jeu', 'other', '', 0, 'jeu'),
        'lancer_jeu'          => array('Lancer un jeu', 'message', '', 0, 'jeu'),
        'jeu_hasard'          => array('Lancer un jeu au hasard', 'message', '', 0, 'jeu'),
        'arreter'             => array('Éteindre', 'other', '', 1, 'controle'),
        'redemarrer'          => array('Redémarrer', 'other', '', 1, 'controle'),
        'allumer'             => array('Allumer', 'other', '', 0, 'controle'),
        'redemarrer_frontend' => array('Redémarrer le frontend', 'other', '', 1, 'controle'),
        'volume_regler'       => array('Régler le volume', 'slider', 'volume', 0, 'controle'),
        'lancer_kodi'         => array('Lancer Kodi', 'other', '', 0, 'kodi'),
        'ecran_on'            => array('Allumer l’écran', 'other', '', 0, 'ecran'),
        'ecran_off'           => array('Éteindre l’écran', 'other', '', 0, 'ecran'),
        'luminosite_regler'   => array('Régler la luminosité', 'slider', 'luminosite', 0, 'ecran'),
        'leds_on'             => array('Allumer les LEDs', 'other', 'leds_luminosite', 0, 'leds'),
        'leds_off'            => array('Éteindre les LEDs', 'other', 'leds_luminosite', 0, 'leds'),
        'leds_regler'         => array('Régler la luminosité des LEDs', 'slider', 'leds_luminosite', 0, 'leds'),
        'leds_couleur'        => array('Couleur des LEDs', 'message', '', 0, 'leds'),
        'leds_systeme'        => array('Couleurs d’une console', 'message', '', 0, 'leds'),
        'leds_clignoter'      => array('Faire clignoter les LEDs', 'other', '', 0, 'leds'),
        'ra_rafraichir'       => array('Relire les défis', 'other', '', 0, 'defis'),
        'commande'            => array('Commande SSH', 'message', '', 1, 'ssh'),
    );

    // ----------------------------------------------------------------
    // Dépendances
    // ----------------------------------------------------------------

    /**
     * Les dépendances reviennent au coeur, qui lit plugin_info/packages.json,
     * tient l'environnement Python du plugin, met son verdict en cache et
     * suit l'avancement de l'installation. Il n'appelle même pas la méthode
     * `dependancy_info` d'un plugin qui a un packages.json : en écrire une
     * revenait à entretenir un second avis, plus lent et jamais consulté.
     *
     * Reste ce que packages.json ne dit pas : un paquet peut être installé
     * sans s'importer — un paramiko trop ancien réclame `six`, absent. Le
     * coeur prévoit ce contrôle-là, qu'il n'appelle qu'une fois le reste en
     * ordre, et dont il garde la réponse.
     */
    public static function additionnalDependancyCheck()
    {
        $python = trim(system::getCmdPython3('recalbox'));
        exec($python . ' -c "import paramiko" 2>&1', $sortie, $rc);
        return array('state' => $rc === 0 ? 'ok' : 'nok');
    }

    /** L'état des dépendances tel que le coeur le connaît, cache compris. */
    public static function etatDependances()
    {
        try {
            return plugin::byId('recalbox')->dependancy_info();
        } catch (Throwable $e) {
            return array('state' => 'nok');
        }
    }

    // ----------------------------------------------------------------
    // Démon
    // ----------------------------------------------------------------

    public static function portDemon()
    {
        $p = (int) config::byKey('socketport', 'recalbox', self::PORT_DEFAUT);
        return ($p > 1024 && $p < 65536) ? $p : self::PORT_DEFAUT;
    }

    /**
     * Le premier port libre à partir de celui-là, ou zéro s'il n'y en a pas.
     *
     * Un port occupé ne se voit qu'en essayant de s'y connecter : personne ne
     * répond sur un port libre. On reste dans une plage étroite pour que le
     * port du plugin demeure reconnaissable.
     */
    private static function portLibre($_depuis)
    {
        for ($port = max(1025, (int) $_depuis); $port < $_depuis + 50 && $port < 65536; $port++) {
            $prise = @fsockopen('127.0.0.1', $port, $errno, $errstr, 1);
            if ($prise === false) {
                return $port;
            }
            fclose($prise);
        }
        return 0;
    }

    /**
     * L'adresse de Jeedom telle que les consoles la voient.
     *
     * Le relais posté sur la console appelle Jeedom par le réseau : une URL
     * en 127.0.0.1, bonne pour le démon, ne mène nulle part depuis une
     * Recalbox. On prend donc l'accès interne du coeur, et l'utilisateur peut
     * l'imposer si son installation est particulière (conteneur, port publié,
     * plusieurs interfaces).
     */
    public static function urlJeedom()
    {
        $forcee = trim((string) config::byKey('urljeedom', 'recalbox', ''));
        if ($forcee !== '') {
            return rtrim($forcee, '/');
        }
        return rtrim(network::getNetworkAccess('internal'), '/');
    }

    private static function fichierPid()
    {
        return jeedom::getTmpFolder('recalbox') . '/deamon.pid';
    }

    /**
     * Ce processus est-il notre démon ?
     *
     * On lit /proc plutôt que posix_getsid() : dans un conteneur, un
     * processus lancé depuis PHP peut se trouver en session 0, valeur fausse
     * au sens booléen. Et on exige un interpréteur Python qui exécute le
     * script, pas une simple mention du chemin : un shell ou un éditeur
     * ouvert sur recalboxd.py ne doit jamais être pris pour lui.
     */
    private static function estNotreDemon($numero)
    {
        $numero = (int) $numero;
        if ($numero <= 0 || !file_exists('/proc/' . $numero . '/cmdline')) {
            return false;
        }
        $ligne = @file_get_contents('/proc/' . $numero . '/cmdline');
        if ($ligne === false || $ligne === '') {
            return false;
        }
        $args = explode("\0", rtrim($ligne, "\0"));
        return count($args) >= 2
            && strpos(basename($args[0]), 'python') === 0
            && substr($args[1], -strlen('/recalboxd.py')) === '/recalboxd.py';
    }

    /* Les démons en vie, fichier de PID ou pas : un orphelin dont le fichier a
       disparu tient encore le port des ordres. */
    private static function demonsVivants()
    {
        $trouves = array();
        foreach (glob('/proc/[0-9]*', GLOB_ONLYDIR) as $dossier) {
            $numero = (int) basename($dossier);
            if (self::estNotreDemon($numero)) {
                $trouves[] = $numero;
            }
        }
        return $trouves;
    }

    public static function deamon_info()
    {
        $retour = array('log' => 'recalbox', 'state' => 'nok', 'launchable' => 'ok');
        $pid = self::fichierPid();
        if (file_exists($pid)) {
            $numero = trim(file_get_contents($pid));
            if (self::estNotreDemon($numero)) {
                $retour['state'] = 'ok';
            } elseif ($numero !== '') {
                @unlink($pid);
            }
        }
        if ($retour['state'] != 'ok') {
            /* Le coeur n'arrête un démon que s'il le sait en marche : un
               orphelin dont le fichier de PID a disparu survivrait à une
               désactivation du plugin, en tenant le port des ordres. On ne
               balaie /proc que lorsque le fichier n'a rien donné : le cas
               courant ne coûte rien. Un seul processus, c'est le nôtre et on
               reprend son numéro ; plusieurs, on n'en adopte aucun et le
               prochain démarrage fera le ménage. */
            $vivants = self::demonsVivants();
            if (count($vivants) === 1) {
                @file_put_contents($pid, $vivants[0]);
                $retour['state'] = 'ok';
            }
        }
        if (self::etatDependances()['state'] != 'ok') {
            $retour['launchable'] = 'nok';
            $retour['launchable_message'] = __('Dépendances non installées', __FILE__);
        }
        return $retour;
    }

    public static function deamon_start()
    {
        self::deamon_stop();
        $info = self::deamon_info();
        if ($info['launchable'] != 'ok') {
            throw new Exception(__('Veuillez vérifier la configuration', __FILE__)
                . ' : ' . ($info['launchable_message'] ?? ''));
        }

        /* Le port des ordres peut être pris par un autre plugin : c'est arrivé
           avec un démon qui écoutait déjà celui qu'on voulait. Sans ce
           contrôle, le nôtre démarre, n'arrive pas à écouter, et Jeedom se
           contente d'annoncer « impossible de démarrer » trente secondes plus
           tard. Nos propres démons viennent d'être arrêtés : ce qui répond
           ici est étranger, et on va simplement se ranger à côté plutôt que
           de renvoyer l'utilisateur dans la configuration. */
        $port = self::portDemon();
        $prise = @fsockopen('127.0.0.1', $port, $errno, $errstr, 1);
        if ($prise !== false) {
            fclose($prise);
            $libre = self::portLibre(self::PORT_DEFAUT);
            if ($libre === 0) {
                throw new Exception(sprintf(
                    __('Le port %s est occupé, et aucun port voisin n\'est libre. Choisissez-en un autre dans la configuration du plugin.', __FILE__),
                    $port));
            }
            config::save('socketport', $libre, 'recalbox');
            log::add('recalbox', 'info', sprintf(
                __('Le port %1$s était occupé : le démon prend le %2$s.', __FILE__), $port, $libre));
            $port = $libre;
        }

        $chemin = '/plugins/recalbox/core/php/jeerecalbox.php';
        $callback = network::getNetworkAccess('internal', 'http:127.0.0.1:port:comp') . $chemin;
        $callbackLan = self::urlJeedom() . $chemin;
        $demon = realpath(__DIR__ . '/../..') . '/resources/recalboxd/recalboxd.py';

        /* La clé d'API figure sur la ligne de commande, donc dans la liste des
           processus : elle est propre au plugin et ne sert qu'à lui. On ne
           l'écrit pas dans le journal. */
        $cmd = system::getCmdPython3('recalbox') . escapeshellarg($demon)
            . ' --socketport ' . $port
            . ' --callback ' . escapeshellarg($callback)
            . ' --callbacklan ' . escapeshellarg($callbackLan)
            . ' --pid ' . escapeshellarg(self::fichierPid())
            . ' --loglevel ' . log::convertLogLevel(log::getLogLevel('recalbox'));
        log::add('recalbox', 'info', __('Démarrage du démon', __FILE__) . ' : ' . $cmd . ' --apikey ***');
        $cmd .= ' --apikey ' . escapeshellarg(jeedom::getApiKey('recalbox'));
        exec($cmd . ' >> ' . log::getPathToLog('recalbox_daemon') . ' 2>&1 &');

        for ($i = 0; $i < 30; $i++) {
            if (self::deamon_info()['state'] == 'ok' && self::parler(array('action' => 'ping'), false)) {
                break;
            }
            sleep(1);
        }
        if ($i >= 30) {
            log::add('recalbox', 'error',
                __('Impossible de démarrer le démon, consultez le journal recalbox_daemon', __FILE__),
                'unableStartDeamon');
            return false;
        }
        message::removeAll('recalbox', 'unableStartDeamon');
        self::transmettreParc();
        log::add('recalbox', 'info', __('Démon démarré', __FILE__));
        return true;
    }

    public static function deamon_stop()
    {
        /* Pas de system::kill() sur un motif : il abat tout processus dont la
           ligne de commande contient le motif, shells et éditeurs compris. On
           ne vise que des numéros vérifiés un par un. */
        foreach (self::demonsVivants() as $numero) {
            posix_kill($numero, 15);
        }
        for ($i = 0; $i < 10 && count(self::demonsVivants()) > 0; $i++) {
            usleep(300000);
        }
        foreach (self::demonsVivants() as $numero) {
            posix_kill($numero, 9);
        }
        @unlink(self::fichierPid());
        self::marquerHorsLigne();
    }

    /* Sans démon, plus personne ne sait si les consoles répondent : on ne
       laisse pas « en ligne » affiché sur une information que rien ne tient
       plus à jour. Le démon remettra 1 en se reconnectant. */
    public static function marquerHorsLigne()
    {
        foreach (eqLogic::byType('recalbox') as $eqLogic) {
            $eqLogic->checkAndUpdateCmd('en_ligne', 0);
            $eqLogic->checkAndUpdateCmd('etat', __('Hors ligne', __FILE__));
            $eqLogic->checkAndUpdateCmd('jeu_en_cours', 0);
        }
    }

    /* Un démon qui meurt sans passer par deamon_stop() — plantage, kill — ne
       prévient personne. Jeedom le relancera ; d'ici là, on corrige
       l'affichage. */
    public static function cron5()
    {
        if (self::deamon_info()['state'] != 'ok') {
            self::marquerHorsLigne();
        }
    }

    /**
     * Une console injoignable a peut-être simplement changé d'adresse : en
     * DHCP, un bail qui expire suffit. On redemande au réseau où elle est,
     * par son nom, et on corrige l'équipement sans rien demander.
     */
    public static function cron15()
    {
        /* Rattrapage d'une mise à jour : le cron tourne dans un processus
           neuf, qui charge toujours la classe telle qu'elle est sur le disque. */
        self::synchroniserCommandes();
        self::cron15Defis();
        if (self::deamon_info()['state'] != 'ok') {
            return;
        }
        $decouverts = null;
        foreach (eqLogic::byType('recalbox', true) as $eqLogic) {
            $enLigne = $eqLogic->getCmd('info', 'en_ligne');
            if (is_object($enLigne) && (int) $enLigne->execCmd() === 1) {
                continue;
            }
            $hote = trim($eqLogic->getConfiguration('hote', ''));
            /* Une console déclarée par son nom se retrouve toute seule : ce
               sont les adresses figées qui vieillissent. */
            if ($hote === '' || !filter_var($hote, FILTER_VALIDATE_IP, FILTER_FLAG_IPV4)) {
                continue;
            }
            $nomCmd = $eqLogic->getCmd('info', 'hostname');
            $nomReseau = is_object($nomCmd) ? trim((string) $nomCmd->execCmd()) : '';
            if ($nomReseau === '') {
                continue;   // jamais vue en ligne : on ne sait pas qui chercher
            }
            if ($decouverts === null) {
                $decouverts = self::decouvrir();
            }
            foreach ($decouverts as $console) {
                if (strcasecmp($console['hote'], $nomReseau) !== 0 || $console['ip'] === $hote) {
                    continue;
                }
                $eqLogic->setConfiguration('hote', $console['ip']);
                $eqLogic->save();
                $texte = sprintf(__('%1$s a changé d\'adresse : %2$s devient %3$s', __FILE__),
                    $eqLogic->getName(), $hote, $console['ip']);
                log::add('recalbox', 'info', $texte);
                message::add('recalbox', $texte);
                break;
            }
        }
    }

    /**
     * Les libellés que le démon fabrique, dans la langue de Jeedom.
     *
     * Le démon parle français : il ne sait rien de la langue de
     * l'installation, et une valeur qui traverse le réseau n'a pas à
     * changer de langue en route. C'est à l'arrivée qu'on traduit, pour
     * les commandes dont la valeur est un libellé et non une mesure.
     *
     * Les scénarios qui veulent une valeur stable ont « Jeu en cours »,
     * qui est binaire.
     */
    const LIBELLES = array(
        'Menus', 'En jeu', 'Démonstration', 'Veille', 'Kodi',
        'Frontend arrêté', 'Hors ligne', 'Extinction', 'Redémarrage',
        'Correcte', 'Alerte', 'sous-tension', 'bridé par la chaleur',
        'fréquence limitée', 'trop chaud',
        'Correcte, mais a déjà été', 'depuis le démarrage',
        'Ethernet gigabit', 'Ethernet', 'Wi-Fi',
        'désactivées', 'Pas encore joué', ' points', ' sur ',
        'terminé', 'minute', 'minutes', 'heure', 'heures', 'jour', 'jours',
        '(en charge)',
    );

    /* Les commandes dont la valeur est un libellé, et non une mesure ou un
       nom propre : un titre de jeu ou un nom de manette n'a rien à y faire. */
    const CMD_LIBELLES = array('etat', 'alimentation', 'reseau', 'maj_branche',
        'manettes_batterie_detail', 'challenge_restant', 'challenge_resume');

    /**
     * Une valeur du démon, telle que Jeedom doit l'afficher.
     *
     * On traduit morceau par morceau : « Alerte : sous-tension, trop chaud »
     * est fait de mots que le démon assemble, et qu'il vaut mieux traduire
     * séparément qu'énumérer dans toutes leurs combinaisons.
     */
    public static function traduireValeur($_logical, $_valeur)
    {
        if (!in_array($_logical, self::CMD_LIBELLES, true) || !is_string($_valeur)) {
            return $_valeur;
        }
        $valeur = $_valeur;
        /* Du plus long au plus court : sans quoi « heure » mangerait le
           début de « heures », et la suite ne voudrait plus rien dire. */
        $libelles = self::LIBELLES;
        usort($libelles, function ($a, $b) {
            return strlen($b) - strlen($a);
        });
        foreach ($libelles as $libelle) {
            $traduit = __($libelle, __FILE__);
            if ($traduit !== $libelle && strpos($valeur, $libelle) !== false) {
                $valeur = str_replace($libelle, $traduit, $valeur);
            }
        }
        return $valeur;
    }

    // ----------------------------------------------------------------
    // Santé
    // ----------------------------------------------------------------

    /**
     * Ce que la page Santé montre : l'état du plugin, puis une ligne par
     * console — en ligne, version, relais, fraîcheur du relevé.
     */
    public static function health()
    {
        $retour = array();

        $dependances = self::etatDependances()['state'] === 'ok';
        $retour[] = array(
            'test' => __('Dépendances Python', __FILE__),
            'result' => $dependances ? __('OK', __FILE__) : __('paramiko ne s\'importe pas', __FILE__),
            'advice' => $dependances ? '' : __('Relancer l\'installation des dépendances', __FILE__),
            'state' => $dependances,
        );

        $demon = self::deamon_info()['state'] === 'ok';
        $retour[] = array(
            'test' => __('Démon', __FILE__),
            'result' => $demon ? __('En fonctionnement', __FILE__) : __('Arrêté', __FILE__),
            'advice' => $demon ? '' : __('Démarrer le démon depuis la page du plugin', __FILE__),
            'state' => $demon,
        );

        /* Le relais appelle Jeedom par le réseau : une adresse en 127.0.0.1
           ne mène nulle part depuis une console. */
        $url = self::urlJeedom();
        $locale = (strpos($url, '127.0.0.1') !== false || strpos($url, 'localhost') !== false);
        $retour[] = array(
            'test' => __('Adresse de Jeedom vue des consoles', __FILE__),
            'result' => $url,
            'advice' => $locale
                ? __('Cette adresse n\'est joignable que depuis Jeedom : renseignez-la dans la configuration du plugin', __FILE__)
                : '',
            'state' => !$locale,
        );

        foreach (eqLogic::byType('recalbox', true) as $eqLogic) {
            $valeur = function ($logical) use ($eqLogic) {
                $cmd = $eqLogic->getCmd('info', $logical);
                return is_object($cmd) ? (string) $cmd->execCmd() : '';
            };
            $enLigne = $valeur('en_ligne') === '1';
            /* Une borne d'arcade passe le plus clair de son temps éteinte :
               ce n'est pas une panne, et la page Santé n'a pas à s'en
               alarmer. Une console qui n'a jamais répondu, en revanche, est
               le signe d'une adresse ou d'un mot de passe à revoir. */
            $dejaVue = (int) cache::byKey('recalbox::vue::' . $eqLogic->getId())->getValue(0);
            $details = array();
            if ($enLigne) {
                if ($valeur('version') !== '') {
                    $details[] = __('Recalbox', __FILE__) . ' ' . $valeur('version');
                }
                if ($valeur('carte') !== '') {
                    $details[] = $valeur('carte');
                }
                /* La fraîcheur du relevé : un démon qui tourne sans plus
                   parler à une console se voit ici. */
                $cmd = $eqLogic->getCmd('info', 'en_ligne');
                $date = is_object($cmd) ? $cmd->getCollectDate() : '';
                if ($date !== '' && $date !== null) {
                    $details[] = __('relevé', __FILE__) . ' ' . date('H:i:s', strtotime($date));
                }
            }
            if ($enLigne) {
                $etat = __('En ligne', __FILE__)
                    . (empty($details) ? '' : ' — ' . implode(' · ', $details));
                $conseil = '';
            } elseif ($dejaVue > 0) {
                $etat = __('Hors ligne', __FILE__) . ' — ' . __('vue pour la dernière fois le', __FILE__)
                    . ' ' . date('d/m/Y à H:i', $dejaVue);
                $conseil = '';
            } else {
                $etat = __('Jamais jointe', __FILE__);
                $conseil = __('Vérifiez l\'adresse, le SSH de la console et son mot de passe : « Tester la connexion » dit ce qui manque', __FILE__);
            }
            $retour[] = array(
                'test' => $eqLogic->getName() . ' (' . $eqLogic->getConfiguration('hote', '?') . ')',
                'result' => $etat,
                'advice' => $conseil,
                /* Éteinte, elle reste au vert : seule une console jamais
                   jointe est un défaut à corriger. */
                'state' => $enLigne || $dejaVue > 0,
            );

            if ($enLigne && (int) $eqLogic->getConfiguration('relais', 1) === 1) {
                /* Deux chemins possibles : Jeedom écoute le bus lui-même, ou
                   un relais posé sur la console le lui répète. Le second se
                   reconnaît à l'événement « relais » qu'il annonce en
                   démarrant. */
                $dernier = $valeur('dernier_evenement');
                $recu = $dernier !== '';
                $chemin = $recu
                    ? ($dernier === 'relais'
                        ? __('par le relais posé sur la console', __FILE__)
                        : __('directement sur le bus de la console', __FILE__))
                    : '';
                $retour[] = array(
                    'test' => '— ' . __('événements en temps réel', __FILE__),
                    'result' => $recu
                        ? __('Reçus', __FILE__) . ' ' . $chemin . ' — '
                            . __('dernier', __FILE__) . ' : ' . $dernier
                        : __('Aucun événement reçu', __FILE__),
                    'advice' => $recu ? '' : __('Utilisez « Tester la connexion » : il dira si le bus de la console répond à Jeedom, et sinon ce qui manque au relais', __FILE__),
                    'state' => $recu,
                );
            }
        }

        if (count($retour) === 3) {
            $retour[] = array(
                'test' => __('Consoles', __FILE__),
                'result' => __('Aucune console', __FILE__),
                'advice' => __('Ajoutez-en une depuis la page du plugin : la détection la trouvera', __FILE__),
                'state' => false,
            );
        }
        return $retour;
    }

    // ----------------------------------------------------------------
    // Dialogue avec le démon
    // ----------------------------------------------------------------

    /**
     * Envoie un ordre au démon et lit sa réponse.
     * Renvoie la réponse décodée, ou false si le démon ne répond pas (et lève
     * une exception si $_exception est vrai).
     */
    public static function parler($_ordre, $_exception = true)
    {
        $_ordre['apikey'] = jeedom::getApiKey('recalbox');
        $socket = @fsockopen('127.0.0.1', self::portDemon(), $errno, $errstr, 3);
        if (!$socket) {
            if ($_exception) {
                throw new Exception(__('Le démon Recalbox ne répond pas', __FILE__));
            }
            return false;
        }
        /* Lister les jeux d'un gros système demande d'aller lire un fichier
           sur la console : on laisse au démon le temps de le faire. */
        stream_set_timeout($socket, 90);
        fwrite($socket, json_encode($_ordre) . "\n");
        $ligne = fgets($socket, 8 * 1024 * 1024);
        fclose($socket);
        $reponse = json_decode((string) $ligne, true);
        if (!is_array($reponse)) {
            if ($_exception) {
                throw new Exception(__('Réponse illisible du démon', __FILE__));
            }
            return false;
        }
        if (empty($reponse['ok']) && $_exception) {
            throw new Exception(self::raison($reponse));
        }
        return $reponse;
    }

    /**
     * Pourquoi le démon a refusé, dans la langue de Jeedom.
     *
     * Il écrit ses messages en français — c'est ce qu'on lit dans son
     * journal — et fait voyager un code à côté pour les raisons qu'un
     * utilisateur rencontre vraiment. Le reste passe tel quel : mieux vaut
     * une phrase en français qu'une phrase perdue.
     */
    private static function raison($_reponse)
    {
        switch ($_reponse['code'] ?? '') {
            case 'ssh_motdepasse':
                return __('Mot de passe refusé par la console. Celui du compte root s\'affiche dans RÉGLAGES RÉSEAU, sur la console.', __FILE__);
            case 'ssh_injoignable':
                return __('Aucune réponse sur le port SSH. La console est éteinte, ou son SSH n\'est pas activé : RÉGLAGES RÉSEAU, sur la console.', __FILE__);
            case 'ssh_nom':
                return __('Ce nom est introuvable sur le réseau. Vérifiez son orthographe, ou indiquez l\'adresse IP de la console.', __FILE__);
            case 'ssh_empreinte':
                return __('L\'empreinte SSH de la console a changé. Si elle a été réinstallée, utilisez « Oublier l\'empreinte » ; sinon, quelqu\'un répond à sa place.', __FILE__);
        }
        return (string) ($_reponse['erreur'] ?? __('Ordre refusé par le démon', __FILE__));
    }

    /* Le démon ne connaît que ce qu'on lui dit : la liste complète des
       consoles actives, à chaque démarrage et à chaque sauvegarde. */
    public static function transmettreParc()
    {
        if (self::deamon_info()['state'] != 'ok') {
            return;
        }
        $liste = array();
        foreach (eqLogic::byType('recalbox', true) as $eqLogic) {
            $hote = trim($eqLogic->getConfiguration('hote', ''));
            if ($hote === '') {
                continue;
            }
            $liste[] = array(
                'id'           => $eqLogic->getId(),
                'name'         => $eqLogic->getName(),
                'hote'         => $hote,
                'port'         => (int) $eqLogic->getConfiguration('port', 22),
                'utilisateur'  => $eqLogic->getConfiguration('utilisateur', 'root'),
                'motdepasse'   => (string) utils::decrypt($eqLogic->getConfiguration('motdepasse', '')),
                'cle'          => trim($eqLogic->getConfiguration('cle', '')),
                'intervalle'   => (int) $eqLogic->getConfiguration('intervalle', self::INTERVALLE_DEFAUT),
                'intervalle_repos' => (int) $eqLogic->getConfiguration('intervalle_repos', 0),
                'mac'          => trim($eqLogic->getConfiguration('mac', '')),
                'roms'         => trim($eqLogic->getConfiguration('roms', '')),
                'relais'       => (int) $eqLogic->getConfiguration('relais', 1),
                'jeton'        => $eqLogic->jeton(),
            );
        }
        try {
            self::parler(array('action' => 'consoles', 'liste' => $liste));
        } catch (Exception $e) {
            log::add('recalbox', 'error', __('Transmission du parc impossible', __FILE__) . ' : ' . $e->getMessage());
        }
    }

    /* « Tester la connexion » : le démon ouvre une session SSH et rapporte ce
       qu'il trouve au bout — version de Recalbox, présence de mosquitto et de
       quoi poster vers Jeedom. */
    public static function tester($_console)
    {
        $reponse = self::parler(array('action' => 'tester', 'console' => array(
            'hote'        => trim((string) ($_console['hote'] ?? '')),
            'port'        => (int) ($_console['port'] ?? 22),
            'utilisateur' => (string) ($_console['utilisateur'] ?? 'root'),
            'motdepasse'  => (string) ($_console['motdepasse'] ?? ''),
            'cle'         => (string) ($_console['cle'] ?? ''),
        )));
        return $reponse['resultat'] ?? array();
    }

    // ----------------------------------------------------------------
    // Découverte réseau
    // ----------------------------------------------------------------

    /**
     * Le préfixe /24 du réseau local du serveur, ex. « 192.168.1 ».
     * Lu dans la table de routage (aucun paquet émis), avec repli sur
     * hostname -I, puis sur 192.168.1 faute de mieux.
     */
    public static function sousReseauLocal()
    {
        $ip = '';
        $sortie = array();
        @exec('ip -o -4 route get 1.1.1.1 2>/dev/null', $sortie);
        if (!empty($sortie) && preg_match('/src\s+(\d+\.\d+\.\d+\.\d+)/', $sortie[0], $m)) {
            $ip = $m[1];
        }
        if ($ip === '') {
            $s2 = array();
            @exec('hostname -I 2>/dev/null', $s2);
            if (!empty($s2)) {
                foreach (preg_split('/\s+/', trim($s2[0])) as $cand) {
                    if (filter_var($cand, FILTER_VALIDATE_IP, FILTER_FLAG_IPV4) && strpos($cand, '127.') !== 0) {
                        $ip = $cand;
                        break;
                    }
                }
            }
        }
        if ($ip !== '' && preg_match('/^(\d+\.\d+\.\d+)\.\d+$/', $ip, $m)) {
            return $m[1];
        }
        return '192.168.1';
    }

    /**
     * Détection automatique.
     *
     * On commence par poser la question au réseau en mDNS : quand une console
     * répond, c'est immédiat. Mais une Recalbox, telle qu'elle sort, ne publie
     * rien — aucun service déclaré dans son Avahi, et pas même sa station :
     * seule une console dont l'utilisateur a ajouté un service se fera
     * connaître ainsi. On enchaîne donc sur le balayage du réseau local, qui,
     * lui, la trouve, et en quelques secondes.
     */
    public static function decouvrir($_avecBalayage = true)
    {
        /* On demande d'abord au réseau qui est là : une question en
           multicast, trois secondes, et les machines répondent
           d'elles-mêmes. Il n'y a plus qu'à examiner celles qui se disent
           ordinateurs — une poignée, au lieu de deux cent cinquante-quatre
           adresses essayées à l'aveugle. */
        $annoncees = self::annoncesReseau();
        if (!empty($annoncees)) {
            $ouverts = self::portsOuvertsSur($annoncees, array(22, 80, 81, 1883), 2.0);
            $trouves = self::examiner($ouverts);
            if (!empty($trouves)) {
                return $trouves;
            }
        }
        /* Rien ne s'est annoncé : le partage de fichiers est peut-être
           éteint sur la console, ou le multicast ne passe pas. On balaie. */
        $trouves = $_avecBalayage ? self::scanReseau(self::sousReseauLocal()) : array();
        if (!empty($trouves)) {
            return $trouves;
        }
        return self::confirmer(self::mdns());
    }

    /**
     * Interroge le réseau en mDNS et renvoie les hôtes entendus (ip => nom).
     *
     * On pose la question avec le bit « réponse en unicast » : les réponses
     * arrivent alors sur notre socket, sans avoir à rejoindre le groupe
     * multicast ni à disputer le port 5353 à un avahi-daemon déjà en place.
     */
    private static function mdns($_attente = 1.2)
    {
        $questions = array(
            array('_ssh._tcp.local', 12),          // PTR : les machines qui offrent SSH
            array('_workstation._tcp.local', 12),  // PTR : ce qu'annonce Avahi côté Recalbox
            array('recalbox.local', 1),            // A : la console au nom par défaut
        );

        /* Un socket *connecté* au groupe multicast ne reçoit que ce qui vient
           de 224.0.0.251 : les réponses, elles, arrivent de l'adresse de la
           console et seraient jetées. On écoute donc sur un port quelconque,
           et on envoie à la cantonade. */
        $socket = @stream_socket_server('udp://0.0.0.0:0', $errno, $errstr,
            STREAM_SERVER_BIND);
        if (!$socket) {
            log::add('recalbox', 'debug', 'mDNS indisponible : ' . $errstr);
            return array();
        }
        stream_set_blocking($socket, false);
        foreach ($questions as $q) {
            @stream_socket_sendto($socket, self::requeteMdns($q[0], $q[1]), 0,
                '224.0.0.251:5353');
        }

        $hotes = array();
        $fin = microtime(true) + $_attente;
        while (microtime(true) < $fin) {
            $reste = $fin - microtime(true);
            $lire = array($socket);
            $ecrire = null;
            $erreur = null;
            $sec = (int) $reste;
            if (@stream_select($lire, $ecrire, $erreur, $sec, (int) (($reste - $sec) * 1e6)) < 1) {
                continue;
            }
            $pair = '';
            $paquet = @stream_socket_recvfrom($socket, 4096, 0, $pair);
            if ($paquet === false || strlen($paquet) < 12) {
                continue;
            }
            foreach (self::lireReponseMdns($paquet) as $nom => $ip) {
                $hotes[$ip] = $nom;
            }
        }
        fclose($socket);
        return $hotes;
    }

    /* Une question DNS, en-tête compris. La classe porte le bit 0x8000 :
       « répondez-moi directement ». */
    private static function requeteMdns($_nom, $_type)
    {
        $qname = '';
        foreach (explode('.', trim($_nom, '.')) as $etiquette) {
            $qname .= chr(strlen($etiquette)) . $etiquette;
        }
        $qname .= "\0";
        return pack('nnnnnn', 0, 0, 1, 0, 0, 0) . $qname . pack('nn', $_type, 0x8001);
    }

    /* Les enregistrements A d'une réponse mDNS, en nom => adresse. Les PTR et
       les SRV ne nous servent qu'à savoir qui a parlé : c'est l'adresse qui
       nous intéresse, et elle est dans le A. */
    private static function lireReponseMdns($_paquet)
    {
        $trouves = array();
        $position = 12;
        $entete = unpack('nid/nflags/nqd/nan/nns/nar', substr($_paquet, 0, 12));
        $total = $entete['qd'] + $entete['an'] + $entete['ns'] + $entete['ar'];
        for ($i = 0; $i < $entete['qd']; $i++) {
            self::lireNomDns($_paquet, $position);
            $position += 4;
        }
        for ($i = 0; $i < $total - $entete['qd']; $i++) {
            $nom = self::lireNomDns($_paquet, $position);
            if ($position + 10 > strlen($_paquet)) {
                break;
            }
            $champs = unpack('ntype/nclasse/Nttl/nlongueur', substr($_paquet, $position, 10));
            $position += 10;
            $donnees = substr($_paquet, $position, $champs['longueur']);
            $position += $champs['longueur'];
            if ($champs['type'] == 1 && strlen($donnees) == 4) {   // A
                $ip = inet_ntop($donnees);
                if ($ip !== false && strpos($ip, '169.254.') !== 0) {
                    $trouves[preg_replace('/\.local\.?$/', '', $nom)] = $ip;
                }
            }
        }
        return $trouves;
    }

    /* Un nom DNS, pointeurs de compression compris. $_position avance. */
    private static function lireNomDns($_paquet, &$_position)
    {
        $etiquettes = array();
        $saut = null;
        $garde = 0;
        while ($_position < strlen($_paquet) && $garde++ < 128) {
            $longueur = ord($_paquet[$_position]);
            if ($longueur === 0) {
                $_position++;
                break;
            }
            if (($longueur & 0xC0) === 0xC0) {
                /* Pointeur : on va lire ailleurs, et on ne revient pas —
                   la position rendue est celle d'après le pointeur. */
                $cible = (($longueur & 0x3F) << 8) | ord($_paquet[$_position + 1]);
                if ($saut === null) {
                    $saut = $_position + 2;
                }
                $_position = $cible;
                continue;
            }
            $etiquettes[] = substr($_paquet, $_position + 1, $longueur);
            $_position += $longueur + 1;
        }
        if ($saut !== null) {
            $_position = $saut;
        }
        return implode('.', $etiquettes);
    }

    /**
     * Les noms que des machines diffusent sur le réseau, demandés en NetBIOS.
     *
     * Recalbox partage ses jeux en Samba : son nom de station est annoncé sur
     * le réseau local, et se demande sans mot de passe. C'est ce nom-là —
     * RECALBOX, BORNE-ARCADE… — qu'un utilisateur reconnaît, bien plus que le
     * titre de la page de son gestionnaire web.
     *
     * Les questions partent toutes ensemble et on écoute une seule fois :
     * interroger trente machines coûte le même temps qu'une seule.
     *
     * Renvoie ip => nom, sans les machines restées muettes.
     */
    /**
     * Le nom que le résolveur du réseau donne à une adresse, sans domaine.
     *
     * « recalbox.home » devient « recalbox ». La résolution inverse est
     * demandée après le balayage, et seulement pour les machines qui ont
     * répondu : quelques adresses, pas deux cent cinquante.
     */
    /**
     * Les machines qui s'annoncent d'elles-mêmes sur le réseau.
     *
     * Une question posée une fois en multicast, et chacune répond : pas
     * besoin d'essayer deux cent cinquante-quatre adresses une par une.
     * C'est le protocole dont Windows se sert pour trouver les partages de
     * fichiers, et le partage de Recalbox y répond — en se déclarant
     * « ordinateur », là où une caméra ou une imprimante se déclarent pour
     * ce qu'elles sont.
     */
    private static function annoncesReseau($_attente = 3.0)
    {
        $socket = @stream_socket_server('udp://0.0.0.0:0', $errno, $errstr, STREAM_SERVER_BIND);
        if (!$socket) {
            return array();
        }
        $question = '<?xml version="1.0" encoding="utf-8"?>'
            . '<soap:Envelope xmlns:soap="http://www.w3.org/2003/05/soap-envelope"'
            . ' xmlns:wsa="http://schemas.xmlsoap.org/ws/2004/08/addressing"'
            . ' xmlns:wsd="http://schemas.xmlsoap.org/ws/2005/04/discovery">'
            . '<soap:Header><wsa:To>urn:schemas-xmlsoap-org:ws:2005:04:discovery</wsa:To>'
            . '<wsa:Action>http://schemas.xmlsoap.org/ws/2005/04/discovery/Probe</wsa:Action>'
            . '<wsa:MessageID>urn:uuid:' . self::uuid() . '</wsa:MessageID></soap:Header>'
            . '<soap:Body><wsd:Probe/></soap:Body></soap:Envelope>';
        @stream_socket_sendto($socket, $question, 0, '239.255.255.250:3702');

        $machines = array();
        $fin = microtime(true) + $_attente;
        while (microtime(true) < $fin) {
            $reste = $fin - microtime(true);
            $lire = array($socket);
            $ecrire = null;
            $erreur = null;
            if (@stream_select($lire, $ecrire, $erreur, 0, (int) max(1, $reste * 1e6)) < 1) {
                continue;
            }
            $source = '';
            $reponse = @stream_socket_recvfrom($socket, 65535, 0, $source);
            if ($reponse === false || $source === '') {
                continue;
            }
            $ip = explode(':', $source)[0];
            /* Une caméra et une imprimante répondent aussi : elles disent ce
               qu'elles sont, et ce n'est pas un ordinateur. */
            if (stripos($reponse, 'Computer') !== false) {
                $machines[$ip] = true;
            }
        }
        @fclose($socket);
        return array_keys($machines);
    }

    private static function uuid()
    {
        $o = bin2hex(random_bytes(16));
        return sprintf('%s-%s-%s-%s-%s', substr($o, 0, 8), substr($o, 8, 4),
            substr($o, 12, 4), substr($o, 16, 4), substr($o, 20, 12));
    }

    private static function nomDns($_ip)
    {
        $nom = @gethostbyaddr($_ip);
        if ($nom === false || $nom === $_ip) {
            return '';
        }
        return explode('.', $nom)[0];
    }

    private static function nomsDiffuses($_ips, $_attente = 0.8)
    {
        if (empty($_ips)) {
            return array();
        }
        $socket = @stream_socket_server('udp://0.0.0.0:0', $errno, $errstr, STREAM_SERVER_BIND);
        if (!$socket) {
            return array();
        }
        stream_set_blocking($socket, false);
        $requete = self::requeteNetbios();
        foreach ($_ips as $ip) {
            @stream_socket_sendto($socket, $requete, 0, $ip . ':137');
        }

        $noms = array();
        $fin = microtime(true) + $_attente;
        while (microtime(true) < $fin && count($noms) < count($_ips)) {
            $reste = $fin - microtime(true);
            $lire = array($socket);
            $ecrire = null;
            $erreur = null;
            $sec = (int) $reste;
            if (@stream_select($lire, $ecrire, $erreur, $sec, (int) (($reste - $sec) * 1e6)) < 1) {
                continue;
            }
            $pair = '';
            $reponse = (string) @stream_socket_recvfrom($socket, 2048, 0, $pair);
            $ip = explode(':', $pair)[0];
            $nom = self::lireNomNetbios($reponse);
            if ($nom !== '' && $ip !== '') {
                $noms[$ip] = $nom;
            }
        }
        fclose($socket);
        return $noms;
    }

    /* Le nom diffusé par une machine, quand on n'en interroge qu'une. */
    private static function nomNetbios($_ip)
    {
        $noms = self::nomsDiffuses(array($_ip));
        return $noms[$_ip] ?? '';
    }

    /**
     * Une requête « état de nœud » : le nom demandé est le joker « * »,
     * encodé à la mode NetBIOS — chaque octet coupé en deux moitiés,
     * décalées de la lettre A.
     */
    private static function requeteNetbios()
    {
        $joker = '*' . str_repeat("\0", 15);
        $encode = '';
        for ($i = 0; $i < 16; $i++) {
            $octet = ord($joker[$i]);
            $encode .= chr(65 + ($octet >> 4)) . chr(65 + ($octet & 0x0F));
        }
        return pack('nnnnnn', 0x4321, 0, 1, 0, 0, 0)
            . chr(32) . $encode . "\0" . pack('nn', 0x21, 0x01);
    }

    /**
     * Le nom de station dans une réponse NetBIOS.
     *
     * En-tête (12) + nom encodé (34) + type, classe, ttl et longueur (10) :
     * le compte des noms est le 57e octet, et les blocs suivent — 15 pour le
     * nom, un pour son suffixe, deux pour les drapeaux.
     */
    private static function lireNomNetbios($_reponse)
    {
        if (strlen($_reponse) < 57) {
            return '';
        }
        $nombre = ord($_reponse[56]);
        $position = 57;
        for ($i = 0; $i < $nombre && $position + 18 <= strlen($_reponse); $i++, $position += 18) {
            $nom = rtrim(substr($_reponse, $position, 15));
            $suffixe = ord($_reponse[$position + 15]);
            $drapeaux = unpack('n', substr($_reponse, $position + 16, 2))[1];
            /* Suffixe 0x00 : le nom de la station. Le bit de poids fort des
               drapeaux marque les noms de groupe (le groupe de travail). */
            if ($suffixe === 0x00 && !($drapeaux & 0x8000) && $nom !== '') {
                return $nom;
            }
        }
        return '';
    }

    /**
     * Des candidats à la liste finale : on ne garde que ce qui ouvre le SSH,
     * et on dit pour chacun si c'est bien une Recalbox.
     */
    private static function confirmer($_candidats)
    {
        $connus = self::adressesConnues();
        $trouves = array();
        foreach ($_candidats as $ip => $nom) {
            $sock = @fsockopen($ip, 22, $errno, $errstr, 1);
            if (!$sock) {
                continue;
            }
            fclose($sock);
            $titre = '';
            $certain = stripos($nom, 'recalbox') !== false || self::estRecalbox($ip, $titre);
            $diffuse = self::nomNetbios($ip);
            if ($diffuse !== '') {
                $nom = $diffuse;
            }
            if (!$certain) {
                continue;
            }
            $trouves[$ip] = array(
                'ip'      => $ip,
                'hote'    => $nom,
                'nom'     => $nom !== '' ? $nom : 'Recalbox ' . self::dernierOctet($ip),
                'titre'   => $titre,
                'connu'   => $connus[$ip] ?? ($connus[$nom] ?? ''),
                'certain' => true,
            );
        }
        usort($trouves, function ($a, $b) {
            return self::dernierOctet($a['ip']) - self::dernierOctet($b['ip']);
        });
        return $trouves;
    }

    /**
     * Balaie un /24 à la recherche de consoles Recalbox : SSH ouvert, puis
     * confirmation par le gestionnaire web, dont la page d'accueil se nomme.
     * Les connexions partent en parallèle, sans blocage : un /24 tient en
     * quelques secondes. Aucune donnée ne quitte le réseau local.
     */
    public static function scanReseau($_base)
    {
        $base = trim((string) $_base);
        if (!preg_match('/^\d{1,3}\.\d{1,3}\.\d{1,3}$/', $base)) {
            throw new Exception(__('Plage de recherche invalide (attendu : 192.168.1)', __FILE__));
        }
        $connus = self::adressesConnues();

        /* Quatre portes plutôt qu'une : le manager web peut être désactivé,
           et une borne dont le nom ne dit pas « recalbox » — une borne
           d'arcade s'appelle rarement ainsi — passait alors inaperçue. */
        /* Deux temps. Le SSH d'abord, sur toutes les adresses et sans
           impatience : une console qui met deux secondes à répondre — cela
           s'est vu — était manquée par un balayage trop pressé. Les autres
           portes ensuite, seulement là où quelque chose a répondu. */
        $ouverts = self::portsOuverts($base, array(22), 2.0, 100);
        $autres = self::portsOuverts($base, array(80, 81, 1883), 1.5, 150);
        foreach ($autres as $ip => $ports) {
            foreach ($ports as $port => $vrai) {
                $ouverts[$ip][$port] = $vrai;
            }
        }
        return self::examiner($ouverts);
    }

    /**
     * Ce que valent les machines trouvées : lesquelles sont des consoles.
     */
    private static function examiner($ouverts)
    {
        $connus = self::adressesConnues();
        /* Les noms sont demandés d'un coup : une question par machine, et une
           seule attente pour toutes les réponses. */
        $noms = self::nomsDiffuses(array_keys($ouverts));
        /* Une console fraîchement installée ne diffuse pas forcément son nom
           en NetBIOS : son partage de fichiers peut être éteint, et c'est
           alors le DNS de la box qui la connaît. Sans cela, une Recalbox qui
           n'a encore ni gestionnaire web ni bus d'événements n'a plus rien
           qui la nomme. */
        foreach (array_keys($ouverts) as $ip) {
            if (($noms[$ip] ?? '') === '') {
                $noms[$ip] = self::nomDns($ip);
            }
        }
        $trouves = array();
        foreach ($ouverts as $ip => $ports) {
            $nom = '';
            $certitude = isset($ports[81]) && self::apiRecalbox($ip);
            if (!$certitude && isset($ports[80])) {
                $certitude = self::estRecalbox($ip, $nom);
            }
            $hote = $noms[$ip] ?? '';
            /* Le bus d'événements : une machine qui ouvre le SSH et ce
               bus-là est une Recalbox, quel que soit son nom. */
            if (!$certitude && isset($ports[1883]) && self::busRecalbox($ip)) {
                $certitude = true;
            }
            if (!$certitude && (!isset($ports[22]) || stripos($hote, 'recalbox') === false)) {
                /* Ni gestionnaire, ni bus, ni nom qui la trahisse : rien ne
                   dit que cette machine est une console. */
                continue;
            }
            /* Une console reconnue dont le SSH est fermé est tout de même
               proposée : le plugin ne pourra rien en faire tant que le SSH
               dort, et c'est précisément ce qu'il faut dire. La jeter en
               silence laisserait croire que la console est introuvable. */
            $trouves[] = array(
                'ip'      => $ip,
                'hote'    => $hote,
                'nom'     => $hote !== '' ? $hote : 'Recalbox ' . self::dernierOctet($ip),
                'titre'   => $nom,
                'connu'   => isset($connus[$ip]) ? $connus[$ip] : '',
                'certain' => $certitude,
                'ssh'     => isset($ports[22]),
            );
        }
        usort($trouves, function ($a, $b) {
            return self::dernierOctet($a['ip']) - self::dernierOctet($b['ip']);
        });
        return $trouves;
    }

    /* Les ports ouverts d'un /24, testés tous en même temps. */
    private static function portsOuverts($_base, $_ports, $_attente = 0.5, $_lot = 200)
    {
        $ips = array();
        for ($h = 1; $h <= 254; $h++) {
            $ips[] = $_base . '.' . $h;
        }
        return self::portsOuvertsSur($ips, $_ports, $_attente, $_lot);
    }

    private static function portsOuvertsSur($_ips, $_ports, $_attente = 1.5, $_lot = 200)
    {
        $cibles = array();
        foreach ($_ips as $ip) {
            foreach ($_ports as $p) {
                $cibles[] = array($ip, $p);
            }
        }
        $ouverts = array();
        /* Trop de connexions lancées d'un coup et des machines répondent
           trop tard pour être vues : des lots plus petits, attendus plus
           longtemps, en trouvent davantage. */
        $lot = $_lot;
        $timeout = $_attente;
        for ($i = 0; $i < count($cibles); $i += $lot) {
            $pending = array();
            foreach (array_slice($cibles, $i, $lot) as $c) {
                $s = @stream_socket_client('tcp://' . $c[0] . ':' . $c[1], $errno, $errstr, 0,
                    STREAM_CLIENT_ASYNC_CONNECT | STREAM_CLIENT_CONNECT);
                if ($s !== false) {
                    stream_set_blocking($s, false);
                    $pending[(int) $s] = array('s' => $s, 'ip' => $c[0], 'port' => $c[1]);
                }
            }
            $fin = microtime(true) + $timeout;
            while (!empty($pending)) {
                $reste = $fin - microtime(true);
                if ($reste <= 0) {
                    break;
                }
                $w = array();
                $e = array();
                foreach ($pending as $p) {
                    $w[] = $p['s'];
                    $e[] = $p['s'];
                }
                $r = null;
                $sec = (int) $reste;
                $n = @stream_select($r, $w, $e, $sec, (int) (($reste - $sec) * 1e6));
                if ($n === false || $n === 0) {
                    break;
                }
                /* Écrivable = connexion aboutie OU refusée : le nom du pair,
                   vide sur un refus, tranche entre les deux. */
                foreach ($w as $s) {
                    $id = (int) $s;
                    if (!isset($pending[$id])) {
                        continue;
                    }
                    $peer = @stream_socket_get_name($s, true);
                    if (is_string($peer) && $peer !== '') {
                        $ouverts[$pending[$id]['ip']][$pending[$id]['port']] = true;
                    }
                    @fclose($s);
                    unset($pending[$id]);
                }
                foreach ($e as $s) {
                    $id = (int) $s;
                    if (isset($pending[$id])) {
                        @fclose($s);
                        unset($pending[$id]);
                    }
                }
            }
            foreach ($pending as $p) {
                @fclose($p['s']);
            }
        }
        return $ouverts;
    }

    /* Le gestionnaire web de Recalbox se présente dans sa page d'accueil : on
       y lit aussi le nom que la console se donne, s'il y figure. */
    /**
     * L'API du gestionnaire, sur le port 81 : elle rend l'état du frontend
     * en quelques millisecondes, et ne ment pas sur ce qu'elle est.
     */
    private static function apiRecalbox($_ip)
    {
        /* Le gestionnaire ne referme pas toujours la connexion : on lit au
           fil de l'eau et on s'arrête dès qu'on l'a reconnu, plutôt que
           d'attendre le délai entier sur chaque machine balayée. */
        $prise = @stream_socket_client('tcp://' . $_ip . ':81', $errno, $errstr, 2);
        if ($prise === false) {
            return false;
        }
        try {
            stream_set_timeout($prise, 2);
            @fwrite($prise, "GET /api/status HTTP/1.0\r\nHost: " . $_ip
                . "\r\nConnection: close\r\n\r\n");
            $recu = '';
            $fin = microtime(true) + 2;
            while (microtime(true) < $fin && strlen($recu) < 8192) {
                if (strpos($recu, '"Action"') !== false || strpos($recu, '"System"') !== false) {
                    return true;
                }
                $bloc = @fread($prise, 2048);
                if ($bloc === '' || $bloc === false) {
                    if (feof($prise)) {
                        break;
                    }
                    usleep(50000);
                    continue;
                }
                $recu .= $bloc;
            }
            return strpos($recu, '"Action"') !== false || strpos($recu, '"System"') !== false;
        } finally {
            @fclose($prise);
        }
    }

    /**
     * Le bus d'événements de la console.
     *
     * Un courtier qui répond ne suffit pas : une maison en compte souvent
     * un, pour la domotique — celui d'un serveur Zigbee a failli être pris
     * pour une console. On s'abonne donc, et on attend d'entendre parler
     * Recalbox : le frontend publie son état chaque seconde.
     */
    private static function busRecalbox($_ip)
    {
        $prise = @stream_socket_client('tcp://' . $_ip . ':1883', $errno, $errstr, 2);
        if ($prise === false) {
            return false;
        }
        try {
            stream_set_timeout($prise, 1);
            $identite = 'jeedom-' . substr(md5(uniqid('', true)), 0, 8);
            $corps = pack('n', 4) . 'MQTT' . chr(4) . chr(2) . pack('n', 10)
                . pack('n', strlen($identite)) . $identite;
            @fwrite($prise, chr(0x10) . chr(strlen($corps)) . $corps);
            $accuse = @fread($prise, 4);
            if (strlen($accuse) < 4 || (ord($accuse[0]) >> 4) !== 2 || ord($accuse[3]) !== 0) {
                return false;
            }
            $sujet = 'Recalbox/#';
            $corps = pack('n', 1) . pack('n', strlen($sujet)) . $sujet . chr(0);
            @fwrite($prise, chr(0x82) . chr(strlen($corps)) . $corps);
            /* Le sujet voyage en clair dans chaque publication : l'y trouver
               suffit, sans démonter le protocole. */
            $fin = microtime(true) + 2;
            $recu = '';
            while (microtime(true) < $fin && strlen($recu) < 8192) {
                $bloc = @fread($prise, 2048);
                if ($bloc === '' || $bloc === false) {
                    usleep(100000);
                    continue;
                }
                $recu .= $bloc;
                if (strpos($recu, 'Recalbox/') !== false) {
                    return true;
                }
            }
            return false;
        } finally {
            @fwrite($prise, chr(0xE0) . chr(0));   // au revoir
            @fclose($prise);
        }
    }

    private static function estRecalbox($_ip, &$_nom)
    {
        $contexte = stream_context_create(array('http' => array(
            'timeout' => 2, 'ignore_errors' => true, 'header' => "Connection: close\r\n",
        )));
        $page = @file_get_contents('http://' . $_ip . '/', false, $contexte, 0, 20000);
        if ($page === false || stripos($page, 'recalbox') === false) {
            return false;
        }
        if (preg_match('#<title>\s*([^<]{1,60}?)\s*</title>#i', $page, $m)) {
            $_nom = trim($m[1]);
        }
        return true;
    }

    /* Dernier octet d'une IP, pour trier. */
    private static function dernierOctet($_ip)
    {
        return (int) substr(strrchr($_ip, '.'), 1);
    }

    /* Les adresses déjà portées par un équipement, associées à son nom. Sert
       au scan (marquer « déjà ajoutée ») et à l'import (ignorer un doublon). */
    private static function adressesConnues()
    {
        $connus = array();
        foreach (eqLogic::byType('recalbox') as $eq) {
            $hote = trim($eq->getConfiguration('hote', ''));
            if ($hote !== '') {
                $connus[$hote] = $eq->getName();
            }
        }
        return $connus;
    }

    /**
     * Crée un équipement par console de la liste. Une adresse déjà connue est
     * ignorée. Le save() habituel chiffre le mot de passe (preSave) et crée
     * les commandes (postSave). Renvoie l'issue de chaque ligne.
     */
    public static function importer($_liste, $_objet = null)
    {
        if (!is_array($_liste) || count($_liste) === 0) {
            throw new Exception(__('Aucune console à ajouter', __FILE__));
        }
        $connus = self::adressesConnues();
        $resultats = array();
        foreach ($_liste as $item) {
            $hote = trim((string) ($item['hote'] ?? ''));
            if ($hote === '') {
                $resultats[] = array('hote' => $hote, 'ok' => false,
                    'message' => __('Adresse vide', __FILE__));
                continue;
            }
            if (isset($connus[$hote])) {
                $resultats[] = array('hote' => $hote, 'ok' => false,
                    'message' => __('Déjà présente, ignorée', __FILE__));
                continue;
            }
            $eq = new recalbox();
            $eq->setEqType_name('recalbox');
            $eq->setName(trim((string) ($item['nom'] ?? '')) ?: ('Recalbox ' . $hote));
            $eq->setIsEnable(1);
            $eq->setIsVisible(1);
            if ($_objet !== null && $_objet !== '' && is_numeric($_objet)) {
                $eq->setObject_id($_objet);
            }
            $eq->setConfiguration('hote', $hote);
            $eq->setConfiguration('port', (int) ($item['port'] ?? 22));
            $eq->setConfiguration('utilisateur', (string) ($item['utilisateur'] ?? 'root'));
            if (!empty($item['motdepasse'])) {
                $eq->setConfiguration('motdepasse', (string) $item['motdepasse']); // preSave() le chiffre
            }
            try {
                $eq->save();
                $connus[$hote] = $eq->getName();
                $resultats[] = array('hote' => $hote, 'ok' => true, 'id' => $eq->getId(),
                    'nom' => $eq->getName(), 'nb_cmd' => count($eq->getCmd()));
            } catch (Exception $ex) {
                $resultats[] = array('hote' => $hote, 'ok' => false, 'message' => $ex->getMessage());
            }
        }
        return $resultats;
    }

    // ----------------------------------------------------------------
    // La jaquette du jeu en cours
    // ----------------------------------------------------------------

    /**
     * Rapatrie l'image du jeu en cours et renvoie son chemin local, ou une
     * chaîne vide. Les jaquettes vivent sur la console : le démon va la lire
     * en SFTP, et on la garde ici tant que le jeu ne change pas — un
     * dashboard ouvert redemande l'image à chaque rafraîchissement.
     */
    public static function imageJeu($_eqLogic, $_chemin = '')
    {
        $chemin = trim((string) $_chemin);
        if ($chemin === '') {
            $cmd = $_eqLogic->getCmd('info', 'image');
            $chemin = is_object($cmd) ? (string) $cmd->execCmd() : '';
        }
        /* Le chemin peut venir du navigateur — une vignette de favori : il
           doit rester sous le partage de la console, ou sous ses thèmes, d'où
           viennent les logos des systèmes. Le démon refuse de toute façon le
           reste, mais autant ne pas le déranger pour rien. */
        $sousLePartage = strpos($chemin, '/recalbox/share/') === 0
            || strpos($chemin, self::LOGOS_RECALBOX) === 0
            || strpos($chemin, self::THEMES_INSTALLES) === 0;
        if (!$sousLePartage || strpos($chemin, '/..') !== false) {
            return '';
        }
        $dossier = jeedom::getTmpFolder('recalbox');
        $extension = strtolower(pathinfo($chemin, PATHINFO_EXTENSION));
        if (!in_array($extension, array('png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp', 'svg'))) {
            $extension = 'png';
        }
        $local = $dossier . '/img_' . $_eqLogic->getId() . '_' . md5($chemin) . '.' . $extension;
        if (file_exists($local) && filesize($local) > 0) {
            return $local;
        }
        $reponse = self::parler(array(
            'action' => 'image', 'eqId' => $_eqLogic->getId(), 'chemin' => $chemin,
        ), false);
        if (!is_array($reponse) || empty($reponse['ok']) || empty($reponse['resultat'])) {
            return '';
        }
        $octets = base64_decode((string) $reponse['resultat'], true);
        if ($octets === false || $octets === '') {
            return '';
        }
        /* Le dossier temporaire ne doit pas grossir sans fin : on garde les
           douze dernières images de cette console, et on jette les plus
           vieilles. */
        $anciennes = glob($dossier . '/img_' . $_eqLogic->getId() . '_*');
        if (count($anciennes) > 12) {
            usort($anciennes, function ($a, $b) {
                return filemtime($a) - filemtime($b);
            });
            foreach (array_slice($anciennes, 0, count($anciennes) - 12) as $vieux) {
                @unlink($vieux);
            }
        }
        file_put_contents($local, $octets);
        return $local;
    }

    // ----------------------------------------------------------------
    // Équipement
    // ----------------------------------------------------------------

    /**
     * Le jeton que le relais présente en appelant Jeedom.
     *
     * Le relais vit dans /recalbox/share, que Recalbox partage en Samba sans
     * mot de passe : ce qu'il contient est lisible de tout le réseau. On n'y
     * met donc pas la clé d'API du plugin, qui ouvre l'API de Jeedom, mais un
     * jeton propre à cette console, qui ne permet qu'une chose — annoncer les
     * événements de cette console-là.
     */
    public function jeton()
    {
        $jeton = (string) utils::decrypt($this->getConfiguration('jeton', ''));
        if (strlen($jeton) < 32) {
            $jeton = bin2hex(random_bytes(20));
            $this->setConfiguration('jeton', utils::encrypt($jeton));
            $this->save(true);
        }
        return $jeton;
    }

    public function preSave()
    {
        if (trim((string) $this->getConfiguration('utilisateur', '')) === '') {
            $this->setConfiguration('utilisateur', 'root');
        }
        if ((int) $this->getConfiguration('port', 0) <= 0) {
            $this->setConfiguration('port', 22);
        }
        if ((int) $this->getConfiguration('intervalle', 0) < 5) {
            $this->setConfiguration('intervalle', self::INTERVALLE_DEFAUT);
        }
        if ($this->getConfiguration('relais', null) === null) {
            $this->setConfiguration('relais', 1);
        }
        /* Le mot de passe SSH est chiffré en base avec la clé de
           l'installation. $_encryptConfigKey ne couvre que la configuration du
           plugin, pas celle d'un équipement : on chiffre nous-mêmes.
           utils::encrypt() laisse intacte une valeur déjà chiffrée
           (« crypt:… »), une sauvegarde sans changement ne la rechiffre donc
           pas. */
        $mdp = (string) $this->getConfiguration('motdepasse', '');
        if ($mdp !== '') {
            $this->setConfiguration('motdepasse', utils::encrypt($mdp));
        }

        /* Jeedom dimensionne une tuile d'après le nombre de commandes, et la
           nôtre n'en montre qu'une poignée : sans cela, elle s'étale sur une
           hauteur vide. Ce calcul est ici, et non dans postSave, qui s'exécute
           une fois l'équipement déjà écrit en base. L'utilisateur reste libre
           de la redimensionner ensuite. */
        if ($this->getDisplay('height', '') === '') {
            $hauteur = 236;
            foreach (array('materiel' => 19, 'leds' => 78, 'defis' => 19,
                           'challenges' => 38) as $groupe => $place) {
                if ($this->groupeActif($groupe)) {
                    $hauteur += $place;
                }
            }
            $this->setDisplay('width', '320px');
            $this->setDisplay('height', $hauteur . 'px');
        }
    }

    /**
     * Ce groupe de commandes est-il demandé pour cette console ?
     *
     * Les anciens équipements portaient deux cases séparées (« écran piloté »
     * et « commande SSH libre ») : on les relit ici, pour qu'une mise à jour
     * du plugin ne change rien à ce qu'ils affichent.
     */
    /* Réveiller une machine par le réseau demande son adresse matérielle, et
       que sa carte sache le faire — un Raspberry Pi, non. Sans adresse
       renseignée, la commande n'est pas créée. */
    public function reveillable()
    {
        return trim((string) $this->getConfiguration('mac', '')) !== '';
    }

    public function groupeActif($_groupe)
    {
        if ($_groupe === '') {
            return true;
        }
        $choix = $this->getConfiguration('groupes', null);
        if (is_array($choix) && array_key_exists($_groupe, $choix)) {
            return (int) $choix[$_groupe] === 1;
        }
        if ($_groupe === 'ecran') {
            return (int) $this->getConfiguration('ecran', 0) === 1;
        }
        if ($_groupe === 'ssh') {
            return (int) $this->getConfiguration('sshlibre', 0) === 1;
        }
        return (int) self::GROUPES[$_groupe][1] === 1;
    }

    /**
     * Crée les commandes qu'une mise à jour a apportées, et rétablit les
     * noms que Jeedom avait abîmés.
     *
     * Une commande n'apparaît qu'à l'enregistrement de l'équipement. Sans
     * cela, une commande ajoutée par une nouvelle version n'existerait pas
     * tant que personne n'ouvre l'équipement — et le démon enverrait ses
     * valeurs dans le vide. On n'enregistre que ce qui en a besoin.
     */
    public static function synchroniserCommandes()
    {
        foreach (eqLogic::byType('recalbox') as $eqLogic) {
            if (!$eqLogic->commandesAJour()) {
                $eqLogic->save();
            }
        }
    }

    public function commandesAJour()
    {
        foreach (array('info' => self::INFOS, 'action' => self::ACTIONS) as $type => $liste) {
            foreach ($liste as $logical => $def) {
                $actif = $this->groupeActif($def[4])
                    && ($logical !== 'allumer' || $this->reveillable());
                $cmd = $this->getCmd($type, $logical);
                if ($actif && !is_object($cmd)) {
                    return false;
                }
                if (is_object($cmd) && isset(self::NOMS_ABIMES[$logical])
                    && $cmd->getName() === self::NOMS_ABIMES[$logical]) {
                    return false;
                }
            }
        }
        return true;
    }

    public function postSave()
    {
        /* Une commande d'un groupe décoché est masquée, pas supprimée : son
           historique et les scénarios qui s'en servent survivent au décochage,
           et la recocher la fait réapparaître telle quelle. */
        $ordre = 0;
        foreach (array('info' => self::INFOS, 'action' => self::ACTIONS) as $type => $liste) {
            foreach ($liste as $logical => $def) {
                $actif = $this->groupeActif($def[4]);
                if ($logical === 'allumer') {
                    $actif = $actif && $this->reveillable();
                }
                $cmd = $this->getCmd($type, $logical);
                if (is_object($cmd) && isset(self::NOMS_ABIMES[$logical])
                    && $cmd->getName() === self::NOMS_ABIMES[$logical]) {
                    $cmd->setName(__($def[0], __FILE__));
                    $cmd->save();
                }
                if (!is_object($cmd)) {
                    if (!$actif) {
                        $ordre++;
                        continue;
                    }
                    $cmd = $this->creerCommande($type, $logical, $def, $ordre);
                }
                if ($cmd->getIsVisible() != ($actif ? 1 : 0) && !$this->discrete($logical)) {
                    $cmd->setIsVisible($actif ? 1 : 0);
                    $cmd->save();
                }
                $ordre++;
            }
        }
        self::transmettreParc();
    }

    /* Ces commandes servent aux scénarios et encombrent un dashboard : elles
       existent, mais ne s'affichent pas. */
    private function discrete($_logical)
    {
        return in_array($_logical, array('systeme_id', 'systeme_logo', 'core',
            'chemin_rom', 'uptime', 'commande'));
    }

    private function creerCommande($_type, $_logical, $_def, $_ordre)
    {
        $cmd = new recalboxCmd();
        $cmd->setLogicalId($_logical);
        $cmd->setEqLogic_id($this->getId());
        $cmd->setName(__($_def[0], __FILE__));
        $cmd->setType($_type);
        $cmd->setSubType($_def[1]);
        $cmd->setOrder($_ordre);
        if ($this->discrete($_logical)) {
            $cmd->setIsVisible(0);
        }
        if ($_type == 'info') {
            $cmd->setUnite($_def[2]);
            $cmd->setIsHistorized($_def[3]);
            if ($_logical === 'duree_partie') {
                /* Jeedom archive un nombre en le moyennant par heure : deux
                   parties dans la même heure n'en feraient plus qu'une. Une
                   durée de partie se garde telle quelle. */
                $cmd->setConfiguration('historizeMode', 'none');
            }
            if ($_logical == 'image') {
                /* Gabarit du plugin : core/template/<version>/cmd.info.string.jaquette.html */
                $cmd->setTemplate('dashboard', 'recalbox::jaquette');
                $cmd->setTemplate('mobile', 'recalbox::jaquette');
                $cmd->setDisplay('showNameOndashboard', 0);
                $cmd->setDisplay('showNameOnmobile', 0);
            }
        } else {
            if ($_def[1] == 'slider') {
                $cmd->setConfiguration('minValue', 0);
                $cmd->setConfiguration('maxValue', 100);
            }
            if ($_def[3]) {
                $cmd->setConfiguration('actionConfirm', 1);
            }
            if ($_def[2] !== '') {
                $info = $this->getCmd('info', $_def[2]);
                if (is_object($info)) {
                    $cmd->setValue($info->getId());
                }
            }
        }
        $cmd->save();
        return $cmd;
    }

    // ----------------------------------------------------------------
    // Les défis
    // ----------------------------------------------------------------

    const RA_API = 'https://retroachievements.org/API/API_GetUserSummary.php';

    /**
     * Les défis d'une console, lus sur RetroAchievements.
     *
     * Recalbox garde le pseudo du joueur ; les succès, eux, vivent sur le
     * site. Il faut donc une clé d'API — celle du compte, à récupérer dans
     * ses paramètres — que l'on range dans la configuration du plugin.
     *
     * Ne lève rien : une console sans compte, ou un site qui ne répond pas,
     * ne doit pas empêcher le reste de tourner.
     */
    public static function defis($_eqLogic)
    {
        $cle = trim((string) config::byKey('racle', 'recalbox', ''));
        $cmdPseudo = $_eqLogic->getCmd('info', 'ra_pseudo');
        $pseudo = is_object($cmdPseudo) ? trim((string) $cmdPseudo->execCmd()) : '';
        if ($cle === '' || $pseudo === '') {
            return false;
        }

        $url = self::RA_API . '?' . http_build_query(array(
            'z' => $pseudo, 'y' => $cle, 'u' => $pseudo, 'g' => 1, 'a' => 10,
        ));
        $contexte = stream_context_create(array('http' => array(
            'timeout' => 8, 'ignore_errors' => true,
            'header' => "User-Agent: jeedom-recalbox\r\nConnection: close\r\n",
        )));
        $reponse = @file_get_contents($url, false, $contexte);
        $resume = json_decode((string) $reponse, true);
        if (!is_array($resume) || !isset($resume['TotalPoints'])) {
            log::add('recalbox', 'debug', __('Défis : réponse inattendue de RetroAchievements', __FILE__));
            return false;
        }

        $_eqLogic->checkAndUpdateCmd('ra_points', (int) $resume['TotalPoints']);
        $_eqLogic->checkAndUpdateCmd('ra_rang', (int) ($resume['Rank'] ?? 0));
        $_eqLogic->checkAndUpdateCmd('ra_statut', (string) ($resume['RichPresenceMsg'] ?? ''));

        /* Les succès récents arrivent groupés par jeu ; on les remet à plat
           pour prendre le dernier et compter ceux du jour. */
        $recents = array();
        foreach ((array) ($resume['RecentAchievements'] ?? array()) as $parJeu) {
            foreach ((array) $parJeu as $succes) {
                if (is_array($succes) && !empty($succes['Title'])) {
                    $recents[] = $succes;
                }
            }
        }
        usort($recents, function ($a, $b) {
            return strcmp((string) ($b['DateAwarded'] ?? ''), (string) ($a['DateAwarded'] ?? ''));
        });
        if (!empty($recents)) {
            $dernier = $recents[0];
            $_eqLogic->checkAndUpdateCmd('ra_dernier',
                $dernier['Title'] . ' — ' . ($dernier['GameTitle'] ?? ''));
        }
        $aujourdhui = date('Y-m-d');
        $duJour = 0;
        foreach ($recents as $succes) {
            if (strpos((string) ($succes['DateAwarded'] ?? ''), $aujourdhui) === 0) {
                $duJour++;
            }
        }
        $_eqLogic->checkAndUpdateCmd('ra_succes_jour', $duJour);

        /* La progression du dernier jeu joué : ce que le site en sait. */
        $dernierJeu = (array) ($resume['LastGame'] ?? array());
        $idJeu = (string) ($dernierJeu['ID'] ?? '');
        $avancement = (array) ($resume['Awarded'][$idJeu] ?? array());
        $possibles = (int) ($avancement['NumPossibleAchievements'] ?? 0);
        $obtenus = (int) ($avancement['NumAchieved'] ?? 0);
        if ($possibles > 0) {
            $_eqLogic->checkAndUpdateCmd('ra_progression', round(100 * $obtenus / $possibles, 1));
        }

        $_eqLogic->emptyCacheWidget();
        $_eqLogic->refreshWidget();
        return true;
    }

    /* Les défis se relisent avec le quart d'heure : le site n'aime pas qu'on
       le harcèle, et un succès n'a pas besoin d'arriver à la seconde. */
    public static function cron15Defis()
    {
        foreach (eqLogic::byType('recalbox', true) as $eqLogic) {
            $actif = $eqLogic->getCmd('info', 'ra_actif');
            if (is_object($actif) && (int) $actif->execCmd() === 1) {
                self::defis($eqLogic);
            }
        }
    }

    // ----------------------------------------------------------------
    // La tuile du dashboard
    // ----------------------------------------------------------------

    /* Ce que la tuile affiche et suit en direct. */
    /* Les noms que Jeedom a amputés de leur apostrophe droite dans les
       versions 1.2.x : ceux-là, et seulement ceux-là, sont rétablis. */
    const NOMS_ABIMES = array(
        'capture' => 'Dernière capture décran',
        'ecran_on' => 'Allumer lécran',
        'ecran_off' => 'Éteindre lécran',
        'leds_systeme' => 'Couleurs dune console',
    );

    /* Les logos des systèmes vivent hors du partage : dans le dossier que le
       frontend interroge en premier, et dans les thèmes livrés avec Recalbox. */
    const LOGOS_RECALBOX = '/recalbox/system/resources/logos/';
    const THEMES_INSTALLES = '/recalbox/share_init/system/.emulationstation/themes/';

    const TUILE_INFOS = array('en_ligne', 'etat', 'jeu_en_cours', 'jeu', 'systeme',
        'emulateur', 'core', 'image', 'systeme_logo', 'volume', 'temperature', 'cpu',
        'disque_libre',
        'carte', 'manettes', 'ra_points', 'ra_dernier', 'disque_utilise', 'leds_couleurs',
        'musique_titre', 'jeu_genre', 'jeu_joueurs', 'jeu_description', 'jeu_annee',
        'jeu_note', 'alimentation',
        'challenge_nom', 'challenge_restant', 'challenge_resume', 'challenge_top');

    /* Les boutons de la tuile, dans l'ordre où ils s'affichent. */
    const TUILE_ACTIONS = array('quitter_jeu', 'redemarrer_frontend', 'lancer_kodi', 'arreter',
        'allumer', 'leds_on', 'leds_off', 'leds_clignoter');

    /**
     * Une petite courbe des dernières heures, en points pour un polyline.
     *
     * Une valeur seule ne dit pas grand-chose : 58 °C, est-ce que ça monte ?
     * L'historique de Jeedom répond, et tient dans seize pixels de haut.
     */
    private function courbe($_logical, $_heures = 4, $_points = 40)
    {
        $cmd = $this->getCmd('info', $_logical);
        if (!is_object($cmd) || !$cmd->getIsHistorized()) {
            return '';
        }
        $valeurs = array();
        try {
            $historique = history::all($cmd->getId(),
                date('Y-m-d H:i:s', strtotime('-' . (int) $_heures . ' hour')),
                date('Y-m-d H:i:s'));
        } catch (Exception $e) {
            return '';
        }
        foreach ((array) $historique as $point) {
            $valeur = $point->getValue();
            if (is_numeric($valeur)) {
                $valeurs[] = (float) $valeur;
            }
        }
        if (count($valeurs) < 3) {
            return '';
        }
        /* Trop de points pour cent pixels de large : on n'en garde qu'un sur n. */
        if (count($valeurs) > $_points) {
            $pas = count($valeurs) / $_points;
            $reduites = array();
            for ($i = 0; $i < $_points; $i++) {
                $reduites[] = $valeurs[(int) floor($i * $pas)];
            }
            $valeurs = $reduites;
        }
        $min = min($valeurs);
        $max = max($valeurs);
        /* Une courbe plate se dessine au milieu, pas collée en haut. */
        $amplitude = ($max - $min) > 0.001 ? ($max - $min) : 1;
        $dernier = count($valeurs) - 1;
        $points = array();
        foreach ($valeurs as $i => $valeur) {
            $x = $dernier > 0 ? round(100 * $i / $dernier, 1) : 0;
            $y = round(20 - 18 * ($valeur - $min) / $amplitude, 1);
            $points[] = $x . ',' . ($max - $min > 0.001 ? $y : 11);
        }
        return implode(' ', $points);
    }

    /**
     * La console sur un tableau de bord : ce qui tourne, sa jaquette, le
     * volume, les mesures et les boutons. Le mobile garde le widget standard
     * de Jeedom, qui s'accommode mieux d'un écran étroit.
     *
     * Une commande masquée — un groupe décoché — ne donne ni valeur ni
     * bouton : la tuile suit ce que l'équipement affiche.
     */
    public function toHtml($_version = 'dashboard')
    {
        if (jeedom::versionAlias($_version) !== 'dashboard') {
            return parent::toHtml($_version);
        }
        $replace = $this->preToHtml($_version);
        if (!is_array($replace)) {
            return $replace;
        }

        $valeurs = array(
            'l_aucun_jeu' => __('Aucun jeu en cours', __FILE__),
            'l_console_eteinte' => __('Console éteinte', __FILE__),
            'l_hors_ligne' => __('Hors ligne', __FILE__),
            'u_temperature' => '°C',
            'u_cpu' => '%',
            'u_disque_libre' => 'Go',
            'l_points' => __('points', __FILE__),
            'l_manettes' => __('manettes', __FILE__),
            'l_joueurs' => __('joueurs', __FILE__),
            'l_fiche' => __('Fiche du jeu', __FILE__),
        );
        $abonnements = array();
        foreach (self::TUILE_INFOS as $logical) {
            $cmd = $this->getCmd('info', $logical);
            if (!is_object($cmd)
                    || (!$cmd->getIsVisible()
                        && !in_array($logical, array('image', 'systeme_logo')))) {
                continue;
            }
            $valeurs[$logical] = (string) $cmd->execCmd();
            /* Un texte de fonction par équipement et par info : Jeedom
               dédoublonne les fonctions de mise à jour par leur texte. */
            $abonnements[] = sprintf(
                "    jeedom.cmd.addUpdateFunction('%d', function (o) { window.recalboxTuile.maj('%d', '%s', o.value); });",
                $cmd->getId(), $this->getId(), $logical);
        }

        $ids = array();
        foreach (self::TUILE_ACTIONS as $logical) {
            $cmd = $this->getCmd('action', $logical);
            $ids[$logical] = (is_object($cmd) && $cmd->getIsVisible()) ? (string) $cmd->getId() : '';
        }
        $rafraichir = $this->getCmd('action', 'rafraichir');

        foreach (array('temperature', 'cpu') as $logical) {
            $replace['#courbe_' . $logical . '#'] = $this->courbe($logical);
        }

        $json = JSON_HEX_TAG | JSON_HEX_APOS | JSON_HEX_QUOT | JSON_HEX_AMP | JSON_UNESCAPED_UNICODE;
        $replace['#rb_valeurs#'] = json_encode($valeurs, $json);
        $replace['#rb_ids#'] = json_encode($ids, $json);
        $replace['#rb_abonnements#'] = implode("\n", $abonnements);
        $replace['#rafraichir_id#'] = is_object($rafraichir) ? $rafraichir->getId() : '';

        $html = template_replace($replace, getTemplate('core', 'dashboard', 'recalbox', 'recalbox'));
        return $this->postToHtml($_version,
            translate::exec($html, 'plugins/recalbox/core/template/dashboard/recalbox.html'));
    }

    public function preRemove()
    {
        /* Le relais vit sur la console : on le retire tant qu'on sait encore
           où elle est. Si elle est éteinte, il restera là — sans Jeedom à
           l'autre bout, il ne fera que des appels sans réponse. */
        if ((int) $this->getConfiguration('relais', 1) === 1
            && self::deamon_info()['state'] == 'ok') {
            try {
                self::parler(array('action' => 'executer', 'eqId' => $this->getId(),
                    'ordre' => 'retirer_relais'));
            } catch (Exception $e) {
                log::add('recalbox', 'info', __('Relais non retiré', __FILE__)
                    . ' (' . $this->getName() . ') : ' . $e->getMessage());
            }
        }
    }

    public function postRemove()
    {
        foreach (glob(jeedom::getTmpFolder('recalbox') . '/img_' . $this->getId() . '_*') as $vieux) {
            @unlink($vieux);
        }
        self::transmettreParc();
    }
}

class recalboxCmd extends cmd
{
    public function execute($_options = array())
    {
        if ($this->getType() != 'action') {
            return;
        }
        if ($this->getLogicalId() === 'ra_rafraichir') {
            /* Les défis se lisent sur le site, pas sur la console : le démon
               n'a rien à voir là-dedans. */
            if (!recalbox::defis($this->getEqLogic())) {
                throw new Exception(__('Défis indisponibles : vérifiez la clé d\'API et le compte de la console', __FILE__));
            }
            return;
        }
        $valeur = null;
        if ($this->getSubType() == 'slider') {
            $valeur = $_options['slider'] ?? null;
        } elseif ($this->getSubType() == 'message') {
            /* « Lancer un jeu » : le titre porte le système, le message le
               chemin du jeu. « Commande SSH » n'utilise que le message. */
            $valeur = array(
                'title' => (string) ($_options['title'] ?? ''),
                'message' => (string) ($_options['message'] ?? ''),
            );
        }
        $reponse = recalbox::parler(array(
            'action' => 'executer',
            'eqId' => $this->getEqLogic_id(),
            'ordre' => $this->getLogicalId(),
            'valeur' => $valeur,
        ));
        if (!empty($reponse['resultat'])) {
            log::add('recalbox', 'info', $this->getHumanName() . ' : ' . $reponse['resultat']);
        }
    }
}
