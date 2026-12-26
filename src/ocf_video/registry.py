"""Allowlisted, renderer-neutral M1 procedural components.

Action state depends only on declared parameters, seed, and absolute scene
time. No mutable playback clock, external assets, or executable user code.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import math
from types import MappingProxyType
from typing import Mapping, Sequence


class RegistryError(ValueError):
    """An unknown component, action or invalid parameter."""


@dataclass(frozen=True)
class Component:
    id: str
    version: int
    actions: tuple[str, ...]
    fallback: str
    background: str
    description: str


COMPONENTS: Mapping[str, Component] = MappingProxyType({
    "nature_journey": Component(
        "nature_journey", 1, ("follow_path",), "original-forest-still",
        "original-forest", "A slow original forest path; no prescribed impressions.",
    ),
    "environment_rest": Component(
        "environment_rest", 1, ("settle",), "original-meadow-still",
        "original-meadow", "A quiet meadow with adjustable gentle motion.",
    ),
    "return_grounding": Component(
        "return_grounding", 1, ("settle",), "original-meadow-still",
        "original-meadow", "A gradual return to stillness in the meadow.",
    ),
})


def _number(value: object, minimum: float, maximum: float, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float, Fraction)):
        raise RegistryError(f"{label} must be numeric")
    if not minimum <= value <= maximum or not math.isfinite(value):
        raise RegistryError(f"{label} is outside its finite bounds")
    return float(value)


def validate_component(component: str, parameters: Mapping) -> Component:
    """Validate the exact v1 per-component parameter set, returning its definition."""
    if not isinstance(component, str) or component not in COMPONENTS:
        raise RegistryError("unknown component")
    if not isinstance(parameters, Mapping):
        raise RegistryError("component parameters must be a mapping")
    definition = COMPONENTS[component]
    if component == "nature_journey":
        if set(parameters) != {"camera_speed_mps", "path_id"}:
            raise RegistryError("nature_journey requires camera_speed_mps and path_id only")
        _number(parameters["camera_speed_mps"], 0.0, 0.5, "camera_speed_mps")
        if parameters["path_id"] != "forest-path":
            raise RegistryError("unknown procedural path_id")
    else:
        if set(parameters) != {"motion_scale"}:
            raise RegistryError(f"{component} requires motion_scale only")
        _number(parameters["motion_scale"], 0.0, 1.0, "motion_scale")
    return definition


def validate_action(component: str, action: str, parameters: Mapping) -> None:
    if not isinstance(component, str) or component not in COMPONENTS:
        raise RegistryError("unknown component")
    if action not in COMPONENTS[component].actions:
        raise RegistryError(f"action not registered for {component}")
    if not isinstance(parameters, Mapping) or parameters:
        raise RegistryError("M1 actions take no event parameter overrides")


def evaluate(
    component: str,
    parameters: Mapping,
    events: Sequence[Mapping],
    scene_time_ms: int | float | Fraction,
    seed: int,
    *,
    reduced_motion: bool = False,
) -> dict:
    """Compute state at scene-relative time, with already layer-filtered events.

    Events can be source or compiled records; only at_ms, duration_ms, action,
    parameters, priority and id affect the evaluation. Events on this layer
    must not overlap; gaps retain completed state. Fraction times allow exact
    frame timestamps. Returned state contains plain JSON-compatible values.
    """
    definition = validate_component(component, parameters)
    _number(scene_time_ms, 0, 7200000, "scene_time_ms")
    t = scene_time_ms
    if not isinstance(seed, int) or isinstance(seed, bool) or not 0 <= seed <= 4294967295:
        raise RegistryError("seed is outside its integer bounds")
    if not isinstance(reduced_motion, bool):
        raise RegistryError("reduced_motion must be boolean")
    seen_ids = set()
    for event in events:
        if not isinstance(event, Mapping):
            raise RegistryError("event must be a mapping")
        if not {"id", "at_ms", "duration_ms", "action", "parameters"} <= set(event):
            raise RegistryError("event lacks required fields")
        event_id = event["id"]
        if not isinstance(event_id, str) or not event_id or event_id in seen_ids:
            raise RegistryError("event ID is empty, invalid or duplicated")
        seen_ids.add(event_id)
        if type(event["at_ms"]) is not int or type(event["duration_ms"]) is not int:
            raise RegistryError("event time must be integer milliseconds")
        if type(event.get("priority", 0)) is not int:
            raise RegistryError("event priority must be integer")
        validate_action(component, event["action"], event["parameters"])
    ordered = sorted(events, key=lambda event: (
        event["at_ms"], event.get("priority", 0), event["id"]
    ))
    elapsed_active_ms = 0.0
    previous_end = 0
    current = None
    progress = 0.0
    phase = "pending"
    for event in ordered:
        start = event["at_ms"]
        length = event["duration_ms"]
        _number(start, 0, 7200000, "at_ms")
        _number(length, 1, 7200000, "duration_ms")
        end = start + length
        if start < previous_end or end > 7200000:
            raise RegistryError("overlapping or out-of-bounds component events")
        previous_end = end
        # A future event cannot affect the current pose.
        if t < start:
            continue
        current = event["id"]
        elapsed = min(length, t - start)
        elapsed_active_ms += elapsed
        progress = float(elapsed / length)
        phase = "active" if t < end else "settled"
    easing = progress * progress * (3.0 - 2.0 * progress)
    factor = 0.25 if reduced_motion else 1.0
    camera_distance = 0.0
    motion_scale = 0.0
    if component == "nature_journey":
        # Integrate declared action duration from absolute time, not prior frames.
        camera_distance = elapsed_active_ms / 1000.0 * parameters["camera_speed_mps"] * factor
        motion_scale = factor if phase == "active" else 0.0
    elif component == "environment_rest":
        motion_scale = parameters["motion_scale"] * factor * (
            1.0 - 0.75 * easing if current is not None else 0.0
        )
    elif component == "return_grounding":
        motion_scale = parameters["motion_scale"] * factor * (
            1.0 - easing if current is not None else 0.0
        )
    return {
        "component": component,
        "component_version": definition.version,
        "fallback": definition.fallback,
        "seed": seed,
        "phase": phase,
        "event_id": current,
        "progress": progress,
        "eased_progress": easing,
        "camera_distance_m": camera_distance,
        "motion_scale": motion_scale,
        "reduced_motion": reduced_motion,
    }
