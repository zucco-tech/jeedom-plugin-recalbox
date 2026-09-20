#!/bin/bash
# Dépendances du plugin Recalbox : un environnement Python isolé, à l'endroit
# où le coeur le cherche (system::getCmdPython3), avec le seul module dont le
# démon a besoin — paramiko, pour parler SSH aux consoles.

PROGRESS_FILE=/tmp/jeedom/recalbox/dependency
if [ ! -z "$1" ]; then
	PROGRESS_FILE=$1
fi
BASE_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
VENV_DIR=${BASE_DIR}/python_venv

log() { echo "$(date +'[%F %T]') $1"; }
avancement() { echo "$1" > "${PROGRESS_FILE}"; }

mkdir -p "$(dirname "${PROGRESS_FILE}")"
avancement 0
log "*** Installation des dépendances Recalbox ***"

avancement 10
sudo apt-get update
avancement 30
sudo apt-get install -y python3 python3-venv

avancement 50
if [ ! -x "${VENV_DIR}/bin/python3" ]; then
	log "Création de l'environnement Python"
	rm -rf "${VENV_DIR}"
	python3 -m venv "${VENV_DIR}"
fi
avancement 70
"${VENV_DIR}/bin/python3" -m pip install --upgrade pip
avancement 85
"${VENV_DIR}/bin/python3" -m pip install -r "${BASE_DIR}/requirements.txt"

if "${VENV_DIR}/bin/python3" -c "import paramiko"; then
	log "*** Installation terminée ***"
	rc=0
else
	log "*** Échec : paramiko ne s'importe pas ***"
	rc=1
fi
avancement 100
rm -f "${PROGRESS_FILE}"
exit $rc
