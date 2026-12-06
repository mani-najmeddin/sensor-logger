import csv
import json

import numpy as np


def _format(value):
    if isinstance(value, (float, np.floating)):
        if np.isnan(value):
            return ""
        return f"{value:.3f}".rstrip("0").rstrip(".")
    return value


def write_table(path, header, columns):
    with open(path, "w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(header)
        for row in zip(*columns):
            writer.writerow([_format(v) for v in row])


def read_raw(path):
    time_s, values = [], []
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            time_s.append(float(row["time_s"]))
            cell = row["temperature_c"].strip()
            values.append(float(cell) if cell else float("nan"))
    return np.array(time_s), np.array(values)


def read_columns(path):
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    columns = {}
    for key in rows[0]:
        column = []
        for r in rows:
            cell = r[key]
            try:
                column.append(float(cell) if cell != "" else float("nan"))
            except ValueError:
                column.append(cell)
        columns[key] = column
    return columns


def write_json(path, data):
    with open(path, "w") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
