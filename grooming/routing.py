"""Livello OTN2: instradamento logico sui lightpath esistenti, crescita della rete ottica."""
import heapq

from .config import MAX_RATE, OTN2
from .tx import Blocked


class RoutingMixin:
    def logical_route(self, s, d, need):
        """Percorso s->d sui lightpath gia' aperti con almeno `need` Gb/s liberi; i nodi intermedi fanno transito
        nell'OTN2 (1 ODU ciascuno). Minimizza il numero di lightpath, poi la lunghezza. Ritorna (nodi, lightpath) o None."""
        best = {}                                            # per ogni coppia ordinata: lightpath con meno spazio libero che basta
        for lp in self.lps:
            if lp.free >= need:
                for a, b in ((lp.a, lp.b), (lp.b, lp.a)):
                    if (a, b) not in best or lp.free < best[(a, b)].free:
                        best[(a, b)] = lp
        adj = {}
        for (a, b), lp in best.items():
            adj.setdefault(a, []).append((b, lp))
        heap, seen = [(0.0, s, (s,), ())], set()
        while heap:
            cost, x, nodes, lps = heapq.heappop(heap)
            if x == d:
                return list(nodes), list(lps)
            if x in seen:
                continue
            seen.add(x)
            if x != s and self.nodes[x].o2.odus >= OTN2["odus"]:
                continue                                     # nodo di transito con matrice ODU piena
            for y, lp in adj.get(x, []):
                if y not in seen:
                    heapq.heappush(heap, (cost + 1 + lp.length / 1e5, y, nodes + (y,), lps + (lp,)))
        return None

    def grow(self, s, d):
        """Nessun percorso logico: 1) alza un lightpath diretto s-d, 2) altrimenti ne apre uno nuovo."""
        for lp in self.lps:
            if {lp.a, lp.b} == {s, d} and lp.rate < MAX_RATE and self.upgrade(lp):
                return [s, d], [lp]
        candidates = self.kpaths[(s, d)]
        if not candidates:
            raise Blocked("no path")
        first = None                                         # si riporta il motivo del primo cammino provato
        for path, length in candidates:
            mark = self.tx.mark()
            try:
                return [s, d], [self.new_lp(path, length)]
            except Blocked as b:
                self.tx.rollback(mark)
                first = first or b
        raise first

    def route(self, s, d, need):
        """Assegna `need` Gb/s sui lightpath scelti e conta 1 ODU in ogni nodo OTN2 attraversato."""
        nodes, lps = self.logical_route(s, d, need) or self.grow(s, d)
        for lp in lps:
            self.tx.add(lp, "used", need)
        for x in nodes:
            self.tx.add(self.nodes[x].o2, "odus", 1, OTN2["odus"], "OTN2 ODUs")
