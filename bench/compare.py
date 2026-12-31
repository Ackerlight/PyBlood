"""Reference only. Run from the workspace root with each CPython version."""
from pathlib import Path
from statistics import median
from time import perf_counter_ns, process_time_ns
import subprocess
import sys


class Game:
    def __init__(self):
        self.calls = []

    def hit(self, target, damage):
        self.calls.append(("game.hit", target, damage))

    def output(self, score):
        self.calls.append(("print", score))


def measure(name, mode, count):
    path = Path(f"examples/{name}.py")
    source = path.read_text()
    code = compile(source, str(path), "exec")
    game = Game()
    env = {"game": game, "print": game.output}
    exec("def run(level):\n" + "".join("    " + s + "\n" for s in source.splitlines()), env)
    run = env.pop("run")
    samples = []
    for trial in range(8):
        total = 0
        start = process_time_ns()
        for i in range(count):
            if mode == "function":
                run(i % 10)
            else:
                scope = env.copy()
                scope["level"] = i % 10
                exec(code if mode == "cached" else source, scope)
            for call in game.calls:
                total += call[-1] * (2 if call[0] == "game.hit" and call[1] == "boss" else 1)
            game.calls.clear()
        elapsed = process_time_ns() - start
        assert total == (253 * (count // 10) if name == "event" else 6000 * count), total
        if trial:
            samples.append(elapsed / count)
    print(name, mode, round(median(samples), 1), "ns/run", flush=True)


def blood():
    rows = subprocess.check_output(["./bin/measure"], text=True)
    groups = {}
    for line in rows.splitlines():
        is_event, mode, count, total, elapsed = line.split()
        count = int(count)
        name = "event" if is_event == "true" else "score"
        if name == "event":
            assert int(total) == 253 * (count // 10)
        else:
            assert int(total) == 6000 * count
        groups.setdefault((name, mode), []).append(int(elapsed) / count)
    assert len(groups) == 9
    for key, samples in groups.items():
        assert len(samples) == 7
        print("Blood", *key, round(median(samples), 2), "ns/run", flush=True)


print(sys.version, flush=True)
if "--blood" in sys.argv:
    blood()
measure("event", "cached", 20000)
measure("event", "parse", 2000)
measure("event", "function", 20000)
measure("score", "cached", 100)
measure("score", "function", 100)
if "--startup" in sys.argv:
    timings = {sys.executable: [], "./bin/pyblood": []}
    if "--blood" in sys.argv:
        timings["./bin/startup"] = []
    for i in range(16):
        for exe in list(timings)[::1 if i % 2 else -1]:
            start = perf_counter_ns()
            output = subprocess.check_output([exe] if exe == "./bin/startup" else [exe, "-c", "print(42)"])
            elapsed = perf_counter_ns() - start
            assert output == b"42\n"
            if i:
                timings[exe].append(elapsed / 1e6)
    for exe, samples in timings.items():
        print("CPython" if exe == sys.executable else exe, "startup ms", round(median(samples), 3), flush=True)
