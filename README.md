# Sensor data logger and alarm monitor

Command line tool that processes a temperature log from a motor: it removes bad measurements, fills short gaps, smooths the signal, detects overheating alarms, and writes a quality report and a dashboard picture.

Real sensor data is never clean. This project deals with the three most common problems of logged sensor data and checks its own result against a simulation where the truth is known.

Only numpy and matplotlib are used.

## The data

The simulator produces two hours of data at one sample per second for a motor that heats up and cools down with its load. The temperature follows a first order response with a time constant of 300 s. Four defects are added to the measurement:

| Defect | What is added |
| --- | --- |
| Noise | Gaussian noise, standard deviation 0.4 degC, rounded to 0.1 degC |
| Spikes | 12 single wrong values, 12 to 30 degC above or below the true value |
| Missing values | Three gaps (8, 15 and 25 samples) and ten single samples |
| Stuck sensor | 90 samples with the same value, from second 6000 |

The load is raised to full power between minute 70 and minute 90, so the motor should be reported as too hot once.

## Processing steps

1. **Stuck detection.** A run of 60 or more identical consecutive values is marked invalid. With a noisy sensor this cannot happen by chance.
2. **Outlier detection.** A Hampel filter compares each value to the median of a 15 sample window. A value is an outlier if it is more than 4 robust standard deviations away (scale from the median absolute deviation, at least 0.4 degC). The median is not influenced by the spikes themselves, and a slow ramp is not flagged.
3. **Gap filling.** Gaps of up to 30 samples are filled by linear interpolation. Longer gaps stay empty, because made-up data over a long time would hide a real problem.
4. **Smoothing.** A trailing average over 15 samples. It only uses past values, so it can be used in real time.
5. **Alarm detection.** The alarm starts when the smoothed value is at or above 80 degC for at least 20 seconds and ends when it falls below 77 degC. The gap between the two levels prevents an alarm that switches on and off around one value. Samples without a value neither start nor end an alarm.

Every sample gets a status in `clean.csv`: `ok`, `missing_filled`, `missing`, `outlier_filled`, `outlier`, `stuck_filled` or `stuck`.

## Result

![Dashboard](results/dashboard.png)

Summary (`results/summary.json`):

| Quantity | Value |
| --- | --- |
| Samples | 7200 |
| Valid samples after cleaning | 7109 (98.74 %) |
| Mean, standard deviation | 63.45 degC, 12.12 degC |
| Minimum, maximum | 39.4 degC, 85.5 degC |
| Time above 80 degC (smoothed) | 756 s |
| Alarms | 1, from 4694 s to 5481 s, peak 84.7 degC |

Check against the known truth (`results/evaluation.json`):

| Check | Result |
| --- | --- |
| Spikes still visible in the data | 11 (the twelfth fell on a missing sample) |
| Spikes found | 11 of 11 |
| Normal samples wrongly flagged as outliers | 0 |
| Stuck samples found | 90 of 90 (1 extra sample, the last good value before the stuck segment, has the same value and is included in the run) |
| Mean absolute difference between cleaned data and true temperature | 0.32 degC |

## Usage

```
pip install -r requirements-sensor.txt

python3 -m sensor_logger demo
```

`demo` simulates the data, processes it and writes everything into `results/`. The single steps can also be run separately:

```
python3 -m sensor_logger simulate --out results/raw.csv --seed 42
python3 -m sensor_logger process results/raw.csv --alarm-high 80 --alarm-clear 77
python3 -m sensor_logger report results/clean.csv results/alarms.csv --out results/dashboard.png
```

`process` reads any CSV file with the columns `time_s` and `temperature_c`. Empty cells are treated as missing values.

## Project layout

```
sensor_logger/
    simulator.py             Test data with known defects
    cleaning.py              Stuck detection, Hampel filter, gap filling, moving average
    alarms.py                Alarm detection with hysteresis and minimum duration
    pipeline.py              Runs the steps, assigns a status to each sample
    stats.py                 Summary values
    io.py                    CSV and JSON files
    report.py                Dashboard picture
    cli.py                   Command line interface
tests/
    test_sensor_logger.py    32 tests
results/
docs/
    sensor-requirements.md   Requirements and the tests that check them
.github/workflows/
    ci.yml                   Runs the tests on every push
```

## Tests

```
python3 -m unittest discover -s tests
```

The tests cover each function on small hand-made arrays (spike, ramp, NaN handling, edge gaps, alarm hysteresis, ongoing alarm, two alarms, short excursions, a dip that restarts the confirmation time), and the whole pipeline on the simulated data (all spikes found, no false flags, stuck values not used, exactly one alarm at the expected time, cleaned signal close to the true temperature).

## Requirements and CI

`docs/sensor-requirements.md` links every requirement to the tests that check it. The workflow in `.github/workflows/ci.yml` runs the tests on every push.
