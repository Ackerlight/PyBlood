# PyBlood

**Write Python. Compile to Blood. Run native.**

**v0.1.0 · Experimental source preview** · [MIT](LICENSE) ·
[Compatibility](docs/COMPATIBILITY.md) · [Examples](examples/README.md) ·
[Benchmarks](docs/BENCHMARKS.md) · [Changelog](CHANGELOG.md)

PyBlood is an experimental Python-to-Blood compiler and embedded scripting
environment. You can migrate a Python application one function or module at
a time, keeping familiar Python syntax. PyBlood supports a [subset of Python
3](docs/COMPATIBILITY.md). Generated executables run without CPython unless
you explicitly use the standard Blender Python host.

## Performance at a glance

In one [sample run](bench/sample.txt), the compiled activity report ran
**6.5× faster than CPython**. Both programs read 1,000 JSON records, grouped
and sorted them, and printed byte-for-byte identical results.

![Application migration. CPython took 84.746 ms and compiled Blood took 13.040 ms.](docs/charts/application.svg)

| Activity report | Median wall time |
|---|---:|
| CPython 3.13.18 | 84.746 ms |
| Compiled Blood 0.0.29 | 13.040 ms |

These medians include startup and file I/O over seven timed launches after
warmup on Apple Silicon macOS. Building the executable took 4.148 seconds,
measured separately.

### Native execution and compiler efficiency

The next two charts compare the same workloads in a running process.
Each bar shows median CPU time per call across seven timed batches.
The Python functions were loaded before timing began.

![Native execution. Event dispatch took 534.60 ns in CPython and 2.03 ns in generated Blood. Score calculation took 188.930 µs and 1.597 µs respectively.](docs/charts/execution.svg)

On two in-process microbenchmarks, generated Blood ran **within 3% of
handwritten Blood** using the same host methods.

![Compiler efficiency. Generated and handwritten Blood took 2.03 and 2.06 ns for event dispatch, and 1.597 and 1.645 µs for score calculation.](docs/charts/efficiency.svg)

| Workload | Generated Blood | Handwritten Blood |
|---|---:|---:|
| Event dispatch | 2.03 ns | 2.06 ns |
| Score calculation, 1,000 iterations | 1.597 µs | 1.645 µs |

These small routines can benefit from compiler inlining. The small timing
differences can vary from run to run.

### Process startup

Each launch started a fresh process, printed `42` and captured the output.
The chart shows median wall time over 15 timed launches after warmup.

![Process startup. CPython took 72.616 ms, the PyBlood interpreter took 14.456 ms and the compiled executable took 16.427 ms.](docs/charts/startup.svg)

Results vary with workload and system load. [Run the benchmarks](docs/BENCHMARKS.md) with
`./scripts/benchmark` to measure performance on your machine.

## Choose an execution path

- **Build an executable** with `./build-native`. It tries the typed compiler
  first, then falls back to the migration frontend, which uses Python's AST
  parser at build time.
- **Migrate a project** with `./migrate` to find supported files and extract
  independently callable functions.
- **Embed game scripts** with `bin/pyblood --module` for typed host bindings,
  or use the interpreter for a smaller language subset with a step budget
  and buffered commands.

## Quick start

