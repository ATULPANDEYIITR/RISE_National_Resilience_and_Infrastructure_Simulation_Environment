"""Deterministic infrastructure resilience simulation engine.

The model is an explainable planning prototype. It is not a hydraulic,
power-flow, structural, traffic, or life-safety engineering model.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import re
import sys
import tempfile
from collections import defaultdict, deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, TextIO

ENGINE_VERSION = "1.5.0"
MAX_SCENARIO_BYTES = 10 * 1024 * 1024
MAX_NODES = 500
MAX_DEPENDENCIES = 2_500
MAX_EVENTS = 1_000
MAX_HORIZON_DAYS = 3_650
ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")


class ScenarioValidationError(ValueError):
    """Raised when a scenario is malformed or unsafe to simulate."""


@dataclass(frozen=True)
class Node:
    id: str
    name: str
    sector: str
    capacity: float
    demand: float
    criticality: float
    recovery_rate: float


@dataclass(frozen=True)
class Dependency:
    provider: str
    consumer: str
    strength: float


@dataclass(frozen=True)
class Impact:
    node_id: str
    damage: float


@dataclass(frozen=True)
class Event:
    id: str
    name: str
    start_day: int
    duration_days: int
    impacts: tuple[Impact, ...]

    @property
    def end_day(self) -> int:
        return self.start_day + self.duration_days - 1


@dataclass(frozen=True)
class Scenario:
    id: str
    name: str
    description: str
    horizon_days: int
    nodes: tuple[Node, ...]
    dependencies: tuple[Dependency, ...]
    events: tuple[Event, ...]
    topological_order: tuple[str, ...]


def _object(value: Any, context: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ScenarioValidationError(f"{context} must be a JSON object.")
    return value


def _array(value: Any, context: str) -> list[Any]:
    if not isinstance(value, list):
        raise ScenarioValidationError(f"{context} must be a JSON array.")
    return value


def _unique_json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Build a JSON object while rejecting duplicate keys instead of silently overwriting."""
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ScenarioValidationError(f"Duplicate JSON object key: '{key}'.")
        result[key] = value
    return result


def _keys(value: dict[str, Any], allowed: set[str], context: str) -> None:
    unknown = sorted(set(value) - allowed)
    if unknown:
        raise ScenarioValidationError(
            f"{context} contains unsupported field(s): {', '.join(unknown)}."
        )


def _string(value: Any, context: str, *, maximum: int = 160) -> str:
    if not isinstance(value, str):
        raise ScenarioValidationError(f"{context} must be a string.")
    normalized = value.strip()
    if not normalized:
        raise ScenarioValidationError(f"{context} must not be empty.")
    if len(normalized) > maximum:
        raise ScenarioValidationError(f"{context} must be at most {maximum} characters.")
    return normalized


def _identifier(value: Any, context: str) -> str:
    result = _string(value, context, maximum=64)
    if not ID_PATTERN.fullmatch(result):
        raise ScenarioValidationError(
            f"{context} must start with a letter or digit and contain only "
            "letters, digits, dots, underscores, or hyphens."
        )
    return result


def _number(
    value: Any,
    context: str,
    *,
    minimum: float | None = None,
    maximum: float | None = None,
    exclusive_minimum: bool = False,
) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ScenarioValidationError(f"{context} must be a number.")
    try:
        result = float(value)
    except (OverflowError, ValueError) as exc:
        raise ScenarioValidationError(f"{context} is outside the supported numeric range.") from exc
    if not math.isfinite(result):
        raise ScenarioValidationError(f"{context} must be finite.")
    if minimum is not None:
        invalid = result <= minimum if exclusive_minimum else result < minimum
        if invalid:
            operator = "greater than" if exclusive_minimum else "at least"
            raise ScenarioValidationError(f"{context} must be {operator} {minimum}.")
    if maximum is not None and result > maximum:
        raise ScenarioValidationError(f"{context} must be at most {maximum}.")
    return result


