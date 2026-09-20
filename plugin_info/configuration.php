<?php
if (!isConnect('admin')) {
    throw new Exception('401 - Accès non autorisé');
}
?>
<div class="row">
  <div class="col-lg-6">
    <form class="form-horizontal">
      <fieldset>
        <legend><i class="fas fa-server"></i> {{Le démon}}</legend>
        <p class="help-block" style="margin-left:15px;">
          {{Il garde une connexion SSH ouverte avec chaque console du réseau local. Il n'écoute les ordres de Jeedom que sur cette machine.}}
        </p>
        <div class="form-group">
          <label class="col-sm-5 control-label">{{Port des ordres}}
            <sup><i class="fas fa-question-circle tooltips" title="{{Sur 127.0.0.1 seulement. À changer uniquement si ce port est déjà pris.}}"></i></sup>
          </label>
          <div class="col-sm-3">
            <input class="configKey form-control" data-l1key="socketport" placeholder="55830"/>
          </div>
        </div>
      </fieldset>
      <fieldset>
        <legend><i class="fas fa-bolt"></i> {{Les événements}}</legend>
        <p class="help-block" style="margin-left:15px;">
          {{Le relais posé sur chaque console appelle Jeedom quand un jeu démarre ou s'arrête. Il a donc besoin d'une adresse joignable depuis le réseau, pas de 127.0.0.1. Jeedom la devine ; renseignez-la si votre installation est particulière (conteneur, port publié, plusieurs interfaces).}}
        </p>
        <div class="form-group">
          <label class="col-sm-5 control-label">{{Adresse de Jeedom vue des consoles}}</label>
          <div class="col-sm-6">
            <input class="configKey form-control" data-l1key="urljeedom" placeholder="http://192.168.1.10:80"/>
          </div>
        </div>
      </fieldset>
      <fieldset>
        <legend><i class="fas fa-trophy"></i> {{Les défis}}</legend>
        <p class="help-block" style="margin-left:15px;">
          {{Recalbox garde le pseudo du joueur ; les succès, eux, vivent sur RetroAchievements. Collez ici la clé d'API de votre compte — elle se trouve dans ses paramètres, sur le site — et le plugin lira les points, le classement et les derniers défis. Elle est stockée chiffrée.}}
        </p>
        <div class="form-group">
          <label class="col-sm-5 control-label">{{Clé d'API RetroAchievements}}</label>
          <div class="col-sm-6">
            <input type="password" autocomplete="new-password" class="configKey form-control" data-l1key="racle"/>
          </div>
        </div>
      </fieldset>
    </form>
  </div>
</div>