Use Apple Silicon macOS with [Blood 0.0.29](https://github.com/anomalyco/blood/releases/tag/v0.0.29),
a C toolchain and CPython 3.10 or newer on PATH. The release checks use
Python 3.13. From the repository root run

```sh
mkdir -p bin
blood build cli.main --release -o bin/pyblood
bin/pyblood -c 'print("damage", 3 * 7)'
./build-native examples/game/battle.py bin/battle
bin/battle
```

The first command example prints `damage 21`. The battle example prints
the remaining health after each hit. See the [example guide](examples/README.md)
for image processing and a two-module application.

## Regression tests

Use an isolated environment for Python reference packages. Install the
native library headers before building the integration fixtures. On
Apple Silicon with Homebrew and the macOS developer tools installed, run

```sh
brew install pcre2 json-c
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install --only-binary=:all: -r requirements-test.txt
./scripts/test
```

The default run covers the interpreter, compilers, migration scanner,
native libraries, image kernels and three examples. To test the optional
standard Blender adapter, set `BLENDER` to the Blender executable and run
`PYBLOOD_BLENDER_TESTS=1 ./scripts/test`.
The CI workflow runs the default suite and has no publish step.
See [dependencies](docs/DEPENDENCIES.md) and [security](SECURITY.md).

## Migrate a project

The following commands assume Blood 0.0.29 is on PATH. The migration frontend
uses Python 3.10 or later. Set `PYTHON` to select the parser executable.

```sh
export PATH="$HOME/.blood/bin:$PATH"
mkdir -p bin
blood build cli.main --release -o bin/pyblood
./migrate tests/migration/app.py > bin/native-app.blood
./build-native tests/migration/app.py bin/native-app
mkdir -p bin/demo-data
bin/native-app bin/demo-data
./migrate tests/migration --build -o bin/demo-report
```

Choose an empty output directory outside the project being scanned. The scanner
does not execute the original modules or launch the generated binaries.
It uses `rg --files` when available, respecting ignore rules. The filesystem
fallback skips hidden directories, virtual environments, caches and symlinks.

- `report.md` lists file results and first blockers. `report.json` also records
  dependencies, source lines, main guards and individual function diagnostics.
- `source/` contains standalone translations. `--check` runs the Blood checker.
  `--build` compiles the translations under `bin/` and a separate function
  bundle. Scan success means the report completed. Read the file statuses
  to see which sources were blocked.
- `functions.blood` contains independently translatable top-level functions.
  With `--build`, invoke one by relative file path and name with a JSON
  argument array, for example
  `bin/demo-report/functions 'app.py::normalize' '["[1, -2, 3]"]'`.
  Pass all positional arguments. Only the return value crosses this JSON
  interface. A successful build does not establish that every call is valid.

**Check paths and side effects before running generated code.** File writes
and absolute paths from the input remain active. Run trusted applications in
an isolated directory with disposable data. The runtime is not a sandbox.

### Native integrations

The migration frontend implements [19 OpenCV-compatible operations](migration/vision.py)
in [native Blood](migration/vision.blood), including resizing, color conversion,
thresholding, filtering and morphology. Support is limited to selected argument
forms. Image codecs, video I/O, optical flow and GPU acceleration are outside
this release.

The frontend also recognizes subsets of `numpy`, `re`, `struct`, `sqlite3`,
`threading` and `bpy`. Only the comparison tests require Python OpenCV and NumPy.
See [the module matrix](docs/COMPATIBILITY.md).
Builds using regex, SQLite, temporary directory contexts or Blender require a C compiler, SQLite, PCRE2
and json-c with their headers. On Apple Silicon the build looks under
`/opt/homebrew` as well as system paths. For standalone generated source in
a clean directory as `main.blood`, run `python3 migration/package.py DIR`
from this repository to create the manifest and copy any required FFI files.
That command replaces the directory's package manifest. The normal build
and scan commands do this automatically in temporary directories.

```sh
./build-native tests/integration/scene.py bin/scene
./run-bpy bin/scene
NUMPY_PYTHON=python3 tests/integration/check.sh
```

`./run-bpy` starts standard Blender in the background with a fresh scene.
Set `BLENDER` to override the executable path. For scripts that import GLB
or FBX assets, pass the asset path with `./run-bpy BINARY FILE`.

### Migration coverage

`./build-native` tries the typed compiler first. When source translation fails,
it tries the migration frontend. To explicitly select the broader frontend,
use `./migrate FILE.py`. The migration path supports these common cases.

| Area | Supported subset |
|---|---|
| Collections | Mixed lists and dictionaries, tuples, unpacking, key/value iteration, comprehensions, negative and stepped slices, eager generator expressions |
| Control flow | Branches, loops, short-circuit expressions, assertions, explicit raises, selected typed exception handlers, try/except/else |
| Definitions | Functions, scalar defaults, static keyword calls, positional and keyword capture, single inheritance, super, properties, class and static methods, basic dataclasses, assigned lambdas, sibling imports, annotations parsed without enforcing types |
| Files | UTF-8 text read and write, append, `with open`, JSON load and dump, nested values, integer indentation |
| Paths and processes | `sys.argv`, `sys.exit`, `os.getenv`, directory lists, creation, common `os.path` and `pathlib.Path` operations |
| Timing and sampling | Wall and monotonic clocks, sleep, seeding, random fractions, uniform samples, integer ranges and choice |

The [standard library implementation](migration/standard.blood) includes
selected math functions, statistics, Counter, chain, shallow and deep
copies of containers, Base64, SHA-256, file copying, temporary directories,
exception suppression and caching. Sorting supports a key function or a
single-parameter lambda. Generator expressions are evaluated eagerly, including
when used with `next`. Decimal rounding and floating-point results can differ
from CPython. Cache keys support a limited set of serializable arguments.

The generated [Blood runtime](migration/runtime.blood) stores mixed objects
in per-run pools. Iteration snapshots and eagerly evaluated comprehensions
can consume substantial memory. Python-specific behavior differs for numeric
overflow, formatting, Unicode escaping, set representation (dictionary keys),
file and exception details, random sequences, and object identity. Text files
are processed as whole files. Place scripts using `__file__` in their expected
working directory because the generated program uses the source basename.
The frontend resolves local imports statically and loads their initializers
before the importer. It does not provide arbitrary packages, general closures,
multiple inheritance, arbitrary decorators, lazy generators, async, try/finally, general streaming
I/O, dynamic imports, arbitrary CPython extensions, PyTorch or the full OpenCV API.
See [the compiler](migration/compiler.py) for the
specific callable names and supported arities.

Run `tests/migration/check.sh` to compare a mixed-data file application with
CPython and check scanner diagnostics. Run `tests/native.sh` for the original
typed tests.

## Run

Tested with Blood 0.0.29 on Apple M4 macOS. From the repository root run

```sh
export PATH="$HOME/.blood/bin:$PATH"
mkdir -p bin
blood build cli.main --release -o bin/pyblood
./bin/pyblood examples/score.py
./bin/pyblood -c 'print("damage", 3 * 7)'
blood check
blood lint
blood test --release
```

The two examples print `6000` and `damage 21`. The CLI binds only `print` and sets
`__name__` to `"__main__"`. Output is buffered until success. Script errors include
the line number and exit with status 1. File and usage errors exit with status 2.

## Embed the interpreter in Blood

Add the `pyblood` package to the host workspace and `Dep { name: "pyblood" }`
to the host package dependencies. Compile [event.py](examples/event.py) once
when the asset loads. For each event the host can use a function like this one.

```blood
pub fn on_event(script: pyblood.Program, level: i64) -> pyblood.Output fails { pyblood.Problem } {
    let vars: Map<str, pyblood.Value> = Map.new()
    vars.insert("level", .Number { n: level })
    script.run(vars, 10000)?
}
```

Use `let script = pyblood.compile(source)?` to create the program. At level 7 the
result contains `game.hit("boss", 23)`. Each command carries a source line, name
and positional values. Validate names, arity, types and game-specific ranges before
applying actions. See [the host example](bench/main.blood) for a working dispatch
loop. The returned globals can be passed to the next run. A failed run consumes
its input map, so pass a clone if you need rollback.

Calls are requests. They cannot return a value or change variables later in the
same execution. A failed script returns no commands. The host controls dispatch
and must decide how to handle partial failures during dispatch. This is a Blood
source package. Other engines would need a binding to their host language.

## Interpreter syntax and differences

- One statement per line, spaces for indentation, ASCII identifiers, comments,
  UTF-8 quoted strings with simple escapes, checked signed 64-bit decimal integers,
  booleans and `None`.
- Assignment and augmented assignment, parentheses, unary minus, `not`, integer
  `+ - * %`, string addition, equality, integer ordering, and truth tests.
- Multiline `if` and optional `else`, `while`, `pass`, standalone calls including
  dotted names. Dotted names identify host actions without Python attribute lookup.
- No imports, user functions, classes, containers, floats, division, `for`,
  `and/or`, chained comparisons, keyword arguments, exception handling or REPL.
  This is a subset parser, not a Python syntax checker. Some invalid Python can
  be accepted and Python's name binding and error behavior differ.
- The instruction budget bounds VM steps (10 million in the CLI). It does not
  bound parsing time, allocations, output volume or host work. Use trusted scripts.
  Expression and block nesting are limited to 64 levels.

## Compile Python to native Blood

Build the CLI once using the instructions above. Compile the arithmetic example
or the [game example](tests/extended/game.py) with its [local module](tests/extended/rules.py).

```sh
bin/pyblood --emit-blood examples/score.py > bin/score.blood
blood run bin/score.blood
./build-native examples/score.py bin/score
./bin/score
./build-native tests/extended/game.py bin/game
./bin/game
```

The two score runs print `6000`. The shell helper puts the generated source in a
temporary package and invokes the Blood release compiler. The resulting binary
requires neither Python nor PyBlood. Compile ahead of time and reuse the binary.

### Typed compiler syntax

| Feature | Supported cases |
|---|---|
| Functions | Top-level definitions, positional parameters, scalar annotations, return values, specialization by argument type, recursion with known return type |
| Lists | Homogeneous literals, indexing including negative offsets, writes, append, iteration, numeric sum, length |
| Dictionaries | Homogeneous integer or string keys, homogeneous values, nested dictionaries, lookup, assignment, key iteration, `get(key, default)` |
| Classes | Constructors with `__init__`, instance fields, methods, mutation, shared references |
| Numbers | Signed 64-bit integers, double precision floats, mixed arithmetic, `/`, `//`, `%`, `**`, conversions, min, max and abs |
| Control flow | Conditions, loops, `for` over collections or integer ranges, break, continue, short-circuit conditions |
| Imports | `import name`, `import name as alias`, `from name import symbol`, aliases, sibling modules and selected `math` functions |

Local modules resolve beside the input script. They may contain definitions,
imports and simple scalar literal constants. The translator reads source files
without executing Python imports. Selected math operations include square root,
trigonometry, logarithms, exponentials, floor, ceil, hypot and pi. Use a single
import per line. No package search, relative package imports, native extensions,
or arbitrary standard library support is provided.

The compiler specializes functions when called. Generating a file does not
validate unused function bodies or export them as a library. Call the functions
from a top-level entry script to exercise them. Use consistent types, initialize
locals before entering a branch, and give each empty container its first typed
write before reading it. The first write can occur in a loop.

Lists, dictionaries and instances use typed storage pools for each entry
invocation. An alias sees mutations made through another reference. Objects stay
allocated until the invocation finishes, so repeatedly constructing temporary
lists in long loops can grow memory use. Avoid unbounded workloads.

### Generate a game module

```sh
bin/pyblood --module bench.event examples/event.py level > bin/event.blood
bin/pyblood --module bench.score examples/score.py > bin/score-module.blood
```

Place the emitted file in the target package. The repository already includes
[the generated event](bench/event.blood) and [score loop](bench/score.blood).
For `bench.event`, the package namespace is `bench` and the generated function
is `py_event(mut host: Host, arg_level: i64)`. Additional input names become
positional parameters in the supplied order. Choose a valid Blood namespace
and a unique function name. The library equivalent is
`pyblood.translate(source, "examples/event.py", "bench.event", ["level"])?`.
The calling function needs `std.sys.Fs` for sibling module resolution.
Pass an empty target and empty input list for a standalone program.

Provide a `Host` type and methods in the same package, as in
[bench/host.blood](bench/host.blood). A Python call becomes a direct method
call with positional arguments. The generator prefixes method names with
`py_`, doubles underscores, and replaces dots with `_d_`. For example,
`game.hit("boss", damage)` calls `host.py_game_d_hit("boss", v_damage)`.
Module mode routes `print` through `host.py_print` too. The Blood compiler
checks method availability and signatures. The host must supply one consistent
signature per command. Module functions communicate through the host and
do not return the interpreter's globals map.

### Typed compiler limits

- External module inputs are integers. Host commands take scalar arguments.
  Keep application state in the host between invocations.
- No inheritance, decorators, closures, default or keyword arguments, exception
  handling, comprehensions, slicing, tuples, heterogeneous collections or
  general mutable globals. Methods and attributes have fixed types.
- Numeric formatting, float rounding, boolean operators and object comparisons
  can differ from CPython. Use `and` and `or` for boolean conditions. Nonnegative
  integer literal exponents preserve integer results. Other powers use floats.
- Each variable must keep one type and have a value on every path before use.
  Variables first assigned inside a loop may be undefined afterwards.
- Host methods execute immediately. They can change game state before a later
  error. Native execution has no VM budget, command rollback or string size
  cap. Arithmetic overflow and zero divisors can cause Blood errors or traps.
  Use trusted, tested inputs and bounded loops.
- Run `tests/native.sh` after building the CLI to verify that fresh output
  matches both checked-in modules and that five standalone programs match
  CPython byte for byte. Three also run through the interpreter.