def _integer(
    value: Any,
    context: str,
    *,
    minimum: int,
    maximum: int,
) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ScenarioValidationError(f"{context} must be an integer.")
    if value < minimum or value > maximum:
        raise ScenarioValidationError(
            f"{context} must be between {minimum} and {maximum}."
        )
    return value


def _topological_order(
    node_ids: list[str], dependencies: Iterable[Dependency]
) -> tuple[str, ...]:
    adjacency: dict[str, list[str]] = {node_id: [] for node_id in node_ids}
    indegree = {node_id: 0 for node_id in node_ids}
    for dependency in dependencies:
        adjacency[dependency.provider].append(dependency.consumer)
        indegree[dependency.consumer] += 1

    queue = deque(node_id for node_id in node_ids if indegree[node_id] == 0)
    order: list[str] = []
    while queue:
        provider = queue.popleft()
        order.append(provider)
        for consumer in adjacency[provider]:
            indegree[consumer] -= 1
            if indegree[consumer] == 0:
                queue.append(consumer)

    if len(order) != len(node_ids):
        cyclic = sorted(node_id for node_id, degree in indegree.items() if degree > 0)
        raise ScenarioValidationError(
            "Infrastructure dependencies must form a directed acyclic graph; "
            f"cycle detected among: {', '.join(cyclic)}."
        )
    return tuple(order)


