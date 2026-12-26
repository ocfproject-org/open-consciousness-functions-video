"""Distinct illustrative REBAL flow, not the OCF-EXP-007 authored lesson.

Coordinates are conceptual: X viewer-right, Y toward external viewer facing
subject, Z up. No physical field, prescribed color, breathing or efficacy.
"""
from __future__ import annotations
from dataclasses import dataclass
from fractions import Fraction
import math
from .appearance import AppearanceSpec


class RebalError(ValueError):
    pass


def _bounded(value, low, high, field):
    if type(value) not in (int,float,Fraction) or not low <= value <= high or not math.isfinite(value):
        raise RebalError(f"invalid {field}")
    return float(value)


@dataclass(frozen=True)
class RebalChoices:
    purpose: str = "neutral"
    appearance: AppearanceSpec = AppearanceSpec("energy","abstract-field","translucent","smooth")
    direction: str = "right-to-left"
    radius_personal: float = 1.0
    flow_period_ms: int = 12000
    spiral_turns: float = 1.0
    flow_enabled: bool = True

    def __post_init__(self):
        if self.purpose not in ("neutral","protection","healing"):
            raise RebalError("unknown optional visual purpose")
        if not isinstance(self.appearance,AppearanceSpec) or (self.appearance.kind,self.appearance.style) != ("energy","abstract-field"):
            raise RebalError("distinct REBAL requires explicit abstract-field appearance")
        if self.direction not in ("right-to-left","left-to-right"):
            raise RebalError("unknown spiral direction")
        object.__setattr__(self,"radius_personal",_bounded(self.radius_personal,1,4,"illustrative extent"))
        object.__setattr__(self,"spiral_turns",_bounded(self.spiral_turns,.5,3,"illustrative spiral turns"))
        if type(self.flow_period_ms) is not int or not 8000 <= self.flow_period_ms <= 120000 or type(self.flow_enabled) is not bool:
            raise RebalError("invalid illustrative flow clock or enable")

    @property
    def color(self):
        if self.appearance.color_rgb is not None:
            return self.appearance.color_rgb
        # Optional illustrative suggestions only. No required meaning.
        return {"neutral":None,"protection":(1.,1.,1.),"healing":(.55,.22,.85)}[self.purpose]


def rebal_path_point(progress: int | float | Fraction, choices: RebalChoices) -> dict:
    """Closed illustrative path, crown out → outside down → feet → inner return."""
    p = _bounded(progress,0,1,"path progress")
    if not isinstance(choices,RebalChoices):
        raise RebalError("invalid illustrative choices")
    extent = choices.radius_personal
    height = extent*1.15
    sign = -1 if choices.direction == "right-to-left" else 1
    if p < .15:
        t = p/.15; radial=.65*extent*t; z=1+(height-1)*t; angle=0; segment="crown-out"
    elif p < .75:
        t=(p-.15)/.6; radial=extent*(.65+.35*math.sin(math.pi*t));z=height*(1-2*t)
        angle=sign*2*math.pi*choices.spiral_turns*t;segment="outside-down"
    elif p < .9:
        t=(p-.75)/.15;radial=.65*extent*(1-t);z=-height+(height-1)*t
        angle=sign*2*math.pi*choices.spiral_turns;segment="feet-return"
    else:
        t=(p-.9)/.1;radial=0;z=-1+2*t;angle=0;segment="inner-return"
    # Exact endpoints and stage joins are normalized, no accumulated clock.
    if p == 0 or p == 1:
        z = 1.0
    return {"segment":segment,"x":radial*math.sin(angle),"y":radial*math.cos(angle),"z":z}


def rebal_pose(source_ms: int | float | Fraction, choices: RebalChoices, *, reduced_motion: bool = False) -> dict:
    _bounded(source_ms,0,7_200_000,"illustrative source time")
    if not isinstance(choices,RebalChoices) or type(reduced_motion) is not bool:
        raise RebalError("invalid illustrative choices or motion mode")
    phase = 0.0 if reduced_motion or not choices.flow_enabled else float((source_ms%choices.flow_period_ms)/choices.flow_period_ms)
    return {"source_variant":"rebal-distinct-symbolic", "provider_admission":"source-only-no-renderer-admitted",
            "color_rgb":None if choices.color is None else list(choices.color),"direction":choices.direction,
            "viewpoint":"external-front-view-X-viewer-right-Y-forward-Z-up", "flow_phase":phase,
            "radius_personal":choices.radius_personal,"spiral_turns":choices.spiral_turns,
            "flow_enabled":choices.flow_enabled,"purpose":choices.purpose,"appearance":choices.appearance.to_dict(),
            "path_point":rebal_path_point(phase,choices),"reduced_motion":reduced_motion,"symbolic_only":True}
