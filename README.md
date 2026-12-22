# Fine vs. coarse grooming in cascaded OTN switches
Compare the effects of fine (10G) and coarse (100G) grooming in cascaded OTN switches. Raffaella Corcione, Matteo Franken, Pierluigi Grossi, Silvio Riccobene. Communication Network Design, Politecnico di Milano, 2026/2027.

This repository contains a multilayer (OTN + WDM) simulator for project 2.1 of the *Adopt a Project 2026* brief
(Nokia). It adds 10G/100G services one at a time between random node pairs, in a chosen proportion, until the
blocking probability exceeds 5%, and reports the network capacity at 0.5%, 1% and 5% blocking for fine and coarse
grooming. It is built on the network graph of [PyNet2Plan](https://github.com/bonsai-lab-polimi/pynet2plan-lab)
(NetworkX); only `pynet2plan.network` is used.

## Results (Spain-7, 200 seeds)

Network capacity at 1% blocking, in Tb/s (mean and 95% confidence interval over the seeds):

| 10G / 100G mix | Coarse | Fine | Resource that blocks (fine) |
|---|---|---|---|
| 90 / 10 | 5.15 ± 0.08 | 3.96 ± 0.07 | OTN2 ODUs (100%) |
| 70 / 30 | 6.57 ± 0.11 | 8.19 ± 0.12 | OTN2 ODUs (81%), switching capacity (19%) |
| 50 / 50 | 8.12 ± 0.11 | 9.71 ± 0.14 | OTN2 switching capacity (98%) |
| 30 / 70 | 9.09 ± 0.12 | 9.95 ± 0.13 | OTN2 switching capacity |
| 10 / 90 | 9.63 ± 0.16 | 10.06 ± 0.15 | OTN2 switching capacity |

![capacity and blocking cause](results/spain7/grooming_fine_vs_coarse.png)

* Coarse grooming is always limited by the **OTN2 switching capacity**: every 100G container fills a lightpath
  whether or not it is full of 10G services.
* Fine grooming fills the lightpaths better, but each service is an ODU for the OTN2, so with a lot of 10G traffic
  the **100 ODUs of the OTN2** run out first. Coarse wins only when almost all services are 10G.
* With 100G services only, the two modes behave identically (a 100G service is a container of its own).

**How much the results depend on the routing policy** is explained below ("Assumptions"): the 90/10 row in
particular is sensitive to it, so state the policy when you report these numbers.

## Install and run

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt                         # also installs PyNet2Plan from GitHub
python -m grooming                                      # Spain-7, 5 mixes, 200 seeds (about 30 s)
python -m grooming --mixes 90/10,50/50 --seeds 20       # quicker run
python -m grooming --topology my_links.csv              # another network (see below)
python -m pytest                                        # tests
```

What each test checks is explained in [`tests/README.md`](tests/README.md).

| option | meaning |
|---|---|
| `--topology` | `.csv` with the links (`node_a,node_b,length_km`) or a PyNet2Plan `.json` (default: Spain-7) |
| `--nodes-csv` | `node,lat,lon`; if missing, `<name>_nodes.csv` next to `<name>_links.csv` is used when present |
| `--mixes` | % of 10G / % of 100G services, e.g. `90/10,70/30,50/50` |
| `--seeds` | independent runs per mix and mode (default 200) |
| `--all-pairs` | also generate traffic between pairs with no path or beyond optical reach (counted as blocked); by default those pairs are excluded and the program says how many |
| `--traffic-seeds` | how many seeds are saved in `traffic.csv` (default 3) |
| `--out` | output folder (default `results/<topology name>/`) |

Output files: `runs.csv` (capacity at each threshold, per seed and blocking causes), `traffic.csv` (the generated
services with the outcome of each in fine and coarse), `topology_nodes.csv` / `topology_links.csv` (the network that
was simulated) and `grooming_fine_vs_coarse.png`.

## What the simulator models

Per node: one OTN2 switch and up to 10 OTN1 switches (a new one is installed only when the existing ones cannot
take a service). Limits are those of the project brief: OTN1 1.2 Tb/s, OTN2 12 Tb/s, 100 ODUs and 70 ports each;
I/O cards of 100 Gb/s (10 x 10G or 1 x 100G); interconnect cards of 100 Gb/s between OTN1 and OTN2; every optical
transponder reserves 500 Gb/s of OTN2 capacity and one port. WDM: C-band, 96 slots of 50 GHz (a 100 GHz channel uses
2 adjacent slots), lightpaths of 100-500 Gb/s with the modulation formats of the brief (rate, spacing, reach).

The two modes differ in one place only (`grooming/sim.py`, `_admit_fine` / `_admit_coarse`):

* **fine**: each service is an ODU for the OTN2 and uses only its own rate on the lightpath;
* **coarse**: the OTN2 switches 100G containers (1 ODU each). A 10G service joins an open container whose card
  has the same destination, otherwise a new container opens and takes 100G on the lightpath.

## Assumptions (not fixed by the brief) and known limits

* **Bidirectional services and lightpaths** (brief, section 3.1): one capacity counter per lightpath, one
  transponder per end node, same path and spectrum in both directions. An ODU is counted once per service in every
  node it crosses (as in Table 2 of the brief: 7 ODUs fine / 4 coarse in the example of Fig. 2, reproduced by the
  simulator).
* **Coarse containers** are looked up per (node, destination), as the brief says; the container between A and B is
  registered under both its cards, so a B-to-A service can use a card of B that already has destination A.
* **Routing policy** (the brief does not give one): a service first uses a path over already open lightpaths with
  enough free capacity, crossing intermediate nodes through their OTN2 (1 ODU each, no limit on the number of
  lightpaths); otherwise it raises the rate of an existing direct lightpath (next rate whose format reaches the
  path) or opens a new direct lightpath on one of the 3 shortest physical paths (first-fit spectrum).
  Lightpaths for transit are never opened on purpose. **This preference for reuse costs the fine mode many transit
  ODUs; with direct lightpaths only, fine beats coarse at the 90/10 mix too (about 6.1 vs 5.1 Tb/s).**
* **Optical reach** is checked on the whole path of the lightpath (no regeneration): a new lightpath starts at the
  lowest rate that has a format covering the path, so a 3500 km path opens a 300G/100 GHz lightpath.
* Link attributes other than `length` (number of fibers, capacity) are ignored: one fiber with 96 slots per link.
* Services are never released (incremental traffic). Parameters live in `grooming/config.py`.

## Layout

```
grooming/        the simulator (python -m grooming)
  config.py      parameters of the brief      model.py     state objects (switches, cards, lightpaths)
  tx.py          blocking + rollback          wdm.py       formats, spectrum, lightpaths
  otn.py         OTN1, I/O and interconnect   routing.py   logical routes on OTN2, growth
  sim.py         admission, fine/coarse       experiment.py  incremental traffic, runs over seeds
  topology.py    CSV/JSON loading             stats.py, report.py, plots.py, cli.py
data/topologies/ Spain-7 as CSV (exported from the PyNet2Plan data of the CND lab)
results/spain7/  results of the run above
tests/           invariants and targeted cases, explained in tests/README.md
documentation/   project documents
```

Code comments and console messages are in Italian.