def parse_scenario(data: Any) -> Scenario:
    """Validate and normalize an in-memory scenario object."""
    root = _object(data, "Scenario")
    _keys(
        root,
        {"id", "name", "description", "horizon_days", "nodes", "dependencies", "events"},
        "Scenario",
    )

    scenario_id = _identifier(root.get("id"), "Scenario.id")
    name = _string(root.get("name"), "Scenario.name")
    description = root.get("description", "")
    if not isinstance(description, str) or len(description) > 2_000:
        raise ScenarioValidationError("Scenario.description must be a string of at most 2000 characters.")
    horizon = _integer(
        root.get("horizon_days"),
        "Scenario.horizon_days",
        minimum=1,
        maximum=MAX_HORIZON_DAYS,
    )

    raw_nodes = _array(root.get("nodes"), "Scenario.nodes")
    if not raw_nodes:
        raise ScenarioValidationError("Scenario.nodes must contain at least one node.")
    if len(raw_nodes) > MAX_NODES:
        raise ScenarioValidationError(f"Scenario.nodes cannot exceed {MAX_NODES} entries.")

    nodes: list[Node] = []
    node_ids: set[str] = set()
    for index, raw in enumerate(raw_nodes):
        context = f"Scenario.nodes[{index}]"
        item = _object(raw, context)
        _keys(item, {"id", "name", "sector", "capacity", "demand", "criticality", "recovery_rate"}, context)
        node_id = _identifier(item.get("id"), f"{context}.id")
        if node_id in node_ids:
            raise ScenarioValidationError(f"Duplicate node id: {node_id}.")
        node_ids.add(node_id)
        sector = _identifier(item.get("sector"), f"{context}.sector")
        nodes.append(
            Node(
                id=node_id,
                name=_string(item.get("name"), f"{context}.name"),
                sector=sector,
                capacity=_number(item.get("capacity"), f"{context}.capacity", minimum=0),
                demand=_number(item.get("demand"), f"{context}.demand", minimum=0, exclusive_minimum=True),
                criticality=_number(item.get("criticality"), f"{context}.criticality", minimum=0, exclusive_minimum=True),
                recovery_rate=_number(item.get("recovery_rate", 0.15), f"{context}.recovery_rate", minimum=0, maximum=1),
            )
        )

    raw_dependencies = _array(root.get("dependencies", []), "Scenario.dependencies")
    if len(raw_dependencies) > MAX_DEPENDENCIES:
        raise ScenarioValidationError(
            f"Scenario.dependencies cannot exceed {MAX_DEPENDENCIES} entries."
        )
    dependencies: list[Dependency] = []
    dependency_pairs: set[tuple[str, str]] = set()
    for index, raw in enumerate(raw_dependencies):
        context = f"Scenario.dependencies[{index}]"
        item = _object(raw, context)
        _keys(item, {"provider", "consumer", "strength"}, context)
        provider = _identifier(item.get("provider"), f"{context}.provider")
        consumer = _identifier(item.get("consumer"), f"{context}.consumer")
        if provider not in node_ids or consumer not in node_ids:
            missing = provider if provider not in node_ids else consumer
            raise ScenarioValidationError(f"{context} references unknown node '{missing}'.")
        if provider == consumer:
            raise ScenarioValidationError(f"{context} cannot depend on itself.")
        pair = (provider, consumer)
        if pair in dependency_pairs:
            raise ScenarioValidationError(
                f"Duplicate dependency from '{provider}' to '{consumer}'."
            )
        dependency_pairs.add(pair)
        dependencies.append(
            Dependency(
                provider=provider,
                consumer=consumer,
                strength=_number(item.get("strength", 1.0), f"{context}.strength", minimum=0, maximum=1),
            )
        )

    order = _topological_order([node.id for node in nodes], dependencies)

    raw_events = _array(root.get("events", []), "Scenario.events")
    if len(raw_events) > MAX_EVENTS:
        raise ScenarioValidationError(f"Scenario.events cannot exceed {MAX_EVENTS} entries.")
    events: list[Event] = []
    event_ids: set[str] = set()
    for index, raw in enumerate(raw_events):
        context = f"Scenario.events[{index}]"
        item = _object(raw, context)
        _keys(item, {"id", "name", "start_day", "duration_days", "impacts"}, context)
        event_id = _identifier(item.get("id"), f"{context}.id")
        if event_id in event_ids:
            raise ScenarioValidationError(f"Duplicate event id: {event_id}.")
        event_ids.add(event_id)
        start_day = _integer(item.get("start_day"), f"{context}.start_day", minimum=1, maximum=horizon)
        duration = _integer(item.get("duration_days"), f"{context}.duration_days", minimum=1, maximum=horizon)
        if start_day + duration - 1 > horizon:
            raise ScenarioValidationError(
                f"{context} ends after the simulation horizon ({horizon} days)."
            )
        raw_impacts = _array(item.get("impacts"), f"{context}.impacts")
        if not raw_impacts:
            raise ScenarioValidationError(f"{context}.impacts must contain at least one impact.")
        impacts: list[Impact] = []
        impacted_nodes: set[str] = set()
        for impact_index, raw_impact in enumerate(raw_impacts):
            impact_context = f"{context}.impacts[{impact_index}]"
            impact_item = _object(raw_impact, impact_context)
            _keys(impact_item, {"node_id", "damage"}, impact_context)
            node_id = _identifier(impact_item.get("node_id"), f"{impact_context}.node_id")
            if node_id not in node_ids:
                raise ScenarioValidationError(
                    f"{impact_context} references unknown node '{node_id}'."
                )
            if node_id in impacted_nodes:
                raise ScenarioValidationError(
                    f"{context} contains more than one impact for node '{node_id}'."
                )
            impacted_nodes.add(node_id)
            impacts.append(
                Impact(
                    node_id=node_id,
                    damage=_number(impact_item.get("damage"), f"{impact_context}.damage", minimum=0, maximum=1),
                )
            )
        events.append(
            Event(
                id=event_id,
                name=_string(item.get("name"), f"{context}.name"),
                start_day=start_day,
                duration_days=duration,
                impacts=tuple(impacts),
            )
        )

    return Scenario(
        id=scenario_id,
        name=name,
        description=description.strip(),
        horizon_days=horizon,
        nodes=tuple(nodes),
        dependencies=tuple(dependencies),
        events=tuple(events),
        topological_order=order,
    )


