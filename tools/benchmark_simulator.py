"""Deterministic scalability benchmark for the RISE simulation engine."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from rise_simulator import MAX_EVENTS, MAX_HORIZON_DAYS, MAX_NODES, parse_scenario, simulate  # noqa: E402


def build_benchmark_scenario(node_count: int, horizon_days: int, event_count: int) -> dict[str, Any]:
    """Build a repeatable synthetic dependency network and disruption schedule."""
    nodes = [
        {
            "id": f"asset-{index:04d}",
            "name": f"Synthetic infrastructure asset {index:04d}",
            "sector": ("energy", "water", "transport", "healthcare")[index % 4],
            "capacity": 100.0,
            "demand": 100.0,
            "criticality": float(1 + index % 7),
            "recovery_rate": 0.1 + (index % 5) * 0.05,
        }
        for index in range(node_count)
    ]
    dependencies: list[dict[str, Any]] = []
    for index in range(1, node_count):
        dependencies.append(
            {
                "provider": f"asset-{index - 1:04d}",
                "consumer": f"asset-{index:04d}",
                "strength": 0.75,
            }
        )
        if index >= 3 and index % 2 == 0:
            dependencies.append(
                {
                    "provider": f"asset-{index - 3:04d}",
                    "consumer": f"asset-{index:04d}",
                    "strength": 0.25,
                }
            )
    events = []
    for index in range(event_count):
        start_day = (index * 17) % horizon_days + 1
        events.append(
            {
                "id": f"event-{index:04d}",
                "name": f"Synthetic disruption {index:04d}",
                "start_day": start_day,
                "duration_days": min(3, horizon_days - start_day + 1),
                "impacts": [
                    {
                        "node_id": f"asset-{(index * 13) % node_count:04d}",
                        "damage": 0.1 + (index % 5) * 0.1,
                    }
                ],
            }
        )
    return {
        "id": "rise-benchmark",
        "name": "Deterministic RISE scalability benchmark",
        "description": "Synthetic workload generated for repeatable performance smoke testing.",
        "horizon_days": horizon_days,
        "nodes": nodes,
        "dependencies": dependencies,
        "events": events,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--nodes", type=int, default=100, help=f"node count (1-{MAX_NODES})")
    parser.add_argument("--days", type=int, default=365, help=f"horizon (1-{MAX_HORIZON_DAYS})")
    parser.add_argument("--events", type=int, default=200, help=f"event count (0-{MAX_EVENTS})")
    args = parser.parse_args(argv)
    if not 1 <= args.nodes <= MAX_NODES:
        parser.error(f"--nodes must be between 1 and {MAX_NODES}")
    if not 1 <= args.days <= MAX_HORIZON_DAYS:
        parser.error(f"--days must be between 1 and {MAX_HORIZON_DAYS}")
    if not 0 <= args.events <= MAX_EVENTS:
        parser.error(f"--events must be between 0 and {MAX_EVENTS}")

    scenario = parse_scenario(build_benchmark_scenario(args.nodes, args.days, args.events))
    started = time.perf_counter()
    report = simulate(scenario)
    elapsed = time.perf_counter() - started
    print(
        json.dumps(
            {
                "benchmark": "rise-simulation",
                "nodes": args.nodes,
                "dependencies": len(scenario.dependencies),
                "events": args.events,
                "horizon_days": args.days,
                "elapsed_seconds": round(elapsed, 6),
                "summary": report["summary"],
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
