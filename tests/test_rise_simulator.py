import csv
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from dataclasses import replace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from rise_simulator import (  # noqa: E402
    ScenarioValidationError,
    load_scenario,
    parse_scenario,
    compare_scenarios,
    simulate,
    write_csv_report,
    write_json_report,
)


class ScenarioValidationTests(unittest.TestCase):
    def setUp(self):
        self.valid = {
            "id": "test-scenario",
            "name": "Small network",
            "horizon_days": 5,
            "nodes": [
                {
                    "id": "power",
                    "name": "Power",
                    "sector": "energy",
                    "capacity": 100,
                    "demand": 100,
                    "criticality": 2,
                    "recovery_rate": 0.5,
                },
                {
                    "id": "water",
                    "name": "Water",
                    "sector": "water",
                    "capacity": 100,
                    "demand": 100,
                    "criticality": 1,
                    "recovery_rate": 0.5,
                },
            ],
            "dependencies": [{"provider": "power", "consumer": "water", "strength": 1}],
            "events": [],
        }

    def test_accepts_valid_scenario(self):
        scenario = parse_scenario(self.valid)
        self.assertEqual(scenario.topological_order, ("power", "water"))
        self.assertEqual(scenario.horizon_days, 5)

    def test_rejects_empty_nodes(self):
        data = dict(self.valid, nodes=[])
        with self.assertRaisesRegex(ScenarioValidationError, "at least one node"):
            parse_scenario(data)

    def test_rejects_duplicate_node_ids(self):
        data = dict(self.valid, nodes=self.valid["nodes"] + [self.valid["nodes"][0]])
        with self.assertRaisesRegex(ScenarioValidationError, "Duplicate node id"):
            parse_scenario(data)

    def test_rejects_boolean_as_numeric_input(self):
        nodes = [dict(node) for node in self.valid["nodes"]]
        nodes[0]["capacity"] = True
        with self.assertRaisesRegex(ScenarioValidationError, "must be a number"):
            parse_scenario(dict(self.valid, nodes=nodes))

    def test_rejects_zero_demand(self):
        nodes = [dict(node) for node in self.valid["nodes"]]
        nodes[0]["demand"] = 0
        with self.assertRaisesRegex(ScenarioValidationError, "greater than 0"):
            parse_scenario(dict(self.valid, nodes=nodes))

    def test_rejects_unrepresentably_large_numbers(self):
        nodes = [dict(node) for node in self.valid["nodes"]]
        nodes[0]["capacity"] = 10**1000
        with self.assertRaisesRegex(ScenarioValidationError, "numeric range"):
            parse_scenario(dict(self.valid, nodes=nodes))

    def test_rejects_unknown_dependency_node(self):
        data = dict(self.valid, dependencies=[{"provider": "missing", "consumer": "water"}])
        with self.assertRaisesRegex(ScenarioValidationError, "unknown node"):
            parse_scenario(data)

    def test_rejects_dependency_cycle(self):
        data = dict(
            self.valid,
            dependencies=[
                {"provider": "power", "consumer": "water"},
                {"provider": "water", "consumer": "power"},
            ],
        )
        with self.assertRaisesRegex(ScenarioValidationError, "directed acyclic graph"):
            parse_scenario(data)

    def test_rejects_event_outside_horizon(self):
        event = {
            "id": "late-event",
            "name": "Late event",
            "start_day": 5,
            "duration_days": 2,
            "impacts": [{"node_id": "power", "damage": 0.5}],
        }
        with self.assertRaisesRegex(ScenarioValidationError, "ends after"):
            parse_scenario(dict(self.valid, events=[event]))

    def test_rejects_damage_above_one(self):
        event = {
            "id": "bad-event",
            "name": "Bad event",
            "start_day": 1,
            "duration_days": 1,
            "impacts": [{"node_id": "power", "damage": 1.1}],
        }
        with self.assertRaisesRegex(ScenarioValidationError, "at most 1"):
            parse_scenario(dict(self.valid, events=[event]))

    def test_rejects_unknown_fields(self):
        data = dict(self.valid, accidental_typo=True)
        with self.assertRaisesRegex(ScenarioValidationError, "unsupported field"):
            parse_scenario(data)

    def test_rejects_duplicate_json_object_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "duplicate.json"
            path.write_text('{"id":"first","id":"second"}', encoding="utf-8")
            with self.assertRaisesRegex(ScenarioValidationError, "Duplicate JSON object key"):
                load_scenario(path)


