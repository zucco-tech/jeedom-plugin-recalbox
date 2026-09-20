<?php
try {
    require_once __DIR__ . '/../../../../core/php/core.inc.php';
    include_file('core', 'authentification', 'php');
    if (!isConnect('admin')) {
        throw new Exception(__('401 - Accès non autorisé', __FILE__));
    }
    ajax::init();

    if (init('action') == 'tester') {
        ajax::success(recalbox::tester(array(
            'hote'        => init('hote'),
            'port'        => init('port', 22),
            'utilisateur' => init('utilisateur', 'root'),
            'motdepasse'  => init('motdepasse'),
            'cle'         => init('cle'),
        )));
    }

    if (init('action') == 'decouvrir') {
        ajax::success(recalbox::decouvrir());
    }

    if (init('action') == 'scan') {
        ajax::success(recalbox::scanReseau(init('base')));
    }

    if (init('action') == 'importer') {
        ajax::success(recalbox::importer(json_decode(init('liste'), true), init('object_id')));
    }

    if (init('action') == 'systemes') {
        $reponse = recalbox::parler(array('action' => 'systemes', 'eqId' => init('id')));
        ajax::success($reponse['resultat'] ?? array());
    }

    if (init('action') == 'jeux') {
        $reponse = recalbox::parler(array('action' => 'jeux', 'eqId' => init('id'),
            'systeme' => init('systeme'), 'filtre' => init('filtre')));
        ajax::success($reponse['resultat'] ?? array());
    }

    if (init('action') == 'oublier') {
        $reponse = recalbox::parler(array('action' => 'executer', 'eqId' => init('id'),
            'ordre' => 'oublier_cle'));
        ajax::success($reponse['resultat'] ?? '');
    }

    if (init('action') == 'favoris') {
        ajax::success(recalbox::favoris(init('id'), json_decode(init('jeu'), true), init('sens')));
    }

    if (init('action') == 'relais') {
        recalbox::parler(array('action' => 'relais', 'eqId' => init('id')));
        ajax::success(__('Relais d\'événements réinstallé', __FILE__));
    }

    throw new Exception(__('Aucune méthode correspondante à', __FILE__) . ' : ' . init('action'));
} catch (Exception $e) {
    ajax::error(displayException($e), $e->getCode());
}
