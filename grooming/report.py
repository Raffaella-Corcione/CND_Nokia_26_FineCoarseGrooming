"""Output: CSV e tabella delle risorse limitanti."""
import csv

import numpy as np


def write_csv(rows, path, keys=None):
    keys = keys or sorted({k for r in rows for k in r})
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, keys, restval=0)
        w.writeheader()
        w.writerows(rows)


def print_bottlenecks(res):
    print("\nRisorsa piu' carica al punto di blocco 1% (max tra i nodi, media sui seed) e cause dei blocchi")
    for (p10, mode), v in res.items():
        snaps = [s for s in v["snaps"] if s]
        if not snaps:
            continue
        util = {k: np.mean([s[k] for s in snaps]) for k in snaps[0] if k.startswith(("OTN", "WDM"))}
        top = sorted(util.items(), key=lambda kv: -kv[1])[:3]
        tot = sum(v["reasons"].values()) or 1
        why = ", ".join(f"{k} {100 * n / tot:.0f}%" for k, n in v["reasons"].most_common(3))
        lp = np.mean([s["n_lightpaths"] for s in snaps])
        fill = np.mean([s["lp_fill"] for s in snaps])
        print(f"  {p10}/{100 - p10} {mode:6s} " + "; ".join(f"{k} {100 * x:.0f}%" for k, x in top)
              + f" | lightpath {lp:.0f}, riempimento {100 * fill:.0f}% | blocchi: {why}")


def write_topology(G, out_dir):
    """topology_nodes.csv (nome, lat, lon) e topology_links.csv (link non orientati, lunghezza in km)."""
    write_csv([dict(node=n, lat=d.get("lat", ""), lon=d.get("lon", "")) for n, d in G.nodes(data=True)],
              f"{out_dir}/topology_nodes.csv", ["node", "lat", "lon"])
    links = [dict(node_a=u, node_b=v, length_km=round(d["length"], 2))
             for u, v, d in G.edges(data=True) if u < v]
    write_csv(links, f"{out_dir}/topology_links.csv", ["node_a", "node_b", "length_km"])


def write_traffic(traffic, out_dir):
    """traffic.csv: sequenza dei servizi generati (coppia, rate) e esito (ok o risorsa che ha bloccato)."""
    write_csv(traffic, f"{out_dir}/traffic.csv", ["mix", "mode", "seed", "n", "src", "dst", "rate_gbps", "result"])