def load_scenario(path: str | Path) -> Scenario:
    """Load a UTF-8 JSON scenario with a bounded input size."""
    scenario_path = Path(path).expanduser()
    try:
        with scenario_path.open("rb") as handle:
            raw_content = handle.read(MAX_SCENARIO_BYTES + 1)
        if len(raw_content) > MAX_SCENARIO_BYTES:
            raise ScenarioValidationError(
                f"Scenario file is larger than the {MAX_SCENARIO_BYTES // (1024 * 1024)} MiB limit."
            )
        content = raw_content.decode("utf-8")
        data = json.loads(content, object_pairs_hook=_unique_json_object)
    except FileNotFoundError as exc:
        raise ScenarioValidationError(f"Scenario file not found: {scenario_path}") from exc
    except PermissionError as exc:
        raise ScenarioValidationError(f"Cannot read scenario file: {scenario_path}") from exc
    except UnicodeDecodeError as exc:
        raise ScenarioValidationError("Scenario file must use UTF-8 encoding.") from exc
    except json.JSONDecodeError as exc:
        raise ScenarioValidationError(
            f"Invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}."
        ) from exc
    except OSError as exc:
        raise ScenarioValidationError(f"Cannot read scenario file '{scenario_path}': {exc}") from exc
    return parse_scenario(data)


def _weighted_score(service: dict[str, float], nodes: tuple[Node, ...]) -> float:
    # Scale weights before summing so valid finite inputs cannot overflow the total.
    maximum_weight = max(node.criticality for node in nodes)
    scaled_weights = {
        node.id: node.criticality / maximum_weight for node in nodes
    }
    weight_total = sum(scaled_weights.values())
    score = sum(service[node.id] * scaled_weights[node.id] for node in nodes) / weight_total
    return score * 100.0


def _calculate_services(
    scenario: Scenario,
    condition: dict[str, float],
    dependencies_by_consumer: dict[str, list[Dependency]],
) -> dict[str, float]:
    service: dict[str, float] = {}
    nodes_by_id = {node.id: node for node in scenario.nodes}

    for node_id in scenario.topological_order:
        node = nodes_by_id[node_id]
        native_fraction = min(1.0, node.capacity * condition[node_id] / node.demand)
        dependency_factor = 1.0
        for dependency in dependencies_by_consumer[node_id]:
            provider_service = service[dependency.provider]
            dependency_factor *= 1.0 - dependency.strength * (1.0 - provider_service)
        service[node_id] = max(0.0, min(1.0, native_fraction * dependency_factor))
    return service


