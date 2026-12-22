"""Oggetti di stato della rete. Tutti i contatori crescono solo tramite Tx.add (che sa annullarli)."""
from dataclasses import dataclass, field


@dataclass(eq=False)
class Otn1:
    """Uno switch OTN1 (aggrega i servizi client a 10G/100G)."""
    ports: int = 0       # porte usate (schede client + schede di interconnessione)
    cap: int = 0         # capacita' di commutazione usata [Gb/s]
    odus: int = 0        # ODU usate
    free10: int = 0      # porte 10G ancora libere nelle schede client 10x10G gia' installate


@dataclass(eq=False)
class Otn2:
    """Lo switch OTN2 di un nodo (commuta ODU/container tra i lightpath)."""
    ports: int = 0
    cap: int = 0
    odus: int = 0


@dataclass(eq=False)
class Card:
    """Scheda di interconnessione OTN1-OTN2: una porta da 100G su `sw` (indice dello switch OTN1)."""
    sw: int
    free: int            # Gb/s ancora liberi nella scheda


@dataclass(eq=False)
class Node:
    sw1: list = field(default_factory=lambda: [Otn1()])    # parte con un solo OTN1
    cards: list = field(default_factory=list)
    o2: Otn2 = field(default_factory=Otn2)


@dataclass(eq=False)
class Lightpath:
    """Canale ottico trasparente tra due nodi (nessun rigeneratore)."""
    a: str
    b: str
    path: list           # nodi attraversati otticamente
    length: float        # km: il reach si confronta con la lunghezza dell'intero cammino
    rate: int            # Gb/s (100..500)
    start: int           # primo slot occupato (uguale su tutti i link del cammino)
    w: int               # numero di slot occupati
    used: int = 0        # Gb/s gia' assegnati ai servizi

    @property
    def free(self):
        return self.rate - self.used
