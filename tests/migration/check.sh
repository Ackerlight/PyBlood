#!/bin/sh
# Compare independent Python and Blood output directories.
set -eu
cd "$(dirname "$0")/../.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/ref" "$tmp/native" "$tmp/scan"
python3 tests/migration/app.py "$tmp/ref" > "$tmp/expected"
./build-native tests/migration/app.py "$tmp/app"
"$tmp/app" "$tmp/native" > "$tmp/actual"
diff -u "$tmp/expected" "$tmp/actual"
diff -ru "$tmp/ref" "$tmp/native"
cp tests/migration/app.py "$tmp/scan/"
printf 'import unsupported_package\nraise RuntimeError("never execute during scan")\n' > "$tmp/scan/blocked.py"
./migrate "$tmp/scan" -o "$tmp/report" --check
python3 - "$tmp/report/report.json" <<'PY'
import sys, json
with open(sys.argv[1]) as f:
    status = json.load(f)["summary"]
assert status["statuses"] == {"checked":1,"blocked":1},status
assert status["bundle"] == "checked",status
assert status["dependencies"]["unsupported_package"] == 1
PY

# Ignore linked inputs, keep report text inert and reject linked outputs.
ln -s "$tmp/scan/app.py" "$tmp/scan/link.py"
printf 'pass\n' > "$tmp/scan/<sample>|.py"
./migrate "$tmp/scan" -o "$tmp/safe"
grep -Fq '&#60;sample&#62;&#124;.py' "$tmp/safe/report.md"
if grep -Fq 'link.py' "$tmp/safe/report.json"; then exit 1; fi
ln -s "$tmp/expected" "$tmp/link"
if ./build-native tests/migration/app.py "$tmp/link" 2>/dev/null; then exit 1; fi
cmp "$tmp/expected" "$tmp/actual"