def simulate(scenario: Scenario, *, disruption_threshold: float = 0.999999) -> dict[str, Any]:
    """Run a deterministic, daily simulation and return a JSON-ready report."""
    if isinstance(disruption_threshold, bool) or not isinstance(disruption_threshold, (int, float)):
        raise ScenarioValidationError(
            "disruption_threshold must be finite, numeric, greater than 0, and at most 1."
        )
    try:
        threshold_value = float(disruption_threshold)
    except (OverflowError, ValueError) as exc:
        raise ScenarioValidationError(
            "disruption_threshold must be finite, numeric, greater than 0, and at most 1."
        ) from exc
    if not math.isfinite(threshold_value) or not 0.0 < threshold_value <= 1.0:
        raise ScenarioValidationError(
            "disruption_threshold must be finite, numeric, greater than 0, and at most 1."
        )
    disruption_threshold = threshold_value

    dependencies_by_consumer: dict[str, list[Dependency]] = defaultdict(list)
    for dependency in scenario.dependencies:
        dependencies_by_consumer[dependency.consumer].append(dependency)

    all_healthy = {node.id: 1.0 for node in scenario.nodes}
    baseline_service = _calculate_services(
        scenario, all_healthy, dependencies_by_consumer
    )
    baseline_score = _weighted_score(baseline_service, scenario.nodes)

    events_by_start: dict[int, list[Event]] = defaultdict(list)
    events_by_end: dict[int, list[Event]] = defaultdict(list)
    for event in scenario.events:
        events_by_start[event.start_day].append(event)
        events_by_end[event.end_day].append(event)

    # Track active event impacts incrementally. This avoids rescanning every
    # event and every impact on every day of the simulation.
    active_impact_counts = {node.id: 0 for node in scenario.nodes}
    conditions = dict(all_healthy)
    daily_results: list[dict[str, Any]] = []
    resilience_scores: list[float] = []
    disruption_days = 0
    node_stats: dict[str, dict[str, float | int]] = {
        node.id: {
            "service_sum": 0.0,
            "minimum_service": 1.0,
            "worst_day": 1,
            "final_service": 1.0,
            "disrupted_days": 0,
        }
        for node in scenario.nodes
    }
    sector_nodes: dict[str, list[Node]] = defaultdict(list)
    for node in scenario.nodes:
        sector_nodes[node.sector].append(node)

    for day in range(1, scenario.horizon_days + 1):
        for event in events_by_start[day]:
            for impact in event.impacts:
                conditions[impact.node_id] *= 1.0 - impact.damage
                active_impact_counts[impact.node_id] += 1

        for node in scenario.nodes:
            if active_impact_counts[node.id] == 0 and conditions[node.id] < 1.0:
                conditions[node.id] += (1.0 - conditions[node.id]) * node.recovery_rate
                conditions[node.id] = min(1.0, conditions[node.id])

        service = _calculate_services(
            scenario, conditions, dependencies_by_consumer
        )
        resilience = _weighted_score(service, scenario.nodes)
        average_service = sum(service.values()) / len(service) * 100.0
        disrupted = sum(value < disruption_threshold for value in service.values())
        disruption_days += disrupted
        resilience_scores.append(resilience)

        for node in scenario.nodes:
            stats = node_stats[node.id]
            current_service = service[node.id]
            stats["service_sum"] += current_service
            stats["final_service"] = current_service
            if current_service < stats["minimum_service"]:
                stats["minimum_service"] = current_service
                stats["worst_day"] = day
            if current_service < disruption_threshold:
                stats["disrupted_days"] += 1

        sector_scores = {
            sector: sum(service[node.id] for node in members) / len(members) * 100.0
            for sector, members in sorted(sector_nodes.items())
        }
        daily_results.append(
            {
                "day": day,
                "resilience_pct": round(resilience, 4),
                "average_service_pct": round(average_service, 4),
                "disrupted_nodes": disrupted,
                "sector_service_pct": {
                    sector: round(score, 4) for sector, score in sector_scores.items()
                },
            }
        )

        # An event remains active through its inclusive end day. Remove it
        # only after calculating that day's service and recovery state.
        for event in events_by_end[day]:
            for impact in event.impacts:
                active_impact_counts[impact.node_id] -= 1

    worst_day_index = min(range(len(resilience_scores)), key=resilience_scores.__getitem__)
    worst_day = daily_results[worst_day_index]
    minimum_resilience = resilience_scores[worst_day_index]
    recovery_target = baseline_score * 0.95 if baseline_score > 0.0 else None
    recovery_day: int | None = None
    if recovery_target is not None and minimum_resilience < recovery_target:
        for index in range(worst_day_index + 1, len(resilience_scores)):
            if resilience_scores[index] >= recovery_target:
                recovery_day = index + 1
                break

    if recovery_target is None:
        recovery_status = "unavailable_zero_baseline"
    elif minimum_resilience >= recovery_target:
        recovery_status = "not_disrupted_below_target"
    elif recovery_day is not None:
        recovery_status = "recovered_within_horizon"
    else:
        recovery_status = "not_recovered_within_horizon"

    node_summary = [
        {
            "node_id": node.id,
            "name": node.name,
            "sector": node.sector,
            "baseline_service_pct": round(baseline_service[node.id] * 100.0, 4),
            "minimum_service_pct": round(float(node_stats[node.id]["minimum_service"]) * 100.0, 4),
            "mean_service_pct": round(
                float(node_stats[node.id]["service_sum"]) / scenario.horizon_days * 100.0, 4
            ),
            "final_service_pct": round(float(node_stats[node.id]["final_service"]) * 100.0, 4),
            "worst_day": int(node_stats[node.id]["worst_day"]),
            "disrupted_days": int(node_stats[node.id]["disrupted_days"]),
        }
        for node in sorted(scenario.nodes, key=lambda item: item.id)
    ]

    summary = {
        "baseline_resilience_pct": round(baseline_score, 4),
        "minimum_resilience_pct": round(minimum_resilience, 4),
        "mean_resilience_pct": round(sum(resilience_scores) / len(resilience_scores), 4),
        "final_resilience_pct": round(resilience_scores[-1], 4),
        "worst_day": worst_day["day"],
        "days_below_80_pct": sum(score < 80.0 for score in resilience_scores),
        "total_node_disruption_days": disruption_days,
        "resilience_deficit_pct_days": round(
            sum(max(0.0, baseline_score - score) for score in resilience_scores), 4
        ),
        "recovery_status": recovery_status,
        "recovery_target_pct": round(recovery_target, 4) if recovery_target is not None else None,
        "recovery_day_95_pct_baseline": recovery_day,
        "days_to_95_pct_baseline_recovery": (
            recovery_day - worst_day["day"] if recovery_day is not None else None
        ),
    }
    return {
        "schema_version": "1.2",
        "engine_version": ENGINE_VERSION,
        "parameters": {"disruption_threshold": disruption_threshold},
        "model_notice": (
            "Deterministic planning prototype. Outputs are scenario estimates, "
            "not certified engineering or emergency-response advice."
        ),
        "scenario": {
            "id": scenario.id,
            "name": scenario.name,
            "description": scenario.description,
            "horizon_days": scenario.horizon_days,
            "node_count": len(scenario.nodes),
            "dependency_count": len(scenario.dependencies),
            "event_count": len(scenario.events),
        },
        "summary": summary,
        "node_summary": node_summary,
        "daily": daily_results,
    }


