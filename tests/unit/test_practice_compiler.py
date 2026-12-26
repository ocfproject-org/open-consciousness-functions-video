"""M2 authoring admission is explicit, bounded and separate from M1 render."""
from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from ocf_video.compiler import (ValidationError, canonical_json, compile_session,
                                frame_boundary, load_source)
from ocf_video.practice_compiler import ADMISSION, compile_practice_session, state_at_frame
from ocf_video.practice_registry import PRACTICE_COMPONENTS
from ocf_video.registry import COMPONENTS
from ocf_video.render import validate_render_style
from ocf_video.providers.ffmpeg import MediaError

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "sessions/practice-source-v2.yaml"
LOCALE = ROOT / "sessions/locales/practice-v2/en-US.yaml"
FPS = Fraction(24000, 1001)


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    return path


def compile_mutated(tmp_path, edit):
    source = load_source(SOURCE)
    edit(source)
    return compile_practice_session(write(tmp_path / "session.json", source), LOCALE)


def test_exact_clock_and_serializable_canonical_compiler():
    a = compile_practice_session(SOURCE, LOCALE)
    b = compile_practice_session(SOURCE, LOCALE)
    assert canonical_json(a) == canonical_json(b)
    assert a["provider_admission"] == ADMISSION
    assert a["audio"]["provider"] == "silent"
    assert a["clock"] == {"frame_count": 1919, "sample_count": 3840000, "sample_rate": 48000}
    assert a["narration_timing"] == "authored-caption-slots-only"
    assert [s["layers"][0]["component"] for s in a["scenes"]] == list(PRACTICE_COMPONENTS)
    for n, scene in enumerate(a["scenes"]):
        assert scene["start_sample"] == n * 960000
        assert scene["end_sample"] == (n + 1) * 960000
        assert scene["start_frame"] == frame_boundary(n * 20000, FPS)
        assert scene["end_frame"] == frame_boundary((n + 1) * 20000, FPS)
        assert scene["layers"][0]["component_version"] == 1
        for event in scene["events"]:
            absolute = scene["start_ms"] + event["at_ms"]
            assert event["absolute_start_ms"] == absolute
            assert event["start_sample"] == absolute * 48
            assert event["start_frame"] == frame_boundary(absolute, FPS)
            assert event["absolute_end_ms"] == absolute + event["duration_ms"]
    assert len(a["captions"]) == 4
    assert a["captions"][0]["end_frame"] == 96
    assert state_at_frame(a, 95)["captions"] == ["caption-conversion"]
    assert state_at_frame(a, 96)["captions"] == []


def test_seek_order_and_reduced_motion_preserve_source_boundaries():
    compiled = compile_practice_session(SOURCE, LOCALE)
    frames = [0, 1, 50, 96, 300, 479, 480, 959, 960, 1438, 1439, 1560, 1918]
    expected = {frame: state_at_frame(compiled, frame) for frame in frames}
    assert expected == {frame: state_at_frame(compiled, frame) for frame in reversed(frames)}
    for frame, result in expected.items():
        exact = Fraction(frame * 1000, 1) / FPS
        assert result["source_ms"] == {"numerator": exact.numerator, "denominator": exact.denominator}
        assert result["source_sample"] == frame * 2002
    assert expected[479]["scene_id"] == "scene-conversion"
    assert expected[480]["scene_id"] == "scene-transmutation"
    a = state_at_frame(compiled, 1, reduced_motion=True)
    b = state_at_frame(compiled, 50, reduced_motion=True)
    assert a["state"]["lid_open"] == b["state"]["lid_open"] == .5
    assert a["state"]["progress"] != b["state"]["progress"]
    assert state_at_frame(compiled, 96, reduced_motion=True)["state"]["stage"] == "place"
    assert expected[1560]["state"]["stage"] == "circulate"
    assert state_at_frame(compiled, 1560, reduced_motion=True)["state"]["flow_phase"] == 0
    for bad in (-1, 1919, True, 1.5):
        with pytest.raises(ValidationError):
            state_at_frame(compiled, bad)
    with pytest.raises(ValidationError):
        state_at_frame(compiled, 0, reduced_motion="true")


