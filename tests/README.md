# Tests

Run them from the root of the repository:

```bash
python -m pytest            # 30 cases, about 1 s
python -m pytest -v         # one line per case
```

All tests are in `test_grooming.py`. They check that the simulator never breaks a constraint of the project brief
and that a few known cases give the expected result. They do **not** check the capacity values of the results
table: those depend on the routing policy and on the random traffic, so there is no "right" number to compare with.

## Helper networks (not tests)

| helper | network |
|---|---|
| `_graph` | any network from a list of links `(a, b, km)` |
| `_ring` | ring of 8 nodes with 900 km links: some paths are longer than 3000 km, so wide formats are needed |
| `_mesh` | 3 x 3 grid |
| `_chain` | nodes in a line, with the given link lengths |

`TOPOLOGIES` groups the three networks used by the general test: Spain-7 (from the CSV), the ring and the grid.

## The tests

**1. `test_invariants` (18 cases: 3 networks x fine/coarse x 90%, 50%, 10% of 10G services).**
Adds 600 random services and checks:

* after every service: no OTN1 or OTN2 switch exceeds its ports, switching capacity or ODUs, and no change is
  left half done;
* spectrum: no slot is used by two lightpaths, and the slots marked as used are exactly those of the lightpaths;
* lightpaths: load <= rate <= 500G, a modulation format covers the path length, the channel has the right width;
* OTN2 accounting: used capacity is exactly 500G per transponder (2 per lightpath) plus 100G per interconnect card,
  and the same holds for ports.

Any counting error anywhere in the model makes this test fail.

**2. `test_csv_roundtrip`.** Saves Spain-7 as CSV and loads it again: nodes, links and lengths must be identical.

**3. `test_disconnected_and_down_link`.** Turns off both links of Murcia, which becomes isolated: the simulator must
not crash and must not generate services towards an unreachable node.

**4. `test_long_path_opens_wide_lightpath` (4 cases).** On an empty network, a 10G service on a 3500 km path (one
3500 km link, or two links of 1750 km) must open a 300G lightpath on 2 slots (100 GHz format, 4700 km reach),
not be blocked because the 100G format reaches only 3000 km. The next service must use the same lightpath, and in
fine mode the first service takes only 10G of it.

**5. `test_path_beyond_every_format_is_blocked`.** On a 5000 km path, beyond every format, the service is blocked
with reason `WDM reach`.

**6. `test_unreachable_pairs_excluded_by_default`.** On the same 5000 km network: by default that pair generates no
traffic; with `all_pairs=True` it does, and the services are blocked.

**7. `test_coarse_container_shared_by_destination`.** Three 10G services (A to B, B to A, A to B) must share one
container: one interconnect card and 1 OTN2 ODU per node, and the lightpath full at 100G. The 11th 10G service
does not fit in the full container and opens a new one.

**8. `test_transit_through_intermediate_nodes` (2 cases).** On a chain A-X-Y-B with the three lightpaths already
open, a service A to B must use them without opening a new one, and cost 1 OTN2 ODU in each of the 4 nodes (add,
two transits, drop).

**9. `test_paper_example_fig2`.** Rebuilds the example of Fig. 2 of the brief (node X with transponders towards A,
B, C; 2x10G + 1x100G added at X, 3x10G + 1x100G in transit from A) and checks Tables 1 and 2:

| | fine | coarse |
|---|---|---|
| OTN1 ODUs at X | 3 | 3 |
| OTN2 ODUs at X | 7 | 4 |
| OTN2 capacity reserved at X | 1500G (3 transponders) + 200G (2 cards) | same |
| load on lightpaths X-A / X-B / X-C | 130 / 50 / 200 Gb/s | 200 / 200 / 200 Gb/s |

## In short

Test 1 checks that the model always respects the constraints; tests 4 to 8 cover the specific cases discussed
during development (long paths, unreachable pairs, coarse containers, transit); test 9 checks that the counts
match the example in the brief.
