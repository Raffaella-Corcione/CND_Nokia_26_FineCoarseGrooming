"""Caricamento della topologia: JSON di PyNet2Plan oppure coppia di CSV (nodi + link).

Formato CSV (lo stesso scritto da report.write_topology):
    <nome>_nodes.csv  node,lat,lon          (lat e lon opzionali; il file stesso e' opzionale)
    <nome>_links.csv  node_a,node_b,length_km   (length_km opzionale: se manca si calcola da lat/lon)
Il file dei nodi si trova da solo se sta accanto a quello dei link con `_nodes` al posto di `_links`.
I link sono non orientati: ogni riga crea le due direzioni.
"""
import csv
import os

from pynet2plan import network


def load_csv(links_csv, nodes_csv=None, name=None):
    default = os.path.basename(links_csv)[:-len(".csv")].removesuffix("_links")
    G = network.new_network(name or default)
    with open(links_csv, newline="") as f:
        links = list(csv.DictReader(f))
    if nodes_csv:
        with open(nodes_csv, newline="") as f:
            for r in csv.DictReader(f):
                lat, lon = (r.get("lat") or "").strip(), (r.get("lon") or "").strip()
                network.add_node(G, r["node"].strip(),
                                 lat=float(lat) if lat else None, lon=float(lon) if lon else None)
    for r in links:
        for n in (r["node_a"].strip(), r["node_b"].strip()):
            if n not in G:
                network.add_node(G, n)
        ln = (r.get("length_km") or "").strip()
        if not ln and None in (G.nodes[r["node_a"].strip()].get("lat"), G.nodes[r["node_b"].strip()].get("lat")):
            raise ValueError(f"Link {r['node_a']}-{r['node_b']}: manca length_km e i nodi non hanno lat/lon")
        network.add_link(G, r["node_a"].strip(), r["node_b"].strip(),
                         length=float(ln) if ln else None, bidirectional=True)
    return G


def load(path, nodes_csv=None):
    """`path` .json -> topologia PyNet2Plan; .csv -> file dei link (con `nodes_csv` opzionale)."""
    if path.lower().endswith(".csv"):
        if nodes_csv is None:
            guess = path[:-len("_links.csv")] + "_nodes.csv" if path.endswith("_links.csv") else None
            nodes_csv = guess if guess and os.path.exists(guess) else None
        return load_csv(path, nodes_csv)
    return network.load_topology(path)
