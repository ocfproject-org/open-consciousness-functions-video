"""Original, renderer-neutral preparation primitives for M2.

States are illustrative, not a physical/medical model. No narration, audio or
external assets are reproduced. Event duration is authored; no internal timer.
Keep this module independent of the M1 registry until the renderer is admitted.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import math
from typing import Mapping, Sequence


class PracticeError(ValueError):
    pass


BOX_COMPONENTS = frozenset(("energy_conversion_box", "transmutation_box"))
ENERGY_COMPONENTS = frozenset(("energy_ball", "rebal"))
MAX_MS = 7_200_000


@dataclass(frozen=True)
class Action:
    id: str
    at_ms: int
    duration_ms: int
    action: str


def _finite(value: object, lower: float, upper: float, field: str) -> float:
    if type(value) not in (int, float, Fraction) or not lower <= value <= upper or not math.isfinite(value):
        raise PracticeError(f"invalid {field}")
    return float(value)


def _params(component: str, parameters: Mapping) -> dict:
    if not isinstance(component, str):
        raise PracticeError("unknown practice component")
    if not isinstance(parameters, Mapping):
        raise PracticeError("practice parameters must be a mapping")
    if component in BOX_COMPONENTS:
        if set(parameters) != {"style"} or parameters["style"] not in ("wood", "stone", "neutral"):
            raise PracticeError("unknown box style or parameter")
    elif component in ENERGY_COMPONENTS:
        if set(parameters) != {"style", "flow_period_ms", "minimum_scale", "maximum_scale"}:
            raise PracticeError("unexpected energy visualization parameter")
        if parameters["style"] not in ("abstract", "silhouette"):
            raise PracticeError("unknown energy visual style")
        if type(parameters["flow_period_ms"]) is not int:
            raise PracticeError("flow period must be integral milliseconds")
        _finite(parameters["flow_period_ms"], 8000, 120000, "flow period")
        small = _finite(parameters["minimum_scale"], .1, .75, "minimum scale")
        large = _finite(parameters["maximum_scale"], .5, 2.0, "maximum scale")
        if small >= large:
            raise PracticeError("minimum scale must be less than maximum")
    else:
        raise PracticeError("unknown practice component")
    return dict(parameters)


def validate(component: str, parameters: Mapping, events: Sequence[Mapping]) -> tuple[Action, ...]:
    """Fail closed on unknown, overlapping, or impossible authored actions."""
    _params(component, parameters)
    if not isinstance(events, (list, tuple)) or not 1 <= len(events) <= 64:
        raise PracticeError("expected one to 64 practice events")
    actions = []
    ids = set()
    for event in events:
        if not isinstance(event, Mapping) or not {"id", "at_ms", "duration_ms", "action", "parameters"} <= set(event):
            raise PracticeError("invalid practice event")
        eid, start, length, name = (event[k] for k in ("id", "at_ms", "duration_ms", "action"))
        if not isinstance(eid, str) or not eid or eid in ids or len(eid) > 64:
            raise PracticeError("duplicate or invalid event id")
        if type(start) is not int or type(length) is not int or start < 0 or length < 1000 or start + length > MAX_MS:
            raise PracticeError("invalid practice source interval")
        if not isinstance(event["parameters"], Mapping) or event["parameters"]:
            raise PracticeError("practice event overrides are not supported")
        if not isinstance(name, str):
            raise PracticeError("invalid practice action")
        ids.add(eid)
        actions.append(Action(eid, start, length, name))
    actions.sort(key=lambda ev: (ev.at_ms, ev.id))
    end, opened, expanded, placements = 0, False, False, 0
    for ev in actions:
        if ev.at_ms < end:
            raise PracticeError("overlapping practice actions")
        end = ev.at_ms + ev.duration_ms
        if component in BOX_COMPONENTS:
            if ev.action == "open" and not opened:
                opened = True
            elif ev.action == "place" and opened and placements < 12:
                placements += 1
            elif ev.action == "close" and opened:
                opened = False
            elif ev.action != "settle":
                raise PracticeError("invalid box action order")
        else:
            if ev.action == "expand" and not expanded:
                expanded = True
            elif ev.action == "contract" and expanded:
                expanded = False
            elif ev.action == "circulate" and component == "rebal" and expanded:
                pass
            elif ev.action not in ("hold", "settle"):
                raise PracticeError("invalid energy action order")
    return tuple(actions)


def evaluate(component: str, parameters: Mapping, events: Sequence[Mapping], source_ms: int | float | Fraction, *, reduced_motion: bool = False) -> dict:
    """Absolute state at source time; seek and pause require no mutable history.

    Reduced motion preserves event boundaries, text/stage and a stable static
    progress illustration (no travel/rotation/pulsing during an action).
    """
    p = _params(component, parameters)
    actions = validate(component, p, events)
    _finite(source_ms, 0, MAX_MS, "source_ms")
    if type(reduced_motion) is not bool:
        raise PracticeError("invalid motion setting")
    box = component in BOX_COMPONENTS
    lid, count, item_travel = 0.0, 0, 0.0
    scale = 0.0 if box else p["minimum_scale"]
    flow_elapsed = 0
    stage, progress, event_id, phase = "ready", 0.0, None, "pending"
    for ev in actions:
        if source_ms < ev.at_ms:
            break
        elapsed = min(ev.duration_ms, source_ms - ev.at_ms)
        q = float(elapsed / ev.duration_ms)
        progress, event_id, stage = q, ev.id, ev.action
        phase = "active" if q < 1 else "settled"
        e = q * q * (3 - 2 * q)
        # Show a representative static pose during a reduced-motion action;
        # semantic completion still occurs at its authored end boundary.
        pose = (1.0 if q == 1 else .5) if reduced_motion else e
        if box:
            item_travel = 0.0
            if stage == "open":
                lid = pose
            elif stage == "close":
                lid = 1 - pose
            elif stage == "place":
                item_travel = pose if q < 1 else 0.0
                count += int(q == 1)
        else:
            lo, hi = p["minimum_scale"], p["maximum_scale"]
            if stage == "expand":
                scale = hi if pose == 1.0 else lo if pose == 0.0 else lo + (hi - lo) * pose
            elif stage == "contract":
                scale = lo if pose == 1.0 else hi if pose == 0.0 else hi - (hi - lo) * pose
            elif stage == "circulate":
                flow_elapsed += elapsed
    result = {"component": component, "component_version": 1, "style": p["style"], "stage": stage,
              "event_id": event_id, "phase": phase, "progress": progress, "reduced_motion": reduced_motion}
    if box:
        result.update(lid_open=lid, items_placed=count, item_travel=item_travel)
    else:
        result.update(scale=scale, flow_phase=0.0 if reduced_motion else float((flow_elapsed % p["flow_period_ms"]) / p["flow_period_ms"]))
    return result
