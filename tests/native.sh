#!/bin/sh
# Run after building the CLI. Python is only used as a reference here.
set -eu
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
bin/pyblood --module bench.event examples/event.py level > "$tmp/event.blood"
bin/pyblood --module bench.score examples/score.py > "$tmp/score.blood"
diff -u bench/event.blood "$tmp/event.blood"
diff -u bench/score.blood "$tmp/score.blood"
for source in examples/score.py tests/features.py tests/startup.py; do
    ./build-native "$source" "$tmp/app"
    "$tmp/app" > "$tmp/native"
    python3 "$source" > "$tmp/python"
    bin/pyblood "$source" > "$tmp/interpreted"
    diff -u "$tmp/python" "$tmp/native"
    diff -u "$tmp/python" "$tmp/interpreted"
done

# The extended language is a native compilation path, outside the stack VM.
for source in tests/extended/game.py tests/extended/collections.py; do
    ./build-native "$source" "$tmp/app"
    "$tmp/app" > "$tmp/native"
    python3 "$source" > "$tmp/python"
    diff -u "$tmp/python" "$tmp/native"
done
