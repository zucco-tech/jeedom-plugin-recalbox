/* This file is part of Jeedom. Licence GPL-3.0. */

function addCmdToTable(_cmd) {
  if (!isset(_cmd)) { var _cmd = { configuration: {} }; }
  if (!isset(_cmd.configuration)) { _cmd.configuration = {}; }
  var tr = '<tr class="cmd" data-cmd_id="' + init(_cmd.id) + '">';
  tr += '<td>';
  tr += '<input class="cmdAttr form-control input-sm" data-l1key="id" style="display:none;">';
  tr += '<input class="cmdAttr form-control input-sm" data-l1key="name">';
  tr += '<span class="cmdAttr" data-l1key="logicalId" style="font-family:monospace;font-size:.85em;opacity:.6;"></span>';
  tr += '</td>';
  tr += '<td>';
  tr += '<span class="type" type="' + init(_cmd.type) + '">' + jeedom.cmd.availableType() + '</span>';
  tr += '<span class="subType" subType="' + init(_cmd.subType) + '"></span>';
  tr += '</td>';
  tr += '<td>';
  if (init(_cmd.type) == 'info') {
    tr += '<span class="cmdValue label label-info" style="font-size:1em;cursor:default;">' +
          (isset(_cmd.state) ? _cmd.state : '') + ' ' + init(_cmd.unite) + '</span>';
  }
  tr += '</td>';
  tr += '<td>';
  tr += '<label class="checkbox-inline"><input type="checkbox" class="cmdAttr" data-l1key="isVisible" checked/> {{Afficher}}</label>';
  if (init(_cmd.type) == 'info') {
    tr += '<label class="checkbox-inline"><input type="checkbox" class="cmdAttr" data-l1key="isHistorized"/> {{Historiser}}</label>';
  }
  tr += '<div style="margin-top:5px;">';
  if (is_numeric(_cmd.id)) {
    tr += '<a class="btn btn-default btn-xs cmdAction" data-action="configure"><i class="fas fa-cogs"></i></a> ';
    tr += '<a class="btn btn-default btn-xs cmdAction" data-action="test"><i class="fas fa-rss"></i> {{Tester}}</a>';
  }
  tr += '</div>';
  tr += '</td>';
  tr += '</tr>';

  $('#table_cmd tbody').append(tr);
  var tr = $('#table_cmd tbody tr').last();
  jeedom.eqLogic.builSelectCmd({
    id: $('.eqLogicAttr[data-l1key=id]').value(),
    filter: { type: 'info' },
    error: function (error) { $('#div_alert').showAlert({ message: error.message, level: 'danger' }); },
    success: function () {
      tr.setValues(_cmd, '.cmdAttr');
      jeedom.cmd.changeType(tr, init(_cmd.subType));
    }
  });
}

var recalboxCmdLancer = null;   // id de la commande « Lancer un jeu » de la console ouverte

/* Appelé par plugin.template.js une fois l'équipement chargé. */
function printEqLogic(_eqLogic) {
  /* Un équipement qui n'a jamais vu ces cases : on affiche les groupes par
     défaut, et on reprend les deux anciennes options si elles existaient. */
  var conf = _eqLogic.configuration || {};
  if (!conf.groupes) {
    $('.groupeCmd').each(function () {
      var cle = $(this).attr('data-l3key');
      var coche = $(this).attr('data-defaut') == '1';
      if (cle == 'ecran') { coche = conf.ecran == 1; }
      if (cle == 'ssh') { coche = conf.sshlibre == 1; }
      $(this).prop('checked', coche);
    });
  }
  recalboxCmdLancer = null;
  $.each(_eqLogic.cmds || [], function (i, cmd) {
    if (cmd.logicalId == 'lancer_jeu') { recalboxCmdLancer = cmd.id; }
  });
  $('#table_jeux').hide();
  $('#table_jeux tbody').empty();
  $('#etat_jeux').empty();
  $('#sel_systeme').html('<option value="">{{— choisir —}}</option>');
  chargerSystemes();
}

// ====================================================================
// Onglet Équipement
// ====================================================================

