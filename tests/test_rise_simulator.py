import csv
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from rise_simulator import (  # noqa: E402
    ScenarioValidationError,
    load_scenario,
    parse_scenario,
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
    try:
        scenario = load_scenario(scenario_path)
        if args.command == "validate":
            print(
                f"Valid scenario '{scenario.name}': {len(scenario.nodes)} nodes, "
                f"{len(scenario.dependencies)} dependencies, {len(scenario.events)} events, "
                f"{scenario.horizon_days} days."
            )
            return 0

        output_path = Path(args.output).expanduser() if args.output != "-" else None
        csv_path = Path(args.csv_output).expanduser() if args.csv_output else None
        paths = [path for path in (output_path, csv_path) if path is not None]
        _ensure_distinct_paths(scenario_path, paths)

        report = simulate(scenario)
        message_stream = sys.stderr if output_path is None else sys.stdout
        if output_path is None:
            print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
        else:
            write_json_report(report, output_path)
            print(f"JSON report written to {output_path}", file=message_stream)
        if csv_path is not None:
            write_csv_report(report, csv_path)
            print(f"Daily CSV written to {csv_path}", file=message_stream)
        summary = report["summary"]
        print(
            "Simulation complete: "
            f"minimum resilience {summary['minimum_resilience_pct']:.2f}%, "
            f"final resilience {summary['final_resilience_pct']:.2f}%.",
            file=message_stream,
        )
        return 0
    except ScenarioValidationError as exc:
        print(f"RISE error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

@@@END:rise_simulator.py@@@

@@@BEGIN:main.py@@@
"""Command-line entry point for the RISE resilience simulation environment."""

from rise_simulator import main


if __name__ == "__main__":
    raise SystemExit(main())

@@@END:main.py@@@

@@@BEGIN:examples/national_resilience.json@@@
{
  "id": "national-resilience-demo",
  "name": "Multi-sector national resilience demonstration",
  "description": "Illustrative power, water, transport, communications, and healthcare dependencies under flood and heat disruption scenarios.",
  "horizon_days": 21,
  "nodes": [
    {
      "id": "power_grid",
      "name": "Regional power grid",
      "sector": "energy",
      "capacity": 120,
      "demand": 100,
      "criticality": 10,
      "recovery_rate": 0.18
    },
    {
      "id": "water_utility",
      "name": "Municipal water utility",
      "sector": "water",
      "capacity": 90,
      "demand": 75,
      "criticality": 9,
      "recovery_rate": 0.22
    },
    {
      "id": "transport_hub",
      "name": "Regional transport hub",
      "sector": "transport",
      "capacity": 110,
      "demand": 100,
      "criticality": 7,
      "recovery_rate": 0.16
    },
    {
      "id": "telecom_core",
      "name": "Core telecommunications exchange",
      "sector": "communications",
      "capacity": 80,
      "demand": 70,
      "criticality": 8,
      "recovery_rate": 0.2
    },
    {
      "id": "hospital_network",
      "name": "Regional hospital network",
      "sector": "healthcare",
      "capacity": 100,
      "demand": 90,
      "criticality": 10,
      "recovery_rate": 0.12
    },
    {
      "id": "emergency_operations",
      "name": "Emergency operations centre",
      "sector": "public_safety",
      "capacity": 70,
      "demand": 60,
      "criticality": 9,
      "recovery_rate": 0.15
    }
  ],
  "dependencies": [
    {"provider": "power_grid", "consumer": "water_utility", "strength": 0.95},
    {"provider": "power_grid", "consumer": "transport_hub", "strength": 0.55},
    {"provider": "power_grid", "consumer": "telecom_core", "strength": 0.9},
    {"provider": "power_grid", "consumer": "hospital_network", "strength": 0.9},
    {"provider": "water_utility", "consumer": "hospital_network", "strength": 0.65},
    {"provider": "telecom_core", "consumer": "hospital_network", "strength": 0.45},
    {"provider": "transport_hub", "consumer": "hospital_network", "strength": 0.25},
    {"provider": "power_grid", "consumer": "emergency_operations", "strength": 0.85},
    {"provider": "telecom_core", "consumer": "emergency_operations", "strength": 0.8},
    {"provider": "transport_hub", "consumer": "emergency_operations", "strength": 0.3}
  ],
  "events": [
    {
      "id": "regional_flood",
      "name": "Regional flood disruption",
      "start_day": 3,
      "duration_days": 3,
      "impacts": [
        {"node_id": "water_utility", "damage": 0.6},
        {"node_id": "transport_hub", "damage": 0.4}
      ]
    },
    {
      "id": "telecom_outage",
      "name": "Communications outage",
      "start_day": 8,
      "duration_days": 2,
      "impacts": [
        {"node_id": "telecom_core", "damage": 0.7}
      ]
    },
    {
      "id": "heat_stress",
      "name": "Extreme heat stress on the grid",
      "start_day": 13,
      "duration_days": 3,
      "impacts": [
        {"node_id": "power_grid", "damage": 0.3}
      ]
    }
  ]
}

@@@END:examples/national_resilience.json@@@

@@@BEGIN:scenario.schema.json@@@
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "RISE infrastructure resilience scenario",
  "type": "object",
  "additionalProperties": false,
  "required": ["id", "name", "horizon_days", "nodes"],
  "properties": {
    "id": {"$ref": "#/$defs/identifier"},
    "name": {"type": "string", "minLength": 1, "maxLength": 160},
    "description": {"type": "string", "maxLength": 2000},
    "horizon_days": {"type": "integer", "minimum": 1, "maximum": 3650},
    "nodes": {
      "type": "array", "minItems": 1, "maxItems": 500,
      "items": {"$ref": "#/$defs/node"}
    },
    "dependencies": {
      "type": "array", "maxItems": 2500,
      "items": {"$ref": "#/$defs/dependency"}
    },
    "events": {
      "type": "array", "maxItems": 1000,
      "items": {"$ref": "#/$defs/event"}
    }
  },
  "$defs": {
    "identifier": {
      "type": "string", "minLength": 1, "maxLength": 64,
      "pattern": "^[A-Za-z0-9][A-Za-z0-9_.-]*$"
    },
    "node": {
      "type": "object", "additionalProperties": false,
      "required": ["id", "name", "sector", "capacity", "demand", "criticality"],
      "properties": {
        "id": {"$ref": "#/$defs/identifier"},
        "name": {"type": "string", "minLength": 1, "maxLength": 160},
        "sector": {"$ref": "#/$defs/identifier"},
        "capacity": {"type": "number", "minimum": 0},
        "demand": {"type": "number", "exclusiveMinimum": 0},
        "criticality": {"type": "number", "exclusiveMinimum": 0},
        "recovery_rate": {"type": "number", "minimum": 0, "maximum": 1, "default": 0.15}
      }
    },
    "dependency": {
      "type": "object", "additionalProperties": false,
      "required": ["provider", "consumer"],
      "properties": {
        "provider": {"$ref": "#/$defs/identifier"},
        "consumer": {"$ref": "#/$defs/identifier"},
        "strength": {"type": "number", "minimum": 0, "maximum": 1, "default": 1}
      }
    },
    "impact": {
      "type": "object", "additionalProperties": false,
      "required": ["node_id", "damage"],
      "properties": {
        "node_id": {"$ref": "#/$defs/identifier"},
        "damage": {"type": "number", "minimum": 0, "maximum": 1}
      }
    },
    "event": {
      "type": "object", "additionalProperties": false,
      "required": ["id", "name", "start_day", "duration_days", "impacts"],
      "properties": {
        "id": {"$ref": "#/$defs/identifier"},
        "name": {"type": "string", "minLength": 1, "maxLength": 160},
        "start_day": {"type": "integer", "minimum": 1},
        "duration_days": {"type": "integer", "minimum": 1},
        "impacts": {"type": "array", "minItems": 1, "items": {"$ref": "#/$defs/impact"}}
      }
    }
  }
}

@@@END:scenario.schema.json@@@

@@@BEGIN:tests/test_rise_simulator.py@@@
import csv
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from rise_simulator import (  # noqa: E402
    ScenarioValidationError,
    load_scenario,
    parse_scenario,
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