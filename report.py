import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

GREY = "#8a8f94"
BLUE = "#1f6f8b"
RED = "#c0392b"
GREEN = "#2e7d32"
AMBER = "#d68910"


def spans(mask, time_s):
    result = []
    start = None
    for i, flag in enumerate(mask):
        if flag and start is None:
            start = i
        if not flag and start is not None:
            result.append((time_s[start], time_s[i - 1] + 1))
            start = None
    if start is not None:
        result.append((time_s[start], time_s[-1] + 1))
    return result


def dashboard(result, alarms, config, path):
    t = result["time_s"] / 60.0
    raw = result["raw"]
    clean = result["clean"]
    smoothed = result["smoothed"]
    status = result["status"]

    fig = plt.figure(figsize=(12, 8))
    grid = fig.add_gridspec(2, 2, height_ratios=[2.2, 1.2])
    ax_main = fig.add_subplot(grid[0, :])
    ax_quality = fig.add_subplot(grid[1, 0])
    ax_hist = fig.add_subplot(grid[1, 1])

    for start, end in spans(status == "stuck", result["time_s"]):
        ax_main.axvspan(start / 60.0, end / 60.0, color=AMBER, alpha=0.25, lw=0)
    for alarm in alarms:
        ax_main.axvspan(alarm["start_s"] / 60.0, alarm["end_s"] / 60.0,
                        color=RED, alpha=0.12, lw=0)

    outlier_mask = np.isin(status, ["outlier_filled", "outlier"])
    ax_main.plot(t, clean, color=GREY, linewidth=0.8, label="cleaned")
    ax_main.plot(t, smoothed, color=BLUE, linewidth=1.8,
                 label=f"smoothed ({config.smooth_window} s average)")
    ax_main.scatter(t[outlier_mask], raw[outlier_mask], color=RED, s=18, zorder=5,
                    label="removed outliers")
    ax_main.axhline(config.alarm_high, color=RED, linestyle="--", linewidth=1,
                    label=f"alarm level {config.alarm_high:g} degC")
    ax_main.axhline(config.alarm_clear, color=GREEN, linestyle=":", linewidth=1,
                    label=f"clear level {config.alarm_clear:g} degC")
    ax_main.set_ylabel("temperature [degC]")
    ax_main.set_xlabel("time [min]")
    ax_main.set_title("Motor temperature log")
    ax_main.grid(alpha=0.3)
    ax_main.legend(fontsize=8, ncol=2, loc="lower right")
    ax_main.set_xlim(t[0], t[-1])
    ax_main.set_ylim(min(30.0, np.nanmin(clean) - 2), max(raw[outlier_mask].max() if outlier_mask.any() else 0, np.nanmax(clean)) + 8)

    names, counts = np.unique(status, return_counts=True)
    order = np.argsort(counts)
    colors = [GREEN if n == "ok" else AMBER if "stuck" in n else RED if "outlier" in n else GREY
              for n in names[order]]
    ax_quality.barh(names[order], counts[order], color=colors)
    ax_quality.set_xscale("log")
    ax_quality.set_xlabel("samples (log scale)")
    ax_quality.set_title("Data quality")
    for y, c in enumerate(counts[order]):
        ax_quality.text(c * 1.1, y, str(int(c)), va="center", fontsize=8)
    ax_quality.set_xlim(1, counts.max() * 6)

    ax_hist.hist(clean[~np.isnan(clean)], bins=40, color=BLUE, alpha=0.85)
    ax_hist.axvline(config.alarm_high, color=RED, linestyle="--", linewidth=1)
    ax_hist.set_xlabel("temperature [degC]")
    ax_hist.set_ylabel("samples")
    ax_hist.set_title("Distribution of cleaned values")
    ax_hist.grid(alpha=0.3)

    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)
