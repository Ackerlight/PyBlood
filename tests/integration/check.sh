#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
reference=${NUMPY_PYTHON:-python3}
for test in arrays structures binary_io bindings threads classes standard vision; do
    script=tests/integration/$test.py
    ./build-native "$script" "$tmp/$test"
    "$reference" "$script" "$tmp/ref.bin" > "$tmp/expected"
    "$tmp/$test" "$tmp/native.bin" > "$tmp/actual"
    diff -u "$tmp/expected" "$tmp/actual"
    echo "$test OK"
done
cmp "$tmp/ref.bin" "$tmp/native.bin"
if [ "${PYBLOOD_BLENDER_TESTS:-0}" != 1 ]; then
    echo "Blender host tests skipped. Set PYBLOOD_BLENDER_TESTS=1 to include them."
    exit 0
fi
./build-native tests/integration/scene.py "$tmp/scene"
./run-bpy "$tmp/scene" > "$tmp/blender"
grep -E '^(SCENE|OBJECTS) ' "$tmp/blender" > "$tmp/actual"
printf 'SCENE Cube 3.0\nOBJECTS 2\n' > "$tmp/expected"
diff -u "$tmp/expected" "$tmp/actual"
echo "Blender scene OK"
./build-native tests/integration/expanded_scene.py "$tmp/expanded_scene"
./run-bpy "$tmp/expanded_scene" > "$tmp/blender"
grep -E '^(@pyblood|PLANE|FRAME|CAMERA|LIGHT|COUNT|EMPTY|CYLINDER)' "$tmp/blender" > "$tmp/actual"
cat > "$tmp/expected" <<'END'
PLANE Floor 4.0 8.0
CYLINDER 16 10
FRAME 10 5.0
CAMERA CAMERA 40.0
LIGHT LIGHT 250.0
COUNT 4
EMPTY 0
@pyblood ordinary output
END
diff -u "$tmp/expected" "$tmp/actual"
echo "Expanded Blender scene OK"
