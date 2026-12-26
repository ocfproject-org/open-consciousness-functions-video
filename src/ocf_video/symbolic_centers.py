"""Separate source-only seven-center visual roadmap; conceptual, not medical.

No canonical OCF narration, anatomy, required colors, timing or renderer. Stable
normalized illustration coordinates allow future desktop/mobile providers.
"""
from __future__ import annotations
from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping

from .appearance import AppearanceSelection, AppearanceSpec

ADMISSION = "source-only-symbolic-centers-no-renderer-admitted"


class CenterError(ValueError):
    pass


@dataclass(frozen=True)
class SymbolicCenter:
    id: str
    label_key: str
    conceptual_reference: str
    position: tuple[float,float,float]


# Normalized illustration coordinates: X viewer-right, Y toward viewer,
# Z up; body silhouette convention -1 feet / +1 crown. These are deliberately
# approximate symbolic references, not anatomical or measurable locations.
CENTERS = MappingProxyType({
    item.id:item for item in (
        SymbolicCenter("chakra-root","chakra_root","base-of-body",(0.,0.,-.60)),
        SymbolicCenter("chakra-sacral","chakra_sacral","lower-torso",(0.,0.,-.36)),
        SymbolicCenter("chakra-solar-plexus","chakra_solar_plexus","upper-abdomen",(0.,0.,-.08)),
        SymbolicCenter("chakra-heart","chakra_heart","center-of-chest",(0.,0.,.22)),
        SymbolicCenter("chakra-throat","chakra_throat","throat",(0.,0.,.48)),
        SymbolicCenter("chakra-third-eye","chakra_third_eye","brow",(0.,0.,.78)),
        SymbolicCenter("chakra-crown","chakra_crown","top-of-head",(0.,0.,1.0)),
    )
})
ORDER = tuple(CENTERS)
DEFAULT_APPEARANCE = AppearanceSpec("energy","abstract-field","neutral","smooth")


@dataclass(frozen=True)
class CenterSelection:
    center_id: str
    appearance: AppearanceSelection

    def __post_init__(self):
        if not isinstance(self.center_id,str) or self.center_id not in CENTERS:
            raise CenterError("unknown symbolic center")
        if (not isinstance(self.appearance,AppearanceSelection) or self.appearance.object_id != self.center_id
                or self.appearance.spec.kind != "energy" or self.appearance.spec.style != "abstract-field"):
            raise CenterError("center selection requires its stable energy-object identity")

    @classmethod
    def default(cls,center_id: str) -> CenterSelection:
        if not isinstance(center_id,str) or center_id not in CENTERS:
            raise CenterError("unknown symbolic center")
        return cls(center_id,AppearanceSelection(center_id,DEFAULT_APPEARANCE))

    def with_appearance(self,spec: AppearanceSpec) -> CenterSelection:
        return CenterSelection(self.center_id,self.appearance.with_spec(spec))

    def to_dict(self) -> dict:
        return {"center_id":self.center_id,"appearance":self.appearance.to_dict()}

    @classmethod
    def from_mapping(cls,value: Mapping) -> CenterSelection:
        if not isinstance(value,Mapping) or set(value)!={"center_id","appearance"}:
            raise CenterError("invalid saved center selection")
        return cls(value["center_id"],AppearanceSelection.from_mapping(value["appearance"]))


@dataclass(frozen=True)
class CenterSequence:
    mode: str
    centers: tuple[CenterSelection,...]
    hold_ms: tuple[int,...] | None = None

    def __post_init__(self):
        if self.mode not in ("individual","progressive") or not isinstance(self.centers,tuple) or not 1 <= len(self.centers) <= 7:
            raise CenterError("invalid symbolic sequence mode or size")
        if any(not isinstance(item,CenterSelection) for item in self.centers):
            raise CenterError("invalid center selection")
        ids=tuple(item.center_id for item in self.centers)
        if self.mode=="individual" and len(ids)!=1:
            raise CenterError("individual mode requires one selected center")
        if len(set(ids))!=len(ids) or tuple(sorted(ids,key=ORDER.index))!=ids:
            raise CenterError("progressive centers require unique bottom-to-top order")
        if self.hold_ms is not None:
            if (not isinstance(self.hold_ms,tuple) or len(self.hold_ms)!=len(ids)
                    or any(type(ms) is not int or not 1<=ms<=7_200_000 for ms in self.hold_ms)
                    or sum(self.hold_ms)>7_200_000):
                raise CenterError("explicit authored visual holds out of bounds")

    @classmethod
    def individual(cls,center_id: str) -> CenterSequence:
        return cls("individual",(CenterSelection.default(center_id),))

    @classmethod
    def progressive(cls) -> CenterSequence:
        return cls("progressive",tuple(CenterSelection.default(ident) for ident in ORDER))

    def to_dict(self) -> dict:
        return {"schema_version":1,"mode":self.mode,"centers":[item.to_dict() for item in self.centers],
                "hold_ms":None if self.hold_ms is None else list(self.hold_ms)}

    @classmethod
    def from_mapping(cls,value: Mapping) -> CenterSequence:
        if (not isinstance(value,Mapping) or set(value)!={"schema_version","mode","centers","hold_ms"}
                or type(value["schema_version"]) is not int or value["schema_version"]!=1
                or not isinstance(value["centers"],list) or not 1 <= len(value["centers"]) <= 7
                or value["hold_ms"] is not None and (not isinstance(value["hold_ms"],list) or len(value["hold_ms"]) != len(value["centers"]))):
            raise CenterError("invalid saved symbolic visual sequence")
        return cls(value["mode"],tuple(CenterSelection.from_mapping(item) for item in value["centers"]),
                   None if value["hold_ms"] is None else tuple(value["hold_ms"]))

    def state_at_index(self,index: int) -> dict:
        if type(index) is not int or not 0<=index<len(self.centers):
            raise CenterError("center index outside sequence")
        selected=self.centers[index];center=CENTERS[selected.center_id]
        return {"provider_admission":ADMISSION,"symbolic_only":True,"mode":self.mode,"index":index,
                "center_id":center.id,"label_key":center.label_key,"conceptual_reference":center.conceptual_reference,
                "position":list(center.position),"viewpoint":"external-front-X-viewer-right-Y-forward-Z-up",
                "appearance":selected.appearance.to_dict(),"appearance_fingerprint":selected.appearance.fingerprint,
                "timing_status":"unresolved-no-authored-timing" if self.hold_ms is None else "explicit-visual-hold-only-no-narration"}

    def state_at_ms(self,source_ms: int) -> dict:
        if self.hold_ms is None:
            raise CenterError("no authored visual timing, select by index")
        if type(source_ms) is not int or not 0<=source_ms<sum(self.hold_ms):
            raise CenterError("source time outside authored visual holds")
        start=0
        for index,hold in enumerate(self.hold_ms):
            if start<=source_ms<start+hold:
                return {**self.state_at_index(index),"source_ms":source_ms,"start_ms":start,"end_ms":start+hold}
            start+=hold
        raise CenterError("uncovered authored visual time")
