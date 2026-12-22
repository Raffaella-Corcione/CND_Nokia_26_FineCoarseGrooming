"""Livello WDM: formati di modulazione, spettro (griglia fissa da 50 GHz) e lightpath."""
import math

import numpy as np

from .config import FORMATS, MAX_RATE, OT_CAP, OTN2, SLOT_GHZ
from .model import Lightpath
from .tx import Blocked


class WdmMixin:
    def plen(self, path):
        return sum(self.U.edges[a, b]["length"] for a, b in zip(path, path[1:]))

    # ---- formati: il rate decide il formato, la lunghezza del cammino decide se e' raggiungibile
    @staticmethod
    def spacing(rate, length):
        """Spaziatura (GHz) del formato piu' stretto di quel rate con reach >= length; None se non esiste."""
        sp = [s for r, s, reach in FORMATS if r == rate and reach >= length]
        return min(sp) if sp else None

    @classmethod
    def width(cls, rate, length):
        """Slot occupati da un canale di quel rate su un cammino lungo `length`."""
        return math.ceil(cls.spacing(rate, length) / SLOT_GHZ)

    @classmethod
    def next_rate(cls, length, above=0):
        """Primo rate > `above` (passi di 100G, <= MAX_RATE) con un formato che copre `length`; None se non c'e'."""
        return next((r for r in range(above + 100, MAX_RATE + 1, 100) if cls.spacing(r, length)), None)

    # ---- spettro
    def occupancy(self, path):
        """Slot occupati su almeno un link del cammino (continuita' dello spettro)."""
        occ = np.zeros(self.nslots, bool)
        for a, b in zip(path, path[1:]):
            occ |= self.spec[frozenset((a, b))]
        return occ

    def mark_slots(self, path, start, width):
        for a, b in zip(path, path[1:]):
            slots = self.spec[frozenset((a, b))][start:start + width]      # vista sull'array
            slots[:] = True
            self.tx.do(lambda slots=slots: slots.__setitem__(slice(None), False))

    # ---- lightpath
    def new_lp(self, path, length):
        """Apre un lightpath al rate piu' basso che copre il cammino (first-fit sullo spettro)."""
        rate = self.next_rate(length)
        if rate is None:
            raise Blocked("WDM reach")                       # nessun formato copre il cammino
        a, b = path[0], path[-1]
        for n in (a, b):                                     # transponder: 1 porta + 500G sull'OTN2
            self.tx.add(self.nodes[n].o2, "ports", 1, OTN2["ports"], "OTN2 ports")
            self.tx.add(self.nodes[n].o2, "cap", OT_CAP, OTN2["cap"], "OTN2 switching capacity")
        w = self.width(rate, length)
        occ = self.occupancy(path)
        start = next((i for i in range(self.nslots - w + 1) if not occ[i:i + w].any()), None)
        if start is None:
            raise Blocked("WDM spectrum")
        self.mark_slots(path, start, w)
        lp = Lightpath(a=a, b=b, path=path, length=length, rate=rate, start=start, w=w)
        self.lps.append(lp)
        self.tx.do(self.lps.pop)
        return lp

    def upgrade(self, lp):
        """Alza il lightpath al primo rate superiore raggiungibile. Se il canale si allarga servono slot
        adiacenti liberi su tutti i link (prima a destra, poi a sinistra)."""
        new = self.next_rate(lp.length, lp.rate)
        if new is None:
            return False
        extra = max(0, self.width(new, lp.length) - lp.w)
        if extra:
            occ = self.occupancy(lp.path)
            end = lp.start + lp.w
            if end + extra <= self.nslots and not occ[end:end + extra].any():
                self.mark_slots(lp.path, end, extra)
            elif lp.start >= extra and not occ[lp.start - extra:lp.start].any():
                self.mark_slots(lp.path, lp.start - extra, extra)
                self.tx.add(lp, "start", -extra)
            else:
                return False
            self.tx.add(lp, "w", extra)
        self.tx.add(lp, "rate", new - lp.rate)
        return True
