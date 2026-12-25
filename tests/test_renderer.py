"""M1 renderer unit/real FFmpeg tests; compiler registry integration is separate."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
import wave

from ocf_video import render
from ocf_video.providers.ffmpeg import MediaError, ffmpeg, probe


def fixture(*, width=160, height=90, fps=30, seconds=3):
    assert seconds == 3
    scenes = []
    for i, component in enumerate(("nature_journey", "environment_rest", "return_grounding")):
        parameters = {"camera_speed_mps": .12, "path_id": "forest-path"} if i == 0 else {"motion_scale": .15 if i == 1 else 0}
        layer = {"id": f"layer{i}", "component": component, "parameters": parameters}
        event = {"id": f"event{i}", "layer": layer["id"], "at_ms": 0, "duration_ms": 1000,
                 "action": "follow_path" if i == 0 else "settle", "parameters": {}}
        scenes.append({"id": f"scene{i}", "start_ms": i*1000, "duration_ms": 1000, "end_ms": (i+1)*1000,
                       "start_frame": i*fps, "end_frame": (i+1)*fps, "layers": [layer], "events": [event],
                       "transition": {"type": "fade" if i == 0 else "crossfade", "duration_ms": 300}})
    return {"id": "renderer-isolation-test", "duration_ms": 3000, "render": {"width": width, "height": height,
            "fps": {"numerator": fps, "denominator": 1}, "seed": 90210},
            "clock": {"frame_count": 3*fps, "sample_count": 144000, "sample_rate": 48000},
            "audio": {"provider": "fixture", "preset_ref": "stereo-test-tone", "channels": 2, "sample_rate": 48000},
            "accessibility": {"reduced_motion": True}, "scenes": scenes,
            "captions": [{"id": "n-one", "text": "Original <symbol> & text", "start_ms": 100, "end_ms": 1000},
                         {"id": "n-two", "text": "Second cue", "start_ms": 2000, "end_ms": 2900}]}


def _fixture_evaluator(layer, events, scene_time_ms, seed, reduced_motion):
    assert len(events) == 1
    return {"camera_distance_m": float(scene_time_ms) / 1000 * .12 * (.25 if reduced_motion else 1),
            "motion_scale": layer["parameters"].get("motion_scale", 0) * (.25 if reduced_motion else 1)}


class RendererTests(unittest.TestCase):
    def test_absolute_seek_order_and_fade(self):
        data = fixture()
        with patch.object(render, "_evaluate_state", side_effect=_fixture_evaluator):
            one = render.SceneRenderer(data)
            requested = [0, 9, 29, 30, 34, 39, 59, 60, 89]
            a = {i: hashlib.sha256(one.frame(i)).digest() for i in requested}
            two = render.SceneRenderer(data)
            b = {i: hashlib.sha256(two.frame(i)).digest() for i in reversed(requested)}
            self.assertEqual(a, b)
            self.assertEqual(a[29], a[30])  # fade begins from prior scene, no jump
            self.assertNotEqual(a[30], a[39])
            self.assertNotEqual(a[0], a[9])
            self.assertEqual(len(one.frame(0)), 160 * 90 * 3)
            with self.assertRaises(MediaError):
                one.frame(90)

    def test_packed_blend_is_exact_per_channel(self):
        renderer = render.SceneRenderer(fixture())
        left = bytes((i * 17) % 256 for i in range(renderer._size))
        right = bytes((i * 29 + 123) % 256 for i in range(renderer._size))
        for w in (0, 1, 64, 128, 223, 255, 256):
            expected = bytes((a*(256-w) + b*w + 128)//256 for a, b in zip(left, right))
            self.assertEqual(renderer._blend(left, right, w/256), expected)

    def test_video_metadata_fails_closed_on_missing_colour_tags(self):
        compiled = fixture()
        stream = {"codec_type": "video", "codec_name": "h264", "width": 160, "height": 90,
                  "pix_fmt": "yuv420p", "nb_frames": "30", "avg_frame_rate": "30/1",
                  "color_space": "bt709", "color_primaries": "bt709", "color_transfer": "bt709",
                  "color_range": "tv", "sample_aspect_ratio": "1:1", "duration_ts": 30,
                  "time_base": "1/30", "start_time": "0"}
        render._check_video({"streams": [stream]}, compiled, 30)
        # FFmpeg 8.0.1 on hosted Linux omitted only primaries and transfer
        # without explicit frame tags and encoder VUI. Do not accept either
        # omission (or any other wrong measurement) as an equivalent.
        for field in ("color_primaries", "color_transfer", "color_space", "color_range",
                      "sample_aspect_ratio", "width", "height", "nb_frames", "avg_frame_rate"):
            with self.subTest(field=field), self.assertRaisesRegex(MediaError, "expected.*got None"):
                changed = dict(stream)
                del changed[field]
                render._check_video({"streams": [changed]}, compiled, 30)

    def test_caption_exact_timing_and_escape(self):
        with tempfile.TemporaryDirectory() as d:
            srt, vtt = Path(d)/"test.srt", Path(d)/"test.vtt"
            render.write_captions(fixture(), srt, vtt)
            self.assertEqual(srt.read_text(), "1\n00:00:00,100 --> 00:00:01,000\nOriginal &lt;symbol&gt; &amp; text\n\n2\n00:00:02,000 --> 00:00:02,900\nSecond cue\n\n")
            self.assertEqual(vtt.read_text(), "WEBVTT\n\nn-one\n00:00:00.100 --> 00:00:01.000\nOriginal &lt;symbol&gt; &amp; text\n\nn-two\n00:00:02.000 --> 00:00:02.900\nSecond cue\n\n")
            data = fixture()
            data["captions"][1]["start_ms"] = 999
            with self.assertRaises(MediaError):
                render.write_captions(data, srt, vtt)

    def test_audio_is_exact_synthetic_stereo_and_refuses_other_provider(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"test.wav"
            data = fixture()
            render.render_audio(data, path)
            with wave.open(str(path), "rb") as inp:
                self.assertEqual((inp.getnchannels(), inp.getframerate(), inp.getnframes()), (2, 48000, 144000))
                self.assertEqual(inp.readframes(1), b"\0" * 4)
                inp.setpos(inp.getnframes()-1)
                self.assertEqual(inp.readframes(1), b"\0" * 4)
            metrics = render._pcm_metrics(path, 144000, raw=False)
            self.assertEqual(metrics["physical_sample_count_per_channel"], 144000)
            data["audio"]["provider"] = "farfield"
            with self.assertRaises(MediaError):
                render.render_audio(data, path)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "local FFmpeg/ffprobe unavailable (explicit integration skip)")
    def test_ffmpeg_chunks_compose_decode_and_reject_wrong_audio(self):
        with tempfile.TemporaryDirectory(prefix="ocf-scene 'quoted path' ") as d, patch.object(render, "_evaluate_state", side_effect=_fixture_evaluator):
            root, data = Path(d), fixture()
            chunks = [root/f"chunk-{i}.mp4" for i in range(3)]
            for i, chunk in enumerate(chunks):
                render.render_chunk(data, i*30, (i+1)*30, chunk)
            wav, mp4 = root/"fixture.wav", root/"pilot.mp4"
            render.render_audio(data, wav)
            render.compose(data, chunks, wav, mp4)
            check = render.verify(data, wav, mp4)
            self.assertEqual(check["frames"], 90)
            self.assertEqual(check["channels"], 2)
            self.assertEqual(check["source_samples_per_channel"], 144000)
            self.assertEqual(check["aac_presentation_samples_per_channel"], 144000)
            self.assertLess(check["aac_trailing_codec_padding_samples_per_channel"], 1024)
            self.assertEqual(json.loads(json.dumps(check)), check)
            self.assertTrue(all(i["mean_rgb_change"] < 12 for i in check["visual"]["transition_boundary_changes"]))
            with self.assertRaises(MediaError):
                render.compose(data, chunks[:-1], wav, root/"incomplete.mp4")
            self.assertFalse((root/"incomplete.mp4").exists())
            with self.assertRaises(MediaError):
                render.compose(data, [chunks[0], chunks[0], chunks[2]], wav, root/"duplicate.mp4")
            with self.assertRaisesRegex(MediaError, "provenance or ordered frame range"):
                render.compose(data, [chunks[1], chunks[0], chunks[2]], wav, root/"reordered.mp4")
            changed = fixture()
            changed["render"]["seed"] = 7
            with self.assertRaisesRegex(MediaError, "provenance or ordered frame range"):
                render.compose(changed, chunks, wav, root/"stale.mp4")
            swapped = root/"swapped.wav"
            ffmpeg(["-y", "-i", str(wav), "-af", "pan=stereo|c0=c1|c1=c0", "-c:a", "pcm_s16le", str(swapped)])
            with self.assertRaisesRegex(MediaError, "routing/spectrum"):
                render.verify(data, swapped, mp4)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "local FFmpeg/ffprobe unavailable")
    def test_rational_fps_uneven_chunk_boundaries(self):
        data = fixture()
        data["render"]["fps"] = {"numerator": 30000, "denominator": 1001}
        with tempfile.TemporaryDirectory() as d, patch.object(render, "_evaluate_state", side_effect=_fixture_evaluator):
            root = Path(d)
            chunks = [root/f"chunk-{i}.mp4" for i in range(3)]
            for path, a, b in zip(chunks, (0, 17, 39), (17, 39, 90)):
                render.render_chunk(data, a, b, path)
            wav, mp4 = root/"fixture.wav", root/"pilot.mp4"
            render.render_audio(data, wav)
            render.compose(data, chunks, wav, mp4)
            receipt = render.verify(data, wav, mp4)
            self.assertEqual(receipt["frames"], 90)
            self.assertEqual(receipt["video_duration_seconds"], "3003/1000")


if __name__ == "__main__":
    unittest.main()
