import warnings

import numpy as np


def stuck_mask(values, min_run):
    values = np.asarray(values, dtype=float)
    mask = np.zeros(len(values), dtype=bool)
    i = 0
    while i < len(values):
        if np.isnan(values[i]):
            i += 1
            continue
        j = i + 1
        while j < len(values) and values[j] == values[i]:
            j += 1
        if j - i >= min_run:
            mask[i:j] = True
        i = j
    return mask


def hampel_mask(values, window=15, n_sigmas=4.0, min_scale=0.4):
    values = np.asarray(values, dtype=float)
    half = window // 2
    padded = np.pad(values, half, mode="constant", constant_values=np.nan)
    windows = np.lib.stride_tricks.sliding_window_view(padded, window)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)
        median = np.nanmedian(windows, axis=1)
        deviation = np.nanmedian(np.abs(windows - median[:, None]), axis=1)
    scale = np.maximum(1.4826 * deviation, min_scale)
    with np.errstate(invalid="ignore"):
        return np.abs(values - median) > n_sigmas * scale


def fill_gaps(values, max_gap):
    values = np.asarray(values, dtype=float)
    result = values.copy()
    missing = np.isnan(values)
    n = len(values)
    i = 0
    while i < n:
        if not missing[i]:
            i += 1
            continue
        j = i
        while j < n and missing[j]:
            j += 1
        length = j - i
        if i > 0 and j < n and length <= max_gap:
            result[i:j] = np.interp(
                np.arange(i, j), [i - 1, j], [values[i - 1], values[j]]
            )
        i = j
    return result


def moving_average(values, window):
    values = np.asarray(values, dtype=float)
    valid = ~np.isnan(values)
    filled = np.where(valid, values, 0.0)
    sums = np.cumsum(filled)
    counts = np.cumsum(valid.astype(float))
    sums = np.concatenate(([0.0], sums))
    counts = np.concatenate(([0.0], counts))
    n = len(values)
    start = np.maximum(np.arange(1, n + 1) - window, 0)
    end = np.arange(1, n + 1)
    window_sums = sums[end] - sums[start]
    window_counts = counts[end] - counts[start]
    with np.errstate(invalid="ignore", divide="ignore"):
        result = window_sums / window_counts
    result[window_counts == 0] = np.nan
    result[~valid] = np.nan
    return result
