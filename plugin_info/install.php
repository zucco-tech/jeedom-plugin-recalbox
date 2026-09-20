<?php
/* Rien à installer en base : les dépendances et le démon sont pris en charge
 * par le coeur, à partir des drapeaux de info.json. Ce fichier est inclus en
 * ligne de commande, donc pas de contrôle isConnect() ici. */

function recalbox_install()
{
}

function recalbox_update()
{
}

function recalbox_remove()
{
    /* Le relais posé sur les machines ne se retire pas d'ici : sans démon ni
     * équipements, on n'a plus d'adresse où aller. Il est retiré à la
     * suppression de chaque équipement (postRemove). */
}
