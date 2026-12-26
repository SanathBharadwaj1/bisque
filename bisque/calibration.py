"""Lagged multiplicative correction for an existing half-second mean path."""
import numpy as np
from scipy.signal import lfilter

from .cross_hawkes import DT


def adapt(counts, means, half_life=300., prior=100.):
    """One session, time by stream. Update only after observing the current bin.

    The prior is measured in pseudo-fills on EACH side of the ratio. The
    denominator uses the original mean path, never the corrected forecast.
    """
    y, mu = np.asarray(counts, float), np.asarray(means, float)
    if (y.shape != mu.shape or y.ndim != 2 or not y.size
            or not np.isfinite(y).all() or not np.isfinite(mu).all()
            or (y < 0).any() or (y != np.floor(y)).any() or (mu <= 0).any()):
        raise ValueError("expected aligned counts and strictly positive base means")
    if not (0 < half_life < np.inf and 0 < prior < np.inf):
        raise ValueError("positive finite half-life and prior required")
    decay = 2. ** (-DT / half_life)

    def lagged(values):
        return lfilter([0., 1.], [1., -decay], values, axis=0)

    return mu * ((prior + lagged(y)) / (prior + lagged(mu)))
