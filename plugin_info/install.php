<?php
/* Rien à installer en base : les dépendances et le démon sont pris en charge
 * par le coeur, à partir des drapeaux de info.json. Ce fichier est inclus en
 * ligne de commande, donc pas de contrôle isConnect() ici. */

function recalbox_install()
{
}

function recalbox_update()
{
    /* Les commandes apportées par cette version, tout de suite. Si la classe
       du plugin était déjà chargée avant le remplacement de ses fichiers, le
       cron15 s'en chargera : il tourne dans un processus neuf. */
    /* La méthode peut ne pas exister si c'est l'ancienne classe qui est en
       mémoire ; et une Error n'est pas une Exception : sans ces deux
       précautions, c'est la mise à jour elle-même qui échouerait. */
    try {
        if (method_exists('recalbox', 'synchroniserCommandes')) {
            recalbox::synchroniserCommandes();
        }
    } catch (Throwable $e) {
        log::add('recalbox', 'warning', $e->getMessage());
    }
}

function recalbox_remove()
{
    /* Le relais posé sur les machines ne se retire pas d'ici : sans démon ni
     * équipements, on n'a plus d'adresse où aller. Il est retiré à la
     * suppression de chaque équipement (postRemove). */
}
