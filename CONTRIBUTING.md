# Contributing

Keep core interpreter and runtime changes in Blood. The migration frontend
uses Python's AST, and Python serves as the reference for behavior tests.
Include a minimal synthetic input, expected output and a regression test.
For new translation paths include an unsupported case that should produce
a diagnostic. Keep fixtures free of private paths, credentials, licensed
assets and application code from other projects.

Follow the setup in [README](README.md). Run `./scripts/test` before
submitting a change. For performance claims, include commands and raw
results following the [benchmark protocol](docs/BENCHMARKS.md). Report
platform, compiler version, build profile and any skipped host tests.
