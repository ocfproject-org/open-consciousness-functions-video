"""Exercise CLI parsing, side effects and durable fake-provider job handoff."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from ocf_video import cli, render
from test_jobs import FakeRenderer, compiled


def test_module_entry_doctor_without_state_creation(tmp_path):
    root = tmp_path / "state"
    result = subprocess.run([sys.executable, "-B", "-m", "ocf_video", "--state-dir", str(root), "doctor"],
                            capture_output=True, text=True, timeout=20)
    report = json.loads(result.stdout)
    assert result.returncode in (0, 2)
    assert report["offline"] is True
    assert report["gpu_required"] is False
    assert not root.exists()


def test_cli_compile_validate_storyboard_render_resume_inspect_verify(tmp_path, monkeypatch, capsys):
    state = tmp_path / "jobs"
    session = tmp_path / "session.yaml"
    locale = tmp_path / "en.yaml"
    session.write_text("synthetic session")
    locale.write_text("synthetic locale")
    renderer = FakeRenderer()
    renderer.validate_render_style = render.validate_render_style
    def compile_session(s, l):
        assert s == session and l == locale
        return compiled()
    monkeypatch.setattr(cli, "_compiler", lambda: SimpleNamespace(compile_session=compile_session))
    monkeypatch.setattr(cli, "_renderer", lambda: renderer)
    monkeypatch.setattr(cli, "backend_fingerprint", lambda: {"backend": "fake-v1"})
    base = ["--state-dir", str(state)]
    args = [str(session), "--locale", str(locale)]
    assert cli.main([*base, "validate", *args]) == 0
    assert json.loads(capsys.readouterr().out)["valid"] is True
    assert not state.exists()
    compiled_file = tmp_path / "resolved.json"
    assert cli.main([*base, "compile", *args, "--output", str(compiled_file)]) == 0
    assert json.loads(compiled_file.read_bytes()) == compiled()
    old = compiled_file.read_bytes()
    assert cli.main([*base, "compile", *args, "--output", str(compiled_file)]) == 2
    assert compiled_file.read_bytes() == old
    capsys.readouterr()
    assert cli.main([*base, "storyboard", *args]) == 0
    assert "&lt;script&gt;" in capsys.readouterr().out
    assert not state.exists()
    assert cli.main([*base, "render", *args, "--chunk-seconds", "1"]) == 0
    result = json.loads(capsys.readouterr().out)
    job_id = result["job_id"]
    directory = state / "artifacts" / job_id
    assert result["state"] == "succeeded"
    assert (directory / "manifest.json").is_file()
    assert cli.main([*base, "inspect", job_id]) == 0
    assert json.loads(capsys.readouterr().out)["state"] == "succeeded"
    assert cli.main([*base, "verify", job_id]) == 0
    assert json.loads(capsys.readouterr().out)["state"] == "verified"
    initial_calls = len(renderer.calls)
    assert cli.main([*base, "resume", job_id]) == 0
    result2 = json.loads(capsys.readouterr().out)
    assert result2 == result
    assert len(renderer.calls) == initial_calls  # no completed provider task rerun
    assert cli.main([*base, "cache", "prune", job_id, "--dry-run"]) == 0
    assert json.loads(capsys.readouterr().out)["deleted"] == 0
    monkeypatch.setattr(cli, "backend_fingerprint", lambda: {"backend": "changed"})
    assert cli.main([*base, "resume", job_id]) == 2
    assert "fingerprint changed" in capsys.readouterr().err
    (directory / "pilot.mp4").write_bytes(b"tampered")
    assert cli.main([*base, "verify", job_id]) == 2
    assert "hash mismatch" in capsys.readouterr().err
    monkeypatch.setattr(cli, "backend_fingerprint", lambda: {"backend": "fake-v1"})
    assert cli.main([*base, "resume", job_id]) == 0
    repaired = json.loads(capsys.readouterr().out)
    assert repaired["state"] == "succeeded"
    assert next(t for t in repaired["tasks"] if t["id"] == "compose")["attempts"] == 2


def test_cli_invalid_input_has_no_state_side_effect(tmp_path, monkeypatch, capsys):
    def invalid(*args):
        raise ValueError("invalid session schema")
    monkeypatch.setattr(cli, "_compiler", lambda: SimpleNamespace(compile_session=invalid))
    path = tmp_path / "state"
    assert cli.main(["--state-dir", str(path), "render", "missing.yaml", "--locale", "locale.yaml"]) == 2
    assert "invalid session schema" in capsys.readouterr().err
    assert not path.exists()
    with pytest.raises(SystemExit):
        cli.main(["--state-dir", str(path), "render", "session.yaml", "--locale", "locale.yaml",
                  "--chunk-seconds", "99"])
    assert not path.exists()
