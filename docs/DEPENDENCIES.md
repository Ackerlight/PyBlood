# Dependency review for the v0.1.0 source distribution

The [MIT license](../LICENSE) applies to PyBlood's own source. This release
ships source and synthetic fixtures. It does not bundle a compiler, external
runtimes, precompiled extensions, package wheels, models, application assets
or installers. Upstream licensing remains with each component.

| Component | Role | Upstream terms and review notes |
|---|---|---|
| Blood 0.0.29 | Required compiler and standard library | [MIT](https://github.com/anomalyco/blood/blob/v0.0.29/LICENSE) with [additional notices](https://github.com/anomalyco/blood/blob/v0.0.29/THIRD-PARTY-NOTICES.md), including Unicode. Review notices for code linked into distributed executables. |
| CPython | AST frontend, test driver, optional host | [PSF and included software licenses](https://docs.python.org/3/license.html). Invoked as an external interpreter. |
| SQLite | Native bridge | [Public domain declaration](https://www.sqlite.org/copyright.html) for SQLite core. The system installation supplies the library. |
| PCRE2 | Native bridge | [BSD-3-Clause with PCRE2 exception](https://github.com/PCRE2Project/pcre2/blob/master/LICENCE.md). The optional JIT includes separate BSD terms. |
| json-c | Native bridge | [MIT notices](https://github.com/json-c/json-c/blob/master/COPYING) for the upstream implementation. |
| NumPy | Test oracle | [BSD-3-Clause and bundled library notices](https://github.com/numpy/numpy/blob/main/LICENSE.txt). Required by Python reference tests only. |
| OpenCV and opencv-python-headless | Test oracle | [OpenCV Apache-2.0](https://github.com/opencv/opencv/blob/4.x/LICENSE), [wrapper license and third-party notices](https://github.com/opencv/opencv-python#licensing). Native image operations are implemented in Blood. |
| ripgrep | Optional project enumeration | [MIT or Unlicense](https://github.com/BurntSushi/ripgrep#license). A filesystem fallback is available. |
| Blender | Optional external Python host | [Blender licensing](https://www.blender.org/about/license/). The adapter imports bpy inside the host. Review the adapter separately before any redistribution bundled with Blender or as an add-on. |
| GitHub Actions checkout and setup-python | CI only | [checkout](https://github.com/actions/checkout/blob/main/LICENSE) and [setup-python](https://github.com/actions/setup-python/blob/main/LICENSE) are MIT licensed. Actions are referenced by commit. |

## Distribution checklist

- The C bridge currently links SQLite, PCRE2 and json-c together if any
  regex, SQL, working temporary directory or Blender binding needs it.
  Install their headers and libraries alongside a C compiler.
- A generated Blood program can contain PyBlood runtime code. Keep
  applicable MIT notices with substantial copies. For binary releases,
  inventory the actual linked dependencies, compiler runtime and their
  notices for the chosen platform. Source-only review does not cover a
  bundled binary distribution.
- Input scripts, models and data remain subject to their own terms. No
  project-specific benchmark code, reports or application data are
  required for the public examples.