$('#bt_testerConnexion').on('click', function () {
  var hote = $('.eqLogicAttr[data-l1key=configuration][data-l2key=hote]').value();
  if (!hote) {
    $('#div_alert').showAlert({ message: '{{Indiquez l\'adresse de la console.}}', level: 'warning' });
    return;
  }
  $('#resultatTest').show().text('{{Test en cours…}}');
  $.ajax({
    type: 'POST',
    url: 'plugins/recalbox/core/ajax/recalbox.ajax.php',
    data: {
      action: 'tester',
      hote: hote,
      port: $('.eqLogicAttr[data-l1key=configuration][data-l2key=port]').value() || 22,
      utilisateur: $('.eqLogicAttr[data-l1key=configuration][data-l2key=utilisateur]').value() || 'root',
      motdepasse: $('.eqLogicAttr[data-l1key=configuration][data-l2key=motdepasse]').value(),
      cle: $('.eqLogicAttr[data-l1key=configuration][data-l2key=cle]').value()
    },
    dataType: 'json',
    error: function (request, status, error) {
      $('#resultatTest').text('{{Échec}} : ' + (request.responseJSON ? request.responseJSON.result : error));
    },
    success: function (data) {
      var r = data.result || {};
      var lignes = [];
      lignes.push('{{Connexion SSH}} : {{établie}} (' + (r.ms || '?') + ' ms)');
      lignes.push('{{Recalbox}} : ' + (r.recalbox == '1' ? (r.version || '{{version inconnue}}') : '{{non reconnue — le plugin fonctionnera peut-être quand même}}'));
      if (r.hostname) { lignes.push('{{Nom réseau}} : ' + r.hostname); }
      lignes.push('{{Bus d\'événements (mosquitto)}} : ' + (r.mosquitto == '1' ? '{{présent}}' : '{{absent — pas de temps réel}}'));
      lignes.push('{{Appel vers Jeedom}} : ' + (r.poste && r.poste != 'aucun' ? r.poste : '{{ni curl ni wget — pas de temps réel}}'));
      lignes.push('{{Arrêt propre (swissknife)}} : ' + (r.swissknife == '1' ? '{{disponible}}' : '{{absent — repli sur shutdown}}'));
      $('#resultatTest').text(lignes.join('\n'));
    }
  });
});

$('#bt_oublier').on('click', function () {
  var id = $('.eqLogicAttr[data-l1key=id]').value();
  if (!id) { return; }
  $.ajax({
    type: 'POST',
    url: 'plugins/recalbox/core/ajax/recalbox.ajax.php',
    data: { action: 'oublier', id: id },
    dataType: 'json',
    error: function (request, status, error) { handleAjaxError(request, status, error); },
    success: function (data) { $('#div_alert').showAlert({ message: data.result, level: 'success' }); }
  });
});

$('#bt_relais').on('click', function () {
  var id = $('.eqLogicAttr[data-l1key=id]').value();
  if (!id) {
    $('#div_alert').showAlert({ message: '{{Sauvegardez d\'abord l\'équipement.}}', level: 'warning' });
    return;
  }
  $.ajax({
    type: 'POST',
    url: 'plugins/recalbox/core/ajax/recalbox.ajax.php',
    data: { action: 'relais', id: id },
    dataType: 'json',
    error: function (request, status, error) { handleAjaxError(request, status, error); },
    success: function (data) { $('#div_alert').showAlert({ message: data.result, level: 'success' }); }
  });
});

// ====================================================================
// Onglet Jeux
// ====================================================================

function chargerSystemes() {
  var id = $('.eqLogicAttr[data-l1key=id]').value();
  if (!id) { return; }
  $.ajax({
    type: 'POST',
    url: 'plugins/recalbox/core/ajax/recalbox.ajax.php',
    data: { action: 'systemes', id: id },
    dataType: 'json',
    error: function () {
      $('#sel_systeme').html('<option value="">{{Console injoignable}}</option>');
    },
    success: function (data) {
      var html = '<option value="">{{— choisir —}}</option>';
      $.each(data.result || [], function (i, s) {
        html += '<option value="' + s.id + '">' + s.id + ' (' + s.jeux + ')</option>';
      });
      $('#sel_systeme').html(html);
    }
  });
}

