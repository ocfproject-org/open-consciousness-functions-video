"""Strict source-only M2 component admission; never a render/plugin dispatch."""
from __future__ import annotations
from dataclasses import dataclass
from fractions import Fraction
from types import MappingProxyType
from typing import Mapping, Sequence

from . import practice


@dataclass(frozen=True)
class PracticeComponent:
    id: str
    version: int
    fallback: str
    actions: tuple[str, ...]


PRACTICE_COMPONENTS = MappingProxyType({
    name: PracticeComponent(name, 1, fallback, actions)
    for names, fallback, actions in (
        (("energy_conversion_box", "transmutation_box"), "original-box-still", ("open", "place", "close", "settle")),
        (("energy_ball",), "original-energy-still", ("expand", "hold", "contract", "settle")),
        (("rebal",), "original-energy-still", ("expand", "hold", "contract", "settle", "circulate")),
    ) for name in names
})


def validate_layer(layer: Mapping, events: Sequence[Mapping], duration_ms: int) -> PracticeComponent:
    """Require explicit layer identity and all ordered events within scene bounds."""
    if not isinstance(layer, Mapping) or not isinstance(layer.get("component"), str):
        raise practice.PracticeError("invalid practice layer")
    component = PRACTICE_COMPONENTS.get(layer["component"])
    if (component is None or layer.get("fallback") != component.fallback
            or not isinstance(layer.get("id"), str) or type(layer.get("z_order")) is not int or layer["z_order"] != 0
            or layer.get("quality_tier") not in ("static", "laptop-preview")):
        raise practice.PracticeError("unknown practice component, fallback or layer policy")
    if type(duration_ms) is not int or not 1 <= duration_ms <= practice.MAX_MS:
        raise practice.PracticeError("invalid practice scene duration")
    if not isinstance(events, (list, tuple)) or any(
        not isinstance(event, Mapping) or event.get("layer") != layer["id"] for event in events
    ):
        raise practice.PracticeError("practice event refers to an unknown layer")
    actions = practice.validate(component.id, layer.get("parameters"), events)
    if any(action.action not in component.actions or action.at_ms + action.duration_ms > duration_ms for action in actions):
        raise practice.PracticeError("practice action outside scene or component registry")
    return component


def evaluate_layer(layer: Mapping, events: Sequence[Mapping], duration_ms: int, scene_time_ms: Fraction,
                   *, reduced_motion: bool) -> dict:
    component = validate_layer(layer, events, duration_ms)
    if type(scene_time_ms) not in (int, Fraction) or not 0 <= scene_time_ms < duration_ms:
        raise practice.PracticeError("practice time outside scene")
    return practice.evaluate(component.id, layer["parameters"], events, scene_time_ms,
                             reduced_motion=reduced_motion)
