"""Measure fresh processes on identical generated data, checking every result."""
import json
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def main():
    source = Path("examples/application/report.py")
    with tempfile.TemporaryDirectory() as directory:
        binary = Path(directory)/"report"
        data = Path(directory)/"log.json"
        data.write_text(json.dumps([{"category": "group"+str(i % 5), "minutes": i % 9 + 1}
                                    for i in range(1000)]))
        start = time.perf_counter()
        subprocess.run(["./build-native", source, binary], check=True)
        print("Report build seconds", round(time.perf_counter()-start, 3))
        commands = [[sys.executable, "-B", source, data], [binary, data]]
        expected = subprocess.check_output(commands[0])
        samples = [[], []]
        for trial in range(8):
            for index in (trial % 2, 1 - trial % 2):
                start = time.perf_counter_ns()
                output = subprocess.check_output(commands[index], timeout=60)
                elapsed = (time.perf_counter_ns()-start)/1e6
                if output != expected:
                    raise RuntimeError("report output mismatch")
                if trial:
                    samples[index].append(elapsed)
        print("Report, 1000 records,", platform.system(), platform.machine())
        for label, row in zip(("CPython", "Blood"), samples):
            print(label, "median ms", round(statistics.median(row), 3),
                  "samples", [round(x, 3) for x in row])


if __name__ == "__main__":
    main()
