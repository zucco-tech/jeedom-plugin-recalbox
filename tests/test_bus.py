"""Éprouve le client MQTT qui écoute le bus d'une console.

    python3 tests/test_bus.py

Le test fait le broker lui-même : il accepte une connexion, vérifie la
poignée de main, publie, puis raccroche pour voir si le client revient.
Rien à installer.
"""
import os
import socket
import struct
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                '..', 'resources', 'recalboxd'))
import bus as B

rates = 0


def verifie(condition, texte):
    global rates
    print(('  ok   ' if condition else '  RATÉ ') + texte)
    if not condition:
        rates += 1


class Broker(threading.Thread):
    """Un broker de pacotille : juste assez pour répondre au client.

    `raccrocher` fait tomber la première connexion sans rien publier, pour
    éprouver la reconnexion.
    """

    def __init__(self, publications=(), raccrocher=0):
        threading.Thread.__init__(self, daemon=True)
        self.publications = list(publications)
        self.raccrocher = raccrocher
        self.prise = socket.socket()
        self.prise.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.prise.bind(('127.0.0.1', 0))
        self.prise.listen(4)
        self.port = self.prise.getsockname()[1]
        self.abonnements = []
        self.connexions = 0
        self.pings = 0
        self.fin = threading.Event()

    def run(self):
        while not self.fin.is_set():
            try:
                client, _ = self.prise.accept()
            except OSError:
                return
            self.connexions += 1
            try:
                self._servir(client)
            except Exception:
                pass
            finally:
                client.close()

    def _trame(self, client):
        entete = client.recv(1)
        if not entete:
            return None, b''
        octets = b''
        while True:
            octet = client.recv(1)
            if not octet:
                return None, b''
            octets += octet
            if not octet[0] & 0x80:
                break
        taille, _ = B._longueur(octets)
        corps = b''
        while len(corps) < taille:
            corps += client.recv(taille - len(corps))
        return entete[0], corps

    def _servir(self, client):
        entete, corps = self._trame(client)
        assert entete >> 4 == B.CONNECT, 'le client doit se présenter'
        client.sendall(B.trame(B.CONNACK, b'\x00\x00'))

        entete, corps = self._trame(client)
        assert entete >> 4 == B.SUBSCRIBE, 'puis s\'abonner'
        # Les sujets demandés, après le numéro de paquet.
        position = 2
        sujets = []
        while position < len(corps):
            taille = struct.unpack('>H', corps[position:position + 2])[0]
            sujets.append(corps[position + 2:position + 2 + taille].decode())
            position += 2 + taille + 1
        self.abonnements = sujets
        client.sendall(B.trame(B.SUBACK, corps[:2] + bytes([0] * len(sujets))))

        if self.connexions <= self.raccrocher:
            return

        for sujet, charge, qualite in self.publications:
            corps = B._chaine(sujet)
            if qualite:
                corps += struct.pack('>H', 7)
            corps += charge.encode('utf-8')
            client.sendall(B.trame(B.PUBLISH, corps, drapeaux=qualite << 1))
        # On reste en ligne le temps que le client lise.
        client.settimeout(2)
        try:
            while True:
                entete, _ = self._trame(client)
                if entete is None:
                    return
                if entete >> 4 == B.PINGREQ:
                    self.pings += 1
                    client.sendall(B.trame(B.PINGRESP, b''))
        except Exception:
            return

    def arreter(self):
        self.fin.set()
        self.prise.close()


def ecouter(broker, duree=3, etats=None):
    recus = []
    client = B.Bus('127.0.0.1', ('Recalbox/EmulationStation/Event',
                                 'Recalbox/WebAPI/SystemInfo'),
                   lambda s, c: recus.append((s, c)),
                   (etats.append if etats is not None else None),
                   port=broker.port, etiquette='essai')
    client.start()
    fin = time.time() + duree
    while time.time() < fin and len(recus) < len(broker.publications):
        time.sleep(0.05)
    client.arreter()
    client.join(3)
    return recus, client


print('-- une session ordinaire --')
broker = Broker([('Recalbox/EmulationStation/Event', 'rungame', 0),
                 ('Recalbox/WebAPI/SystemInfo', '{"temperature":{}}', 0)])
broker.start()
etats = []
recus, client = ecouter(broker, etats=etats)
verifie(recus == [('Recalbox/EmulationStation/Event', 'rungame'),
                  ('Recalbox/WebAPI/SystemInfo', '{"temperature":{}}')],
        'les deux messages arrivent, sujet et charge intacts')
verifie(broker.abonnements == ['Recalbox/EmulationStation/Event',
                               'Recalbox/WebAPI/SystemInfo'],
        'les sujets demandés sont bien ceux annoncés')
verifie(etats and etats[0] is True and etats[-1] is False,
        'le lien s’annonce quand il s’établit, et quand il se rompt')
verifie(not client.is_alive(), 'le fil s’arrête quand on le lui demande')
broker.arreter()

print('-- un message à accuser --')
broker = Broker([('Recalbox/EmulationStation/Event', 'endgame', 1)])
broker.start()
recus, _ = ecouter(broker)
verifie(recus == [('Recalbox/EmulationStation/Event', 'endgame')],
        'une publication de qualité 1 est lue sans son numéro')
broker.arreter()

print('-- un bus qui raccroche --')
broker = Broker([('Recalbox/EmulationStation/Event', 'rungame', 0)], raccrocher=1)
broker.start()
recus, _ = ecouter(broker, duree=8)
verifie(recus == [('Recalbox/EmulationStation/Event', 'rungame')],
        'le client revient de lui-même et ne perd pas la suite')
verifie(broker.connexions >= 2, 'il s’est bien reconnecté')
broker.arreter()

print('-- des longueurs et des trames --')
verifie(B._encoder_longueur(0) == b'\x00' and B._encoder_longueur(127) == b'\x7f',
        'une longueur courte tient sur un octet')
verifie(B._encoder_longueur(128) == b'\x80\x01'
        and B._encoder_longueur(16383) == b'\xff\x7f',
        'au-delà, elle se continue sur l’octet suivant')
verifie(B._longueur(b'\x80\x01') == (128, 2) and B._longueur(b'\x05') == (5, 1),
        'et se relit à l’identique')
verifie(B._longueur(b'\x80') == (None, 1), 'une longueur incomplète ne trompe pas')
verifie(B.trame(B.PINGREQ, b'') == b'\xc0\x00', 'un battement de cœur tient en deux octets')

print()
print('Échecs : %d' % rates)
sys.exit(1 if rates else 0)
