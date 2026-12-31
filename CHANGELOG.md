# Changelog

## 0.1.0 — experimental preview

Initial source release for review. Use trusted inputs and test the generated
program on disposable data before integrating it.

- Compile and cache Python-like command scripts in Blood, then dispatch
  commands from a host.
- Translate statically typed scripts into native Blood programs or game
  modules. A Python AST frontend covers a broader dynamic subset.
- Scan a source tree, build supported files and invoke individual functions
  over a JSON interface.
- Use selected standard library, NumPy, OpenCV and Blender operations.
- Run synthetic game, image and application examples, repeatable benchmarks
  and output comparisons with CPython.

See the [compatibility matrix](docs/COMPATIBILITY.md) for limitations.
The tested target is Apple Silicon macOS with Blood 0.0.29. Other platforms
and arbitrary Python packages are unverified. This is a source distribution.