class SimulationTests(unittest.TestCase):
    def simple_scenario(self, events=None):
        data = {
            "id": "simple-network",
            "name": "Simple network",
            "horizon_days": 5,
            "nodes": [
                {"id": "power", "name": "Power", "sector": "energy", "capacity": 100, "demand": 100, "criticality": 2, "recovery_rate": 0.5},
                {"id": "water", "name": "Water", "sector": "water", "capacity": 100, "demand": 100, "criticality": 1, "recovery_rate": 0.5},
            ],
            "dependencies": [{"provider": "power", "consumer": "water", "strength": 1}],
            "events": events or [],
        }
        return parse_scenario(data)

    def test_healthy_network_scores_one_hundred(self):
        report = simulate(self.simple_scenario())
        self.assertEqual(report["summary"]["baseline_resilience_pct"], 100.0)
        self.assertEqual(report["summary"]["minimum_resilience_pct"], 100.0)
        self.assertEqual(report["summary"]["total_node_disruption_days"], 0)
        self.assertEqual(report["summary"]["resilience_deficit_pct_days"], 0.0)
        self.assertEqual(report["summary"]["recovery_status"], "not_disrupted_below_target")
        self.assertIsNone(report["summary"]["recovery_day_95_pct_baseline"])

    def test_node_summary_reports_each_asset(self):
        report = simulate(self.simple_scenario())
        nodes = {item["node_id"]: item for item in report["node_summary"]}
        self.assertEqual(set(nodes), {"power", "water"})
        self.assertEqual(nodes["power"]["baseline_service_pct"], 100.0)
        self.assertEqual(nodes["power"]["minimum_service_pct"], 100.0)
        self.assertEqual(nodes["power"]["mean_service_pct"], 100.0)
        self.assertEqual(nodes["power"]["final_service_pct"], 100.0)
        self.assertEqual(nodes["power"]["worst_day"], 1)
        self.assertEqual(nodes["power"]["disrupted_days"], 0)

    def test_recovery_is_relative_to_healthy_baseline(self):
        data = {
            "id": "partial-baseline",
            "name": "Partial healthy baseline",
            "horizon_days": 5,
            "nodes": [
                {"id": "limited", "name": "Limited capacity", "sector": "water",
                 "capacity": 50, "demand": 100, "criticality": 1, "recovery_rate": 0.5},
                {"id": "damaged", "name": "Damaged asset", "sector": "energy",
                 "capacity": 100, "demand": 100, "criticality": 1, "recovery_rate": 0.5},
            ],
            "dependencies": [],
            "events": [
                {"id": "outage", "name": "Asset outage", "start_day": 1, "duration_days": 1,
                 "impacts": [{"node_id": "damaged", "damage": 1.0}]}
            ],
        }
        report = simulate(parse_scenario(data))
        summary = report["summary"]
        self.assertEqual(summary["baseline_resilience_pct"], 75.0)
        self.assertEqual(summary["minimum_resilience_pct"], 25.0)
        self.assertEqual(summary["recovery_target_pct"], 71.25)
        self.assertEqual(summary["recovery_day_95_pct_baseline"], 5)
        self.assertEqual(summary["days_to_95_pct_baseline_recovery"], 4)
        self.assertEqual(summary["recovery_status"], "recovered_within_horizon")
        self.assertEqual(summary["resilience_deficit_pct_days"], 96.875)

    def test_report_is_deterministic(self):
        scenario = self.simple_scenario(
            [{"id": "outage", "name": "Outage", "start_day": 1, "duration_days": 2,
              "impacts": [{"node_id": "water", "damage": 0.6}]}]
        )
        self.assertEqual(simulate(scenario), simulate(scenario))

    def test_compare_scenarios_reports_network_and_asset_deltas(self):
        baseline = self.simple_scenario()
        scenario = self.simple_scenario(
            [{"id": "power-loss", "name": "Power loss", "start_day": 1, "duration_days": 1,
              "impacts": [{"node_id": "power", "damage": 1.0}]}]
        )
        report = compare_scenarios(baseline, scenario)
        self.assertEqual(report["comparison"]["baseline"]["event_count"], 0)
        self.assertEqual(report["comparison"]["scenario"]["event_count"], 1)
        self.assertLess(report["delta"]["mean_resilience_change_pct_points"], 0.0)
        self.assertGreater(report["delta"]["resilience_deficit_change_pct_days"], 0.0)
        power_delta = next(item for item in report["node_deltas"] if item["node_id"] == "power")
        self.assertEqual(power_delta["baseline_minimum_service_pct"], 100.0)
        self.assertEqual(power_delta["scenario_minimum_service_pct"], 0.0)
        self.assertEqual(power_delta["minimum_service_change_pct_points"], -100.0)

    def test_compare_scenarios_rejects_different_horizons(self):
        baseline = self.simple_scenario()
        with self.assertRaisesRegex(ScenarioValidationError, "same simulation horizon"):
            compare_scenarios(baseline, replace(baseline, horizon_days=4))

    def test_compare_scenarios_rejects_different_networks(self):
        baseline = self.simple_scenario()
        with self.assertRaisesRegex(ScenarioValidationError, "identical node IDs"):
            compare_scenarios(baseline, replace(baseline, nodes=(baseline.nodes[0],)))

    def test_compare_scenarios_rejects_different_dependencies(self):
        baseline = self.simple_scenario()
        with self.assertRaisesRegex(ScenarioValidationError, "identical infrastructure dependencies"):
            compare_scenarios(baseline, replace(baseline, dependencies=()))

    def test_disruption_threshold_controls_classification_and_is_reported(self):
        scenario = self.simple_scenario(
            [{"id": "water-loss", "name": "Water loss", "start_day": 1,
              "duration_days": 1, "impacts": [{"node_id": "water", "damage": 0.2}]}]
        )
        strict = simulate(scenario, disruption_threshold=0.95)
        permissive = simulate(scenario, disruption_threshold=0.75)

        self.assertEqual(strict["parameters"]["disruption_threshold"], 0.95)
        self.assertEqual(permissive["parameters"]["disruption_threshold"], 0.75)
        self.assertEqual(strict["daily"][0]["disrupted_nodes"], 1)
        self.assertEqual(permissive["daily"][0]["disrupted_nodes"], 0)
        self.assertEqual(strict["daily"][0]["resilience_pct"], permissive["daily"][0]["resilience_pct"])

    def test_compare_scenarios_uses_and_records_disruption_threshold(self):
        baseline = self.simple_scenario()
        scenario = self.simple_scenario(
            [{"id": "water-loss", "name": "Water loss", "start_day": 1,
              "duration_days": 1, "impacts": [{"node_id": "water", "damage": 0.2}]}]
        )
        report = compare_scenarios(baseline, scenario, disruption_threshold=0.95)

        self.assertEqual(report["schema_version"], "1.1")
        self.assertEqual(report["parameters"]["disruption_threshold"], 0.95)
        self.assertGreater(report["scenario_summary"]["total_node_disruption_days"], 0)

    def test_dependency_outage_cascades_to_consumer(self):
        scenario = self.simple_scenario(
            [{"id": "power-loss", "name": "Power loss", "start_day": 1, "duration_days": 1, "impacts": [{"node_id": "power", "damage": 1}]}]
        )
        report = simulate(scenario)
        self.assertEqual(report["daily"][0]["resilience_pct"], 0.0)
        self.assertEqual(report["daily"][0]["disrupted_nodes"], 2)

    def test_damage_recovers_after_event_ends(self):
        scenario = self.simple_scenario(
            [{"id": "water-loss", "name": "Water loss", "start_day": 1, "duration_days": 2, "impacts": [{"node_id": "water", "damage": 1}]}]
        )
        daily = simulate(scenario)["daily"]
        self.assertEqual(daily[0]["resilience_pct"], 66.6667)
        self.assertEqual(daily[1]["resilience_pct"], 66.6667)
        self.assertGreater(daily[2]["resilience_pct"], daily[1]["resilience_pct"])
        self.assertGreater(daily[3]["resilience_pct"], daily[2]["resilience_pct"])

    def test_partial_dependency_strength_limits_cascade(self):
        data = {
            "id": "partial-link",
            "name": "Partial dependency",
            "horizon_days": 1,
            "nodes": [
                {"id": "provider", "name": "Provider", "sector": "energy", "capacity": 100, "demand": 100, "criticality": 1},
                {"id": "consumer", "name": "Consumer", "sector": "water", "capacity": 100, "demand": 100, "criticality": 1}
            ],
            "dependencies": [{"provider": "provider", "consumer": "consumer", "strength": 0.5}],
            "events": [{"id": "outage", "name": "Outage", "start_day": 1, "duration_days": 1, "impacts": [{"node_id": "provider", "damage": 1}]}]
        }
        report = simulate(parse_scenario(data))
        self.assertEqual(report["daily"][0]["resilience_pct"], 25.0)

    def test_sector_metrics_are_reported(self):
        report = simulate(self.simple_scenario())
        self.assertEqual(report["daily"][0]["sector_service_pct"], {"energy": 100.0, "water": 100.0})

    def test_overlapping_events_pause_recovery_until_all_events_end(self):
        scenario = self.simple_scenario(
            [
                {"id": "event-a", "name": "First outage", "start_day": 1, "duration_days": 2,
                 "impacts": [{"node_id": "water", "damage": 0.5}]},
                {"id": "event-b", "name": "Second outage", "start_day": 2, "duration_days": 2,
                 "impacts": [{"node_id": "water", "damage": 0.5}]},
            ]
        )
        daily = simulate(scenario)["daily"]
        self.assertEqual(daily[1]["resilience_pct"], daily[2]["resilience_pct"])
        self.assertGreater(daily[3]["resilience_pct"], daily[2]["resilience_pct"])

    def test_weighted_score_handles_very_large_finite_criticality(self):
        data = {
            "id": "large-weights",
            "name": "Large finite weights",
            "horizon_days": 1,
            "nodes": [
                {"id": "a", "name": "A", "sector": "energy", "capacity": 100, "demand": 100,
                 "criticality": 1e308},
                {"id": "b", "name": "B", "sector": "water", "capacity": 100, "demand": 100,
                 "criticality": 1e308},
            ],
            "dependencies": [],
            "events": [
                {"id": "outage", "name": "A outage", "start_day": 1, "duration_days": 1,
                 "impacts": [{"node_id": "a", "damage": 1}]}
            ],
        }
        report = simulate(parse_scenario(data))
        self.assertEqual(report["daily"][0]["resilience_pct"], 50.0)

    def test_rejects_invalid_disruption_thresholds(self):
        for threshold in (float("nan"), float("inf"), 10**1000, True, 0.0, 1.01):
            with self.subTest(threshold=repr(threshold)[:40]):
                with self.assertRaisesRegex(ValueError, "finite, numeric"):
                    simulate(self.simple_scenario(), disruption_threshold=threshold)

    def test_report_exports_valid_json_and_csv(self):
        report = simulate(self.simple_scenario())
        with tempfile.TemporaryDirectory() as directory:
            json_path = Path(directory) / "report.json"
            csv_path = Path(directory) / "report.csv"
            write_json_report(report, json_path)
            write_csv_report(report, csv_path)
            loaded = json.loads(json_path.read_text(encoding="utf-8"))
            with csv_path.open(encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(loaded["daily"]), 5)
            self.assertEqual(len(rows), 5)
            self.assertIn("sector_energy_service_pct", rows[0])

    def test_output_write_errors_are_reported_cleanly(self):
        report = simulate(self.simple_scenario())
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ScenarioValidationError, "Cannot write output file"):
                write_json_report(report, Path(directory))

    def test_example_scenario_loads_and_runs(self):
        scenario = load_scenario(ROOT / "examples" / "national_resilience.json")
        report = simulate(scenario)
        self.assertEqual(len(report["daily"]), 21)
        self.assertEqual(report["scenario"]["node_count"], 6)


