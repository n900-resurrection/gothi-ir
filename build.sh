#!/bin/bash
# Nothing to compile: check that the files are valid and the sample parses and encodes, copy them to build/out.   make -C apps/gothi-ir build
# Output: /project/build/out/gothi-ir-$VERSION/{module/ir, ir}
set -euo pipefail
VERSION="${VERSION:-0.1.2}"
PROJ=/project
HERE="$PROJ/apps/gothi-ir"
OUT="$PROJ/build/out/gothi-ir-$VERSION"
python3 -I -m py_compile "$HERE"/module/ir/*.py
find "$HERE" -name __pycache__ -prune -exec rm -rf {} +
python3 -I - "$HERE" <<'PY'
import json, os, sys
here = sys.argv[1]
sys.path.insert(0, os.path.join(here, "module", "ir"))
import ir_lib
d = json.load(open(os.path.join(here, "module", "ir", "module.json")))
assert d["type"] == "python" and d["entry"] == "module.py"
buttons, errors = ir_lib.parse(open(os.path.join(here, "samples", "Samsung_TV_basic.ir")).read())
assert buttons and not errors, errors
for b in buttons:
    p = ir_lib.encode(b)
    assert len(p.timings) % 2 == 1 and len(p.timings) <= 255
print("manifest ok:", d["title"], "-", len(buttons), "buttons in the sample")
PY
rm -rf "$OUT"; mkdir -p "$OUT/module" "$OUT/ir"
cp -r "$HERE/module/ir" "$OUT/module/ir"
cp "$HERE"/samples/*.ir "$OUT/ir/"
