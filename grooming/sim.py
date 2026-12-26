"""Stato della rete e ammissione di un servizio (fine / coarse)."""
import networkx as nx
import numpy as np

from pynet2plan import network

from .config import CBAND_GHZ, K_PATHS, OTN1, OTN2, SLOT_GHZ
from .model import Node
from .otn import OtnMixin
from .routing import RoutingMixin
from .tx import Blocked, Tx
from .wdm import WdmMixin


class Sim(WdmMixin, OtnMixin, RoutingMixin):
    """mode = "fine": ogni servizio e' un ODU per l'OTN2.  mode = "coarse": l'OTN2 commuta container da 100G."""

    def __init__(self, G, mode, k_paths=K_PATHS, candidate_paths=None):
        self.mode = mode
        self.nslots = int(CBAND_GHZ / SLOT_GHZ)
        self.U = network.working_graph(G).to_undirected()   # solo nodi e link 'up'
        self.names = sorted(self.U.nodes)
        self.tx = Tx()
        self.nodes = {n: Node() for n in self.names}
        self.spec = {frozenset(e): np.zeros(self.nslots, bool) for e in self.U.edges}   # slot occupati per link
        self.lps = []                                        # lightpath aperti
        self.conts = {}                                      # (coarse) (nodo, destinazione) -> container 10G aperti
        self.kpaths = candidate_paths if candidate_paths is not None else {
            (s, d): self._k_paths(s, d, k_paths)
            for s in self.names for d in self.names if s != d
        }

    def _k_paths(self, s, d, k):
        """k cammini piu' corti (per lunghezza); lista vuota se s e d non sono collegati."""
        if not nx.has_path(self.U, s, d):
            return []
        gen = nx.shortest_simple_paths(self.U, s, d, weight="length")
        return [(p, self.plen(p)) for _, p in zip(range(k), gen)]

    def servable_pairs(self):
        """Coppie con almeno un cammino candidato coperto da un qualche formato (nessun rigeneratore)."""
        return [pair for pair, paths in self.kpaths.items()
                if any(self.next_rate(length) is not None for _, length in paths)]

    # ---- ammissione: tutto o niente (se un vincolo e' violato si annulla ogni modifica)
    def admit(self, s, d, r):
        """Prova ad ammettere un servizio da r Gb/s (10 o 100). Ritorna None se ok, altrimenti la risorsa che blocca."""
        try:
            (self._admit_fine if self.mode == "fine" else self._admit_coarse)(s, d, r)
            self.tx.commit()
            return None
        except Blocked as b:
            self.tx.rollback()
            return b.reason

    def _admit_fine(self, s, d, r):
        self.attach(s, r)
        self.attach(d, r)
        self.route(s, d, r)

    def _admit_coarse(self, s, d, r):
        if r == 10 and self._join_container(s, d, r):
            return
        cs, cd = self.attach(s, r, True), self.attach(d, r, True)    # container nuovo: schede di interconnessione nuove
        self.route(s, d, 100)
        if r == 10:
            # La scheda in s ha destinazione d e quella in d ha destinazione s: il container (bidirezionale)
            # e' raggiungibile da entrambe, quindi un servizio d->s puo' entrarci come uno s->d.
            container = {s: cs, d: cd}
            self.conts.setdefault((s, d), []).append(container)
            self.conts.setdefault((d, s), []).append(container)

    def _join_container(self, s, d, r):
        """Mette un servizio 10G in una scheda di s che ha gia' destinazione d (stessa destinazione, come da PDF).
        False se nessuna ha posto."""
        for c in self.conts.get((s, d), []):
            if c[s].free >= r:
                mark = self.tx.mark()
                try:
                    self.join(s, c[s], r)
                    self.join(d, c[d], r)
                    return True
                except Blocked:                              # OTN1 di quel container pieno: si prova un altro
                    self.tx.rollback(mark)
        return False

    def utilization(self):
        """Carico massimo (tra i nodi/link) di ogni risorsa, in frazione del limite."""
        u = {}
        o1 = [sw for n in self.nodes.values() for sw in n.sw1]
        o2 = [n.o2 for n in self.nodes.values()]
        for tag, objs, lim in (("OTN1", o1, OTN1), ("OTN2", o2, OTN2)):
            for k in ("odus", "cap", "ports"):
                u[f"{tag} {k}"] = max(getattr(o, k) for o in objs) / lim[k]
        u["WDM spectrum"] = max(a.mean() for a in self.spec.values())
        u["n_lightpaths"] = len(self.lps)
        u["lp_fill"] = sum(lp.used for lp in self.lps) / max(1, sum(lp.rate for lp in self.lps))
        return u