@pytest.mark.parametrize("edit", [
    lambda x: x.update(schema_version=1),
    lambda x: x.update(provider_admission="blender"),
    lambda x: x["render"].update(style="m1-simple-v1"),
    lambda x: x["render"].update(plugin="evil.py"),
    lambda x: x["render"].update(fps={"numerator": 60000, "denominator": 1}),
    lambda x: x["audio"].update(provider="fixture"),
    lambda x: x["audio"].update(narration_voice="local-file.wav"),
    lambda x: x["accessibility"].update(reduced_motion="false"),
    lambda x: x["accessibility"].update(normal_breathing_override=False),
    lambda x: x["scenes"][0].update(start_ms=1),
    lambda x: x["scenes"][0].update(background="/tmp/asset"),
    lambda x: x["scenes"][0].update(transition={"type":"crossfade","duration_ms":1000}),
    lambda x: x["scenes"][0].update(transition={"type":"none","duration_ms":1}),
    lambda x: x["scenes"][0].update(layers=[]),
    lambda x: x["scenes"][0]["layers"].append(deepcopy(x["scenes"][0]["layers"][0])),
    lambda x: x["scenes"][0]["layers"][0].update(z_order=False),
    lambda x: x["scenes"][0]["layers"][0].update(component="nature_journey"),
    lambda x: x["scenes"][0]["layers"][0].update(fallback="original-energy-still"),
    lambda x: x["scenes"][0]["layers"][0]["parameters"].update(style="unknown"),
    lambda x: x["scenes"][0]["layers"][0]["parameters"].update(path="x.blend"),
    lambda x: x["scenes"][2]["layers"][0]["parameters"].update(minimum_scale=.7,maximum_scale=.6),
    lambda x: x["scenes"][2]["layers"][0]["parameters"].update(flow_period_ms=7999),
    lambda x: x["scenes"][2]["layers"][0]["parameters"].update(maximum_scale=True),
    lambda x: x["scenes"][0].update(events=[]),
    lambda x: x["scenes"][0]["events"][0].update(action="place"),
    lambda x: x["scenes"][0]["events"][1].update(action="open"),
    lambda x: x["scenes"][2]["events"][1].update(action="circulate"),
    lambda x: x["scenes"][3]["events"][0].update(action="circulate"),
    lambda x: x["scenes"][0]["events"][0].update(layer="other-layer"),
    lambda x: x["scenes"][0]["events"][0].update(duration_ms=999),
    lambda x: x["scenes"][0]["events"][0].update(duration_ms=4000.0),
    lambda x: x["scenes"][0]["events"][0].update(duration_ms=20001),
    lambda x: x["scenes"][0]["events"][1].update(at_ms=3999),
    lambda x: x["scenes"][0]["events"][0].update(narration_anchor="fake-anchor"),
    lambda x: x["scenes"][0]["events"][0]["parameters"].update(custom=1),
    lambda x: x["scenes"][0]["events"][0].update(id=x["scenes"][1]["id"]),
    lambda x: x["scenes"][1]["layers"][0].update(id=x["scenes"][0]["layers"][0]["id"]),
    lambda x: x["scenes"][0]["narration"][0].update(id=x["scenes"][0]["events"][0]["id"]),
    lambda x: x["scenes"][0]["narration"][0].update(anchors=["fake-anchor"]),
    lambda x: x["scenes"][0]["narration"][0].update(at_ms=19000),
    lambda x: x["scenes"][0]["narration"].append(dict(id="overlap-caption",text_key="title",at_ms=20,slot_ms=1000)),
    lambda x: x["scenes"].pop(),
])
def test_reject_invalid_admission_and_order(tmp_path, edit):
    with pytest.raises(ValidationError):
        compile_mutated(tmp_path, edit)


def test_shuffled_source_semantics_and_transition_duration(tmp_path):
    def edit(source):
        source["scenes"][0]["events"].reverse()
        source["scenes"][1]["transition"] = {"type":"crossfade","duration_ms":1000}
    changed = compile_mutated(tmp_path, edit)
    original = compile_practice_session(SOURCE, LOCALE)
    assert changed["scenes"][0]["events"] == original["scenes"][0]["events"]
    assert changed["clock"] == original["clock"]
    assert changed["scenes"][1]["transition"]["duration_ms"] == 1000


