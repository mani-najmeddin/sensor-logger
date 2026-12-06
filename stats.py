import numpy as np


def summarize(result, config):
    clean = result["clean"]
    smoothed = result["smoothed"]
    status = result["status"]
    valid = ~np.isnan(clean)

    names, counts = np.unique(status, return_counts=True)
    quality = {str(n): int(c) for n, c in zip(names, counts)}

    time_above = 0
    above = smoothed >= config.alarm_high
    if len(result["time_s"]) > 1:
        dt = float(result["time_s"][1] - result["time_s"][0])
        time_above = float(np.sum(above & ~np.isnan(smoothed)) * dt)

    return {
        "samples": int(len(clean)),
        "valid_samples": int(np.sum(valid)),
        "valid_percent": round(100.0 * float(np.sum(valid)) / len(clean), 2),
        "mean_c": round(float(np.nanmean(clean)), 2),
        "std_c": round(float(np.nanstd(clean)), 2),
        "min_c": round(float(np.nanmin(clean)), 2),
        "max_c": round(float(np.nanmax(clean)), 2),
        "seconds_above_alarm_level": round(time_above, 1),
        "alarm_count": len(result["alarms"]),
        "quality": quality,
    }
