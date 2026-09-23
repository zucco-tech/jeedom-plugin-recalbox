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
if (!is_array($corps)) {
    http_response_code(400);
    echo 'requête illisible';
    die();
}

/* Un événement du frontend, envoyé par une console.
 *
 * Celle-ci ne porte pas la clé d'API du plugin — son relais est posé dans un
 * dossier que Recalbox partage sur le réseau — mais un jeton propre à elle,
 * qui n'autorise que cet appel-ci. */
if (isset($corps['event'])) {
    $eqLogic = eqLogic::byId((int) ($corps['eqId'] ?? 0));
    if (!is_object($eqLogic) || $eqLogic->getEqType_name() != 'recalbox') {
        http_response_code(404);
        echo 'équipement inconnu';
        die();
    }
    if (!hash_equals($eqLogic->jeton(), (string) ($corps['token'] ?? ''))) {
        http_response_code(401);
        echo 'non autorisé';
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

/* Les valeurs du démon, qui tourne sur ce serveur et porte la clé d'API. */
if (!jeedom::apiAccess((string) ($corps['apikey'] ?? ''), 'recalbox')) {
    http_response_code(401);
    echo 'non autorisé';
    die();
}

foreach ($corps['events'] ?? array() as $evenement) {
    $eqLogic = eqLogic::byId((int) ($evenement['eqId'] ?? 0));
    if (!is_object($eqLogic) || $eqLogic->getEqType_name() != 'recalbox') {
        continue;
    }
    $change = false;
    foreach ((array) ($evenement['values'] ?? array()) as $logical => $valeur) {
        /* Le démon parle français : les libellés qu'il fabrique passent
           dans la langue de Jeedom à l'arrivée. */
        $valeur = recalbox::traduireValeur($logical, $valeur);
        $change = $eqLogic->checkAndUpdateCmd($logical, $valeur) || $change;
    }
    /* Quand une console répond, on retient l'heure : la page Santé sait
       alors distinguer une borne simplement éteinte — son état le plus
       courant — d'une console qui n'a jamais répondu. Une fois par heure
       suffit, l'écriture n'a pas à suivre chaque relevé. */
    if ((string) ($evenement['values']['en_ligne'] ?? '') === '1') {
        $cle = 'recalbox::vue::' . $eqLogic->getId();
        if (time() - (int) cache::byKey($cle)->getValue(0) > 3600) {
            cache::set($cle, time());
        }
    }

    /* Mettre à jour les commandes rafraîchit leurs widgets, pas la tuile de
       l'équipement : c'est elle qui rassemble tout, et c'est à nous de
       demander son redessin. */
    if ($change) {
        $eqLogic->emptyCacheWidget();
        $eqLogic->refreshWidget();
    }
}
echo 'ok';
