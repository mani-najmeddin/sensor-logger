import math
import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sensor_logger import Config, process, simulate
from sensor_logger.alarms import detect_alarms
from sensor_logger.cleaning import fill_gaps, hampel_mask, moving_average, stuck_mask
from sensor_logger.cli import evaluation, main
from sensor_logger.io import read_raw, write_table
from sensor_logger.stats import summarize


class SimulatorTests(unittest.TestCase):
    def test_same_seed_gives_same_data(self):
        a = simulate(600, seed=1)["measured"]
        b = simulate(600, seed=1)["measured"]
        np.testing.assert_array_equal(a, b)

    def test_different_seed_gives_different_data(self):
        a = simulate(600, seed=1)["measured"]
        b = simulate(600, seed=2)["measured"]
        self.assertFalse(np.array_equal(np.nan_to_num(a), np.nan_to_num(b)))

    def test_length_and_defects(self):
        data = simulate(7200, seed=42)
        self.assertEqual(len(data["measured"]), 7200)
        self.assertTrue(np.isnan(data["measured"]).any())
        self.assertTrue(data["spike_mask"].any())
        self.assertTrue(data["stuck_mask"].any())


class CleaningTests(unittest.TestCase):
    def test_hampel_flags_spike_only(self):
        rng = np.random.default_rng(0)
        values = 50.0 + rng.normal(0, 0.3, 200)
        values[100] += 20.0
        mask = hampel_mask(values)
        self.assertTrue(mask[100])
        self.assertEqual(int(mask.sum()), 1)

    def test_hampel_ignores_nan(self):
        values = np.full(50, 20.0)
        values[10:15] = np.nan
        self.assertFalse(hampel_mask(values).any())

    def test_hampel_does_not_flag_a_slow_ramp(self):
        values = np.linspace(20.0, 80.0, 600)
        self.assertFalse(hampel_mask(values).any())

    def test_stuck_run_detected(self):
        values = np.arange(200, dtype=float)
        values[50:120] = 7.0
        mask = stuck_mask(values, 60)
        self.assertEqual(int(mask.sum()), 70)
        self.assertTrue(mask[50] and mask[119])

    def test_short_equal_run_is_not_stuck(self):
        values = np.arange(200, dtype=float)
        values[50:100] = 7.0
        self.assertFalse(stuck_mask(values, 60).any())

    def test_stuck_run_is_broken_by_nan(self):
        values = np.full(100, 5.0)
        values[50] = np.nan
        self.assertFalse(stuck_mask(values, 60).any())

    def test_short_gap_is_interpolated_linearly(self):
        values = np.array([0.0, 1.0, np.nan, np.nan, 4.0, 5.0])
        np.testing.assert_allclose(fill_gaps(values, 5), [0, 1, 2, 3, 4, 5])

    def test_long_gap_stays_empty(self):
        values = np.array([0.0, np.nan, np.nan, np.nan, 4.0])
        result = fill_gaps(values, 2)
        self.assertTrue(np.isnan(result[1:4]).all())

    def test_gap_at_the_edges_stays_empty(self):
        values = np.array([np.nan, np.nan, 3.0, 4.0, np.nan])
        result = fill_gaps(values, 5)
        self.assertTrue(np.isnan(result[0]) and np.isnan(result[1]) and np.isnan(result[4]))

    def test_moving_average_is_trailing(self):
        result = moving_average(np.array([1.0, 2.0, 3.0, 4.0, 5.0]), 3)
        np.testing.assert_allclose(result, [1.0, 1.5, 2.0, 3.0, 4.0])

    def test_moving_average_skips_nan(self):
        result = moving_average(np.array([2.0, np.nan, 4.0]), 3)
        self.assertAlmostEqual(result[0], 2.0)
        self.assertTrue(math.isnan(result[1]))
        self.assertAlmostEqual(result[2], 3.0)


