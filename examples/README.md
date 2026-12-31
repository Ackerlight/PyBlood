# Three small ports

Build the CLI using the [quick start](../README.md) first. Run these
commands from the repository root. Each input is a Python program that
also runs under CPython with the documented reference dependencies.

## Game logic

[Battle](game/battle.py) resolves damage after armor with an overridden
method. The remaining hit points are 26, 26 and 18.

```sh
./build-native examples/game/battle.py bin/battle
bin/battle
```

For queued commands or typed host methods see [event.py](event.py) and
the [Blood host](../bench/host.blood).

## Image processing

[Threshold](image/threshold.py) converts a generated color image to
grayscale and produces a binary mask. It needs no images or codecs.

```sh
./build-native examples/image/threshold.py bin/threshold
bin/threshold
```

## Migrating a small application

[Report](application/report.py) imports a [helper](application/totals.py),
reads [JSON](application/activity.json) and prints totals for two categories.
Run the project build with a fresh output folder.

```sh
./migrate examples/application --build -o bin/report-demo
bin/report-demo/bin/report examples/application/activity.json
bin/report-demo/functions 'totals.py::by_category' '[[{"category":"walk","minutes":4}]]'
```

The report prints design 25, testing 45 and Total 70. The standalone
function returns a JSON object with a walk total of 4. Run
`tests/examples.sh` to check all three against the reference interpreter.
