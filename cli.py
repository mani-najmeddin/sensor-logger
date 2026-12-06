import argparse
import os

import numpy as np

from .io import read_columns, read_raw, write_json, write_table
from .pipeline import Config, process
from .report import dashboard
from .simulator import simulate
from .stats import summarize


def cmd_simulate(args):
    data = simulate(args.duration, args.seed)
    write_table(args.out, ["time_s", "temperature_c"],
                [data["time_s"], data["measured"]])
    print(f"wrote {args.out}")


def save_processed(result, config, clean_path, alarms_path, summary_path):
    write_table(
        clean_path,
        ["time_s", "raw_c", "clean_c", "smoothed_c", "status"],
        [result["time_s"], result["raw"], result["clean"], result["smoothed"],
         result["status"]],
    )
    alarms = result["alarms"]
    write_table(
        alarms_path,
        ["start_s", "end_s", "duration_s", "peak_c", "ongoing"],
        [[a["start_s"] for a in alarms], [a["end_s"] for a in alarms],
         [a["duration_s"] for a in alarms], [a["peak_c"] for a in alarms],
         [int(a["ongoing"]) for a in alarms]],
    )
    write_json(summary_path, summarize(result, config))


def cmd_process(args):
    config = Config(alarm_high=args.alarm_high, alarm_clear=args.alarm_clear)
    time_s, raw = read_raw(args.input)
    result = process(time_s, raw, config)
    save_processed(result, config, args.out, args.alarms, args.summary)
    print(f"wrote {args.out}, {args.alarms}, {args.summary}")


def cmd_report(args):
    config = Config(alarm_high=args.alarm_high, alarm_clear=args.alarm_clear)
    columns = read_columns(args.clean)
    alarm_columns = read_columns(args.alarms) if os.path.getsize(args.alarms) > 0 else {}
    alarms = []
    if alarm_columns and alarm_columns.get("start_s"):
        for i in range(len(alarm_columns["start_s"])):
            alarms.append({
                "start_s": alarm_columns["start_s"][i],
                "end_s": alarm_columns["end_s"][i],
            })
    result = {
        "time_s": np.array(columns["time_s"]),
        "raw": np.array(columns["raw_c"]),
        "clean": np.array(columns["clean_c"]),
        "smoothed": np.array(columns["smoothed_c"]),
        "status": np.array(columns["status"]),
    }
    dashboard(result, alarms, config, args.out)
    print(f"wrote {args.out}")


def evaluation(data, result):
    origin_outlier = np.isin(result["status"], ["outlier_filled", "outlier"])
    truth = data["spike_mask"]
    true_positive = int(np.sum(origin_outlier & truth))
    false_positive = int(np.sum(origin_outlier & ~truth))
    false_negative = int(np.sum(~origin_outlier & truth))

    stuck_found = np.isin(result["status"], ["stuck_filled", "stuck"])
    stuck_truth = data["stuck_mask"]

    return {
        "injected_spikes": int(np.sum(truth)),
        "spikes_found": true_positive,
        "spikes_missed": false_negative,
        "false_outlier_flags": false_positive,
        "stuck_samples_injected": int(np.sum(stuck_truth)),
        "stuck_samples_found": int(np.sum(stuck_found & stuck_truth)),
        "stuck_false_flags": int(np.sum(stuck_found & ~stuck_truth)),
        "injected_missing_samples": int(np.sum(data["missing_mask"])),
        "mean_abs_error_vs_true_c": round(
            float(np.nanmean(np.abs(result["clean"] - data["true"]))), 3
        ),
    }


def cmd_demo(args):
    os.makedirs(args.outdir, exist_ok=True)
    path = lambda name: os.path.join(args.outdir, name)

    config = Config()
    data = simulate(args.duration, args.seed)
    write_table(path("raw.csv"), ["time_s", "temperature_c"],
                [data["time_s"], data["measured"]])

    time_s, raw = read_raw(path("raw.csv"))
    result = process(time_s, raw, config)
    save_processed(result, config, path("clean.csv"), path("alarms.csv"),
                   path("summary.json"))
    write_json(path("evaluation.json"), evaluation(data, result))
    dashboard(result, result["alarms"], config, path("dashboard.png"))
    print(f"results written to {args.outdir}")


def build_parser():
    parser = argparse.ArgumentParser(prog="sensor_logger")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("simulate")
    p.add_argument("--out", default="results/raw.csv")
    p.add_argument("--duration", type=int, default=7200)
    p.add_argument("--seed", type=int, default=42)
    p.set_defaults(func=cmd_simulate)

    p = sub.add_parser("process")
    p.add_argument("input")
    p.add_argument("--out", default="results/clean.csv")
    p.add_argument("--alarms", default="results/alarms.csv")
    p.add_argument("--summary", default="results/summary.json")
    p.add_argument("--alarm-high", type=float, default=80.0)
    p.add_argument("--alarm-clear", type=float, default=77.0)
    p.set_defaults(func=cmd_process)

    p = sub.add_parser("report")
    p.add_argument("clean")
    p.add_argument("alarms")
    p.add_argument("--out", default="results/dashboard.png")
    p.add_argument("--alarm-high", type=float, default=80.0)
    p.add_argument("--alarm-clear", type=float, default=77.0)
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("demo")
    p.add_argument("--outdir", default="results")
    p.add_argument("--duration", type=int, default=7200)
    p.add_argument("--seed", type=int, default=42)
    p.set_defaults(func=cmd_demo)

    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    args.func(args)
