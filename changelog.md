<!-- Ce fichier est fabriqué à partir de docs/fr_FR/changelog.md, qui fait
     foi : c'est celui-là qu'on modifie. tests/test_doc.py vérifie que les
     deux disent la même chose. Le Market Jeedom attend un changelog à la
     racine du dépôt ; la documentation, elle, vit dans docs/. -->

# Journal des versions

La même chose [en anglais](docs/en_US/changelog.md).

## 1.3.19

- Une jaquette annoncée mais absente de la console ne laisse plus un cadre
  vide : le logo du système est servi à sa place. Un gamelist cite parfois un
  fichier qui n'y est plus ; on rendait alors une image d'un pixel, qu'aucun
  affichage ne sait distinguer d'une vraie boîte. Le repli se fait à la
  source, donc sans rien changer aux tuiles, widgets et écrans qui demandent
  l'image.

## 1.3.18

- Régénérer la clé d'API de Jeedom ne rend plus le plugin muet sans
  explication. Le démon qui tourne garde l'ancienne clé, et ses envois
  étaient rejetés en silence : le plugin paraissait mort. Jeedom affiche
  maintenant un message — « relancez le démon depuis la page du plugin » —
  et le démon consigne une erreur, visible même au niveau de journal par
  défaut. Le message disparaît dès que les valeurs reviennent.

## 1.3.17

- Une connexion qui échoue explique pourquoi, en français ou en anglais selon
  Jeedom, au lieu de recopier l'erreur de la bibliothèque SSH. « Authentication
  failed. » devient « Mot de passe refusé par la console. Celui du compte root
  s'affiche dans RÉGLAGES RÉSEAU, sur la console. » Même chose pour un nom
  introuvable, une console qui ne répond pas et une empreinte SSH qui a changé.

## 1.3.16

- Le démon se range tout seul sur un port libre quand le sien est déjà pris.
  Il refusait de démarrer en nommant le coupable, ce qui était honnête mais
  laissait l'installation à la charge de l'utilisateur : un plugin fraîchement
  installé doit fonctionner sans qu'on aille lui choisir un numéro. Le
  nouveau port est retenu, et le journal dit lequel.

## 1.3.15

- Un lancement de jeu qui échoue le dit. Sur Recalbox 11, le frontend garde
  l'écran : l'émulateur lancé dans son dos ressort aussitôt, et l'ordre
  annonçait pourtant un succès. Il rapporte maintenant ce que le lanceur a
  dit. La documentation détaille le cas, et les actions y sont désormais
  listées une par une avec le résultat de leur essai sur une vraie borne.

## 1.3.14

- **Lancer un jeu** fonctionne de nouveau sur Recalbox 11. Son lanceur exige
  désormais l'émulateur et son core, en plus du système et du jeu : sans eux
  il répond son mode d'emploi et rien ne démarre. Le plugin prend le choix
  de l'utilisateur dans `recalbox.conf`, ou demande au frontend la liste de
  ses systèmes. Les Recalbox plus anciennes, qui s'en passaient, continuent
  de se lancer sans.
- L'ordre annonçait « lancement demandé » sans rien vérifier. Il laisse
  maintenant au lanceur le temps de refuser, et rapporte son refus.

## 1.3.13

- **Quitter le jeu** referme aussi Kodi. Le lanceur de Recalbox ne vise que
  les émulateurs : une borne partie sur Kodi ne revenait aux menus que
  manette en main, alors que le plugin propose le bouton qui l'y envoie.
- **Allumer / Éteindre l'écran** annonçaient un succès sur une borne qui n'a
  ni rétroéclairage pilotable ni `vcgencmd display_power` — le cas d'un
  Raspberry Pi 5. Elles refusent maintenant en le disant, comme le réglage de
  la luminosité le faisait déjà.

## 1.3.12

- **Couleur des LEDs** : demander du vert allumait du rouge. Les WS2812B de
  la carte All-in-One sont câblées vert, rouge, bleu, alors que leur pilote
  annonce l'ordre inverse. Le plugin corrigeait bien cette annonce menteuse
  en lecture — c'est ce qui donne les couleurs réelles sur la tuile — mais
  pas à l'écriture. Trouvé en essayant l'action sur une vraie borne.

## 1.3.11

- Le widget **Jaquette** suit la forme que Jeedom donne aux siens : il posait
  un attribut `style` sur un marqueur que le coeur ne remplit pas, et il lui
  manquait l'identifiant de l'équipement que les autres widgets portent. Il
  n'a du coup plus besoin du marqueur maison que le plugin remplaçait
  lui-même après coup, ni du bout de code qui s'en chargeait.

## 1.3.10

Revue des conflits possibles avec les autres plugins.

- Le démon refuse de démarrer sur un port déjà occupé, et le dit. Il
  démarrait jusqu'ici sans pouvoir écouter, et Jeedom annonçait seulement
  « impossible de démarrer » trente secondes plus tard.
