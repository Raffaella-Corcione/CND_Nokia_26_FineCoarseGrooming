"""Statistica sui seed."""
import math

import numpy as np


def ci95(v):
    """Intervallo di confidenza al 95% (normale: usare molte seed)."""
    v = np.asarray(v, float)
    if len(v) < 2:
        return 0.0
    return float(1.96 * v.std(ddof=1) / math.sqrt(len(v)))
