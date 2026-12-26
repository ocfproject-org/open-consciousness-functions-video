# M1 procedural component registry

The built-in M1 registry lives in `src/ocf_video/registry.py`: immutable definitions,
parameter validation and renderer-neutral absolute-time action evaluation.
Only `nature_journey`, `environment_rest` and `return_grounding` are implemented.
Future component additions must update the schema, registry, tests and docs together.
No imported source can load or execute user-provided component code; component and
fallback identifiers are allowlisted. Forest/meadow imagery is original procedural
work. No audio or private material is embedded here.
