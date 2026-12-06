import numpy as np


def detect_alarms(time_s, values, high, clear, min_duration_s):
    time_s = np.asarray(time_s, dtype=float)
    values = np.asarray(values, dtype=float)

    events = []
    active = False
    candidate_start = None
    peak = None
    last_time = None

    for t, v in zip(time_s, values):
        if np.isnan(v):
            continue
        last_time = t
        if active:
            peak = max(peak, v)
            if v < clear:
                events.append(
                    {"start_s": start, "end_s": t, "duration_s": t - start,
                     "peak_c": peak, "ongoing": False}
                )
                active = False
                candidate_start = None
        else:
            if v >= high:
                if candidate_start is None:
                    candidate_start = t
                    candidate_peak = v
                else:
                    candidate_peak = max(candidate_peak, v)
                if t - candidate_start >= min_duration_s:
                    active = True
                    start = candidate_start
                    peak = candidate_peak
            else:
                candidate_start = None

    if active:
        events.append(
            {"start_s": start, "end_s": last_time, "duration_s": last_time - start,
             "peak_c": peak, "ongoing": True}
        )
    return events
