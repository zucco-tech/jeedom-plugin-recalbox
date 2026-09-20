<?php
/* Éprouve la tuile du dashboard sur une installation Jeedom :
 *
 *   sudo -u www-data php test_tuile.php
 *
 * Crée un équipement jetable, lui donne des valeurs, fabrique le HTML de sa
 * tuile et vérifie ce qu'elle contient — puis supprime tout.
 */
require_once '/var/www/html/core/php/core.inc.php';

/* Les deux objets JSON que la tuile passe à son script : les valeurs, puis
   les identifiants de commandes. */
function lireTuile($html, $eqId)
{
    if (!preg_match('/recalboxTuile\.init\(\'' . $eqId . '\', (\{.*?\}), (\{.*?\})\);/s',
        $html, $m)) {
        return array(null, null);
    }
    return array(json_decode($m[1], true), json_decode($m[2], true));
}

function verifie($condition, $texte)
{
    echo ($condition ? '  ok   ' : '  RATÉ ') . $texte . "\n";
    if (!$condition) {
        $GLOBALS['rates']++;
    }
}

/* En ligne de commande, personne n'est connecté : eqLogic::preToHtml refuse
   alors de rendre quoi que ce soit (hasRight). On se présente donc comme un
   administrateur, le temps du test. */
foreach (user::all() as $utilisateur) {
    if ($utilisateur->getProfils() == 'admin') {
        $_SESSION['user'] = $utilisateur;
        break;
    }
}
if (!isset($_SESSION['user'])) {
    echo "aucun administrateur trouvé : le rendu ne peut pas être testé\n";
    exit(1);
}

$rates = 0;
$eq = new recalbox();
$eq->setEqType_name('recalbox');
$eq->setName('Zz test tuile ' . getmypid());
/* Un équipement désactivé ne rend aucun widget : le coeur s'arrête avant
   (eqLogic::preToHtml). Celui-ci est donc actif, sur une adresse qui ne
   répond pas — le démon essaiera, échouera, et ce n'est pas le sujet. */
$eq->setIsEnable(1);
/* Sans adresse, le démon ne suit pas cette console : il ne viendra pas
   écraser les valeurs du test en la trouvant injoignable. */
$eq->setConfiguration('hote', '');
$eq->save();
$eq = eqLogic::byId($eq->getId());