def compare_scenarios(
    baseline: Scenario,
    scenario: Scenario,
    *,
    disruption_threshold: float = 0.999999,
) -> dict[str, Any]:
    """Compare event scenarios that share an identical infrastructure network."""
    if baseline.horizon_days != scenario.horizon_days:
        raise ScenarioValidationError("Compared scenarios must use the same simulation horizon.")

    baseline_nodes = {node.id: node for node in baseline.nodes}
    scenario_nodes = {node.id: node for node in scenario.nodes}
    if baseline_nodes != scenario_nodes:
        raise ScenarioValidationError(
            "Compared scenarios must have identical node IDs and infrastructure definitions."
        )

    def dependency_signature(item: Scenario) -> tuple[tuple[str, str, float], ...]:
        return tuple(
            sorted(
                (link.provider, link.consumer, link.strength)
                for link in item.dependencies
            )
        )

    if dependency_signature(baseline) != dependency_signature(scenario):
        raise ScenarioValidationError(
            "Compared scenarios must have identical infrastructure dependencies."
        )

    baseline_report = simulate(baseline, disruption_threshold=disruption_threshold)
    scenario_report = simulate(scenario, disruption_threshold=disruption_threshold)
    baseline_summary = baseline_report["summary"]
    scenario_summary = scenario_report["summary"]

    def difference(key: str) -> float:
        return round(scenario_summary[key] - baseline_summary[key], 4)

    baseline_recovery = baseline_summary["days_to_95_pct_baseline_recovery"]
    scenario_recovery = scenario_summary["days_to_95_pct_baseline_recovery"]
    recovery_delta = (
        scenario_recovery - baseline_recovery
        if baseline_recovery is not None and scenario_recovery is not None
        else None
    )

    baseline_nodes_by_id = {
        item["node_id"]: item for item in baseline_report["node_summary"]
    }
    scenario_nodes_by_id = {
        item["node_id"]: item for item in scenario_report["node_summary"]
    }
    node_deltas = []
    for node_id in sorted(baseline_nodes_by_id):
        before = baseline_nodes_by_id[node_id]
        after = scenario_nodes_by_id[node_id]
        node_deltas.append(
            {
                "node_id": node_id,
                "name": after["name"],
                "sector": after["sector"],
                "baseline_minimum_service_pct": before["minimum_service_pct"],
                "scenario_minimum_service_pct": after["minimum_service_pct"],
                "minimum_service_change_pct_points": round(
                    after["minimum_service_pct"] - before["minimum_service_pct"], 4
                ),
                "baseline_disrupted_days": before["disrupted_days"],
                "scenario_disrupted_days": after["disrupted_days"],
                "disrupted_days_change": (
                    after["disrupted_days"] - before["disrupted_days"]
                ),
            }
        )

    return {
        "schema_version": "1.1",
        "engine_version": ENGINE_VERSION,
        "parameters": {
            "disruption_threshold": baseline_report["parameters"]["disruption_threshold"]
        },
        "model_notice": (
            "Scenario comparison is valid only for the same infrastructure network "
            "and horizon. Differences reflect the supplied event schedules and "
            "the deterministic planning model, not certified engineering advice."
        ),
        "comparison": {
            "horizon_days": baseline.horizon_days,
            "baseline": {
                "id": baseline.id,
                "name": baseline.name,
                "event_count": len(baseline.events),
            },
            "scenario": {
                "id": scenario.id,
                "name": scenario.name,
                "event_count": len(scenario.events),
            },
        },
        "baseline_summary": baseline_summary,
        "scenario_summary": scenario_summary,
        "delta": {
            "minimum_resilience_change_pct_points": difference("minimum_resilience_pct"),
            "mean_resilience_change_pct_points": difference("mean_resilience_pct"),
            "final_resilience_change_pct_points": difference("final_resilience_pct"),
            "resilience_deficit_change_pct_days": difference("resilience_deficit_pct_days"),
            "days_to_recovery_change": recovery_delta,
        },
        "node_deltas": node_deltas,
    }


