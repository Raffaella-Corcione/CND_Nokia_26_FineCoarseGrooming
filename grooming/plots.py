"""Figura: capacita' a 1% di blocco e cause dei blocchi."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from .stats import ci95  # noqa: E402

RESOURCE_COLORS = ["#7a5195", "#2a9d8f", "#e9c46a", "#8d99ae", "#a0522d", "#6a994e"]   # diversi da coarse/fine


def plot_results(res, mixes, path):
    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    xs = np.arange(len(mixes))
    for i, (mode, col) in enumerate((("coarse", "#2a78d6"), ("fine", "#eb6834"))):
        m = [np.mean(res[(p, mode)]["caps"][0.01]) for p, _ in mixes]
        e = [ci95(res[(p, mode)]["caps"][0.01]) for p, _ in mixes]
        ax[0].bar(xs + (i - 0.5) * 0.38, m, 0.38, yerr=e, capsize=3, label=mode, color=col)
    ax[0].set_xticks(xs, [f"{p}/{q}" for p, q in mixes])
    ax[0].set(xlabel="mix servizi 10G/100G [%]", ylabel="capacita' a 1% di blocco [Tb/s]",
              title="Capacita' di rete")
    ax[0].legend()
    allr = sorted({k for v in res.values() for k in v["reasons"]})
    bottoms = np.zeros(len(res))
    for i, rs in enumerate(allr):                                  # palette diversa da coarse/fine a sinistra
        vals = [100 * v["reasons"].get(rs, 0) / (sum(v["reasons"].values()) or 1) for v in res.values()]
        ax[1].bar(range(len(res)), vals, bottom=bottoms, label=rs, color=RESOURCE_COLORS[i % len(RESOURCE_COLORS)])
        bottoms += vals
    ax[1].set_xticks(range(len(res)), [f"{p}/{100 - p}\n{m}" for (p, m) in res], fontsize=8)
    ax[1].set(ylabel="% dei blocchi", title="Risorsa che causa il blocco")
    ax[1].legend(fontsize=7, loc="upper left", bbox_to_anchor=(1.01, 1.0))
    fig.tight_layout()
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
