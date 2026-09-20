# Éprouver le plugin sans console

Ces tests tournent sans Jeedom et sans Recalbox. Il faut Python 3 avec
paramiko, Docker pour la fausse console, et PHP pour le parseur mDNS.

```bash
python3 -m venv /tmp/venv-recalbox && /tmp/venv-recalbox/bin/pip install paramiko
```

| Test | Ce qu'il éprouve |
| --- | --- |
| `test_traduction.py` | Le passage d'un relevé brut aux valeurs de Jeedom : états, seuils, charge CPU, citation des chemins de jeu |
| `test_demon.py` | Le démon vivant : clé d'API, ordres refusés, console injoignable, arrêt propre |
| `test_bout_en_bout.py` | Tout le chemin contre une fausse console SSH : relevé, listes de jeux, jaquette, relais, ordres |
| `test_touches.py` | La lecture des touches d'une carte All-in-One : couleurs, allumage, ordre des boutons |
| `test_mdns.php` | Le parseur des réponses mDNS de la détection automatique |
| `test_groupes.php` | Les groupes de commandes, sur une installation Jeedom |
| `test_tuile.php` | La tuile de dashboard, sur une installation Jeedom |

La fausse console est une image Docker qui porte un serveur SSH, l'arborescence
de Recalbox et de faux processus de frontend :

```bash
cd tests/faux-recalbox && docker build -t faux-recalbox . && docker run -d --name faux-recalbox -p 12222:22 faux-recalbox
docker exec faux-recalbox sh -c 'cp /bin/sleep /usr/bin/emulationstation; cp /bin/sleep /usr/bin/emulatorlauncher'
```

Puis :

```bash
python3 tests/test_touches.py
/tmp/venv-recalbox/bin/python3 tests/test_traduction.py
/tmp/venv-recalbox/bin/python3 tests/test_demon.py
/tmp/venv-recalbox/bin/python3 tests/test_bout_en_bout.py
php -d zend.assertions=1 -d assert.exception=1 tests/test_mdns.php
```