def _atomic_write(path: Path, writer: Any, *, encoding: str = "utf-8", newline: str | None = None) -> None:
    path = path.expanduser()
    temporary_name: str | None = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding=encoding,
            newline=newline,
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temporary_name = handle.name
            writer(handle)
        os.replace(temporary_name, path)
        temporary_name = None
    except OSError as exc:
        raise ScenarioValidationError(f"Cannot write output file '{path}': {exc}") from exc
    finally:
        if temporary_name is not None:
            try:
                os.unlink(temporary_name)
            except OSError:
                pass


def write_json_report(report: dict[str, Any], path: str | Path) -> None:
    output_path = Path(path).expanduser()
    _atomic_write(
        output_path,
        lambda handle: json.dump(report, handle, ensure_ascii=False, indent=2, sort_keys=True),
    )


def write_csv_report(report: dict[str, Any], path: str | Path) -> None:
    sectors = sorted(
        {
            sector
            for day in report["daily"]
            for sector in day["sector_service_pct"]
        }
    )
    fieldnames = ["day", "resilience_pct", "average_service_pct", "disrupted_nodes"]
    fieldnames.extend(f"sector_{sector}_service_pct" for sector in sectors)

    def write(handle: TextIO) -> None:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="raise")
        writer.writeheader()
        for day in report["daily"]:
            row = {
                "day": day["day"],
                "resilience_pct": day["resilience_pct"],
                "average_service_pct": day["average_service_pct"],
                "disrupted_nodes": day["disrupted_nodes"],
            }
            row.update(
                {
                    f"sector_{sector}_service_pct": day["sector_service_pct"][sector]
                    for sector in sectors
                }
            )
            writer.writerow(row)

    _atomic_write(Path(path), write, newline="")


