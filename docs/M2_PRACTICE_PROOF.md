# Original M2 local practice proof

Separately selectable source-only preview harness. It does not alter M1 registry, schema, authoring, narration or audio. Geometry and materials are original procedural Blender objects, no external assets. These are symbolic, optional visual instructions with no physical, medical or protective-effect claim. Silhouette or abstract scene choice.

## Exact illustrative source clocks

Native 1920×1080, 24 fps, silent. Rational source milliseconds plus integer 48 kHz source-sample references (no soundtrack).

- Conversion and Transmutation boxes: 0–3 s open; 3–4 hold; 4–7 placement; 7–10 close; 10–12 rest. Default wood and stone; neutral selectable. Stills at 3, 5, 7, 11; complete 12 s/288 frames or placement 2–10 s/192 frames.
- REBAL: 0–4 s expand; 4–12 circulate; 12–16 contract; 16–18 rest. Six distinct contour planes, 12 s witness period. Stills at 2/4/9/17; clips expansion-flow 0–12, circulation 4–12, return 8–16.
- Energy Ball: two independent 3-second expand/contract pairs (0–12 s), rest 12–14. Stills at 3/6/9/12; clip 0–12. Separate ball contours.
- Reduced-motion poses and witnesses stay static during an active action. Semantic stage/progress and completion retained at authored boundaries. No flashing, sound, narration or prescribed breathing. No claim of matching a specific recording.

## Plan only

```sh
python3 renderers/blender/practice_probe.py --component energy_conversion_box --stills open place closed
python3 renderers/blender/practice_probe.py --component transmutation_box --stills open place closed --style stone
python3 renderers/blender/practice_probe.py --component rebal --clip circulation --reduced-motion
python3 renderers/blender/practice_probe.py --component energy_ball --clip two-expansions
```

```sh
PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests/unit -p 'test_practice*.py' -v
"$BLENDER" --background --factory-startup --disable-autoexec --threads 2 --python-exit-code 1 --python tests/manual/practice_probe_smoke.py
```

Smoke checks actual native geometry, camera framing and clearance at quarter-second intervals across all four source timelines, repeatable seek, static reduced motion and actual pose. It never renders. Actual still and decoded motion review remain necessary.

## Explicit authorized local render

Only after sole personal RTX 3060 lane transfer, using admitted executable and a new private output:

```sh
python3 renderers/blender/practice_probe.py --component energy_conversion_box --stills open place closed --render --blender "$BLENDER" --output "$PRIVATE_STILLS" --samples 16
python3 renderers/blender/practice_probe.py --component energy_conversion_box --clip placement --render --blender "$BLENDER" --output "$PRIVATE_CLIP" --samples 16
```

Default is plan-only. Inspect stills for all four variants first, then select exact clips. Resume with identical command and `--resume` only. Job checks exact binary, device, actual Vulkan renderer, driver ICD, source and plan. Thermal watchdog stops only own process group. Frame receipts bind actual pose, exact source and PNG bytes, and are verified before resume. Orphaned outputs retained. Decode gate verifies exact native dimensions, frames, 24 fps, duration, H.264 BT.709 limited color and zero audio streams. Native media remains private.
