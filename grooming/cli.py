"""Riga di comando del simulatore:  python -m grooming [opzioni]"""
import argparse
import os

from . import config, plots, report, topology
from .experiment import campaign

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser(prog="python -m grooming", description="Fine (10G) vs coarse (100G) grooming in OTN cascaded switches")
    ap.add_argument("--topology", default=os.path.join(ROOT, "data", "topologies", "spain7_links.csv"),
                    help="file .csv dei link (node_a,node_b,length_km) oppure .json di PyNet2Plan")
    ap.add_argument("--nodes-csv", default=None, help="CSV dei nodi (node,lat,lon); se manca si cerca <nome>_nodes.csv accanto ai link")
    ap.add_argument("--mixes", default="90/10,70/30,50/50,30/70,10/90", help="% servizi 10G / % servizi 100G, separati da virgola")
    ap.add_argument("--seeds", type=int, default=200)
    ap.add_argument("--max-services", type=int, default=5000)
    ap.add_argument("--all-pairs", action="store_true",
                    help="genera traffico anche tra coppie non collegate o oltre il reach (contano come bloccate)")
    ap.add_argument("--traffic-seeds", type=int, default=3, help="quanti seed salvare in traffic.csv")
    ap.add_argument("--out", default=None, help="cartella dei risultati (default: results/<nome topologia>)")
    args = ap.parse_args()

    G = topology.load(args.topology, args.nodes_csv)
    if args.out is None:
        name = os.path.basename(args.topology).rsplit(".", 1)[0].removesuffix("_links")
        args.out = os.path.join(ROOT, "results", name)
    os.makedirs(args.out, exist_ok=True)
    mixes = [tuple(int(x) for x in m.split("/")) for m in args.mixes.split(",")]
    print(f"Topologia {G.graph.get('name', os.path.basename(args.topology))}: {G.number_of_nodes()} nodi, "
          f"{G.number_of_edges() // 2} link; griglia fissa {config.SLOT_GHZ:g} GHz ({int(config.CBAND_GHZ / config.SLOT_GHZ)} slot)")

    rows, res, traffic = campaign(G, mixes, ("coarse", "fine"), args.seeds,
                                  args.max_services, args.traffic_seeds, args.all_pairs)
    report.write_csv(rows, os.path.join(args.out, "runs.csv"))
    report.write_topology(G, args.out)
    report.write_traffic(traffic, args.out)
    report.print_bottlenecks(res)
    plots.plot_results(res, mixes, os.path.join(args.out, "grooming_fine_vs_coarse.png"))
    print(f"\nRisultati in {os.path.relpath(args.out)}/ (runs.csv, topology_*.csv, traffic.csv, grooming_fine_vs_coarse.png)")

