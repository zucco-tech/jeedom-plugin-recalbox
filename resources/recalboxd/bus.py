"""
Un client MQTT réduit à ce que le plugin en fait : écouter.

Recalbox publie ses événements sur un bus MQTT. Sur les versions récentes,
ce bus écoute sur toutes les interfaces de la console — Jeedom peut donc
s'y abonner directement, sans qu'on pose quoi que ce soit là-bas.

Écouter, c'est très peu de protocole : se connecter, s'abonner, lire, et
répondre aux battements de cœur. De quoi éviter une dépendance de plus à
installer sur chaque Jeedom.

Réf. MQTT 3.1.1, OASIS.
"""
import logging
import random
import socket
import struct
import threading
import time

log = logging.getLogger('recalboxd.bus')

CONNECT, CONNACK, PUBLISH, PUBACK = 1, 2, 3, 4
SUBSCRIBE, SUBACK, PINGREQ, PINGRESP, DISCONNECT = 8, 9, 12, 13, 14

# Le temps qu'on laisse au bus avant de le déclarer muet, et celui qu'on
# attend entre deux tentatives — de plus en plus long, sans s'acharner.
BATTEMENT = 30
ATTENTE = (2, 5, 15, 30, 60)

REFUS = {
    1: 'version du protocole refusée',
    2: 'identifiant de client refusé',
    3: 'service indisponible',
    4: 'identifiants refusés',
    5: 'connexion non autorisée',
}


def _chaine(texte):
    """Une chaîne MQTT : sa longueur sur deux octets, puis ses octets."""
    octets = texte.encode('utf-8')
    return struct.pack('>H', len(octets)) + octets


def _longueur(octets):
    """La longueur variable d'une trame : sept bits utiles par octet.

    Rend (valeur, octets lus), ou (None, lus) tant qu'il en manque.
    """
    valeur, decalage = 0, 0
    for rang, octet in enumerate(octets):
        valeur |= (octet & 0x7F) << decalage
        if not octet & 0x80:
            return valeur, rang + 1
        decalage += 7
        if decalage > 21:
            raise ValueError('longueur de trame aberrante')
    return None, len(octets)


def _encoder_longueur(valeur):
    octets = bytearray()
    while True:
        octet = valeur % 128
        valeur //= 128
        octets.append(octet | (0x80 if valeur else 0))
        if not valeur:
            return bytes(octets)


def trame(type_paquet, corps, drapeaux=0):
    return bytes([(type_paquet << 4) | drapeaux]) + _encoder_longueur(len(corps)) + corps


