<?php
/* Diagnostic à lancer sur un Jeedom, en ligne de commande :
 *
 *   sudo -u www-data php diagnostic.php
 *
 * Dit où en est le plugin : actif, dépendances, démon, équipements et
 * commandes, sans rien changer.
 */
require_once '/var/www/html/core/php/core.inc.php';

function ligne($cle, $valeur)
{
    echo str_pad($cle, 24) . ' : ' . $valeur . "\n";
}

$plugin = plugin::byId('recalbox');
ligne('plugin', is_object($plugin) ? $plugin->getName() : 'introuvable');
ligne('actif', config::byKey('active', 'recalbox', 0) ? 'oui' : 'non');

$dep = recalbox::dependancy_info();
ligne('dépendances', $dep['state']);
$demon = recalbox::deamon_info();
ligne('démon', $demon['state'] . ' (lançable : ' . $demon['launchable'] . ')');
if (!empty($demon['launchable_message'])) {
    ligne('  motif', $demon['launchable_message']);
}
ligne('port des ordres', recalbox::portDemon());
ligne('url pour consoles', recalbox::urlJeedom());

echo "\n";
foreach (eqLogic::byType('recalbox') as $eq) {
    ligne('équipement', $eq->getName() . ' (#' . $eq->getId() . ')');
    ligne('  adresse', $eq->getConfiguration('hote', '(vide)') . ':' . $eq->getConfiguration('port', 22));
    ligne('  activé / visible', ($eq->getIsEnable() ? 'oui' : 'non') . ' / ' . ($eq->getIsVisible() ? 'oui' : 'non'));
    ligne('  commandes', count($eq->getCmd()));
    $etat = $eq->getCmd('info', 'etat');
    $enligne = $eq->getCmd('info', 'en_ligne');
    ligne('  état', (is_object($etat) ? $etat->execCmd() : '—')
        . ' / en ligne : ' . (is_object($enligne) ? (int) $enligne->execCmd() : '—'));
    $invisibles = 0;
    foreach ($eq->getCmd() as $cmd) {
        if (!$cmd->getIsVisible()) {
            $invisibles++;
        }
    }
    ligne('  masquées', $invisibles);
    echo "\n";
}

foreach (array('recalbox', 'recalbox_daemon', 'recalbox_update') as $journal) {
    $chemin = log::getPathToLog($journal);
    echo '--- ' . $journal . ' ---' . "\n";
    if (!file_exists($chemin)) {
        echo "(aucun)\n\n";
        continue;
    }
    echo shell_exec('tail -n 12 ' . escapeshellarg($chemin)) . "\n";
}
