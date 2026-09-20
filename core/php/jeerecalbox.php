<?php
/* Point d'entrée du plugin, pour deux interlocuteurs :
 *
 *  - le démon, qui poste les valeurs déjà traduites ;
 *  - le relais posé sur une console, qui poste un événement brut du frontend.
 *    Celui-là, on le passe au démon : c'est lui qui sait traduire, et lui qui
 *    enchaînera sur un relevé.
 *
 * Seul un porteur de la clé d'API du plugin est entendu.
 */
require_once __DIR__ . '/../../../../core/php/core.inc.php';

$corps = json_decode(file_get_contents('php://input'), true);
if (!is_array($corps) || !jeedom::apiAccess((string) ($corps['apikey'] ?? ''), 'recalbox')) {
    http_response_code(401);
    echo 'non autorisé';
    die();
}

/* Un événement du frontend, envoyé par une console. */
if (isset($corps['event'])) {
    $eqLogic = eqLogic::byId((int) ($corps['eqId'] ?? 0));
    if (!is_object($eqLogic) || $eqLogic->getEqType_name() != 'recalbox') {
        http_response_code(404);
        echo 'équipement inconnu';
        die();
    }
    try {
        recalbox::parler(array(
            'action' => 'evenement',
            'eqId'   => $eqLogic->getId(),
            'event'  => (string) $corps['event'],
            'state'  => (string) ($corps['state'] ?? ''),
        ));
    } catch (Exception $e) {
        /* Le démon est arrêté : l'événement est perdu, le prochain relevé
           rattrapera l'état. Inutile d'alarmer, mais on le note. */
        log::add('recalbox', 'debug', 'événement non transmis : ' . $e->getMessage());
    }
    echo 'ok';
    die();
}

/* Les valeurs du démon. */
foreach ($corps['events'] ?? array() as $evenement) {
    $eqLogic = eqLogic::byId((int) ($evenement['eqId'] ?? 0));
    if (!is_object($eqLogic) || $eqLogic->getEqType_name() != 'recalbox') {
        continue;
    }
    foreach ((array) ($evenement['values'] ?? array()) as $logical => $valeur) {
        $eqLogic->checkAndUpdateCmd($logical, $valeur);
    }
}
echo 'ok';