class AlarmTests(unittest.TestCase):
    def run_alarm(self, values, **kwargs):
        t = np.arange(len(values), dtype=float)
        args = dict(high=80.0, clear=77.0, min_duration_s=5.0)
        args.update(kwargs)
        return detect_alarms(t, np.array(values, dtype=float), **args)

    def test_no_alarm_below_level(self):
        self.assertEqual(self.run_alarm([70.0] * 30), [])

    def test_short_excursion_is_ignored(self):
        values = [70.0] * 10 + [85.0] * 3 + [70.0] * 10
        self.assertEqual(self.run_alarm(values), [])

    def test_alarm_after_minimum_duration(self):
        values = [70.0] * 10 + [85.0] * 10 + [70.0] * 10
        events = self.run_alarm(values)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["start_s"], 10.0)
        self.assertEqual(events[0]["end_s"], 20.0)
        self.assertEqual(events[0]["peak_c"], 85.0)
        self.assertFalse(events[0]["ongoing"])

    def test_hysteresis_keeps_alarm_between_levels(self):
        values = [70.0] * 5 + [85.0] * 10 + [78.0] * 10 + [70.0] * 5
        events = self.run_alarm(values)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["end_s"], 25.0)

    def test_nan_keeps_alarm_state(self):
        values = [70.0] * 5 + [85.0] * 10 + [float("nan")] * 10 + [85.0] * 5 + [70.0] * 5
        events = self.run_alarm(values)
        self.assertEqual(len(events), 1)

    def test_ongoing_alarm_at_end_of_data(self):
        events = self.run_alarm([70.0] * 5 + [85.0] * 20)
        self.assertEqual(len(events), 1)
        self.assertTrue(events[0]["ongoing"])

    def test_two_separate_alarms(self):
        values = ([70.0] * 5 + [85.0] * 10 + [70.0] * 5) * 2
        self.assertEqual(len(self.run_alarm(values)), 2)

    def test_dip_below_level_restarts_confirmation(self):
        values = [70.0] * 5 + [85.0] * 4 + [79.0] + [85.0] * 4 + [70.0] * 5
        self.assertEqual(self.run_alarm(values), [])


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.data = simulate(7200, seed=42)
        self.result = process(self.data["time_s"], self.data["measured"], Config())

    def test_all_injected_spikes_are_found(self):
        report = evaluation(self.data, self.result)
        self.assertEqual(report["spikes_missed"], 0)
        self.assertEqual(report["false_outlier_flags"], 0)

    def test_stuck_segment_is_found(self):
        report = evaluation(self.data, self.result)
        self.assertEqual(report["stuck_samples_found"], report["stuck_samples_injected"])
        self.assertLessEqual(report["stuck_false_flags"], 2)

    def test_stuck_values_are_not_used(self):
        mask = self.data["stuck_mask"]
        self.assertTrue(np.isnan(self.result["clean"][mask]).all())

    def test_short_gaps_are_filled(self):
        missing = self.data["missing_mask"]
        self.assertFalse(np.isnan(self.result["clean"][missing]).any())

    def test_clean_signal_is_close_to_truth(self):
        error = np.abs(self.result["clean"] - self.data["true"])
        self.assertLess(float(np.nanmean(error)), 0.5)
        self.assertLess(float(np.nanmax(error)), 3.0)

    def test_exactly_one_overheating_alarm(self):
        alarms = self.result["alarms"]
        self.assertEqual(len(alarms), 1)
        self.assertGreater(alarms[0]["start_s"], 4600)
        self.assertLess(alarms[0]["start_s"], 4800)
        self.assertGreater(alarms[0]["end_s"], 5400)
        self.assertLess(alarms[0]["end_s"], 5600)
        self.assertGreater(alarms[0]["peak_c"], 84.0)

    def test_summary(self):
        summary = summarize(self.result, Config())
        self.assertEqual(summary["samples"], 7200)
        self.assertEqual(summary["alarm_count"], 1)
        self.assertEqual(sum(summary["quality"].values()), 7200)
        self.assertLess(summary["valid_percent"], 100.0)


class IoAndCliTests(unittest.TestCase):
    def test_csv_roundtrip_with_missing_values(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "raw.csv")
            t = np.array([0.0, 1.0, 2.0])
            v = np.array([20.5, np.nan, 21.0])
            write_table(path, ["time_s", "temperature_c"], [t, v])
            t2, v2 = read_raw(path)
            np.testing.assert_array_equal(t, t2)
            self.assertEqual(v2[0], 20.5)
            self.assertTrue(math.isnan(v2[1]))
            self.assertEqual(v2[2], 21.0)

    def test_demo_command_creates_all_files(self):
        with tempfile.TemporaryDirectory() as d:
            main(["demo", "--outdir", d, "--duration", "7200", "--seed", "3"])
            names = set(os.listdir(d))
            for expected in ("raw.csv", "clean.csv", "alarms.csv", "summary.json",
                             "evaluation.json", "dashboard.png"):
                self.assertIn(expected, names)

    def test_separate_commands_work_together(self):
        with tempfile.TemporaryDirectory() as d:
            raw = os.path.join(d, "raw.csv")
            clean = os.path.join(d, "clean.csv")
            alarms = os.path.join(d, "alarms.csv")
            summary = os.path.join(d, "summary.json")
            picture = os.path.join(d, "dashboard.png")
            main(["simulate", "--out", raw])
            main(["process", raw, "--out", clean, "--alarms", alarms, "--summary", summary])
            main(["report", clean, alarms, "--out", picture])
            self.assertTrue(os.path.getsize(picture) > 0)


if __name__ == "__main__":
    unittest.main()
