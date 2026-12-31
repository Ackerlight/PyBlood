# Reproducing the benchmarks

Run `./scripts/benchmark` from a checkout with Blood 0.0.29 on PATH and
CPython 3.10 or later. No external project, game engine, Python packages or
input downloads are needed. Run three times on an idle machine and report
all rounds with the CPU, OS and versions. Keep power settings consistent.
The script builds release executables in bin/ and checks outputs first.

| Workload | Measurement | What the comparison includes |
|---|---|---|
| Event | CPU ns per dispatch | Conditionals and a host call for one of ten levels |
| Score | CPU ns per script | 1,000 arithmetic iterations and output dispatch |
| Startup | Wall ms per launch | Fresh process printing 42, including captured output |
| Activity report | Wall ms per launch | 1,000 generated JSON records, local helper import, grouping, sorting and printing |

[Blood](../bench/main.blood) runs each in-process case once for warmup
and seven times for measurement. The C clock binding assumes one million
ticks per second and a 64-bit clock. Tiny native routines can be inlined.
Generated and handwritten cases use the same typed host. Direct mode
only computes the checksum. The interpreter builds and dispatches queued
commands. [CPython](../bench/compare.py) measures parsing, cached code with
a fresh scope, and a function with local variables. Each mode checks totals.

The [application driver](../bench/application.py) runs the same generated
fixture through the actual CPython script and its migrated executable. It
reports build time separately and checks all output bytes. Both startup
and application measurements alternate launch order. Startup uses 15
timed launches per implementation and the application uses seven, after
one warmup each. CPU timings and fresh-process timings answer different
questions. These examples cannot predict application-wide performance.

The [sample run](../bench/sample.txt) records one development machine
under variable load. Compare your own medians before drawing conclusions.
