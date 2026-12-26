"""Reusable bounded local appearance selection, independent from action clocks.

This source contract is not proof that a visual provider supports all choices.
No path, asset import, executable module, remote resource or arbitrary shader.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from hashlib import sha256
import json
import math
import re
from types import MappingProxyType
from typing import Mapping


class AppearanceError(ValueError):
    pass


ALLOWLIST = MappingProxyType({
    "box": (("classic-chest", "simple-box", "stone-coffer"),
            ("wood", "stone", "metal", "neutral"),
            ("smooth", "wood-grain", "stone-grain", "brushed", "matte")),
    "energy": (("surrounding-sphere", "abstract-field"),
               ("translucent", "soft-light", "neutral"),
               ("smooth", "soft-flow", "subtle-rays")),
    "waterfall": (("natural-falls", "tiered-falls", "sheet-falls"),
                  ("clear-water", "misty-water"),
                  ("smooth", "ripples", "fine-spray")),
})


def _unit(value, field):
    if type(value) not in (int, float) or not 0 <= value <= 1 or not math.isfinite(value):
        raise AppearanceError(f"invalid {field}")
    return 0.0 if value == 0 else float(value)


@dataclass(frozen=True)
class AppearanceSpec:
    kind: str
    style: str
    material: str
    texture: str
    color_rgb: tuple[float, float, float] | None = None
    opacity: float = 1.0
    roughness: float = .5
    texture_strength: float = 0.0

    def __post_init__(self):
        if not isinstance(self.kind, str) or self.kind not in ALLOWLIST:
            raise AppearanceError("unknown appearance kind")
        if any(not isinstance(x, str) or x not in allowed for x, allowed in zip(
            (self.style, self.material, self.texture), ALLOWLIST[self.kind]
        )):
            raise AppearanceError("unknown appearance style, material or texture")
        if self.color_rgb is not None:
            if not isinstance(self.color_rgb, tuple) or len(self.color_rgb) != 3:
                raise AppearanceError("color must be RGB tuple or None")
            object.__setattr__(self, "color_rgb", tuple(_unit(v,"RGB channel") for v in self.color_rgb))
        for field in ("opacity", "roughness", "texture_strength"):
            object.__setattr__(self,field,_unit(getattr(self,field),field))

    @classmethod
    def from_mapping(cls, value: Mapping) -> AppearanceSpec:
        """Strict saved JSON appearance; normalize list RGB, reject all extras."""
        required = {"kind","style","material","texture","color_rgb","opacity","roughness","texture_strength"}
        if not isinstance(value, Mapping) or set(value) != required:
            raise AppearanceError("appearance requires exact declared fields")
        kwargs = dict(value)
        if isinstance(kwargs["color_rgb"], list):
            kwargs["color_rgb"] = tuple(kwargs["color_rgb"])
        return cls(**kwargs)

    def to_dict(self) -> dict:
        return {"kind":self.kind,"style":self.style,"material":self.material,"texture":self.texture,
                "color_rgb":None if self.color_rgb is None else list(self.color_rgb), "opacity":self.opacity,
                "roughness":self.roughness,"texture_strength":self.texture_strength}


@dataclass(frozen=True)
class AppearanceSelection:
    """Persistent logical object identity; appearance can change independently."""
    object_id: str
    spec: AppearanceSpec

    def __post_init__(self):
        if not isinstance(self.object_id,str) or re.fullmatch(r"[a-z][a-z0-9-]{0,63}",self.object_id) is None:
            raise AppearanceError("invalid stable object ID")
        if not isinstance(self.spec,AppearanceSpec):
            raise AppearanceError("invalid appearance specification")

    @classmethod
    def from_mapping(cls, value: Mapping) -> AppearanceSelection:
        if not isinstance(value, Mapping) or set(value) != {"schema_version","object_id","appearance"} or type(value["schema_version"]) is not int or value["schema_version"] != 1:
            raise AppearanceError("unknown saved appearance record")
        return cls(value["object_id"],AppearanceSpec.from_mapping(value["appearance"]))

    def with_spec(self,spec: AppearanceSpec) -> AppearanceSelection:
        if not isinstance(spec,AppearanceSpec) or spec.kind != self.spec.kind:
            raise AppearanceError("cannot change object kind when selecting appearance")
        return replace(self,spec=spec)

    def to_dict(self) -> dict:
        return {"schema_version":1,"object_id":self.object_id,"appearance":self.spec.to_dict()}

    @property
    def fingerprint(self) -> str:
        """Versioned deterministic selection identity, not a render receipt."""
        return sha256(json.dumps(self.to_dict(),sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
