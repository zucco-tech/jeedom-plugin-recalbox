<?php
/* Éprouve les groupes de commandes sur une installation Jeedom :
 *
 *   sudo -u www-data php test_groupes.php
 *
 * Crée un équipement jetable, le sauvegarde dans plusieurs configurations,
 * vérifie ce qui est créé, masqué, réaffiché — puis le supprime.
 */
require_once '/var/www/html/core/php/core.inc.php';

function verifie($condition, $texte)
{
    echo ($condition ? '  ok   ' : '  RATÉ ') . $texte . "\n";
    if (!$condition) {
        $GLOBALS['rates']++;
    }
}

$rates = 0;
$eq = new recalbox();
$eq->setEqType_name('recalbox');
$eq->setName('Zz test groupes ' . getmypid());
$eq->setIsEnable(0);
/* Sans adresse, le démon ne suit pas cette console : il ne viendra pas
   écraser les valeurs du test en la trouvant injoignable. */
$eq->setConfiguration('hote', '');
$eq->save();
echo "équipement jetable #" . $eq->getId() . "\n\n";

try {
    /* 1. Les groupes par défaut */
    $eq->save();
    $eq = eqLogic::byId($eq->getId());
    verifie(is_object($eq->getCmd('info', 'jeu')), 'le jeu en cours est créé');
    verifie(is_object($eq->getCmd('info', 'temperature')), 'les mesures sont créées');
    verifie(is_object($eq->getCmd('action', 'arreter')), 'le contrôle est créé');
    verifie(!is_object($eq->getCmd('action', 'lancer_kodi')), 'Kodi n\'est pas créé par défaut');
    verifie(!is_object($eq->getCmd('action', 'commande')), 'la commande SSH n\'est pas créée par défaut');
    verifie(!is_object($eq->getCmd('info', 'luminosite')), 'l\'écran n\'est pas créé par défaut');
    $visibles = 0;
    foreach ($eq->getCmd() as $cmd) {
        if ($cmd->getIsVisible()) {
            $visibles++;
        }
    }
    echo "  (" . count($eq->getCmd()) . " commandes, dont $visibles visibles)\n\n";

    /* 2. On ajoute Kodi */
    $eq->setConfiguration('groupes', array('jeu' => 1, 'mesures' => 1, 'controle' => 1,
        'kodi' => 1, 'ecran' => 0, 'ssh' => 0));
    $eq->save();
    $eq = eqLogic::byId($eq->getId());
    verifie(is_object($eq->getCmd('action', 'lancer_kodi')), 'cocher Kodi crée sa commande');

    /* 3. On retire les mesures */
    $eq->setConfiguration('groupes', array('jeu' => 1, 'mesures' => 0, 'controle' => 1,
        'kodi' => 1, 'ecran' => 0, 'ssh' => 0));
    $eq->save();
    $eq = eqLogic::byId($eq->getId());
    $temp = $eq->getCmd('info', 'temperature');
    verifie(is_object($temp), 'décocher les mesures ne supprime pas la température');
    verifie(is_object($temp) && !$temp->getIsVisible(), 'la température est masquée');
    $jeu = $eq->getCmd('info', 'jeu');
    verifie(is_object($jeu) && $jeu->getIsVisible(), 'le jeu reste affiché');

    /* 4. On les remet */
    $eq->setConfiguration('groupes', array('jeu' => 1, 'mesures' => 1, 'controle' => 1,
        'kodi' => 1, 'ecran' => 0, 'ssh' => 0));
    $eq->save();
    $eq = eqLogic::byId($eq->getId());
    $temp = $eq->getCmd('info', 'temperature');
    verifie(is_object($temp) && $temp->getIsVisible(), 'recocher les mesures les réaffiche');
    verifie($temp->getId() == $eq->getCmd('info', 'temperature')->getId(),
        'c\'est la même commande, son historique est intact');

    /* 5. Ce qui doit rester discret */
    $rom = $eq->getCmd('info', 'chemin_rom');
    verifie(is_object($rom) && !$rom->getIsVisible(), 'le chemin du jeu reste masqué');

    /* 6. Un équipement d'avant les groupes */
    $ancien = new recalbox();
    $ancien->setEqType_name('recalbox');
    $ancien->setName('Zz ancien ' . getmypid());
    $ancien->setIsEnable(0);
    $ancien->setConfiguration('hote', '');
    $ancien->setConfiguration('ecran', 1);       // l'ancienne case
    $ancien->setConfiguration('sshlibre', 1);    // l'autre
    $ancien->save();
    $ancien = eqLogic::byId($ancien->getId());
    verifie(is_object($ancien->getCmd('info', 'luminosite')), 'l\'ancienne case « écran » est reprise');
    verifie(is_object($ancien->getCmd('action', 'commande')), 'l\'ancienne case « SSH » est reprise');
    $ancien->remove();

    /* 7. Une mise à jour qui apporte des commandes, et des noms abîmés */
    $maj = new recalbox();
    $maj->setEqType_name('recalbox');
    $maj->setName('Zz mise à jour ' . getmypid());
    $maj->setIsEnable(0);
    $maj->setConfiguration('hote', '');
    $maj->setConfiguration('groupes', array('jeu' => 1, 'ecran' => 1, 'leds' => 1));
    $maj->save();
    $maj = eqLogic::byId($maj->getId());
    /* Comme une installation d'avant la 1.3 : une commande qui n'existe pas
       encore, un nom que Jeedom a amputé, et un nom que l'utilisateur a
       choisi lui-même. */
    $maj->getCmd('info', 'partie_terminee')->remove();
    $abime = $maj->getCmd('action', 'ecran_on');
    DB::Prepare('UPDATE cmd SET name = :n WHERE id = :id',
        array('n' => 'Allumer lécran', 'id' => $abime->getId()), DB::FETCH_TYPE_ROW);
    $choisi = $maj->getCmd('action', 'ecran_off');
    $choisi->setName('Extinction du moniteur');
    $choisi->save();
    $maj = eqLogic::byId($maj->getId());
    verifie(!$maj->commandesAJour(), 'une commande manquante est repérée');
    recalbox::synchroniserCommandes();
    $maj = eqLogic::byId($maj->getId());
    verifie(is_object($maj->getCmd('info', 'partie_terminee')),
        'la commande apportée par la mise à jour est créée sans rouvrir l\'équipement');
    verifie($maj->getCmd('action', 'ecran_on')->getName() === 'Allumer l’écran',
        'le nom que Jeedom avait abîmé est rétabli');
    verifie($maj->getCmd('action', 'ecran_off')->getName() === 'Extinction du moniteur',
        'le nom choisi par l\'utilisateur est laissé tel quel');
    verifie($maj->commandesAJour(), 'et ensuite, plus rien à faire');
    $maj->remove();

    /* 8. Une borne éteinte n'est pas une panne */
    $eteinte = new recalbox();
    $eteinte->setEqType_name('recalbox');
    $eteinte->setName('Zz éteinte ' . getmypid());
    $eteinte->setIsEnable(1);
    $eteinte->setConfiguration('hote', '');
    $eteinte->save();
    $eteinte = eqLogic::byId($eteinte->getId());
    $eteinte->checkAndUpdateCmd('en_ligne', 0);

    $ligne = null;
    foreach (recalbox::health() as $l) {
        if (strpos($l['test'], 'Zz éteinte') === 0) { $ligne = $l; }
    }
    verifie(is_array($ligne) && $ligne['state'] === false,
        'une console jamais jointe est signalée comme un défaut');
    verifie(is_array($ligne) && strpos($ligne['advice'], 'adresse') !== false,
        'et elle dit quoi vérifier');

    /* Elle a déjà répondu une fois : l'éteindre n'est plus une anomalie. */
    cache::set('recalbox::vue::' . $eteinte->getId(), time() - 7200);
    $ligne = null;
    foreach (recalbox::health() as $l) {
        if (strpos($l['test'], 'Zz éteinte') === 0) { $ligne = $l; }
    }
    verifie(is_array($ligne) && $ligne['state'] === true,
        'une borne déjà vue, puis éteinte, ne met plus la santé au rouge');
    verifie(is_array($ligne) && strpos($ligne['result'], 'Hors ligne') !== false
        && strpos($ligne['result'], 'dernière fois') !== false,
        'elle dit depuis quand elle est hors ligne');
    verifie(is_array($ligne) && $ligne['advice'] === '',
        'et ne conseille rien : il n\'y a rien à corriger');
    cache::byKey('recalbox::vue::' . $eteinte->getId())->remove();
    $eteinte->remove();
} finally {
    $eq->remove();
    echo "\néquipements jetables supprimés\n";
}

echo $rates ? "\n$rates contrôle(s) en échec\n" : "\nTous les contrôles passent.\n";