function listerJeux() {
  var systeme = $('#sel_systeme').value();
  var id = $('.eqLogicAttr[data-l1key=id]').value();
  if (!systeme || !id) { return; }
  $('#etat_jeux').text('{{Lecture de la liste…}}');
  $.ajax({
    type: 'POST',
    url: 'plugins/recalbox/core/ajax/recalbox.ajax.php',
    data: { action: 'jeux', id: id, systeme: systeme, filtre: $('#in_filtre').value() },
    dataType: 'json',
    error: function (request, status, error) {
      $('#etat_jeux').text('');
      handleAjaxError(request, status, error);
    },
    success: function (data) {
      var jeux = data.result || [];
      var tbody = $('#table_jeux tbody').empty();
      $.each(jeux, function (i, j) {
        var tr = $('<tr>');
        tr.append($('<td>').text(j.nom + (j.favori ? ' ★' : '')));
        tr.append($('<td style="font-family:monospace;font-size:.85em;opacity:.75;">').text(j.chemin));
        var actions = $('<td>');
        $('<a class="btn btn-default btn-xs">').html('<i class="fas fa-copy"></i> {{Copier}}')
          .on('click', function () {
            var zone = $('<textarea>').val(j.chemin).appendTo('body').select();
            document.execCommand('copy');
            zone.remove();
            $('#div_alert').showAlert({ message: '{{Chemin copié}}', level: 'success' });
          }).appendTo(actions);
        $('<a class="btn btn-default btn-xs" style="margin-left:4px;">')
          .html('<i class="fas fa-bookmark"></i>')
          .attr('title', '{{Mettre dans les favoris de la tuile}}')
          .on('click', function () {
            $.ajax({
              type: 'POST',
              url: 'plugins/recalbox/core/ajax/recalbox.ajax.php',
              data: {
                action: 'favoris', id: $('.eqLogicAttr[data-l1key=id]').value(), sens: 'ajouter',
                jeu: JSON.stringify({ nom: j.nom, systeme: systeme, chemin: j.chemin, image: j.image })
              },
              dataType: 'json',
              error: function (request, status, error) { handleAjaxError(request, status, error); },
              success: function (data) {
                $('#div_alert').showAlert({
                  message: '{{Favoris de la tuile}} : ' + (data.result || []).length, level: 'success' });
              }
            });
          }).appendTo(actions);
        if (recalboxCmdLancer) {
          $('<a class="btn btn-success btn-xs" style="margin-left:4px;">').html('<i class="fas fa-play"></i>')
            .attr('title', '{{Lancer maintenant}}')
            .on('click', function () {
              jeedom.cmd.execute({
                id: recalboxCmdLancer,
                options: { title: systeme, message: j.chemin },
                error: function (error) { $('#div_alert').showAlert({ message: error.message, level: 'danger' }); },
                success: function () { $('#div_alert').showAlert({ message: '{{Lancement demandé}}', level: 'success' }); }
              });
            }).appendTo(actions);
        }
        tr.append(actions);
        tbody.append(tr);
      });
      $('#etat_jeux').text(jeux.length + ' {{jeu(x)}}');
      $('#table_jeux').toggle(jeux.length > 0);
    }
  });
}

$('#bt_jeux').on('click', listerJeux);
$('#sel_systeme').on('change', listerJeux);
$('#in_filtre').on('keypress', function (e) { if (e.which == 13) { listerJeux(); } });

// ====================================================================
// Recherche sur le réseau
// ====================================================================

function ouvrirRecherche() {
  $('.eqLogic').hide();
  $('#recalbox-recherche').show();
  if (!$('#rb-base').value()) {
    $('#rb-base').value(typeof recalbox_base !== 'undefined' ? recalbox_base : '192.168.1');
  }
}

$('#bt_rechercher').on('click', function () {
  ouvrirRecherche();
  detecter();
});

$('#rb-fermer').on('click', function () { $('#recalbox-recherche').hide(); });