- Quatre règles de style de la tuile s'appliquaient à tout le dashboard, donc
  aux widgets des autres plugins. Elles sont refermées sur la tuile.
- Le widget **Jaquette** habillait au passage l'image de la tuile, qui porte
  la même classe, et il s'inscrivait aux mises à jour d'une façon qui pouvait
  désabonner la tuile de la même commande. Classe propre, et inscription par
  la fonction que Jeedom prévoit pour cela.
- Le client MQTT du test de connexion s'annonçait « jeedom ». Un courtier
  expulse le client déjà connecté quand un autre se présente sous le même
  nom : le test pouvait couper une connexion d'un autre plugin, ou celle
  d'une console testée en même temps. Chaque essai porte désormais un nom qui
  lui est propre.

## 1.3.9

- Les dépendances reviennent au coeur de Jeedom. Le plugin en tenait un
  second avis, qui lançait un interpréteur Python à chaque interrogation du
  démon — cinq fois par minute par moments — et surveillait un fichier
  d'avancement que le coeur n'écrit jamais : pendant une installation, il
  annonçait « manquantes » au lieu de « en cours », et le coeur relançait
  l'installation par-dessus la précédente. Le contrôle qui comptait
  vraiment, « paramiko s'importe-t-il », passe par le crochet prévu pour
  cela. La page Santé et les crons y gagnent deux cents millisecondes
  chacun.
- Un démon orphelin, dont le fichier de PID a disparu, est désormais
  reconnu : sans cela il survivait à une désactivation du plugin, en tenant
  le port des ordres.

## 1.3.8

- L'onglet **Commandes** d'un équipement redevient lisible : faute de
  largeur annoncée, la colonne des noms était écrasée par les listes
  déroulantes du type, au point de découper « jeu_en_cours » une lettre par
  ligne.

## 1.3.7

- Une console qui ne répond pas pendant la recherche de son logo ne reste
  plus sans image jusqu'au redémarrage du démon : l'échec n'est plus retenu
  comme une réponse, et le relevé suivant redemande.
- Sans jeu sélectionné, la tuile ne laisse plus de ligne vide au-dessus du
  nom du système.

## 1.3.6

- Les systèmes physiques retrouvent l'illustration de leur console. La
  version précédente allait chercher les logos de Recalbox avant le thème,
  et remplaçait la SNES dessinée par son logo seul. Le thème repasse en
  premier ; les logos de Recalbox ne servent plus qu'à ce qu'il ne dessine
  pas — les fabricants d'arcade, et les systèmes qui n'avaient qu'une icône
  de carrousel.

## 1.3.5

- Les sous-menus arcade ont leur logo. Le thème ne couvre que six fabricants
  sur la quarantaine que Recalbox propose : Atari, Namco ou Taito restaient
  sans image. Le plugin interroge désormais le dossier de logos de Recalbox
  — celui que le frontend lui-même consulte en premier, trois cent seize
  systèmes —, et ne se rabat sur le thème qu'à défaut.

## 1.3.4

- La tuile montre le logo du système quand aucun jeu n'est sélectionné :
  en parcourant le carrousel des menus, et dans les systèmes virtuels —
  Favoris, Tous les jeux, Derniers joués —, la place de la jaquette restait
  vide. Le logo est celui du thème de la console, décliné par région et par
  langue comme le frontend le fait lui-même.

## 1.3.3

- La jaquette ne disparaît plus quand on parcourt les menus de la console.
  En survolant ses listes, le frontend annonce tour à tour le jeu pointé et
  le carrousel des systèmes ; cette dernière annonce ne dit rien du jeu, et
  le plugin la prenait au mot — elle effaçait aussitôt la boîte que la
  précédente venait d'afficher. La tuile garde maintenant le jeu affiché et
  se contente de suivre le système survolé.

## 1.3.2

- La détection demande au réseau qui est là, au lieu d'essayer deux cent
  cinquante-quatre adresses : une question en multicast, trois secondes, et
  les consoles répondent d'elles-mêmes. Le balayage reste en secours quand
  rien ne s'annonce.
- Une console dont le SSH est désactivé apparaît désormais dans la liste,
  avec ce qu'il faut faire pour l'activer. Elle était reconnue, puis écartée
  sans un mot.
- Le nom d'une console peut aussi venir du DNS du réseau, quand elle ne le
  diffuse pas elle-même.

## 1.3.1

- La détection reconnaît une console par son API ou par son bus d'événements,
  et non plus seulement par son gestionnaire web : une borne dont le nom ne
  dit pas « recalbox » et dont le gestionnaire est désactivé restait
  invisible. Le bus doit parler Recalbox pour compter — un courtier MQTT
  domotique n'est pas une console.
