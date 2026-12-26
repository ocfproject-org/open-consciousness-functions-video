"""Deterministic strict M1 authoring-to-runtime compiler."""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
from functools import lru_cache
from importlib.resources import files
import json
import math
from pathlib import Path
import re
import unicodedata

from jsonschema import Draft202012Validator, validators
import yaml

from .registry import RegistryError, validate_action, validate_component


MAX_SOURCE_BYTES = 1024 * 1024
MAX_YAML_EVENTS = 100_000
MAX_YAML_DEPTH = 32


class ValidationError(ValueError):
    """Rejected source or unresolved semantic constraint."""


class _StrictLoader(yaml.SafeLoader):
    """Safe YAML with no implicit timestamps, non-JSON numerics or duplicate keys."""

    def construct_mapping(self, node, deep=False):
        result = {}
        for key_node, value_node in node.value:
            key = self.construct_object(key_node, deep=deep)
            if not isinstance(key, str):
                raise ValidationError("YAML mapping keys must be strings")
            if key in result:
                raise ValidationError(f"duplicate YAML mapping key: {key[:64]!r}")
            result[key] = self.construct_object(value_node, deep=deep)
        return result


# Copy the resolver before changing it. Never mutate PyYAML's global loaders.
_REPLACED_TAGS = {
    f"tag:yaml.org,2002:{name}"
    for name in ("bool", "int", "float", "timestamp", "merge", "null")
}
_StrictLoader.yaml_implicit_resolvers = {
    first: [(tag, pattern) for tag, pattern in rules if tag not in _REPLACED_TAGS]
    for first, rules in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
_StrictLoader.add_implicit_resolver(
    "tag:yaml.org,2002:bool", re.compile(r"^(?:true|false)$"), list("tf")
)
_StrictLoader.add_implicit_resolver(
    "tag:yaml.org,2002:int", re.compile(r"^-?(?:0|[1-9][0-9]*)$"), list("-0123456789")
)
_StrictLoader.add_implicit_resolver(
    "tag:yaml.org,2002:float",
    re.compile(r"^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+(?:[eE][+-]?[0-9]+)?|[eE][+-]?[0-9]+)$"),
    list("-0123456789"),
)
_StrictLoader.add_implicit_resolver(
    "tag:yaml.org,2002:null", re.compile(r"^(?:null)?$"), ["n", ""]
)


def load_source(path: Path) -> dict:
    """Read a bounded, explicitly selected UTF-8 YAML/JSON authoring file.

    Block tags/anchors/aliases before object construction. Use one document,
    strict string keys, JSON-style scalar resolution and a finite node/depth
    budget. This never resolves filesystem or network references from YAML.
    """
    path = Path(path)
    try:
        if not path.is_file():
            raise ValidationError("selected source must be a regular file")
        with path.open("rb") as handle:
            raw = handle.read(MAX_SOURCE_BYTES + 1)
    except OSError as exc:
        raise ValidationError("cannot read selected source file") from exc
    if len(raw) > MAX_SOURCE_BYTES:
        raise ValidationError("source file exceeds 1 MiB")
    try:
        source = raw.decode("utf-8", errors="strict")
        depth = count = documents = 0
        for event in yaml.parse(source, Loader=_StrictLoader):
            count += 1
            if count > MAX_YAML_EVENTS:
                raise ValidationError("YAML event limit exceeded")
            if getattr(event, "anchor", None) is not None or getattr(event, "tag", None) is not None:
                raise ValidationError("explicit YAML tags, anchors and aliases are forbidden")
            if isinstance(event, yaml.events.AliasEvent):
                raise ValidationError("YAML aliases are forbidden")
            if isinstance(event, yaml.events.DocumentStartEvent):
                documents += 1
                if documents > 1:
                    raise ValidationError("only one YAML document is allowed")
            if isinstance(event, (yaml.events.MappingStartEvent, yaml.events.SequenceStartEvent)):
                depth += 1
                if depth > MAX_YAML_DEPTH:
                    raise ValidationError("YAML nesting limit exceeded")
            elif isinstance(event, (yaml.events.MappingEndEvent, yaml.events.SequenceEndEvent)):
                depth -= 1
        value = yaml.load(source, Loader=_StrictLoader)
    except UnicodeError as exc:
        raise ValidationError("source must be UTF-8") from exc
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        where = f" at line {mark.line + 1}, column {mark.column + 1}" if mark else ""
        raise ValidationError(f"invalid YAML{where}") from exc
    except (OverflowError, ValueError) as exc:
        if isinstance(exc, ValidationError):
            raise
        raise ValidationError("invalid or overflowing numeric value") from exc
    if not isinstance(value, dict):
        raise ValidationError("source root must be a mapping")
    _validate_json_values(value)
    return value


def _validate_json_values(value: object) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            if not isinstance(key, str):
                raise ValidationError("source mapping keys must be strings")
            _validate_json_values(child)
    elif isinstance(value, list):
        for child in value:
            _validate_json_values(child)
    elif isinstance(value, float):
        if not math.isfinite(value):
            raise ValidationError("non-finite numeric values are forbidden")
    elif not isinstance(value, (str, int, bool, type(None))):
        raise ValidationError("non-JSON source value")


# JSON Schema mathematical integers may include values like 30.0.
# Authoring milliseconds, seed, and FPS fields require actual integers.
_StrictValidator = validators.extend(
    Draft202012Validator,
    type_checker=Draft202012Validator.TYPE_CHECKER.redefine(
        "integer", lambda _checker, value: type(value) is int
    ),
)


@lru_cache(maxsize=2)
def _validator(name: str) -> Draft202012Validator:
    schema = json.loads(files("ocf_video").joinpath("schemas", name).read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return _StrictValidator(schema)


def _validate_schema(value: dict, name: str) -> None:
    errors = sorted(
        _validator(name).iter_errors(value),
        key=lambda error: (tuple(str(item) for item in error.absolute_path), str(error.validator)),
    )
    if errors:
        error = errors[0]
        location = "$" + "".join(
            f"[{part}]" if isinstance(part, int) else f".{str(part)[:64]!r}"
            for part in error.absolute_path
        )
        # Report the rule and path, not arbitrary authored text.
        raise ValidationError(f"{location}: {error.validator} schema constraint failed")


def canonical_json(value: dict) -> str:
    """Canonical UTF-8 JSON text (without a trailing newline)."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _fps(value: int | dict) -> Fraction:
    fps = Fraction(value) if isinstance(value, int) else Fraction(value["numerator"], value["denominator"])
    if not 1 <= fps <= 60:
        raise ValidationError("$.render.fps: rational FPS must be between 1 and 60")
    return fps


def _ceil(value: Fraction) -> int:
    return -(-value.numerator // value.denominator)


def frame_boundary(at_ms: int, fps: Fraction) -> int:
    """First frame whose timestamp falls on or after an absolute integer ms."""
    return _ceil(Fraction(at_ms, 1000) * fps)


def frame_time_ms(frame: int, fps: Fraction) -> Fraction:
    """Exact absolute timestamp of a frame."""
    return Fraction(frame * 1000, 1) / fps


def _bounds(start: int, end: int, fps: Fraction, sample_rate: int) -> dict:
    return {
        "start_frame": frame_boundary(start, fps),
        "end_frame": frame_boundary(end, fps),
        "start_sample": start * sample_rate // 1000,
        "end_sample": end * sample_rate // 1000,
    }


def _unique(seen: set[str], value: str, location: str) -> None:
    if value in seen:
        raise ValidationError(f"{location}: duplicate ID {value}")
    seen.add(value)


def _sorted_events(events: list[dict]) -> list[dict]:
    return sorted(events, key=lambda event: (event["at_ms"], event.get("priority", 0), event["id"]))


def _validate_text(locale: dict, required: set[str]) -> None:
    translations = locale["translations"]
    missing, extra = required - set(translations), set(translations) - required
    if missing or extra:
        raise ValidationError(
            f"locale key parity failed (missing={len(missing)} {sorted(missing)[:8]}, "
            f"extra={len(extra)} {sorted(extra)[:8]})"
        )
    for key, value in translations.items():
        if not value.strip() or any(unicodedata.category(char) in ("Cc", "Cs") for char in value):
            raise ValidationError(f"translations.{key}: expected nonblank, single-line text")
    pronunciation = locale.get("pronunciation_notes", {})
    if set(pronunciation) - required:
        raise ValidationError("pronunciation_notes references unknown translation key")
    for text in pronunciation.values():
        if not text.strip() or any(unicodedata.category(char) in ("Cc", "Cs") for char in text):
            raise ValidationError("pronunciation_notes requires nonblank, single-line text")


def _read_locale(path: Path, required: set[str], default_locale: str) -> dict:
    selected = load_source(path)
    _validate_schema(selected, "locale-v1.json")
    _validate_text(selected, required)
    if selected["locale"] != default_locale:
        # Canonical sibling name is a fixed validated locale ID, not an arbitrary
        # path drawn from untrusted session/locale content.
        canonical_path = path.with_name(f"{default_locale}.yaml")
        if canonical_path.is_symlink():
            raise ValidationError("canonical locale sibling cannot be a symbolic link")
        canonical = load_source(canonical_path)
        _validate_schema(canonical, "locale-v1.json")
        _validate_text(canonical, required)
        if canonical["locale"] != default_locale or canonical["canonical_revision"] != selected["canonical_revision"]:
            raise ValidationError("locale canonical revision or identity mismatch")
    return selected


def compile_session(session_path: Path, locale_path: Path) -> dict:
    """Compile one source session and complete locale to canonical JSON data."""
    source = load_source(Path(session_path))
    _validate_schema(source, "session-v1.json")
    fps = _fps(source["render"]["fps"])
    if source["render"].get("style") == "cinematic-matte-v1" and (
        source["render"]["width"], source["render"]["height"]
    ) not in {(1280, 720), (1920, 1080)}:
        raise ValidationError("$.render: cinematic-matte-v1 requires native 1280x720 or 1920x1080")
    sample_rate = source["audio"]["sample_rate"]
    duration = source["duration_ms"]
    scene_ids: set[str] = set()
    event_ids: set[str] = set()
    narration_ids: set[str] = set()
    required_text_keys = {source["title_key"]}
    captions = []
    compiled = deepcopy(source)
    compiled["render"]["fps"] = {"numerator": fps.numerator, "denominator": fps.denominator}
    compiled["clock"] = {
        "frame_count": frame_boundary(duration, fps),
        "sample_count": duration * sample_rate // 1000,
        "sample_rate": sample_rate,
    }
    next_scene_start = 0
    previous_duration = 0
    for index, scene in enumerate(compiled["scenes"]):
        location = f"$.scenes[{index}]"
        _unique(scene_ids, scene["id"], location)
        start, length = scene["start_ms"], scene["duration_ms"]
        end = start + length
        if start != next_scene_start or end > duration:
            raise ValidationError(f"{location}: scenes must cover the session exactly without gaps or overlaps")
        next_scene_start = end
        timing = _bounds(start, end, fps, sample_rate)
        if timing["start_frame"] >= timing["end_frame"]:
            raise ValidationError(f"{location}: scene has no frame at the selected FPS")
        scene.update(timing, end_ms=end)
        transition = scene["transition"]
        transition_length = transition["duration_ms"]
        kind = transition["type"]
        if transition_length > length or (kind == "none") != (transition_length == 0):
            raise ValidationError(f"{location}.transition: invalid in-range transition duration")
        if kind == "crossfade" and (index == 0 or transition_length > previous_duration):
            raise ValidationError(f"{location}.transition: crossfade requires enough preceding scene")
        previous_duration = length

        layers: dict[str, dict] = {}
        for layer in scene["layers"]:
            if layer["id"] in layers:
                raise ValidationError(f"{location}: duplicate layer ID {layer['id']}")
            try:
                definition = validate_component(layer["component"], layer["parameters"])
            except RegistryError as exc:
                raise ValidationError(f"{location}.layers: {exc}") from exc
            if (layer["fallback"], scene["background"]) != (definition.fallback, definition.background):
                raise ValidationError(f"{location}.layers: component background/fallback mismatch")
            layers[layer["id"]] = layer
        scene["layers"].sort(key=lambda layer: (layer["z_order"], layer["id"]))

        last_layer_end: dict[str, int] = {}
        scene["events"] = _sorted_events(scene["events"])
        for event in scene["events"]:
            _unique(event_ids, event["id"], f"{location}.events")
            relative_start = event["at_ms"]
            relative_end = relative_start + event["duration_ms"]
            if relative_end > length or event["layer"] not in layers:
                raise ValidationError(f"{location}.events: event outside scene or unknown layer")
            if "narration_anchor" in event:
                raise ValidationError(f"{location}.events: narration anchor has no measured audio in M1")
            if relative_start < last_layer_end.get(event["layer"], 0):
                raise ValidationError(f"{location}.events: incompatible overlapping events on one layer")
            last_layer_end[event["layer"]] = relative_end
            try:
                validate_action(layers[event["layer"]]["component"], event["action"], event["parameters"])
            except RegistryError as exc:
                raise ValidationError(f"{location}.events: {exc}") from exc
            absolute_start, absolute_end = start + relative_start, start + relative_end
            timing = _bounds(absolute_start, absolute_end, fps, sample_rate)
            if timing["start_frame"] >= timing["end_frame"]:
                raise ValidationError(f"{location}.events: action has no frame at selected FPS")
            event.update(
                timing,
                absolute_start_ms=absolute_start, absolute_end_ms=absolute_end,
                priority=event.get("priority", 0),
            )

        prior_caption_end = 0
        scene["narration"].sort(key=lambda item: (item["at_ms"], item["id"]))
        for narration in scene["narration"]:
            _unique(narration_ids, narration["id"], f"{location}.narration")
            relative_start = narration["at_ms"]
            relative_end = relative_start + narration["slot_ms"]
            if relative_end > length or relative_start < prior_caption_end:
                raise ValidationError(f"{location}.narration: caption slot overlaps or exceeds scene")
            if "anchors" in narration:
                raise ValidationError(f"{location}.narration: measured narration anchors unavailable in M1")
            prior_caption_end = relative_end
            required_text_keys.add(narration["text_key"])
            absolute_start, absolute_end = start + relative_start, start + relative_end
            timing = _bounds(absolute_start, absolute_end, fps, sample_rate)
            if timing["start_frame"] >= timing["end_frame"]:
                raise ValidationError(f"{location}.narration: caption slot has no frame at selected FPS")
            narration.update(timing, absolute_start_ms=absolute_start, absolute_end_ms=absolute_end)
            captions.append({
                "id": narration["id"], "text_key": narration["text_key"],
                "start_ms": absolute_start, "end_ms": absolute_end, **timing,
            })

    if next_scene_start != duration:
        raise ValidationError("$.scenes: final scene does not reach session end")
    locale = _read_locale(Path(locale_path), required_text_keys, source["default_locale"])
    compiled["locale"] = locale["locale"]
    compiled["canonical_revision"] = locale["canonical_revision"]
    compiled["translations"] = locale["translations"]
    compiled["captions"] = [
        {**caption, "text": locale["translations"][caption["text_key"]]}
        for caption in captions
    ]
    # The compiler never claims measurement or truncates captions to fit speech.
    compiled["narration_timing"] = "authored-caption-slots-only"
    return compiled