function afficherTrouves(trouves, rien) {
  var tbody = $('#rb-liste').empty();
  $.each(trouves, function (i, c) {
    var tr = $('<tr>').addClass(c.connu ? 'connu' : '');
    var cocher = $('<input type="checkbox" class="rb-choix">').attr('data-hote', c.ip);
    if (!c.connu) { cocher.prop('checked', true); }
    tr.append($('<td>').append(cocher));
    tr.append($('<td class="mono">').text(c.ip));
    tr.append($('<td>').text(c.hote || (c.certain ? 'Recalbox' : '')));
    var nom = $('<input type="text" class="form-control input-sm rb-nom">')
      .val(c.connu ? c.connu : (c.hote || c.nom));
    if (c.connu) { nom.prop('disabled', true); }
    tr.append($('<td>').append(nom));
    tbody.append(tr);
  });
  $('#rb-etat').text(trouves.length ? (trouves.length + ' {{console(s) trouvée(s)}}') : rien);
  $('#rb-resultats').toggle(trouves.length > 0);
}

/* Détection automatique : les consoles s'annoncent elles-mêmes sur le
   réseau, il suffit de le leur demander. */
function detecter() {
  $('#rb-etat').text('{{Détection en cours…}}');
  $('#rb-resultats').hide();
  $.ajax({
    type: 'POST',
    url: 'plugins/recalbox/core/ajax/recalbox.ajax.php',
    data: { action: 'decouvrir' },
    dataType: 'json',
    error: function (request, status, error) {
      $('#rb-etat').text('');
      handleAjaxError(request, status, error);
    },
    success: function (data) {
      afficherTrouves(data.result || [],
        '{{Aucune console ne s\'est annoncée. Essayez le balayage de la plage.}}');
    }
  });
}

$('#rb-auto').on('click', detecter);

$('#rb-lancer').on('click', function () {
  $('#rb-etat').text('{{Balayage en cours, une vingtaine de secondes…}}');
  $('#rb-resultats').hide();
  $.ajax({
    type: 'POST',
    url: 'plugins/recalbox/core/ajax/recalbox.ajax.php',
    data: { action: 'scan', base: $('#rb-base').value() },
    dataType: 'json',
    error: function (request, status, error) {
      $('#rb-etat').text('');
      handleAjaxError(request, status, error);
    },
    success: function (data) {
      afficherTrouves(data.result || [], '{{Aucune console trouvée sur cette plage}}');
    }
  });
});

/* Aucune console configurée : on cherche sans attendre qu'on le demande. */
$(function () {
  if (typeof recalbox_aucune !== 'undefined' && recalbox_aucune == 1) {
    ouvrirRecherche();
    detecter();
  }
});

$('#rb-ajouter').on('click', function () {
  var liste = [];
  $('#rb-liste tr').each(function () {
    var choix = $(this).find('.rb-choix');
    if (!choix.is(':checked') || choix.is(':disabled')) { return; }
    liste.push({
      hote: choix.attr('data-hote'),
      nom: $(this).find('.rb-nom').value(),
      port: 22,
      utilisateur: 'root',
      motdepasse: $('#rb-motdepasse').value() || 'recalboxroot'
    });
  });
  if (!liste.length) {
    $('#div_alert').showAlert({ message: '{{Cochez au moins une console.}}', level: 'warning' });
    return;
  }
  $.ajax({
    type: 'POST',
    url: 'plugins/recalbox/core/ajax/recalbox.ajax.php',
    data: { action: 'importer', liste: JSON.stringify(liste), object_id: $('#rb-objet').value() },
    dataType: 'json',
    error: function (request, status, error) { handleAjaxError(request, status, error); },
    success: function (data) {
      var lignes = [];
      $.each(data.result || [], function (i, r) {
        lignes.push(r.hote + ' — ' + (r.ok ? ('{{ajoutée}} : ' + r.nom + ' (' + r.nb_cmd + ' {{commandes}})')
                                           : r.message));
      });
      $('#rb-import').show().text(lignes.join('\n'));
      $('#div_alert').showAlert({ message: '{{Import terminé. Rechargez la page pour voir les nouvelles consoles.}}', level: 'success' });
    }
  });
});