- La page Santé ne s'alarme plus d'une borne éteinte : elle dit depuis quand
  elle est hors ligne. Seule une console jamais jointe reste signalée comme
  un défaut, avec ce qu'il faut vérifier.

## 1.3.0

- La fiche du jeu affiché : sa description, son année et sa note, lues en une
  seule fois dans le gamelist et gardées en mémoire — le défilement des clips
  ne relit pas un jeu déjà vu. Sur la tuile, la description tient sur deux
  lignes ; un clic sur la boîte ouvre la fiche entière.
- Chaque partie terminée laisse une ligne historisée : jeu, système, début,
  fin, durée. De quoi tenir un palmarès sans rien garder ailleurs.
- Les démonstrations ne comptent plus comme des parties.
- Quatre noms de commande perdaient leur apostrophe, que Jeedom retire des
  noms : ils sont rétablis, sans toucher à ceux qu'on aurait renommés.

## 1.2.2

- Le port d'ordres du démon passe de 55830 à 55840 : le premier était déjà
  celui du plugin Anycubic, et les deux démons ne pouvaient pas tourner
  ensemble. Une installation qui a réglé son port à la main le garde.

## 1.2.1

- Correction : une installation neuve recevait paramiko 2.9.0, qui ne
  s'importe plus avec une cryptography récente, et le démon refusait de
  démarrer. Le minimum passe à 3.4, et une installation qui a reçu la 2.9.0
  est détectée et réparée par la réinstallation des dépendances.

## 1.2

- Jeedom écoute directement le bus d'événements de la console quand celle-ci
  l'accepte : plus rien n'est déposé là-bas, et le relais déjà posé est
  retiré. Température et charge suivent le bus, toutes les quinze secondes.
- La musique en cours, nommée par la liste de lecture de Recalbox ou par les
  étiquettes du fichier.
- Le jeu en détail : développeur, éditeur, genre, région, nombre de joueurs,
  favori — et la jaquette de boîte plutôt que la capture d'écran.
- L'alimentation du Raspberry Pi, signalée sur la tuile quand elle faiblit.
- Le jeu de la partie en cours, distinct du jeu survolé dans les menus, et
  la description du jeu lue dans son gamelist.
- Les challenges Recalbox : celui qui court, le temps restant, notre rang et
  le podium, lus dans share/system/challenges. Ils remplacent le « défi du
  mois », qui lisait une clé de configuration périmée.
- Les libellés que le démon fabrique passent dans la langue de Jeedom.
- L'état « Jeu en cours » devient « En jeu ».
- La tuile réveille la borne : bouton « Allumer » quand elle est hors ligne
  et qu'une adresse MAC est renseignée.
- Lancer un jeu au hasard, sur toute la ludothèque ou sur un système.
- Le niveau des manettes sans fil.
- La durée de chaque partie, mesurée entre son début et sa fin, historisée.
- Le clip d'aperçu du jeu et la dernière capture d'écran.
- Le nom des manettes, le type de réseau, la branche de mise à jour, le défi
  Recalbox du mois, le nombre de systèmes et de jeux.

## 1.1

- Allumer la console par le réseau, relevé adaptatif au repos, dossier des jeux réglable.
- Page Santé : démon, adresse de rappel, état de chaque console et de son relais.
- Tuile de dashboard : jaquette du jeu, courbes de température et de charge,
  panneau d'arcade aux couleurs réelles des touches, mesures en pied.
- Matériel de la borne : carte, LEDs, manettes, machine, niveau de patron.
- Pilotage des LEDs d'une carte All-in-One.
- Défis RetroAchievements.
- Détection des consoles par balayage et nom NetBIOS, cinq fois plus rapide.
- Corrections venues d'une borne réelle : lecture des couleurs (la carte
  annonce RGB et câble GRB), ordre des boutons, chemins relatifs des
  gamelists, rafraîchissement de la tuile.

## 1.0

Première version.

- Détection des consoles sur le réseau, en mDNS, avec balayage d'une plage en secours.
- Relevé périodique par SSH : état du frontend, jeu et système en cours, émulateur, jaquette, température, charge, mémoire, espace disque, volume, version.
- Événements du frontend en temps réel, par un relais posé sur la console.
- Actions : éteindre, redémarrer, quitter le jeu, relancer le frontend, Kodi, volume, écran, lancer un jeu, commande SSH.
- Commandes réparties en groupes, cochables par console.
- Tuile de dashboard : jeu en cours, jaquette, volume, mesures et boutons.
- Matériel de la borne : carte, LEDs, manettes, machine, niveau de patron.
- Pilotage des LEDs d'une carte All-in-One : allumage, luminosité, couleur, clignotement, couleurs d'une console.
- Défis RetroAchievements : points, classement, défis du jour, dernier défi, progression du jeu.
- Couleurs des touches sur la tuile : une pastille par bouton, joueur par joueur.
- Suivi d'adresse : une console qui change d'adresse est retrouvée par son nom.
