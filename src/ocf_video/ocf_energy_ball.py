"""Owner-reviewed OCF-EXP-007 symbolic Energy Ball source mapping.

A separate source-only variant, not the generic handheld ball/REBAL and not a
renderer or mental-state detector. No source audio, narration or timing guessed.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from fractions import Fraction
import math
from types import MappingProxyType
from typing import Literal, Mapping

SOURCE_COMMIT = "a1771a505e84324eb923080ac95fd035c169744b"
SOURCE_BLOBS = MappingProxyType({
    "function": "239c1e7b01cd2c4e4cc8809d5b6a260736d764b0",
    "documentation": "c803405c6c899f3745fb59722ee038c31ad63f43",
    "lesson_stage": "ad00e0cfd39a6c57c5dd9620844b458cec894a11",
    "reminder_stage": "cc9c3c2fa7e76a71b8f46d3c2210ada4bf49bfd7",
    "reminder_locale": "fbc248861fe7fdbfaa547557dc00dc7f33d750ba",
    "reminder_pacing_base": "3b7214c98f04610174026c97321a524eb19fdf8c",
})
ADMISSION = "source-only-ocf-exp-007-no-renderer-admitted"
SAMPLE_RATE = 48_000
HEART_SEED_RADIUS = .08
MAX_RADIUS = 4.0  # Illustration coordinate limit, not a listener limit.
MAX_ROTATION = 6.0  # Gentle visual tier only; no prescribed mental speed.
Appearance = Literal["visible", "transparent", "none"]
Quality = Literal["unspecified", "chosen", "healing-restoration", "protection-balance"]


class EnergyBallError(ValueError):
    pass


def _bounded(value, lower, upper, name):
    if type(value) not in (int, float, Fraction) or not lower <= value <= upper or not math.isfinite(value):
        raise EnergyBallError(f"invalid {name}")
    return float(value)


def _appearance(value, color):
    if value not in ("visible", "transparent", "none"):
        raise EnergyBallError("unknown illustrative appearance")
    if color is not None:
        if not isinstance(color, tuple) or len(color) != 3:
            raise EnergyBallError("illustrative color is an RGB tuple or None")
        for channel in color:
            _bounded(channel, 0, 1, "RGB channel")


@dataclass(frozen=True)
class BallChoices:
    radius_personal: float = 1.0
    appearance: Appearance = "transparent"
    color_rgb: tuple[float, float, float] | None = None
    rotation_turns_per_min: float = .6
    quality: Quality = "unspecified"

    def __post_init__(self):
        object.__setattr__(self,"radius_personal",_bounded(self.radius_personal, 1, MAX_RADIUS, "illustrative whole-body extent"))
        object.__setattr__(self,"rotation_turns_per_min",_bounded(self.rotation_turns_per_min, 0, MAX_ROTATION, "illustrative rotation"))
        _appearance(self.appearance, self.color_rgb)
        if self.color_rgb is not None:
            object.__setattr__(self,"color_rgb",tuple(float(x) for x in self.color_rgb))
        if self.quality not in ("unspecified", "chosen", "healing-restoration", "protection-balance"):
            raise EnergyBallError("unknown symbolic quality")


@dataclass(frozen=True)
class BallState:
    """A symbolic application identity, not an actual listener state."""
    application_id: int | None = None
    applications_started: int = 0
    choices: BallChoices = BallChoices()
    learned_available: bool = False

    def __post_init__(self):
        if type(self.applications_started) is not int or self.applications_started < 0:
            raise EnergyBallError("invalid application count")
        if self.application_id is not None and (type(self.application_id) is not int
                or self.application_id < 1 or self.application_id != self.applications_started):
            raise EnergyBallError("invalid current application identity")
        if not isinstance(self.choices, BallChoices) or type(self.learned_available) is not bool:
            raise EnergyBallError("invalid symbolic state")

    @property
    def active(self) -> bool:
        return self.application_id is not None


# Instructions and unrelated lifecycle events are never deliberate use.
PASSIVE_EVENTS = frozenset(("hear_inflate", "read_inflate", "hear_deflate", "read_deflate",
                            "hear_energize", "access_close", "sleep_entry", "wake", "closer", "playback_end"))


def apply_lifecycle(state: BallState, event: str, *, choices: BallChoices | None = None) -> BallState:
    """Pure deliberate-action model; the caller explicitly chooses the action.

    No narration or player event invokes any cue. A renewed application stays
    exactly the same; explicit adjustment is a separate operation. Learned
    availability is caller-declared and never revoked by withdrawal.
    """
    if not isinstance(state, BallState) or not isinstance(event, str):
        raise EnergyBallError("invalid lifecycle input")
    if event != "adjust" and choices is not None:
        raise EnergyBallError("choices belong only to deliberate adjustment")
    if event in PASSIVE_EVENTS:
        return state
    if event == "deliberate_inflate":
        if state.active:
            return state
        return replace(state, application_id=state.applications_started + 1,
                       applications_started=state.applications_started + 1,
                       choices=replace(state.choices, radius_personal=1.0))
    if event == "deliberate_deflate":
        return replace(state, application_id=None) if state.active else state
    if event == "adjust" and state.active and isinstance(choices, BallChoices):
        return replace(state, choices=choices)
    raise EnergyBallError("unknown or inapplicable deliberate action")


@dataclass(frozen=True)
class LessonChoices:
    """Explicit optional illustrative choices, never requirements for listeners."""
    healing: BallChoices = BallChoices()
    initial_appearance: Appearance = "transparent"
    initial_color_rgb: tuple[float, float, float] | None = None
    healing_post_radius: float | None = None
    withdraw_between: bool = False
    protection: BallChoices | None = None
    protection_space_radius: float | None = None

    def __post_init__(self):
        if not isinstance(self.healing, BallChoices) or self.protection is not None and not isinstance(self.protection, BallChoices):
            raise EnergyBallError("invalid illustrative choices")
        _appearance(self.initial_appearance, self.initial_color_rgb)
        if self.initial_color_rgb is not None:
            object.__setattr__(self,"initial_color_rgb",tuple(float(x) for x in self.initial_color_rgb))
        if type(self.withdraw_between) is not bool:
            raise EnergyBallError("withdrawal choice must be explicit boolean")
        if self.healing_post_radius is not None:
            object.__setattr__(self,"healing_post_radius",_bounded(self.healing_post_radius, 1, MAX_RADIUS, "optional healing extent"))
        if self.protection_space_radius is not None:
            post_healing = self.healing_post_radius if self.healing_post_radius is not None else self.healing.radius_personal
            current = self.protection.radius_personal if self.protection is not None else (1 if self.withdraw_between else post_healing)
            object.__setattr__(self,"protection_space_radius",_bounded(self.protection_space_radius, current, MAX_RADIUS, "optional expanded protection extent"))


@dataclass(frozen=True)
class Stage:
    id: str
    narration_key: str | None
    pause_ms: int
    meaning: str


# Exact source stage IDs and narration references, not duplicated script text.
LESSON = (
    Stage("detailed", "guided-first", 5000, "heart-center-small-sun"),
    Stage("healing-2", "guided-healing-2", 5000, "whole-body-surrounding-sphere"),
    Stage("healing-3", "guided-healing-3", 5000, "optional-enlarge-all-directions"),
    Stage("healing-4", "guided-healing-4", 5000, "chosen-smooth-rotation"),
    Stage("healing-5", "guided-healing-5", 5000, "optional-appearance-color-or-none"),
    Stage("healing-6", "guided-healing-6", 5000, "optional-open-or-concentrated-extent"),
    Stage("healing-start", "guided-healing-start", 60000, "healing-restoration-practice"),
    Stage("withdrawal", "guided-withdrawal", 10000, "optional-whole-withdrawal-or-retention"),
    Stage("rehearsal", "guided-second", 5000, "fresh-if-withdrawn-otherwise-same-ball"),
    Stage("protection-2", "guided-protection-2", 5000, "protection-balance-intention"),
    Stage("protection-3", "guided-protection-3", 5000, "independent-extent-color-quality"),
    Stage("protection-4", "guided-protection-4", 5000, "optional-surround-chosen-space"),
    Stage("protection-start", "guided-protection-start", 60000, "protection-balance-practice"),
    Stage("continuation", "guided-continuation", 5000, "retain-chosen-state"),
)
REMINDER = (
    Stage("begin", "hplus.optional.energy-ball.v3.begin", 0, "hear-cue-not-invocation"),
    Stage("practice", None, 15000, "optional-deliberate-establish-or-renew"),
    Stage("complete", "hplus.optional.energy-ball.v3.complete", 3000, "optional-deliberate-withdraw-or-retain"),
)


def authored_plan(variant: Literal["lesson", "reminder"]) -> dict:
    """Unresolved authoring contract. No measured audio claimed or guessed."""
    if variant not in ("lesson", "reminder"):
        raise EnergyBallError("unknown canonical variant")
    stages = LESSON if variant == "lesson" else REMINDER
    prefix = "hplus.function.ocf-exp-007." if variant == "lesson" else ""
    return {"variant": variant, "function_id": "OCF-EXP-007", "provider_admission": ADMISSION,
            "source_commit": SOURCE_COMMIT, "source_blobs": dict(SOURCE_BLOBS),
            "stage_template": ("OCF-TPL-STAGE-HPLUS-ENERGY-BALL-LEARN-002" if variant == "lesson"
                               else "OCF-TPL-STAGE-HPLUS-ENERGY-BALL-003"),
            "sample_rate": SAMPLE_RATE, "timing_status": "unresolved-measured-speech-required", "source_clock": None,
            "stages": [{"id": stage.id, "narration_key": prefix + stage.narration_key if stage.narration_key else None,
                        "meaning": stage.meaning, "anchor": "speech-end" if stage.narration_key else "previous-speech-end",
                        "authored_pause_ms": stage.pause_ms, "speech_duration_samples": None,
                        "source_start_sample": None, "speech_end_sample": None, "source_end_sample": None}
                       for stage in stages]}


def resolve_measured_plan(variant: Literal["lesson", "reminder"], measurements: Mapping[str, tuple[int, int]]) -> dict:
    """Bind caller-supplied measured 48kHz start/end speech samples, fail closed.

    Inputs must reflect actual source narration measurement; this adapter does
    not independently listen or verify that measurement. No guessed durations.
    Stage speech-end pause boundaries remain exact including fractional ms.
    """
    plan = authored_plan(variant)
    expected = {stage["id"] for stage in plan["stages"] if stage["narration_key"]}
    if not isinstance(measurements, Mapping) or set(measurements) != expected:
        raise EnergyBallError("complete exact measured stage identity required")
    next_sample = None
    for stage in plan["stages"]:
        ident = stage["id"]
        if stage["narration_key"]:
            pair = measurements[ident]
            if not isinstance(pair, tuple) or len(pair) != 2 or any(type(x) is not int for x in pair):
                raise EnergyBallError("speech measurements require integer sample pairs")
            start, speech_end = pair
            if not 0 <= start < speech_end <= 345_600_000:
                raise EnergyBallError("speech samples out of bounds")
            if next_sample is not None and start != next_sample:
                raise EnergyBallError("measured stage gap or overlap violates authored anchor")
        else:
            start = speech_end = next_sample
        end = speech_end + stage["authored_pause_ms"] * SAMPLE_RATE // 1000
        if end > 345_600_000:
            raise EnergyBallError("measured source clock exceeds bounds")
        stage.update(source_start_sample=start, speech_end_sample=speech_end, source_end_sample=end,
                     speech_duration_samples=speech_end-start)
        next_sample = end
    plan.update(timing_status="caller-supplied-measured-speech-bound", source_clock={
        "start_sample":plan["stages"][0]["source_start_sample"], "end_sample":next_sample,
        "sample_count":next_sample-plan["stages"][0]["source_start_sample"]})
    return plan


def lesson_pose(stage_id: str, progress: int | float | Fraction, choices: LessonChoices, *,
                reduced_motion: bool = False, visual_stage_duration_ms: int | None = None,
                rotation_origin_turns: float = 0.0) -> dict:
    """Pure illustrative pose at normalized stage progress; not source timing.

    An explicit illustrative stage duration and prior cumulative phase allow
    smooth deterministic spin across variable-rate stages. No duration guessed.
    """
    if not isinstance(stage_id, str) or stage_id not in {stage.id for stage in LESSON} or not isinstance(choices, LessonChoices):
        raise EnergyBallError("unknown lesson stage or choices")
    p = _bounded(progress, 0, 1, "stage progress")
    if type(reduced_motion) is not bool:
        raise EnergyBallError("reduced motion must be boolean")
    if visual_stage_duration_ms is not None and (type(visual_stage_duration_ms) is not int or not 1 <= visual_stage_duration_ms <= 7_200_000):
        raise EnergyBallError("illustrative duration must be explicit integer milliseconds")
    origin = _bounded(rotation_origin_turns, 0, 1_000_000, "rotation origin")
    # Reduced motion freezes each active representative pose; exact completion
    # remains at the authored endpoint. This does not modify user choices.
    q = (.5 if 0 < p < 1 else p) if reduced_motion else p
    ease = q*q*(3-2*q)
    h = choices.healing
    post = choices.healing_post_radius if choices.healing_post_radius is not None else h.radius_personal
    protected = choices.protection
    inherited = 1.0 if choices.withdraw_between else post
    near = protected.radius_personal if protected is not None else inherited
    far = choices.protection_space_radius if choices.protection_space_radius is not None else near
    second_rate = protected.rotation_turns_per_min if protected is not None else h.rotation_turns_per_min
    rate0 = rate1 = h.rotation_turns_per_min
    radius0 = radius1 = post
    appearance, color, quality = h.appearance, h.color_rgb, h.quality
    application = 1
    phase, intention = "established", "unspecified"
    if stage_id == "detailed":
        radius0 = radius1 = HEART_SEED_RADIUS; rate0 = rate1 = 0
        appearance, color, quality = choices.initial_appearance, choices.initial_color_rgb, "unspecified"
        phase = "heart-seed"
    elif stage_id == "healing-2":
        radius0, radius1 = HEART_SEED_RADIUS, 1.0; rate0 = rate1 = 0
        appearance, color, quality = choices.initial_appearance, choices.initial_color_rgb, "unspecified"
        phase = "forming" if p < 1 else "established"
    elif stage_id == "healing-3":
        radius0, radius1 = 1.0, h.radius_personal; rate0 = rate1 = 0
        appearance, color, quality = choices.initial_appearance, choices.initial_color_rgb, "unspecified"
    elif stage_id == "healing-4":
        radius0 = radius1 = h.radius_personal; rate0 = 0
        appearance, color, quality = choices.initial_appearance, choices.initial_color_rgb, "unspecified"
    elif stage_id == "healing-5":
        radius0 = radius1 = h.radius_personal
        if p == 0:
            appearance, color, quality = choices.initial_appearance, choices.initial_color_rgb, "unspecified"
    elif stage_id == "healing-6":
        radius0, radius1 = h.radius_personal, post
    elif stage_id == "healing-start":
        intention = "healing-restoration"
    elif stage_id == "withdrawal":
        intention = "healing-restoration"
        if choices.withdraw_between:
            radius1 = 0.0; rate1 = 0
            phase = "withdrawing" if p < 1 else "withdrawn"
            if p == 1:
                application = None
    else:
        application = 2 if choices.withdraw_between else 1
        intention = "protection-balance"
        if stage_id == "rehearsal":
            radius0, radius1 = (HEART_SEED_RADIUS, 1.0) if choices.withdraw_between else (post, post)
            rate0 = 0 if choices.withdraw_between else h.rotation_turns_per_min
            rate1 = second_rate
            if choices.withdraw_between and p < 1:
                phase = "forming"
        else:
            if protected is not None:
                appearance, color, quality = protected.appearance, protected.color_rgb, protected.quality
            rate0 = rate1 = second_rate
            if stage_id == "protection-2":
                radius0 = radius1 = inherited
            elif stage_id == "protection-3":
                radius0, radius1 = inherited, near
            elif stage_id == "protection-4":
                radius0, radius1 = near, far
            else:
                radius0 = radius1 = far
    radius = radius0 + (radius1-radius0)*ease
    rotation = rate0 + (rate1-rate0)*ease
    turns = None
    if visual_stage_duration_ms is not None:
        # Integral of smoothstep over p is p³ - p⁴/2. Explicit clock only.
        turns = origin if reduced_motion else origin + visual_stage_duration_ms / 60000 * (rate0*p + (rate1-rate0)*(p**3-p**4/2))
    return {"source_variant":"ocf-exp-007-canonical", "provider_admission":ADMISSION,
            "stage_id":stage_id, "progress":p, "phase":phase, "center":"heart-center",
            "shape":"surrounding-sphere", "application_id":application,
            "applications_started":2 if application == 2 else 1, "radius_personal":radius,
            "whole_body_surrounded":radius >= 1 and application is not None,
            "appearance":appearance, "color_rgb":None if color is None else list(color),
            "rotation_turns_per_min":rotation, "rotation_phase_turns":turns,
            "intention":intention, "quality":quality, "reduced_motion":reduced_motion,
            "symbolic_only":True, "normal_breathing_optional_aids_only":True}


def pose_at_sample(plan: Mapping, source_sample: int, choices: LessonChoices, *, reduced_motion: bool = False) -> dict:
    """Stage-level illustration bound to supplied measured speech, not word cues.

    During a measured spoken entry the opening pose holds; the authored
    post-speech pause carries the optional illustrative transition. This is
    an explicit visual convention, not a claim of word-level alignment or
    required mental timing. Spin continues on the exact sample clock.
    """
    if not isinstance(plan, Mapping) or plan.get("variant") != "lesson" or plan.get("timing_status") != "caller-supplied-measured-speech-bound":
        raise EnergyBallError("resolved canonical lesson measurements required")
    if not isinstance(choices, LessonChoices) or type(reduced_motion) is not bool or type(source_sample) is not int:
        raise EnergyBallError("invalid measured pose input")
    try:
        measurements = {stage["id"]:(stage["source_start_sample"],stage["speech_end_sample"])
                        for stage in plan["stages"]}
        expected = resolve_measured_plan("lesson", measurements)
    except (KeyError, TypeError, AttributeError) as exc:
        raise EnergyBallError("invalid measured plan record") from exc
    if expected != plan or not expected["source_clock"]["start_sample"] <= source_sample < expected["source_clock"]["end_sample"]:
        raise EnergyBallError("invalid measured plan or sample outside source clock")
    turns = 0.0
    for stage in expected["stages"]:
        ident = stage["id"]
        begin = lesson_pose(ident, 0, choices, reduced_motion=reduced_motion)
        finish = lesson_pose(ident, 1, choices, reduced_motion=reduced_motion)
        rate0, rate1 = begin["rotation_turns_per_min"], finish["rotation_turns_per_min"]
        speech_samples = stage["speech_duration_samples"]
        pause_samples = stage["source_end_sample"] - stage["speech_end_sample"]
        if source_sample >= stage["source_end_sample"]:
            if not reduced_motion:
                turns += (rate0*speech_samples + (rate0+rate1)*pause_samples/2) / (SAMPLE_RATE*60)
            continue
        if source_sample < stage["speech_end_sample"]:
            state = begin
            part = "speech"
            if not reduced_motion:
                turns += rate0*(source_sample-stage["source_start_sample"])/(SAMPLE_RATE*60)
        else:
            part = "authored-pause"
            progress = Fraction(source_sample-stage["speech_end_sample"], pause_samples)
            state = lesson_pose(ident, progress, choices, reduced_motion=reduced_motion)
            if not reduced_motion:
                p = float(progress)
                turns += (rate0*speech_samples + pause_samples*(rate0*p+(rate1-rate0)*(p**3-p**4/2))) / (SAMPLE_RATE*60)
        return {**state, "source_sample":source_sample, "stage_part":part, "rotation_phase_turns":turns,
                "timing_status":"caller-supplied-measured-speech-bound"}
    raise EnergyBallError("uncovered measured sample")


def reminder_state(stage_id: str, state: BallState, *, deliberate_action: str | None = None) -> BallState:
    """Reminder prompts do not act; only caller's explicit symbolic action does."""
    if not isinstance(stage_id,str) or stage_id not in {stage.id for stage in REMINDER} or not isinstance(state, BallState):
        raise EnergyBallError("invalid reminder stage or state")
    if deliberate_action is None:
        return state
    if deliberate_action not in ("deliberate_inflate", "deliberate_deflate"):
        raise EnergyBallError("reminder action must be explicitly deliberate")
    return apply_lifecycle(state, deliberate_action)
