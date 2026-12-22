"""Livello OTN1: schede client, schede di interconnessione OTN1-OTN2, switch OTN1 aggiuntivi."""
from .config import K_OTN1, OTN1, OTN2
from .model import Card, Otn1
from .tx import Blocked


class OtnMixin:
    def _client(self, sw, r):
        """Porta client del servizio sullo switch `sw`: 10G in una scheda 10x10G (nuova se piena), 100G in una scheda 1x100G."""
        tx = self.tx
        if r == 10 and sw.free10 > 0:
            tx.add(sw, "free10", -1)
        else:
            tx.add(sw, "ports", 1, OTN1["ports"], "OTN1 ports")
            tx.add(sw, "cap", 100, OTN1["cap"], "OTN1 switching capacity")
            if r == 10:
                tx.add(sw, "free10", 9)
        tx.add(sw, "odus", 1, OTN1["odus"], "OTN1 ODUs")

    def _card(self, node, si, r, new_only):
        """Scheda di interconnessione OTN1 `si` -> OTN2. Riusa una scheda con spazio libero, salvo new_only."""
        n, tx = self.nodes[node], self.tx
        if not new_only:
            for c in n.cards:
                if c.sw == si and c.free >= r:
                    tx.add(c, "free", -r)
                    return c
        sw = n.sw1[si]
        tx.add(sw, "ports", 1, OTN1["ports"], "OTN1 ports")
        tx.add(sw, "cap", 100, OTN1["cap"], "OTN1 switching capacity")
        tx.add(n.o2, "ports", 1, OTN2["ports"], "OTN2 ports")
        tx.add(n.o2, "cap", 100, OTN2["cap"], "OTN2 switching capacity")
        c = Card(sw=si, free=100 - r)
        n.cards.append(c)
        tx.do(n.cards.pop)
        return c

    def attach(self, node, r, new_only=False):
        """Porta client + scheda di interconnessione sul primo OTN1 del nodo che le regge;
        se nessuno basta installa un nuovo OTN1 (massimo K_OTN1)."""
        n, tx = self.nodes[node], self.tx
        last = None
        for si in range(min(len(n.sw1) + 1, K_OTN1)):
            mark = tx.mark()
            try:
                if si == len(n.sw1):
                    n.sw1.append(Otn1())
                    tx.do(n.sw1.pop)
                self._client(n.sw1[si], r)
                return self._card(node, si, r, new_only)
            except Blocked as b:
                tx.rollback(mark)
                last = b
        raise last

    def join(self, node, card, r):
        """(coarse) un altro servizio 10G entra in un container gia' aperto: solo porta client, niente OTN2."""
        self._client(self.nodes[node].sw1[card.sw], r)
        self.tx.add(card, "free", -r)
