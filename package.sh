#!/bin/bash
# Package gothi-ir: make -C apps/gothi-ir deb
# Output: /project/build/deb/gothi-ir_<VERSION>-<REV>_armel.deb
set -euo pipefail
PROJ=/project
. "$PROJ/scripts/debpack.sh"
PY_CONTENT_MTIME=1      # the date of every .py depends on its content: a stale .pyc is never used after an upgrade (see scripts/debpack.sh)

PKG=gothi-ir
VERSION="${VERSION:-0.2.0}"
OUT="$PROJ/build/out/gothi-ir-$VERSION"
STAGE="$PROJ/build/deb/stage-$PKG"
[ -f "$OUT/module/ir/module.json" ] || { echo "Missing build output in $OUT, run build.sh first (make build)"; exit 1; }

rm -rf "$STAGE"
mkdir -p "$STAGE/opt/gothi/modules" "$STAGE/opt/gothi/ir"
cp -r "$OUT/module/ir" "$STAGE/opt/gothi/modules/ir"
cp "$OUT"/ir/*.ir "$STAGE/opt/gothi/ir/"

SECTION=user/utilities
DEPENDS="gothi (>= 0.13.0), python3.11"
RECOMMENDS="pierogi"           # its scripts load the IR driver; without it the entry is simply not shown
DISPLAY_NAME="gothi: infrared"
SHORT_DESC="Module for gothi: infrared remotes (Flipper .ir files)"
LONG_DESC="Adds the entry Infrared to the menu Modules of gothi (restart gothi after the installation): a list of remotes, a list of their buttons, OK sends the button with the IR transmitter of the N900.
The remotes are Flipper .ir files. Put them in MyDocs/gothi/ir (copy from a computer over USB, or upload with the file server module) or in ~/.config/gothi/ir; they are found every time the module is opened. A sample remote (a Samsung TV) is installed in /opt/gothi/ir.
Protocols: NEC (also ext, 42, 42ext), Samsung32, SIRC (12, 15, 20 bits), RC5 and raw signals. The N900 can only send, it cannot learn a remote. The IR driver is loaded through pierogi and unloaded again when you leave the module.
Upstream: https://github.com/n900-resurrection/nokia-n900-apps"
debpack_build
