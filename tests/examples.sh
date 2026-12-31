#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
reference=${NUMPY_PYTHON:-python3}
check_example() {
    script=$1
    shift
    ./build-native "$script" "$tmp/demo"
    "$reference" -B "$script" "$@" > "$tmp/python"
    "$tmp/demo" "$@" > "$tmp/blood"
    diff -u "$tmp/python" "$tmp/blood"
    echo "$script OK"
}
check_example examples/game/battle.py
check_example examples/image/threshold.py
check_example examples/application/report.py examples/application/activity.json
./migrate examples/application --build -o "$tmp/project"
"$tmp/project/bin/report" examples/application/activity.json > "$tmp/report"
diff -u "$tmp/python" "$tmp/report"
"$tmp/project/functions" 'totals.py::by_category' '[[{"category":"walk","minutes":4}]]' > "$tmp/value"
python3 -c 'import json,sys; assert json.load(sys.stdin)=={"walk":4}' < "$tmp/value"
