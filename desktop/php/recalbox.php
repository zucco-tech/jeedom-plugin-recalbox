<?php
if (!isConnect('admin')) {
    throw new Exception('{{401 - Accès non autorisé}}');
}
$plugin = plugin::byId('recalbox');
sendVarToJS('eqType', $plugin->getId());
sendVarToJS('recalbox_base', recalbox::sousReseauLocal());
sendVarToJS('recalbox_groupes', recalbox::GROUPES);
$eqLogics = eqLogic::byType($plugin->getId());
/* Première visite, aucune console : on cherche tout de suite, plutôt que
   d'attendre que l'utilisateur devine où cliquer. */
sendVarToJS('recalbox_aucune', count($eqLogics) === 0 ? 1 : 0);
?>

<div class="row row-overflow">
  <div class="col-xs-12 eqLogicThumbnailDisplay">
    <legend><i class="fas fa-cog"></i> {{Gestion}}</legend>
    <div class="eqLogicThumbnailContainer">
      <div class="cursor eqLogicAction logoPrimary" data-action="add">
        <i class="fas fa-plus-circle"></i>
        <br><span>{{Ajouter}}</span>
      </div>
      <div class="cursor logoSecondary" id="bt_rechercher">
        <i class="fas fa-search"></i>
        <br><span>{{Rechercher}}</span>
      </div>
      <div class="cursor eqLogicAction logoSecondary" data-action="gotoPluginConf">
        <i class="fas fa-wrench"></i>
        <br><span>{{Configuration}}</span>
      </div>
    </div>

    <legend><i class="fas fa-gamepad"></i> {{Mes consoles}}</legend>
    <div class="eqLogicThumbnailContainer">
      <?php
      foreach ($eqLogics as $eqLogic) {
          $opacity = ($eqLogic->getIsEnable()) ? '' : 'disableCard';
          echo '<div class="eqLogicDisplayCard cursor ' . $opacity . '" data-eqLogic_id="' . $eqLogic->getId() . '">';
          echo '<img src="' . $plugin->getPathImgIcon() . '"/>';
          echo '<br>';
          echo '<span class="name">' . $eqLogic->getHumanName(true, true) . '</span>';
          echo '<span class="hiddenAsCard displayTableRight">' . $eqLogic->getConfiguration('hote') . '</span>';
          echo '</div>';
      }
      ?>
    </div>
  </div>

  <!-- ====================== Recherche sur le réseau ====================== -->
  <div class="col-xs-12" id="recalbox-recherche" style="display:none;">
    <style>
  .rb-sans-ssh { font-size: 11px; color: #e67e22; margin-top: 2px; }
      #recalbox-recherche .rb-panel{border:1px solid var(--border-color,#ddd);border-radius:4px;}
      #recalbox-recherche .rb-head{display:flex;align-items:center;gap:12px;padding:12px 16px;border-bottom:1px solid var(--border-color,#ddd);}
      #recalbox-recherche .rb-head h4{margin:0;font-weight:600;}
      #recalbox-recherche .rb-head small{opacity:.65;}
      #recalbox-recherche .rb-body{padding:16px;}
      #recalbox-recherche .mono{font-family:monospace;}
      #recalbox-recherche tr.connu{opacity:.55;}
      #recalbox-recherche td{vertical-align:middle !important;}
    </style>
    <div class="rb-panel">
      <div class="rb-head">
        <i class="fas fa-search" style="font-size:20px;opacity:.75;"></i>
        <div>
          <h4>{{Rechercher mes consoles}}</h4>
          <small>{{La détection automatique demande au réseau qui s'appelle Recalbox : c'est immédiat. Le balayage, lui, essaie toutes les adresses de la plage, une à une.}}</small>
        </div>
        <div style="margin-left:auto;">
          <a class="btn btn-default btn-sm" id="rb-fermer"><i class="fas fa-times"></i> {{Fermer}}</a>
        </div>
      </div>
      <div class="rb-body">
        <div class="form-inline" style="margin-bottom:12px;">
          <a class="btn btn-primary btn-sm" id="rb-auto"><i class="fas fa-magic"></i> {{Détection automatique}}</a>
          <span style="margin:0 16px;opacity:.5;">{{ou}}</span>
          <label style="margin-right:8px;">{{balayer}}</label>
          <input type="text" class="form-control input-sm mono" id="rb-base" style="width:120px;">
          <span style="opacity:.6;margin-right:12px;">.1 → .254</span>
          <a class="btn btn-default btn-sm" id="rb-lancer"><i class="fas fa-search"></i> {{Balayer la plage}}</a>
          <span id="rb-etat" style="margin-left:10px;opacity:.7;"></span>
        </div>

        <div id="rb-resultats" style="display:none;">
          <table class="table table-condensed table-bordered">
            <thead>
              <tr>
                <th style="width:30px;"></th>
                <th>{{Adresse}}</th>
                <th>{{Nom}}</th>
                <th>{{Nom de l'équipement}}</th>
              </tr>
            </thead>
            <tbody id="rb-liste"></tbody>
          </table>
          <div class="form-inline">
            <label style="margin-right:8px;">{{Mot de passe SSH}}</label>
            <input type="password" autocomplete="new-password" class="form-control input-sm" id="rb-motdepasse" placeholder="recalboxroot" style="width:160px;">
            <label style="margin:0 8px 0 16px;">{{Objet parent}}</label>
            <select class="form-control input-sm" id="rb-objet" style="width:200px;">
              <option value="">{{Aucun}}</option>
              <?php
              foreach (jeeObject::buildTree(null, false) as $object) {
                  echo '<option value="' . $object->getId() . '">' . $object->getHumanName() . '</option>';
              }
              ?>
            </select>
            <a class="btn btn-success btn-sm" id="rb-ajouter" style="margin-left:16px;"><i class="fas fa-plus-circle"></i> {{Ajouter les consoles cochées}}</a>
          </div>
          <pre id="rb-import" style="display:none;margin-top:12px;"></pre>
        </div>
      </div>
    </div>
  </div>

  <!-- ============================== Équipement ============================= -->
  <div class="col-xs-12 eqLogic" style="display:none;">
    <div class="input-group pull-right" style="display:inline-flex;">
      <span class="input-group-btn">
        <a class="btn btn-sm btn-default eqLogicAction roundedLeft" data-action="configure"><i class="fa fa-cogs"></i> {{Configuration avancée}}</a>
        <a class="btn btn-sm btn-default eqLogicAction" data-action="copy"><i class="fa fa-copy"></i> {{Dupliquer}}</a>
        <a class="btn btn-sm btn-success eqLogicAction" data-action="save"><i class="fas fa-check-circle"></i> {{Sauvegarder}}</a>
        <a class="btn btn-danger btn-sm eqLogicAction roundedRight" data-action="remove"><i class="fas fa-minus-circle"></i> {{Supprimer}}</a>
      </span>
    </div>

    <ul class="nav nav-tabs" role="tablist">
      <li role="presentation"><a href="#" class="eqLogicAction" aria-controls="home" role="tab" data-toggle="tab" data-action="returnToThumbnailDisplay"><i class="fas fa-arrow-circle-left"></i></a></li>
      <li role="presentation" class="active"><a href="#eqlogictab" aria-controls="home" role="tab" data-toggle="tab"><i class="fas fa-tachometer-alt"></i> {{Équipement}}</a></li>
      <li role="presentation"><a href="#jeuxtab" aria-controls="jeux" role="tab" data-toggle="tab"><i class="fas fa-gamepad"></i> {{Jeux}}</a></li>
      <li role="presentation"><a href="#commandtab" aria-controls="profile" role="tab" data-toggle="tab"><i class="fas fa-list-alt"></i> {{Commandes}}</a></li>
    </ul>

    <div class="tab-content">
      <div role="tabpanel" class="tab-pane active" id="eqlogictab">
        <br>
        <div class="col-lg-6">
          <form class="form-horizontal">
            <fieldset>
              <legend><i class="fas fa-info"></i> {{Général}}</legend>
              <div class="form-group">
                <label class="col-sm-4 control-label">{{Nom}}</label>
                <div class="col-sm-6">
                  <input type="text" class="eqLogicAttr form-control" data-l1key="id" style="display:none;"/>
                  <input type="text" class="eqLogicAttr form-control" data-l1key="name" placeholder="{{Recalbox du salon}}"/>
                </div>
              </div>
              <div class="form-group">
                <label class="col-sm-4 control-label">{{Objet parent}}</label>
                <div class="col-sm-6">
                  <select class="eqLogicAttr form-control" data-l1key="object_id">
                    <option value="">{{Aucun}}</option>
                    <?php
                    foreach (jeeObject::buildTree(null, false) as $object) {
                        echo '<option value="' . $object->getId() . '">' . $object->getHumanName() . '</option>';
                    }
                    ?>
                  </select>
                </div>
              </div>
              <div class="form-group">
                <label class="col-sm-4 control-label">{{Catégorie}}</label>
                <div class="col-sm-8">
                  <?php
                  foreach (jeedom::getConfiguration('eqLogic:category') as $key => $value) {
                      echo '<label class="checkbox-inline">';
                      echo '<input type="checkbox" class="eqLogicAttr" data-l1key="category" data-l2key="' . $key . '"/>' . $value['name'];
                      echo '</label>';
                  }
                  ?>
                </div>
              </div>
              <div class="form-group">
                <label class="col-sm-4 control-label">{{Activer}}</label>
                <div class="col-sm-8"><input type="checkbox" class="eqLogicAttr" data-l1key="isEnable" checked/></div>
              </div>
              <div class="form-group">
                <label class="col-sm-4 control-label">{{Visible}}</label>
                <div class="col-sm-8"><input type="checkbox" class="eqLogicAttr" data-l1key="isVisible" checked/></div>
              </div>
            </fieldset>
          </form>
        </div>

        <div class="col-lg-6">
          <form class="form-horizontal">
            <fieldset>
              <legend><i class="fas fa-network-wired"></i> {{Console}}</legend>
              <div class="form-group">
                <label class="col-sm-4 control-label">{{Adresse}}
                  <sup><i class="fas fa-question-circle tooltips" title="{{Adresse IP ou nom réseau de la console, par exemple 192.168.1.30 ou recalbox. Une adresse fixe évite d'avoir à la corriger après un redémarrage de la box.}}"></i></sup>
                </label>
                <div class="col-sm-6">
                  <input type="text" class="eqLogicAttr form-control" data-l1key="configuration" data-l2key="hote" placeholder="192.168.1.30"/>
                </div>
              </div>
              <div class="form-group">
                <label class="col-sm-4 control-label">{{Port SSH}}</label>
                <div class="col-sm-3">
                  <input type="text" class="eqLogicAttr form-control" data-l1key="configuration" data-l2key="port" placeholder="22"/>
                </div>
              </div>
              <div class="form-group">
                <label class="col-sm-4 control-label">{{Utilisateur}}</label>
                <div class="col-sm-3">
                  <input type="text" class="eqLogicAttr form-control" data-l1key="configuration" data-l2key="utilisateur" placeholder="root"/>
                </div>
              </div>
              <div class="form-group">
                <label class="col-sm-4 control-label">{{Mot de passe}}
                  <sup><i class="fas fa-question-circle tooltips" title="{{Celui du compte root de Recalbox : recalboxroot par défaut, ou celui affiché dans le menu Réglages réseau de la console. Stocké chiffré. Laisser vide si vous utilisez une clé.}}"></i></sup>
                </label>
                <div class="col-sm-6">
                  <input type="password" autocomplete="new-password" class="eqLogicAttr form-control" data-l1key="configuration" data-l2key="motdepasse"/>
                </div>
              </div>
              <div class="form-group">
                <label class="col-sm-4 control-label">{{Clé privée}}
                  <sup><i class="fas fa-question-circle tooltips" title="{{Chemin, sur le serveur Jeedom, d'une clé privée SSH autorisée sur la console. Si elle est renseignée, elle remplace le mot de passe (qui sert alors de phrase de passe).}}"></i></sup>
                </label>
                <div class="col-sm-6">
                  <input type="text" class="eqLogicAttr form-control" data-l1key="configuration" data-l2key="cle" placeholder="/var/www/.ssh/id_recalbox"/>
                </div>
              </div>
              <div class="form-group">
                <label class="col-sm-4 control-label">{{Relevé toutes les}}</label>
                <div class="col-sm-3">
                  <div class="input-group">
                    <input type="number" min="5" class="eqLogicAttr form-control" data-l1key="configuration" data-l2key="intervalle" placeholder="10"/>
                    <span class="input-group-addon">{{s}}</span>
                  </div>
                </div>
              </div>
              <div class="form-group">
                <label class="col-sm-4 control-label">{{Événements en temps réel}}
                  <sup><i class="fas fa-question-circle tooltips" title="{{Jeedom écoute le bus d'EmulationStation et sait dès qu'un jeu démarre ou s'arrête, sans attendre le relevé suivant. Il s'y abonne directement quand la console le permet ; sinon il dépose là-bas un petit script qui lui répète les événements. Le bouton réinstalle ce script si besoin.}}"></i></sup>
                </label>
                <div class="col-sm-8" style="padding-top:7px;">
                  <input type="checkbox" class="eqLogicAttr" data-l1key="configuration" data-l2key="relais" checked/>
                  <a class="btn btn-default btn-xs" id="bt_relais" style="margin-left:12px;"><i class="fas fa-sync"></i> {{Réinstaller}}</a>
                </div>
              </div>
              <div class="form-group">
                <label class="col-sm-4 control-label">{{Relevé au repos}}
                  <sup><i class="fas fa-question-circle tooltips" title="{{Quand aucun jeu ne tourne, la console n'a rien d'urgent à dire : on peut l'interroger moins souvent. Laisser vide pour garder la même cadence tout le temps.}}"></i></sup>
                </label>
                <div class="col-sm-3">
                  <div class="input-group">
                    <input type="number" min="5" class="eqLogicAttr form-control" data-l1key="configuration" data-l2key="intervalle_repos" placeholder="30"/>
                    <span class="input-group-addon">{{s}}</span>
                  </div>
                </div>
              </div>
              <div class="form-group">
                <label class="col-sm-4 control-label">{{Dossier des jeux}}
                  <sup><i class="fas fa-question-circle tooltips" title="{{Où la console range ses jeux, si ce n'est pas l'endroit habituel — un disque externe, un partage réseau. Laisser vide pour /recalbox/share/roms.}}"></i></sup>
                </label>
                <div class="col-sm-6">
                  <input type="text" class="eqLogicAttr form-control" data-l1key="configuration" data-l2key="roms" placeholder="/recalbox/share/roms"/>
                </div>
              </div>
              <div class="form-group">
                <label class="col-sm-4 control-label">{{Réveil par le réseau}}
                  <sup><i class="fas fa-question-circle tooltips" title="{{L'adresse matérielle de la console, pour la rallumer par un paquet magique. La commande « Allumer » n'apparaît que si elle est renseignée. Un Raspberry Pi ne sait pas se réveiller ainsi.}}"></i></sup>
                </label>
                <div class="col-sm-6">
                  <input type="text" class="eqLogicAttr form-control" data-l1key="configuration" data-l2key="mac" placeholder="00:11:22:33:44:55"/>
                </div>
              </div>
              <div class="form-group">
                <label class="col-sm-4 control-label">{{Commandes à créer}}
                  <sup><i class="fas fa-question-circle tooltips" title="{{Chaque groupe décoché masque ses commandes sans les supprimer : leur historique et les scénarios qui s'en servent restent intacts, et les recocher les fait réapparaître.}}"></i></sup>
                </label>
                <div class="col-sm-8" style="padding-top:5px;">
                  <?php
                  foreach (recalbox::GROUPES as $cle => $def) {
                      echo '<label class="checkbox-inline" style="margin-right:14px;">';
                      echo '<input type="checkbox" class="eqLogicAttr groupeCmd" data-l1key="configuration" '
                          . 'data-l2key="groupes" data-l3key="' . $cle . '" data-defaut="' . $def[1] . '"/> '
                          . __($def[0], __FILE__);
                      echo '</label>';
                  }
                  ?>
                  <div class="help-block" style="margin-top:4px;">{{« Écran piloté » ne sert que sur une borne dont le système gère le rétroéclairage. « Commande SSH » exécute sur la console ce qu'on lui passe.}}</div>
                </div>
              </div>
              <div class="form-group">
                <label class="col-sm-4 control-label"></label>
                <div class="col-sm-8">
                  <a class="btn btn-default btn-sm" id="bt_testerConnexion"><i class="fas fa-plug"></i> {{Tester la connexion}}</a>
                  <a class="btn btn-default btn-sm" id="bt_oublier"><i class="fas fa-key"></i> {{Oublier l'empreinte}}</a>
                  <pre id="resultatTest" style="display:none;margin-top:8px;"></pre>
                </div>
              </div>
              <p class="help-block" style="margin-left:15px;">
                {{Le SSH doit être activé sur la console : menu RÉGLAGES RÉSEAU d'EmulationStation. Tout se passe sur le réseau local.}}
              </p>
            </fieldset>
          </form>
        </div>
      </div>

      <div role="tabpanel" class="tab-pane" id="jeuxtab">
        <br>
        <div class="col-xs-12">
          <p class="help-block">
            {{Les jeux présents sur la console, lus dans ses listes. Le chemin d'un jeu se colle dans un scénario, sur la commande « Lancer un jeu » : le système va dans le titre, le chemin dans le message.}}
          </p>
          <div class="form-inline" style="margin-bottom:12px;">
            <label style="margin-right:8px;">{{Système}}</label>
            <select class="form-control input-sm" id="sel_systeme" style="min-width:220px;"><option value="">{{Chargement…}}</option></select>
            <input type="text" class="form-control input-sm" id="in_filtre" placeholder="{{Filtrer par nom}}" style="margin-left:12px;width:200px;">
            <a class="btn btn-default btn-sm" id="bt_jeux" style="margin-left:8px;"><i class="fas fa-list"></i> {{Lister}}</a>
            <span id="etat_jeux" style="margin-left:10px;opacity:.7;"></span>
          </div>
          <table class="table table-condensed table-bordered" id="table_jeux" style="display:none;">
            <thead>
              <tr>
                <th>{{Jeu}}</th>
                <th>{{Chemin}}</th>
                <th style="width:140px;"></th>
              </tr>
            </thead>
            <tbody></tbody>
          </table>
        </div>
      </div>

      <div role="tabpanel" class="tab-pane" id="commandtab">
        <br>
        <table id="table_cmd" class="table table-bordered table-condensed">
          <thead>
            <tr>
              <!-- Sans largeur annoncée, le navigateur donne à chaque colonne
                   ce que son contenu exige : les deux listes déroulantes du
                   type et les cases à cocher des options en réclament plus
                   que le nom, qui se retrouve écrasé et découpé une lettre
                   par ligne. Le cœur de Jeedom dimensionne les siennes de la
                   même façon. -->
              <th style="min-width:250px;">{{Nom}}</th>
              <th style="min-width:190px;">{{Type}}</th>
              <th style="min-width:110px;">{{Valeur}}</th>
              <th>{{Options}}</th>
            </tr>
          </thead>
          <tbody></tbody>
        </table>
      </div>
    </div>
  </div>
</div>

<?php include_file('desktop', 'recalbox', 'js', 'recalbox'); ?>
<?php include_file('core', 'plugin.template', 'js'); ?>