try {
    /* Une console hors ligne : ni jaquette, ni mesures, ni boutons. */
    $html = $eq->toHtml('dashboard');
    verifie(strpos($html, 'recalbox-tuile') !== false, 'le gabarit est bien rendu');
    verifie(strpos($html, 'recalboxTuile.init') !== false, 'la tuile reçoit ses valeurs');
    verifie(strpos($html, '#rb_valeurs#') === false && strpos($html, '#name_display#') === false,
        'aucun marqueur laissé en place');
    verifie(strpos($html, 'widget-name') !== false, "l'en-tête standard de Jeedom est là");

    /* Une console qui joue. */
    $eq->checkAndUpdateCmd('en_ligne', 1);
    $eq->checkAndUpdateCmd('etat', 'Jeu en cours');
    $eq->checkAndUpdateCmd('jeu_en_cours', 1);
    $eq->checkAndUpdateCmd('jeu', 'Super Mario World');
    $eq->checkAndUpdateCmd('systeme', 'Super Nintendo');
    $eq->checkAndUpdateCmd('emulateur', 'libretro');
    $eq->checkAndUpdateCmd('image', '/recalbox/share/roms/snes/media/smw.png');
    $eq->checkAndUpdateCmd('volume', 75);
    $eq->checkAndUpdateCmd('temperature', 52);
    $eq->checkAndUpdateCmd('cpu', 38);
    $eq->checkAndUpdateCmd('disque_libre', 19);
    $eq = eqLogic::byId($eq->getId());

    /* Le coeur garde le widget en cache : sans cela on relirait le premier. */
    $eq->emptyCacheWidget();
    $html = $eq->toHtml('dashboard');
    list($valeurs, $ids) = lireTuile($html, $eq->getId());
    verifie(is_array($valeurs), 'les valeurs passent en JSON');
    verifie(($valeurs['jeu'] ?? '') === 'Super Mario World', 'le jeu est transmis');
    verifie(($valeurs['systeme'] ?? '') === 'Super Nintendo', 'le système est transmis');
    verifie(($valeurs['volume'] ?? '') === '75', 'le volume est transmis');
    verifie(($valeurs['temperature'] ?? '') === '52', 'la température est transmise');
    verifie(substr_count($html, 'addUpdateFunction') >= 10, 'chaque info est suivie en direct');

    verifie(is_array($ids) && !empty($ids['arreter']), "le bouton « éteindre » a son identifiant");
    verifie(is_array($ids) && !empty($ids['quitter_jeu']), "le bouton « quitter » a son identifiant");
    verifie(empty($ids["allumer"]),
        "sans adresse MAC, pas de bouton « allumer » : le réveil par le réseau n'irait nulle part");

    /* Une borne qu'on peut réveiller : le bouton apparaît, et c'est le seul
       qui serve lorsqu'elle est éteinte. */
    $eq->setConfiguration('mac', '00:11:22:33:44:55');
    $eq->save();
    $eq = eqLogic::byId($eq->getId());
    $eq->emptyCacheWidget();
    list($valeurs, $ids) = lireTuile($eq->toHtml('dashboard'), $eq->getId());
    verifie(!empty($ids['allumer']), "avec une adresse MAC, le bouton « allumer » est là");
    verifie(strpos($eq->toHtml('dashboard'), 'bouton_allumer') !== false,
        'et la tuile lui fait une place');

    /* Groupes décochés : la tuile n'a plus de quoi les afficher. */
    $eq->setConfiguration('groupes', array('jeu' => 1, 'mesures' => 0, 'controle' => 0,
        'kodi' => 0, 'ecran' => 0, 'ssh' => 0));
    $eq->save();
    $eq = eqLogic::byId($eq->getId());
    $eq->emptyCacheWidget();
    $html = $eq->toHtml('dashboard');
    list($valeurs, $ids) = lireTuile($html, $eq->getId());
    verifie(!isset($valeurs['temperature']), 'mesures décochées : plus de température');
    verifie(($valeurs['jeu'] ?? '') === 'Super Mario World', 'le jeu reste transmis');
    verifie(empty($ids['arreter']), 'contrôle décoché : plus de bouton éteindre');

    /* Le panneau des touches, et les lignes venues des autres groupes. */
    $eq->setConfiguration('groupes', array('jeu' => 1, 'mesures' => 1, 'controle' => 1,
        'kodi' => 0, 'ecran' => 0, 'ssh' => 0, 'materiel' => 1, 'leds' => 1, 'defis' => 1));
    $eq->save();
    $eq = eqLogic::byId($eq->getId());
    $eq->checkAndUpdateCmd('carte', 'All-in-One');
    $eq->checkAndUpdateCmd('manettes', 2);
    $eq->checkAndUpdateCmd('leds_couleurs',
        '{"p1":["#ff0000","#0000ff","off","off","off","off","#aaaaaa","off"],'
        . '"p2":["#ff0000","off","off","off","off","off","off","off"],"hk":"off"}');
    $eq->checkAndUpdateCmd('ra_points', 1240);
    $eq->checkAndUpdateCmd('ra_dernier', 'Premier sang — Metal Slug');
    $eq = eqLogic::byId($eq->getId());
    $eq->emptyCacheWidget();
    $html = $eq->toHtml('dashboard');
    list($valeurs, $ids) = lireTuile($html, $eq->getId());
    verifie(strpos($valeurs['leds_couleurs'] ?? '', '#ff0000') !== false,
        'les couleurs des touches arrivent dans la tuile');
    verifie(($valeurs['carte'] ?? '') === 'All-in-One', 'la carte est transmise');
    verifie(($valeurs['ra_points'] ?? '') === '1240', 'les défis sont transmis');
    verifie(strpos($html, 'bloc_touches') !== false, 'le panneau des touches est dessiné');
    verifie(strpos($html, 'rangee basse') !== false, 'la seconde rangée de boutons existe');
    verifie(!empty($ids['leds_on']), 'le bouton des LEDs a son identifiant');

    /* Le mobile garde le widget standard de Jeedom. */
    $eq->emptyCacheWidget();
    $html = $eq->toHtml('mobile');
    verifie(strpos($html, 'recalbox-tuile') === false, 'le mobile garde le widget standard');
} finally {
    $eq->remove();
    echo "\néquipement jetable supprimé\n";
}

echo $rates ? "\n$rates contrôle(s) en échec\n" : "\nTous les contrôles passent.\n";
