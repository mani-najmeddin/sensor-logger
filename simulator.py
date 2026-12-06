import numpy as np


def load_profile(t):
    return np.select(
        [t < 1200, t < 3000, t < 4200, t < 5400],
        [0.3, 0.8, 0.5, 1.0],
        default=0.3,
    )


def simulate(duration_s=7200, seed=42):
    rng = np.random.default_rng(seed)
    n = int(duration_s)
    t = np.arange(n, dtype=float)

    target = 35.0 + 50.0 * load_profile(t)
    alpha = np.exp(-1.0 / 300.0)
    true = np.empty(n)
    true[0] = 40.0
    for k in range(1, n):
        true[k] = alpha * true[k - 1] + (1.0 - alpha) * target[k]

    measured = true + rng.normal(0.0, 0.4, n)

    spike_positions = rng.choice(np.arange(30, n - 30), size=12, replace=False)
    signs = rng.choice([-1.0, 1.0], size=12)
    sizes = rng.uniform(12.0, 30.0, size=12)
    measured[spike_positions] += signs * sizes
    spike_mask = np.zeros(n, dtype=bool)
    spike_mask[spike_positions] = True

    stuck_mask = np.zeros(n, dtype=bool)
    stuck_start, stuck_end = 6000, 6090
    if stuck_end < n:
        measured[stuck_start:stuck_end] = measured[stuck_start - 1]
        stuck_mask[stuck_start:stuck_end] = True

    missing_mask = np.zeros(n, dtype=bool)
    for start, length in ((800, 8), (2500, 15), (3900, 25)):
        if start + length < n:
            missing_mask[start:start + length] = True
    single_positions = rng.choice(np.arange(30, n - 30), size=10, replace=False)
    missing_mask[single_positions] = True
    measured[missing_mask] = np.nan

    measured = np.round(measured, 1)
    spike_mask &= ~missing_mask & ~stuck_mask

    return {
        "time_s": t,
        "measured": measured,
        "true": true,
        "spike_mask": spike_mask,
        "stuck_mask": stuck_mask,
        "missing_mask": missing_mask,
    }