def _ensure_distinct_paths(
    scenario_path: Path,
    outputs: Iterable[Path],
    *,
    additional_sources: Iterable[Path] = (),
) -> None:
    sources = {
        path.expanduser().resolve()
        for path in (scenario_path, *additional_sources)
    }
    resolved_outputs = [path.expanduser().resolve() for path in outputs]
    if len(set(resolved_outputs)) != len(resolved_outputs):
        raise ScenarioValidationError("JSON and CSV output paths must be different.")
    if any(path in sources for path in resolved_outputs):
        raise ScenarioValidationError("An output path must not overwrite an input scenario.")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="rise",
        description="Simulate cascading disruptions and recovery in infrastructure networks.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {ENGINE_VERSION}")
    subparsers = parser.add_subparsers(dest="command", required=True)
    default_scenario = os.getenv("RISE_DEFAULT_SCENARIO")
    default_disruption_threshold = os.getenv("RISE_DISRUPTION_THRESHOLD", "0.999999")

    validate_parser = subparsers.add_parser("validate", help="validate a scenario JSON file")
    validate_parser.add_argument("--scenario", default=default_scenario, help="scenario JSON path")

    simulate_parser = subparsers.add_parser("simulate", help="run a scenario and export results")
    simulate_parser.add_argument("--scenario", default=default_scenario, help="scenario JSON path")
    output_dir = Path(os.getenv("RISE_OUTPUT_DIR", "results"))
    simulate_parser.add_argument(
        "--output", default=str(output_dir / "simulation.json"), help="JSON report path, or '-' for stdout"
    )
    simulate_parser.add_argument("--csv", dest="csv_output", help="optional daily metrics CSV path")
    simulate_parser.add_argument(
        "--disruption-threshold",
        type=float,
        default=default_disruption_threshold,
        metavar="FRACTION",
        help="classify a node as disrupted when service is below this fraction (0, 1]",
    )

    compare_parser = subparsers.add_parser(
        "compare", help="compare two event scenarios on the same infrastructure network"
    )
    compare_parser.add_argument("--baseline", required=True, help="healthy or reference scenario JSON path")
    compare_parser.add_argument("--scenario", required=True, help="scenario JSON path to compare")
    compare_parser.add_argument(
        "--output", default=str(output_dir / "comparison.json"), help="comparison JSON report path"
    )
    compare_parser.add_argument(
        "--disruption-threshold",
        type=float,
        default=default_disruption_threshold,
        metavar="FRACTION",
        help="classify a node as disrupted when service is below this fraction (0, 1]",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "compare":
            baseline_path = Path(args.baseline).expanduser()
            scenario_path = Path(args.scenario).expanduser()
            output_path = Path(args.output).expanduser()
            _ensure_distinct_paths(
                baseline_path,
                [output_path],
                additional_sources=[scenario_path],
            )
            baseline = load_scenario(baseline_path)
            scenario = load_scenario(scenario_path)
            report = compare_scenarios(
                baseline, scenario, disruption_threshold=args.disruption_threshold
            )
            write_json_report(report, output_path)
            print(f"Comparison report written to {output_path}")
            print(
                "Scenario change: "
                f"mean resilience {report['delta']['mean_resilience_change_pct_points']:+.2f} "
                "percentage points, "
                f"resilience deficit {report['delta']['resilience_deficit_change_pct_days']:+.2f} "
                "percentage-point-days."
            )
            return 0

        if not args.scenario:
            parser.error("--scenario is required unless RISE_DEFAULT_SCENARIO is set")

        scenario_path = Path(args.scenario).expanduser()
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

        report = simulate(scenario, disruption_threshold=args.disruption_threshold)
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