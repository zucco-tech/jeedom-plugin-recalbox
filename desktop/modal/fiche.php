<?php
/* La fiche du jeu affiché, ouverte d'un clic sur sa boîte dans la tuile.
 *
 * Tout ce qui s'affiche vient des commandes de l'équipement, donc de la
 * console : chaque valeur est échappée, aucune n'est jamais interprétée. */
if (!isConnect()) {
    throw new Exception('{{401 - Accès non autorisé}}');
}
$eqLogic = eqLogic::byId(init('eqId'));
if (!is_object($eqLogic) || $eqLogic->getEqType_name() !== 'recalbox') {
    throw new Exception('{{Console introuvable}}');
}

$valeur = function ($logical) use ($eqLogic) {
    $cmd = $eqLogic->getCmd('info', $logical);
    return is_object($cmd) ? trim((string) $cmd->execCmd()) : '';
};
$e = function ($texte) {
    return htmlspecialchars($texte, ENT_QUOTES, 'UTF-8');
};

$jeu = $valeur('jeu');
$note = (float) $valeur('jeu_note');
$lignes = array(
    '{{Système}}' => $valeur('systeme'),
    '{{Année}}' => (int) $valeur('jeu_annee') > 0 ? $valeur('jeu_annee') : '',
    '{{Genre}}' => $valeur('jeu_genre'),
    '{{Développeur}}' => $valeur('jeu_developpeur'),
    '{{Éditeur}}' => $valeur('jeu_editeur'),
    '{{Joueurs}}' => (int) $valeur('jeu_joueurs') > 0 ? $valeur('jeu_joueurs') : '',
    '{{Région}}' => $valeur('jeu_region'),
    '{{Émulateur}}' => implode(' · ', array_filter(array($valeur('emulateur'), $valeur('core')))),
);
?>
<div class="recalbox-fiche">
  <?php if ($jeu === '') { ?>
    <div class="alert alert-info">{{Aucun jeu sélectionné sur la console.}}</div>
  <?php } else { ?>
    <div class="rb-fiche-haut">
      <img class="rb-fiche-boite" alt=""
           src="plugins/recalbox/core/php/recalbox.image.php?eqId=<?php echo (int) $eqLogic->getId(); ?>&amp;v=<?php echo rawurlencode($valeur('image')); ?>"/>
      <div class="rb-fiche-infos">
        <h3><?php echo $e($jeu); ?></h3>
        <?php if ($note > 0) { ?>
          <div class="rb-fiche-note" title="<?php echo $e(number_format($note, 1, ',', '')); ?> / 5">
            <?php
            $pleines = (int) round($note);
            echo str_repeat('★', $pleines) . '<span class="rb-fiche-vide">' . str_repeat('★', 5 - $pleines) . '</span>';
            ?>
            <span class="rb-fiche-chiffre"><?php echo $e(number_format($note, 1, ',', '')); ?> / 5</span>
          </div>
        <?php } ?>
        <table class="table table-condensed">
          <?php foreach ($lignes as $titre => $texte) {
              if ($texte === '') {
                  continue;
              } ?>
            <tr><th><?php echo $titre; ?></th><td><?php echo $e($texte); ?></td></tr>
          <?php } ?>
        </table>
      </div>
    </div>
    <?php if ($valeur('jeu_description') !== '') { ?>
      <p class="rb-fiche-description"><?php echo nl2br($e($valeur('jeu_description'))); ?></p>
    <?php } else { ?>
      <p class="rb-fiche-description rb-fiche-vide">{{Le gamelist de ce jeu ne porte pas de description.}}</p>
    <?php } ?>
  <?php } ?>
</div>
<style>
  .recalbox-fiche .rb-fiche-haut { display: flex; gap: 18px; align-items: flex-start; }
  .recalbox-fiche .rb-fiche-boite { width: 180px; max-height: 250px; object-fit: contain; flex: none; }
  .recalbox-fiche .rb-fiche-infos { flex: 1; min-width: 0; }
  .recalbox-fiche h3 { margin-top: 0; }
  .recalbox-fiche .rb-fiche-note { color: #d4a017; font-size: 18px; margin-bottom: 8px; }
  .recalbox-fiche .rb-fiche-chiffre { font-size: 12px; opacity: .7; margin-left: 6px; }
  .recalbox-fiche .rb-fiche-vide { opacity: .35; }
  .recalbox-fiche th { width: 110px; font-weight: normal; opacity: .7; }
  .recalbox-fiche .rb-fiche-description { margin-top: 14px; line-height: 1.5; }
</style>
