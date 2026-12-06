# Requirements: Sensor logger

Each requirement is linked to the tests that check it.

| ID | Topic | Requirement | Tests |
| --- | --- | --- | --- |
| R01 | Simulation | The simulated data is reproducible for a given seed and contains the defects. | `test_same_seed_gives_same_data`<br>`test_different_seed_gives_different_data`<br>`test_length_and_defects` |
| R02 | Outliers | Spikes are detected, normal noise and slow ramps are not flagged, and missing values are ignored. | `test_hampel_flags_spike_only`<br>`test_hampel_ignores_nan`<br>`test_hampel_does_not_flag_a_slow_ramp` |
| R03 | Stuck sensor | A run of 60 or more identical values is stuck, shorter runs are not, and a missing value breaks a run. | `test_stuck_run_detected`<br>`test_short_equal_run_is_not_stuck`<br>`test_stuck_run_is_broken_by_nan` |
| R04 | Gap filling | Short gaps are interpolated linearly. Long gaps and gaps at the edges stay empty. | `test_short_gap_is_interpolated_linearly`<br>`test_long_gap_stays_empty`<br>`test_gap_at_the_edges_stays_empty` |
| R05 | Smoothing | The moving average uses only past values and skips missing values. | `test_moving_average_is_trailing`<br>`test_moving_average_skips_nan` |
| R06 | Alarm rules | An alarm needs the minimum duration, uses hysteresis, keeps its state over missing values, can be ongoing at the end of the data, and a dip restarts the confirmation time. | `test_no_alarm_below_level`<br>`test_short_excursion_is_ignored`<br>`test_alarm_after_minimum_duration`<br>`test_hysteresis_keeps_alarm_between_levels`<br>`test_nan_keeps_alarm_state`<br>`test_ongoing_alarm_at_end_of_data`<br>`test_two_separate_alarms`<br>`test_dip_below_level_restarts_confirmation` |
| R07 | Pipeline result | On the simulated data all spikes and the stuck segment are found without false flags, short gaps are filled, the cleaned signal stays close to the true temperature, and exactly one overheating alarm is reported at the expected time. | `test_all_injected_spikes_are_found`<br>`test_stuck_segment_is_found`<br>`test_stuck_values_are_not_used`<br>`test_short_gaps_are_filled`<br>`test_clean_signal_is_close_to_truth`<br>`test_exactly_one_overheating_alarm` |
| R08 | Summary | The summary counts every sample once and reports the alarm. | `test_summary` |
| R09 | Files and CLI | CSV files with empty cells are read and written correctly, and the command line commands work alone and together. | `test_csv_roundtrip_with_missing_values`<br>`test_demo_command_creates_all_files`<br>`test_separate_commands_work_together` |

## Other properties

- Only numpy and matplotlib are used.