def test_locale_exact_parity_and_revision(tmp_path):
    canonical = load_source(LOCALE)
    write(tmp_path / "en-US.yaml", canonical)
    localized = deepcopy(canonical)
    localized["locale"] = "fr-FR"
    # Synthetic translation fixture only, not a published French locale.
    localized["translations"]["title"] = "Illustration symbolique facultative"
    path = write(tmp_path / "fr-FR.yaml", localized)
    result = compile_practice_session(SOURCE, path)
    assert result["locale"] == "fr-FR"
    assert result["translations"]["title"] == localized["translations"]["title"]
    for edit in (lambda x:x["translations"].pop("title"), lambda x:x["translations"].update(extra="x"),
                 lambda x:x.update(canonical_revision=2), lambda x:x["translations"].update(title="\n")):
        bad=deepcopy(localized); edit(bad)
        with pytest.raises(ValidationError): compile_practice_session(SOURCE, write(path,bad))


@pytest.mark.parametrize("raw", ["!!python/object/apply:os.system ['echo never']", "x: &alias 1\ny: *alias", "x: 1\nx: 2", "x: 1e999"])
def test_reject_unsafe_yaml(tmp_path, raw):
    path = tmp_path / "unsafe.yaml"; path.write_text(raw, encoding="utf-8")
    with pytest.raises(ValidationError): compile_practice_session(path, LOCALE)


def test_actual_cli_and_m1_default_unchanged(tmp_path):
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), PYTHONDONTWRITEBYTECODE="1")
    args = [str(SOURCE), "--locale", str(LOCALE)]
    m2 = subprocess.run([sys.executable,"-B","-m","ocf_video.practice_compiler",*args], env=env,
                        capture_output=True, timeout=20, check=True)
    assert json.loads(m2.stdout)["provider_admission"] == ADMISSION
    state = tmp_path / "m1-state"
    m1 = subprocess.run([sys.executable,"-B","-m","ocf_video","--state-dir",str(state),"render",*args],
                        env=env, capture_output=True, timeout=20)
    assert m1.returncode != 0 and b"schema constraint failed" in m1.stderr
    # A rejected source must never create a job or dispatch a renderer.
    assert not list(state.glob("artifacts/*"))
    with pytest.raises(ValidationError): compile_session(SOURCE, LOCALE)
    with pytest.raises(MediaError): validate_render_style(json.loads(m2.stdout))
    assert set(COMPONENTS) == {"nature_journey","environment_rest","return_grounding"}
    pilot = compile_session(ROOT / "sessions/forest-meadow-pilot.yaml", ROOT / "sessions/locales/en-US.yaml")
    assert sha256((canonical_json(pilot)+"\n").encode()).hexdigest() == "e84d082928bd9f7d0e7438e33bfb9efb65501e203dab0625e7a59fc998a74ca9"


def test_scene_bounds_placement_cap_and_caption_without_frame(tmp_path):
    def too_many(source):
        scene = source["scenes"][0]
        scene["events"] = [dict(id=f"item-{i}",at_ms=i*1000,duration_ms=1000,layer="layer-conversion",
                                action=action,parameters={}) for i,action in enumerate(["open"]+["place"]*13+["close"])]
    with pytest.raises(ValidationError, match="order"):
        compile_mutated(tmp_path, too_many)
    def no_caption_frame(source):
        source["render"]["fps"] = 1
        source["scenes"][0]["narration"][0].update(at_ms=1,slot_ms=1)
    with pytest.raises(ValidationError, match="caption slot has no frame"):
        compile_mutated(tmp_path,no_caption_frame)


def test_direct_layer_state_fail_closed_on_invalid_provider_or_time():
    from ocf_video.practice import PracticeError
    from ocf_video.practice_registry import evaluate_layer, validate_layer
    compiled = compile_practice_session(SOURCE, LOCALE)
    scene = compiled["scenes"][0]
    layer, events, duration = scene["layers"][0], scene["events"], scene["duration_ms"]
    with pytest.raises(PracticeError): validate_layer(None, events, duration)
    with pytest.raises(PracticeError): validate_layer(layer, events, True)
    with pytest.raises(PracticeError): validate_layer(layer, None, duration)
    with pytest.raises(PracticeError): validate_layer({**layer,"fallback":"/tmp/file"}, events, duration)
    for time in (False, -1, duration, Fraction(duration,1), 1.5):
        with pytest.raises(PracticeError): evaluate_layer(layer,events,duration,time,reduced_motion=False)
    with pytest.raises(ValidationError): state_at_frame({**compiled,"provider_admission":"blender"},0)