class CommandLineTests(unittest.TestCase):
    def test_cli_reports_engine_version(self):
        run = subprocess.run(
            [sys.executable, str(ROOT / "main.py"), "--version"],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stdout.strip(), "rise 1.5.0")

    def test_cli_compares_reference_and_disruption_scenario(self):
        baseline = ROOT / "examples" / "national_resilience_baseline.json"
        scenario = ROOT / "examples" / "national_resilience.json"
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "comparison.json"
            run = subprocess.run(
                [
                    sys.executable, str(ROOT / "main.py"), "compare",
                    "--baseline", str(baseline),
                    "--scenario", str(scenario),
                    "--output", str(output),
                    "--disruption-threshold", "0.95",
                ],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(run.returncode, 0, run.stderr)
            report = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(report["parameters"]["disruption_threshold"], 0.95)
            self.assertEqual(report["comparison"]["baseline"]["event_count"], 0)
            self.assertEqual(report["comparison"]["scenario"]["event_count"], 3)
            self.assertLess(report["delta"]["mean_resilience_change_pct_points"], 0.0)

    def test_cli_compare_rejects_output_overwriting_input(self):
        baseline = ROOT / "examples" / "national_resilience_baseline.json"
        scenario = ROOT / "examples" / "national_resilience.json"
        run = subprocess.run(
            [
                sys.executable, str(ROOT / "main.py"), "compare",
                "--baseline", str(baseline),
                "--scenario", str(scenario),
                "--output", str(baseline),
            ],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        self.assertEqual(run.returncode, 2)
        self.assertIn("must not overwrite", run.stderr)

    def test_cli_rejects_non_finite_disruption_threshold(self):
        scenario = ROOT / "examples" / "national_resilience.json"
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "report.json"
            run = subprocess.run(
                [
                    sys.executable, str(ROOT / "main.py"), "simulate",
                    "--scenario", str(scenario),
                    "--output", str(output),
                    "--disruption-threshold", "nan",
                ],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
        self.assertEqual(run.returncode, 2)
        self.assertIn("RISE error: disruption_threshold must be finite", run.stderr)
        self.assertFalse(output.exists())

    def test_validate_and_simulate_commands(self):
        scenario = ROOT / "examples" / "national_resilience.json"
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "report.json"
            csv_path = Path(directory) / "daily.csv"
            validate = subprocess.run(
                [sys.executable, str(ROOT / "main.py"), "validate", "--scenario", str(scenario)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(validate.returncode, 0, validate.stderr)
            self.assertIn("Valid scenario", validate.stdout)

            run = subprocess.run(
                [sys.executable, str(ROOT / "main.py"), "simulate", "--scenario", str(scenario), "--output", str(report), "--csv", str(csv_path)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertTrue(report.exists())
            self.assertTrue(csv_path.exists())

    def test_stdout_json_remains_parseable_when_csv_is_also_written(self):
        scenario = ROOT / "examples" / "national_resilience.json"
        with tempfile.TemporaryDirectory() as directory:
            csv_path = Path(directory) / "daily.csv"
            run = subprocess.run(
                [sys.executable, str(ROOT / "main.py"), "simulate", "--scenario", str(scenario), "--output", "-", "--csv", str(csv_path)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(len(json.loads(run.stdout)["daily"]), 21)
            self.assertIn("Daily CSV written", run.stderr)

    def test_cli_rejects_output_overwriting_scenario(self):
        scenario = ROOT / "examples" / "national_resilience.json"
        run = subprocess.run(
            [sys.executable, str(ROOT / "main.py"), "simulate", "--scenario", str(scenario), "--output", str(scenario)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        self.assertEqual(run.returncode, 2)
        self.assertIn("must not overwrite", run.stderr)


if __name__ == "__main__":
    unittest.main()
