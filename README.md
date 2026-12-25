# Open Consciousness Functions — Visual Meditation Engine

A local-first, free and open-source engine for authoring precise visual sessions, creating offline procedural previews, and eventually playing reusable visual components on phones alongside OCF audio. It is an independent OCF project, not a recreation of any commercial guided recording.

**Status: M1 foundation development.** The first pilot is an original, three-minute forest-to-meadow scene with captions and a deliberately synthetic stereo routing test. It is not a Focus-level signal, an audio meditation, or a substitute for an approved OCF preparation session. The optional AI, Blender, Three.js/mobile runtime and actual OCF/Farfield audio adapters are later milestones, not required dependencies.

## Start here

- [Authoring and timing contract](docs/ARCHITECTURE.md)
- [Contributing, translations and word corrections](CONTRIBUTING.md)
- [Component definitions](components/)
- [Example session and locale resources](sessions/)
- [Schemas](schemas/)
- [Optional native 720p/1080p cinematic-matte CPU scenery proof](docs/CINEMATIC_MATTE.md)

M1 uses Python 3.11+ with PyYAML and jsonschema, and invokes an existing FFmpeg/ffprobe installation for rendering. It does not require a GPU, a paid account, a model download, a network connection after setup, or any private OCF recording. Use a separate Python environment; never change another OCF project's environment to run this tool.

After explicitly setting up dependencies in that environment, the command line is available as `ocf-video` (or `python -m ocf_video` from source using `PYTHONPATH=src`). Inspect `--help` for the current command contract.

```sh
ocf-video doctor
ocf-video validate sessions/forest-meadow-pilot.yaml --locale sessions/locales/en-US.yaml
ocf-video compile sessions/forest-meadow-pilot.yaml --locale sessions/locales/en-US.yaml --output resolved.json
ocf-video --state-dir /path/to/persistent/job-data render sessions/forest-meadow-pilot.yaml --locale sessions/locales/en-US.yaml --chunk-seconds 5
ocf-video --state-dir /path/to/persistent/job-data verify JOB_ID
ocf-video --state-dir /path/to/persistent/job-data resume JOB_ID
```

Replace the example state directory and `JOB_ID` with your own persistent directory and the printed job identifier. Rendering creates a local H.264/AAC MP4, separate original caption files and synthetic stereo PCM source, plus hash-based QA receipts. Results are never uploaded. Keep resolved JSON outside Git if it contains personal content. The pilot's intended output is 180 seconds, 640×360, 30 frames/second (5,400 frames), with exactly 8,640,000 source audio samples per channel at 48 kHz. Audio test tones serve only to verify independent stereo channels and the clock. Render outputs and resumable job data belong in a user-owned persistent data directory outside Git.

## Design principles

- Absolute scene and audio time, deterministic components and explicit seek/replay semantics.
- Original procedural imagery; symbolic visual interpretations, not claims about physical energy fields or brain states.
- Accessible captions, slow motion and an eventual static/audio-only option. A visual guide must never force imagery or breathing patterns.
- Strict input validation, transparent errors, content hashes and resumable output.
- English is canonical. Translations preserve stable keys, source meaning and timing; original recording languages remain exactly identified.
- No telemetry, mandatory downloads, proprietary model requirement or automatic publishing.

## License and asset policy

Source code is Apache-2.0 ([LICENSE](LICENSE)). This does not grant rights to third-party recordings, music, weights, fonts, textures or other assets. M1 includes only original procedural artwork and original text with generated synthetic routing tones. The render uses the locally installed FFmpeg executable; it does not redistribute FFmpeg or its codecs. Dependency, model and asset terms are reviewed separately before inclusion. No private voice, audio, filesystem paths or credentials belong in shared artifacts.
