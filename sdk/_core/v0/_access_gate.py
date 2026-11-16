from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

from .types import ArticulationType

_MOVING = {ArticulationType.REVOLUTE, ArticulationType.PRISMATIC, ArticulationType.CONTINUOUS}


def resolve_access_gate_graph(
    parts: list[dict[str, Any]],
    joint_by_child: Mapping[str, str],
    mimic_sources: Mapping[str, str],
    *,
    invalid_mimics: Mapping[str, str] | None = None,
) -> tuple[dict[str, list[str]], list[dict[str, str]], list[dict[str, Any]]]:
    moving = set(joint_by_child.values())
    invalid = invalid_mimics or {}
    gate_map: dict[str, list[str]] = {}
    unresolved: list[dict[str, str]] = []
    issues: list[dict[str, Any]] = []

    def independent(part: str, role: str, target: str) -> str | None:
        joint = joint_by_child.get(part)
        detail = invalid.get(joint or "")
        if joint is None:
            detail = (
                "no movable joint in built model"
                if role == "gated"
                else f"gate of '{target}' has no movable joint in built model"
            )
        elif joint in mimic_sources:
            driver = mimic_sources[joint]
            if not detail and driver not in moving:
                detail = f"mimic joint '{joint}' has no movable driver '{driver}'"
            elif not detail and driver in mimic_sources:
                detail = (
                    f"mimic chain or cycle at '{joint}' is unsupported; use a direct root driver"
                )
            if not detail:
                return driver
        if detail:
            unresolved.append({"part": part, "role": role, "detail": detail})
            return None
        return joint

    for part in parts:
        if not isinstance(part, dict) or not isinstance(part.get("motion_gate"), dict):
            continue
        name = part.get("name")
        gates = part["motion_gate"].get("gates") or []
        if not isinstance(name, str) or not gates:
            continue
        target = independent(name, "gated", name)
        if target is None:
            continue
        for gate_part in gates:
            gate = independent(str(gate_part), "gate", name)
            if gate is None:
                continue
            if gate == target:
                issues.append(
                    {
                        "state": "unsupported_gate_topology",
                        "target_joint": target,
                        "chain": [target, gate],
                        "detail": "target joint cannot gate itself (gate and target share a driver)",
                    }
                )
                continue
            values = gate_map.setdefault(target, [])
            if gate not in values:
                values.append(gate)
    gate_map = {target: sorted(gates) for target, gates in sorted(gate_map.items())}
    for target, gates in gate_map.items():
        nested = [gate for gate in gates if gate in gate_map]
        if nested:
            issues.append(
                {
                    "state": "unsupported_gate_topology",
                    "target_joint": target,
                    "chain": [target, nested[0], *gate_map[nested[0]]],
                    "detail": "recursive gate witness composition is unsupported",
                }
            )
    return gate_map, unresolved, issues


def resolve_model_access_gates(
    blueprint: dict[str, Any] | None, model: object
) -> tuple[dict[str, list[str]], list[dict[str, str]], list[dict[str, Any]]]:
    joints = [
        joint
        for joint in getattr(model, "articulations", []) or []
        if getattr(joint, "articulation_type", None) in _MOVING
        and isinstance(getattr(joint, "name", None), str)
        and isinstance(getattr(joint, "child", None), str)
    ]
    sources: dict[str, str] = {}
    invalid: dict[str, str] = {}
    for joint in joints:
        mimic = getattr(joint, "mimic", None)
        if mimic is None:
            continue
        sources[joint.name] = str(getattr(mimic, "joint", ""))
        poly = getattr(mimic, "poly", ()) or ()
        try:
            if poly:
                values = tuple(float(value) for value in poly)
                valid = all(math.isfinite(value) for value in values) and any(values[1:])
            else:
                multiplier = float(getattr(mimic, "multiplier", 1.0))
                offset = float(getattr(mimic, "offset", 0.0))
                valid = math.isfinite(multiplier) and multiplier != 0 and math.isfinite(offset)
        except (ValueError, TypeError):
            valid = False
        if not valid:
            invalid[joint.name] = f"mimic joint '{joint.name}' has a constant or invalid motion map"
    return resolve_access_gate_graph(
        (blueprint or {}).get("parts") or [],
        {joint.child: joint.name for joint in joints},
        sources,
        invalid_mimics=invalid,
    )
