from dataclasses import dataclass

import numpy as np

from .alarms import detect_alarms
from .cleaning import fill_gaps, hampel_mask, moving_average, stuck_mask

STATUS_OK = 0
STATUS_MISSING = 1
STATUS_OUTLIER = 2
STATUS_STUCK = 3

STATUS_NAMES = {
    (STATUS_OK, False): "ok",
    (STATUS_MISSING, True): "missing_filled",
    (STATUS_MISSING, False): "missing",
    (STATUS_OUTLIER, True): "outlier_filled",
    (STATUS_OUTLIER, False): "outlier",
    (STATUS_STUCK, True): "stuck_filled",
    (STATUS_STUCK, False): "stuck",
}


@dataclass
class Config:
    hampel_window: int = 15
    hampel_sigmas: float = 4.0
    hampel_min_scale: float = 0.4
    stuck_min_run: int = 60
    max_gap: int = 30
    smooth_window: int = 15
    alarm_high: float = 80.0
    alarm_clear: float = 77.0
    alarm_min_duration_s: float = 20.0


def process(time_s, raw, config=None):
    config = config or Config()
    time_s = np.asarray(time_s, dtype=float)
    raw = np.asarray(raw, dtype=float)

    origin = np.full(len(raw), STATUS_OK, dtype=np.int8)
    origin[np.isnan(raw)] = STATUS_MISSING

    stuck = stuck_mask(raw, config.stuck_min_run)
    origin[stuck] = STATUS_STUCK

    candidate = raw.copy()
    candidate[stuck] = np.nan

    outliers = hampel_mask(
        candidate, config.hampel_window, config.hampel_sigmas, config.hampel_min_scale
    )
    origin[outliers & (origin == STATUS_OK)] = STATUS_OUTLIER
    candidate[outliers] = np.nan

    cleaned = fill_gaps(candidate, config.max_gap)
    filled = np.isnan(candidate) & ~np.isnan(cleaned)

    smoothed = moving_average(cleaned, config.smooth_window)

    status = np.array(
        [STATUS_NAMES[(int(o), bool(f))] for o, f in zip(origin, filled)]
    )

    alarms = detect_alarms(
        time_s,
        smoothed,
        config.alarm_high,
        config.alarm_clear,
        config.alarm_min_duration_s,
    )

    return {
        "time_s": time_s,
        "raw": raw,
        "clean": cleaned,
        "smoothed": smoothed,
        "status": status,
        "origin": origin,
        "filled": filled,
        "alarms": alarms,
    }
