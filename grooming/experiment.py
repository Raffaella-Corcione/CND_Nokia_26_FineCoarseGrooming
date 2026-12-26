"""Traffico incrementale, run singolo e campagna su mix x modo x seed."""
import random
from collections import Counter

import numpy as np

from .config import BLOCK_THRESHOLDS
from .sim import Sim
from .stats import ci95


def run(G, mode, p10, seed, max_services=5000, events=None, all_pairs=False):
    """Aggiunge servizi 10G/100G uno alla volta fino a blocco > 5%.
    Ritorna (capacita' offerta alle soglie, cause blocchi, utilizzo a blocco<=1%).
    Se `events` e' una lista, vi accoda (n, src, dst, rate, esito) di ogni servizio."""
    return _run(G, mode, p10, seed, max_services, events, all_pairs)


def _run(G, mode, p10, seed, max_services, events, all_pairs, candidate_paths=None, pairs=None):
    rng = random.Random(seed)
    sim = Sim(G, mode, candidate_paths=candidate_paths)
    if len(sim.names) < 2:
        raise ValueError("La topologia deve avere almeno 2 nodi attivi")
    # di default solo coppie collegate e raggiungibili da almeno un formato; all_pairs=True le include tutte
    if pairs is None:
        pairs = [(a, b) for (a, b), p in sim.kpaths.items() if p] if all_pairs else sim.servable_pairs()
    if not pairs:
        raise ValueError("Nessuna coppia di nodi servibile (topologia non connessa o reach insufficiente)")
    cap = {x: 0.0 for x in BLOCK_THRESHOLDS}
    offered, nblock, reasons, snap = 0, 0, Counter(), {}
    for n in range(1, max_services + 1):
        s, d = rng.choice(pairs)
        r = 10 if rng.random() < p10 else 100
        offered += r
        why = sim.admit(s, d, r)
        if events is not None:
            events.append((n, s, d, r, why or "ok"))
        if why:
            nblock += 1
            reasons[why] += 1
        ratio = nblock / n
        for x in cap:
            if ratio <= x:
                cap[x] = offered
        if ratio <= 0.01:
            snap = sim.utilization()
        if ratio > 0.05 and n >= 20:
            break
    return cap, reasons, snap


def campaign(G, mixes, modes, seeds, max_services=5000, traffic_seeds=3, all_pairs=False, log=print):
    """Ritorna (righe per CSV, risultati aggregati, traffico dei primi `traffic_seeds` seed)."""
    probe = Sim(G, modes[0])
    n_all = len(probe.kpaths)
    all_servable_pairs = [(a, b) for (a, b), paths in probe.kpaths.items() if paths]
    servable_pairs = probe.servable_pairs()
    n_ok = n_all if all_pairs else len(servable_pairs)
    if n_ok < n_all:
        log(f"  Attenzione: {n_all - n_ok} coppie su {n_all} escluse dal traffico (non collegate o oltre il reach); "
            f"--all-pairs per includerle come servizi bloccati")
    pairs = all_servable_pairs if all_pairs else servable_pairs
    rows, res, traffic = [], {}, []
    for p10, p100 in mixes:
        for mode in modes:
            caps = {x: [] for x in BLOCK_THRESHOLDS}
            reasons, snaps = Counter(), []
            for seed in range(seeds):
                ev = [] if seed < traffic_seeds else None
                c, rs, sn = _run(G, mode, p10 / 100, seed, max_services, ev, all_pairs,
                                 candidate_paths=probe.kpaths, pairs=pairs)
                for e in ev or []:
                    traffic.append(dict(mix=f"{p10}/{p100}", mode=mode, seed=seed, n=e[0], src=e[1], dst=e[2],
                                        rate_gbps=e[3], result=e[4]))
                for x in caps:
                    caps[x].append(c[x] / 1000)       # Tb/s
                reasons.update(rs)
                snaps.append(sn)
                rows.append(dict(mix=f"{p10}/{p100}", mode=mode, seed=seed,
                                 **{f"cap_{int(x * 1000)}permille_Tbps": c[x] / 1000 for x in c},
                                 **{f"block_{k}": v for k, v in rs.items()}))
            res[(p10, mode)] = dict(caps=caps, reasons=reasons, snaps=snaps)
            m = {x: np.mean(v) for x, v in caps.items()}
            log(f"  mix {p10}/{p100}  {mode:6s} capacita' [Tb/s]  0.5%: {m[0.005]:.2f}  "
                f"1%: {m[0.01]:.2f} +-{ci95(caps[0.01]):.2f}  5%: {m[0.05]:.2f}")
    return rows, res, traffic