class Bus(threading.Thread):
    """Un abonné au bus d'une console, qui se reconnecte tout seul.

    `sur_message(sujet, charge)` est appelé pour chaque message reçu, et
    `sur_etat(connecte)` chaque fois que le lien s'établit ou se rompt —
    c'est à cela que le plugin sait s'il a besoin d'un relais.
    """

    def __init__(self, hote, sujets, sur_message, sur_etat=None, port=1883,
                 identite='jeedom-recalbox', etiquette=''):
        threading.Thread.__init__(self, daemon=True)
        self.hote, self.port = hote, port
        self.sujets = list(sujets)
        self.sur_message = sur_message
        self.sur_etat = sur_etat
        self.identite = identite
        self.etiquette = etiquette or hote
        self.fin = threading.Event()
        self.connecte = False
        self.prise = None

    # -- la boucle ---------------------------------------------------------

    def run(self):
        essais = 0
        while not self.fin.is_set():
            try:
                self._session()
                essais = 0
            except Exception as exc:
                log.debug('%s : bus — %s', self.etiquette, exc)
                essais += 1
            self._changer_etat(False)
            if self.fin.is_set():
                break
            self.fin.wait(ATTENTE[min(essais, len(ATTENTE) - 1)])

    def arreter(self):
        self.fin.set()
        prise = self.prise
        if prise is not None:
            try:
                prise.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    # -- une session -------------------------------------------------------

    def _session(self):
        self.prise = socket.create_connection((self.hote, self.port), timeout=8)
        try:
            self.prise.settimeout(BATTEMENT + 10)
            self._connecter()
            self._abonner()
            self._changer_etat(True)
            self._lire()
        finally:
            try:
                self.prise.close()
            except OSError:
                pass
            self.prise = None

    def _connecter(self):
        corps = (_chaine('MQTT') + bytes([4])          # protocole 3.1.1
                 + bytes([0x02])                        # session propre
                 + struct.pack('>H', BATTEMENT)
                 # Un identifiant unique : un broker chasse le client
                 # précédent quand deux se présentent sous le même nom.
                 + _chaine('%s-%04x' % (self.identite, random.getrandbits(16))))
        self.prise.sendall(trame(CONNECT, corps))
        entete = self._recevoir(4)
        if entete[0] >> 4 != CONNACK:
            raise RuntimeError('réponse inattendue à la connexion')
        code = entete[3]
        if code:
            raise RuntimeError(REFUS.get(code, 'connexion refusée (%d)' % code))

    def _abonner(self):
        corps = struct.pack('>H', 1)
        for sujet in self.sujets:
            corps += _chaine(sujet) + bytes([0])        # qualité 0 : au fil de l'eau
        self.prise.sendall(trame(SUBSCRIBE, corps, drapeaux=0x02))
        entete = self._recevoir(4 + len(self.sujets))
        if entete[0] >> 4 != SUBACK:
            raise RuntimeError('réponse inattendue à l\'abonnement')
        if all(code == 0x80 for code in entete[4:]):
            raise RuntimeError('abonnement refusé')

    def _lire(self):
        """Lit les messages jusqu'à ce que le lien tombe, ou qu'on s'arrête."""
        tampon = b''
        dernier_ping = time.time()
        while not self.fin.is_set():
            if time.time() - dernier_ping > BATTEMENT:
                self.prise.sendall(trame(PINGREQ, b''))
                dernier_ping = time.time()
            try:
                bloc = self.prise.recv(65536)
            except socket.timeout:
                raise RuntimeError('bus muet')
            if not bloc:
                raise RuntimeError('bus fermé')
            tampon += bloc
            tampon = self._depiler(tampon)

    def _depiler(self, tampon):
        """Sort du tampon toutes les trames complètes."""
        while len(tampon) >= 2:
            taille, lus = _longueur(tampon[1:5])
            if taille is None or len(tampon) < 1 + lus + taille:
                break
            entete = tampon[0]
            corps = tampon[1 + lus:1 + lus + taille]
            tampon = tampon[1 + lus + taille:]
            if entete >> 4 == PUBLISH:
                self._publication(entete, corps)
        return tampon

    def _publication(self, entete, corps):
        longueur_sujet = struct.unpack('>H', corps[:2])[0]
        sujet = corps[2:2 + longueur_sujet].decode('utf-8', 'replace')
        reste = corps[2 + longueur_sujet:]
        qualite = (entete >> 1) & 0x03
        if qualite:
            # Un message à accuser : son numéro précède la charge.
            numero = reste[:2]
            reste = reste[2:]
            if qualite == 1:
                self.prise.sendall(trame(PUBACK, numero))
        charge = reste.decode('utf-8', 'replace')
        try:
            self.sur_message(sujet, charge)
        except Exception as exc:
            log.warning('%s : message du bus — %s', self.etiquette, exc)

    # -- petites choses ----------------------------------------------------

    def _recevoir(self, taille):
        morceaux = b''
        while len(morceaux) < taille:
            bloc = self.prise.recv(taille - len(morceaux))
            if not bloc:
                raise RuntimeError('bus fermé pendant la poignée de main')
            morceaux += bloc
        return morceaux

    def _changer_etat(self, connecte):
        if connecte == self.connecte:
            return
        self.connecte = connecte
        if self.sur_etat is not None:
            try:
                self.sur_etat(connecte)
            except Exception as exc:
                log.warning('%s : bus — %s', self.etiquette, exc)
