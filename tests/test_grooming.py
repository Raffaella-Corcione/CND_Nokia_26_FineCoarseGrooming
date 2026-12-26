"""Invarianti del simulatore di grooming (progetto 2.1)."""
import os
import random

import numpy as np
import pytest
from pynet2plan import network

from grooming import topology
from grooming.config import OTN1, OTN2
from grooming.sim import Sim

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPAIN7 = os.path.join(ROOT, "data", "topologies", "spain7_links.csv")


def _graph(name, edges):
    """Rete sintetica non orientata: edges = [(a, b, km), ...]."""
    G = network.new_network(name)
    for a, b, _ in edges:
        for n in (a, b):
            if n not in G:
                network.add_node(G, n)
    for a, b, km in edges:
        network.add_link(G, a, b, length=km, bidirectional=True)
    return G


def _ring(n, km):
    return _graph(f"ring{n}", [(f"R{i}", f"R{(i + 1) % n}", km) for i in range(n)])


def _mesh():
    edges = [(f"M{r}{c}", f"M{r}{c + 1}", 400) for r in range(3) for c in range(2)]
    edges += [(f"M{r}{c}", f"M{r + 1}{c}", 350) for r in range(2) for c in range(3)]
    return _graph("mesh3x3", edges)


# spain7 (CSV incluso), un anello con cammini oltre 3000 km (servono formati larghi) e una maglia
TOPOLOGIES = {"spain7": lambda: topology.load(SPAIN7), "ring_long": lambda: _ring(8, 900), "mesh3x3": _mesh}


@pytest.mark.parametrize("topo", TOPOLOGIES)
@pytest.mark.parametrize("mode", ["fine", "coarse"])
@pytest.mark.parametrize("p10", [0.9, 0.5, 0.1])
def test_invariants(topo, mode, p10):
    G = TOPOLOGIES[topo]()
    sim = Sim(G, mode)
    rng = random.Random(1)
    for _ in range(600):
        s, d = rng.sample(sim.names, 2)
        sim.admit(s, d, 10 if rng.random() < p10 else 100)
        # nessun valore oltre i limiti, nessun log pendente
        assert not sim.tx.log
        for n in sim.nodes.values():
            for sw in n.sw1:
                assert sw.ports <= OTN1["ports"] and sw.cap <= OTN1["cap"] and sw.odus <= OTN1["odus"]
            assert n.o2.ports <= OTN2["ports"] and n.o2.cap <= OTN2["cap"] and n.o2.odus <= OTN2["odus"]
    # spettro: i canali occupano esattamente gli slot marcati, senza sovrapposizioni
    expect = {k: np.zeros(sim.nslots, int) for k in sim.spec}
    for lp in sim.lps:
        assert lp.used <= lp.rate <= 500
        assert sim.spacing(lp.rate, lp.length) is not None                      # formato esistente con reach sufficiente
        assert lp.w >= sim.width(lp.rate, lp.length)
        for a, b in zip(lp.path, lp.path[1:]):
            expect[frozenset((a, b))][lp.start:lp.start + lp.w] += 1
    for k, arr in expect.items():
        assert arr.max() <= 1
        assert (arr > 0).tolist() == sim.spec[k].tolist()
    # OTN2: 500G per transponder (2 per lightpath) + 100G per scheda di interconnessione
    n_cards = sum(len(n.cards) for n in sim.nodes.values())
    assert sum(n.o2.cap for n in sim.nodes.values()) == 2 * 500 * len(sim.lps) + 100 * n_cards
    assert sum(n.o2.ports for n in sim.nodes.values()) == 2 * len(sim.lps) + n_cards


def test_csv_roundtrip(tmp_path):
    from grooming import report
    G = topology.load(SPAIN7)
    report.write_topology(G, str(tmp_path))
    H = topology.load(str(tmp_path / "topology_links.csv"), str(tmp_path / "topology_nodes.csv"))
    assert sorted(H.nodes) == sorted(G.nodes) and H.number_of_edges() == G.number_of_edges()
    for u, v, d in G.edges(data=True):
        assert H.edges[u, v]["length"] == pytest.approx(d["length"], abs=0.01)


def test_disconnected_and_down_link():
    from grooming.experiment import run
    G = topology.load(SPAIN7)
    network.set_link_up(G, "Malaga", "Murcia", False)
    network.set_link_up(G, "Murcia", "Malaga", False)
    network.set_link_up(G, "Murcia", "Valencia", False)
    network.set_link_up(G, "Valencia", "Murcia", False)           # Murcia resta isolata
    for mode in ("fine", "coarse"):
        cap, reasons, _ = run(G, mode, 0.5, 0, 2000)
        assert cap[0.05] > 0 and not reasons.get("no path")          # servizi generati solo tra nodi collegati


def test_campaign_reuses_candidate_paths(monkeypatch):
    from grooming.experiment import campaign

    G = _graph("two_nodes", [("A", "B", 100)])
    original = Sim._k_paths
    calls = 0

    def count_calls(self, *args):
        nonlocal calls
        calls += 1
        return original(self, *args)

    monkeypatch.setattr(Sim, "_k_paths", count_calls)
    campaign(G, [(50, 50)], ("fine", "coarse"), seeds=3, max_services=20,
             traffic_seeds=0, log=lambda _: None)

    assert calls == 2


