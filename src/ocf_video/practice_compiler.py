"""Explicit M2 source-only compiler. No provider, audio, plugin or render dispatch.

The normal M1 entry point and schema are deliberately unchanged. The compiled
M2 artifact advertises no admitted renderer and cannot be passed to M1 render.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from pathlib import Path
import sys

from .compiler import (ValidationError, _bounds, _fps, _read_locale, _unique,
                       _validate_schema, canonical_json, frame_boundary,
                       frame_time_ms, load_source)
from .practice import PracticeError
from .practice_registry import evaluate_layer, validate_layer

ADMISSION = "source-only-no-renderer-admitted"
SAMPLE_RATE = 48000


def compile_practice_session(session_path: Path, locale_path: Path) -> dict:
    source = load_source(Path(session_path))
    _validate_schema(source, "session-v2.json")
    compiled = deepcopy(source)
    fps = _fps(source["render"]["fps"])
    duration = source["duration_ms"]
    compiled["render"]["fps"] = {"numerator": fps.numerator, "denominator": fps.denominator}
    compiled["clock"] = {"frame_count": frame_boundary(duration, fps),
                         "sample_count": duration * SAMPLE_RATE // 1000, "sample_rate": SAMPLE_RATE}
    compiled["provider_admission"] = ADMISSION
    compiled["narration_timing"] = "authored-caption-slots-only"
    seen_ids = {source["id"]}
    text_keys = {source["title_key"]}
    captions = []
    next_start = previous_duration = 0
    for index, scene in enumerate(compiled["scenes"]):
        location = f"$.scenes[{index}]"
        _unique(seen_ids, scene["id"], location)
        start, length = scene["start_ms"], scene["duration_ms"]
        end = start + length
        if start != next_start or end > duration:
            raise ValidationError(f"{location}: scenes must cover the session exactly")
        next_start = end
        bounds = _bounds(start, end, fps, SAMPLE_RATE)
        if bounds["start_frame"] >= bounds["end_frame"]:
            raise ValidationError(f"{location}: scene has no frame")
        scene.update(bounds, end_ms=end)
        transition = scene["transition"]
        kind, span = transition["type"], transition["duration_ms"]
        if span > length or (kind == "none") != (span == 0):
            raise ValidationError(f"{location}: invalid transition duration")
        if kind == "crossfade" and (index == 0 or span > previous_duration):
            raise ValidationError(f"{location}: crossfade exceeds preceding scene")
        previous_duration = length
        layer = scene["layers"][0]
        _unique(seen_ids, layer["id"], location)
        scene["events"].sort(key=lambda event: (event["at_ms"], event["id"]))
        try:
            definition = validate_layer(layer, scene["events"], length)
        except PracticeError as exc:
            raise ValidationError(f"{location}: {exc}") from exc
        layer["component_version"] = definition.version
        for event in scene["events"]:
            _unique(seen_ids, event["id"], location)
            absolute_start = start + event["at_ms"]
            absolute_end = absolute_start + event["duration_ms"]
            timing = _bounds(absolute_start, absolute_end, fps, SAMPLE_RATE)
            if timing["start_frame"] >= timing["end_frame"]:
                raise ValidationError(f"{location}: event has no frame")
            event.update(timing, absolute_start_ms=absolute_start, absolute_end_ms=absolute_end)
        prior_caption_end = 0
        scene["narration"].sort(key=lambda item: (item["at_ms"], item["id"]))
        for item in scene["narration"]:
            _unique(seen_ids, item["id"], location)
            relative_start, relative_end = item["at_ms"], item["at_ms"] + item["slot_ms"]
            if relative_start < prior_caption_end or relative_end > length:
                raise ValidationError(f"{location}: caption slot overlaps or exceeds scene")
            prior_caption_end = relative_end
            text_keys.add(item["text_key"])
            absolute_start, absolute_end = start + relative_start, start + relative_end
            timing = _bounds(absolute_start, absolute_end, fps, SAMPLE_RATE)
            if timing["start_frame"] >= timing["end_frame"]:
                raise ValidationError(f"{location}: caption slot has no frame")
            item.update(timing, absolute_start_ms=absolute_start, absolute_end_ms=absolute_end)
            captions.append({"id": item["id"], "text_key": item["text_key"], "start_ms": absolute_start,
                             "end_ms": absolute_end, **timing})
    if next_start != duration:
        raise ValidationError("$.scenes: final scene does not reach session end")
    locale = _read_locale(Path(locale_path), text_keys, source["default_locale"])
    compiled.update(locale=locale["locale"], canonical_revision=locale["canonical_revision"],
                    translations=locale["translations"], captions=[{**caption, "text": locale["translations"][caption["text_key"]]}
                                                                  for caption in captions])
    return compiled


def state_at_frame(compiled: dict, frame: int, *, reduced_motion: bool | None = None) -> dict:
    """Seek a compiler-produced artifact on the exact source clock; no render.

    This is an in-process helper for a trusted compiler result, not a serialized
    compiled-artifact import or provider API. Never grants renderer admission.
    """
    if (not isinstance(compiled, dict) or compiled.get("schema_version") != 2
            or compiled.get("provider_admission") != ADMISSION):
        raise ValidationError("expected source-only M2 compiler result")
    if type(frame) is not int or not 0 <= frame < compiled["clock"]["frame_count"]:
        raise ValidationError("frame outside compiled source clock")
    if reduced_motion is None:
        reduced_motion = compiled["accessibility"]["reduced_motion"]
    if type(reduced_motion) is not bool:
        raise ValidationError("reduced_motion must be boolean")
    fps = _fps(compiled["render"]["fps"])
    absolute = frame_time_ms(frame, fps)
    for scene in compiled["scenes"]:
        if scene["start_ms"] <= absolute < scene["end_ms"]:
            try:
                state = evaluate_layer(scene["layers"][0], scene["events"], scene["duration_ms"],
                                       absolute - scene["start_ms"], reduced_motion=reduced_motion)
            except PracticeError as exc:
                raise ValidationError(str(exc)) from exc
            return {"frame": frame, "source_ms": {"numerator": absolute.numerator, "denominator": absolute.denominator},
                    "source_sample": int(absolute * SAMPLE_RATE / 1000),
                    "scene_id": scene["id"], "state": state,
                    "captions": [caption["id"] for caption in compiled["captions"]
                                 if caption["start_frame"] <= frame < caption["end_frame"]]}
    raise ValidationError("compiled scene clock does not cover frame")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compile source-only M2 practice states; no renderer admitted")
    parser.add_argument("session", type=Path)
    parser.add_argument("--locale", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = compile_practice_session(args.session, args.locale)
    except ValidationError as exc:
        parser.exit(2, f"practice source rejected: {exc}\n")
    sys.stdout.buffer.write((canonical_json(result) + "\n").encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
