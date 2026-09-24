<?php
/* Sert la jaquette du jeu en cours au gabarit du dashboard. L'image est sur
 * la console : le démon va la lire en SFTP, on la garde en cache tant que le
 * jeu ne change pas. */
require_once __DIR__ . '/../../../../core/php/core.inc.php';
include_file('core', 'authentification', 'php');

if (!isConnect()) {
    http_response_code(401);
    die();
}

$eqLogic = eqLogic::byId(init('eqId', 0));
if (!is_object($eqLogic) || $eqLogic->getEqType_name() != 'recalbox') {
    http_response_code(404);
    die();
}

try {
    /* « v » porte le chemin de l'image voulue : la jaquette du jeu en cours
       pour la tuile, celle d'un favori pour sa vignette. Vide, on sert le jeu
       en cours. */
    $fichier = recalbox::imageJeu($eqLogic, init('v'));
} catch (Exception $e) {
    $fichier = '';
}
if ($fichier === '' || !file_exists($fichier)) {
    /* Pas de jaquette : une image d'un pixel, transparente, plutôt qu'une
       erreur qui afficherait une icône cassée sur le dashboard. */
    header('Content-Type: image/gif');
    header('Cache-Control: no-store');
    echo base64_decode('R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7');
    die();
}

$types = array('png' => 'image/png', 'jpg' => 'image/jpeg', 'jpeg' => 'image/jpeg',
               'gif' => 'image/gif', 'webp' => 'image/webp', 'bmp' => 'image/bmp',
               'svg' => 'image/svg+xml');
$extension = strtolower(pathinfo($fichier, PATHINFO_EXTENSION));
header('Content-Type: ' . ($types[$extension] ?? 'image/png'));
header('Content-Length: ' . filesize($fichier));
header('Cache-Control: private, max-age=60');
readfile($fichier);