def _chain(lengths):
    G = network.new_network("chain")
    names = [f"N{i}" for i in range(len(lengths) + 1)]
    for n in names:
        network.add_node(G, n)
    for a, b, ln in zip(names, names[1:], lengths):
        network.add_link(G, a, b, length=ln, bidirectional=True)
    return G, names


@pytest.mark.parametrize("lengths", [[3500], [1750, 1750]], ids=["un_link_3500km", "due_link_1750km"])
@pytest.mark.parametrize("mode", ["fine", "coarse"])
def test_long_path_opens_wide_lightpath(lengths, mode):
    """Rete vuota, cammino 3500 km: il 100G (3000 km) non basta, il 300G a 100 GHz (4700 km) si'."""
    G, names = _chain(lengths)
    sim = Sim(G, mode)
    assert sim.admit(names[0], names[-1], 10) is None
    [lp] = sim.lps
    assert (lp.rate, lp.w) == (300, 2)
    assert sim.nodes[names[0]].o2.cap >= 500 and sim.nodes[names[-1]].o2.cap >= 500   # 500G per transponder
    assert (names[0], names[-1]) in sim.servable_pairs()
    if mode == "fine":
        assert lp.used == 10                                      # restano 290G per altro traffico
    assert sim.admit(names[0], names[-1], 100) is None           # il traffico successivo usa lo stesso lightpath
    assert len(sim.lps) == 1


def test_path_beyond_every_format_is_blocked():
    G, names = _chain([4000, 1000])                                # 5000 km > 4700 km (reach massimo)
    sim = Sim(G, "fine")
    assert sim.admit(names[0], names[-1], 10) == "WDM reach"
    assert (names[0], names[-1]) not in sim.servable_pairs()


def test_unreachable_pairs_excluded_by_default():
    from grooming.experiment import run
    G, names = _chain([4000, 1000])                               # coppia N0-N2: 5000 km, oltre ogni formato
    cap, reasons, _ = run(G, "fine", 0.5, 0, 400)
    assert not reasons.get("WDM reach")                           # di default la coppia non genera traffico
    cap_all, reasons_all, _ = run(G, "fine", 0.5, 0, 400, all_pairs=True)
    assert reasons_all.get("WDM reach")                           # con all_pairs conta come bloccata


def test_coarse_container_shared_by_destination():
    """Servizi 10G A->B e B->A: la scheda di ciascun nodo ha gia' la destinazione giusta, quindi un solo container."""
    G, names = _chain([300])
    a, b = names
    sim = Sim(G, "coarse")
    for s, d in [(a, b), (b, a), (a, b)]:
        assert sim.admit(s, d, 10) is None
    assert [len(sim.nodes[n].cards) for n in names] == [1, 1]
    assert [sim.nodes[n].o2.odus for n in names] == [1, 1]
    assert sim.lps[0].used == 100
    sim = Sim(G, "coarse")
    for _ in range(11):                                              # l'11-esimo 10G non entra nel container pieno
        sim.admit(a, b, 10)
    assert len(sim.nodes[a].cards) == 2


@pytest.mark.parametrize("mode", ["fine", "coarse"])
def test_transit_through_intermediate_nodes(mode):
    """Catena A-X-Y-B con i lightpath A-X, X-Y, Y-B gia' aperti: un servizio A->B passa per i nodi intermedi
    senza aprire un lightpath nuovo e costa 1 ODU OTN2 in ognuno dei 4 nodi (aggiunta, 2 transiti, drop)."""
    G, names = _chain([200, 200, 200])
    sim = Sim(G, mode)
    for a, b in zip(names, names[1:]):
        sim.new_lp([a, b], 200)
    sim.tx.commit()
    assert sim.admit(names[0], names[-1], 100) is None
    assert len(sim.lps) == 3
    assert [sim.nodes[n].o2.odus for n in names] == [1, 1, 1, 1]


def test_paper_example_fig2():
    """Esempio della Fig. 2 e Tabelle 1-2 del PDF: nodo X con OT verso A, B, C; 2x10G + 1x100G aggiunti in X,
    3x10G + 1x100G in transito da A. ODU: OTN1 = 3; OTN2 = 7 (fine) / 4 (coarse); 3 OT = 1500G riservati."""
    G = _graph("fig2", [("X", "A", 100), ("X", "B", 100), ("X", "C", 100)])
    expected = {"fine": (7, [130, 50, 200]), "coarse": (4, [200, 200, 200])}   # carico su X-A, X-B, X-C
    for mode, (odus, load) in expected.items():
        sim = Sim(G, mode)
        for n in "ABC":                                  # i tre lightpath dell'esempio, tutti a 200G
            sim.new_lp(["X", n], 100)
            sim.upgrade(sim.lps[-1])
        sim.tx.commit()
        for s, d, r in [("X", "B", 10), ("X", "B", 10), ("X", "C", 100),
                        ("A", "B", 10), ("A", "B", 10), ("A", "B", 10), ("A", "C", 100)]:
            assert sim.admit(s, d, r) is None
        x = sim.nodes["X"]
        assert sum(sw.odus for sw in x.sw1) == 3
        assert x.o2.odus == odus
        assert x.o2.cap == 3 * 500 + 2 * 100 and len(x.cards) == 2     # 3 OT + 2 schede di interconnessione
        assert [lp.used for lp in sim.lps] == load

