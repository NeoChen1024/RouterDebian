#!/bin/sh
# Record a parser fixture from a lab RouterOS router: the export in three modes and, as the independent reference,
# the values that RouterOS reports for each exported menu with ":serialize to=json [... print as-value]".
# Use a lab router only. The export contains /user ssh-keys, so give the router a lab-only key first.
# Load the synthetic configuration first: copy seed.rsc to the router and run "/import file-name=seed.rsc".
# Usage: capture.sh SSH_TARGET OUTPUT_DIR [ssh options...]
set -eu
target=$1
out=$2
shift 2
mkdir -p "$out"
[ -e "$out/export-default.rsc" ] && { echo "capture.sh: $out holds a fixture already" >&2; exit 1; }
here=$(cd "$(dirname "$0")" && pwd)
python=$here/../../.venv/bin/python

for mode in default terse verbose; do
	opt=$mode
	[ "$mode" = default ] && opt=""
	ssh "$@" "$target" "/export $opt file=rd-capture-$mode" >/dev/null
	sleep 1
	scp -q "$@" "$target:rd-capture-$mode.rsc" "$out/export-$mode.rsc"
	ssh "$@" "$target" "/file remove rd-capture-$mode.rsc" >/dev/null
	# The system id identifies the router (licence); the fixture keeps the line but not the value.
	sed -i 's/^# system id = .*\r$/# system id = REMOVED\r/' "$out/export-$mode.rsc"
done

# The menus of the default export, in order; one JSON document for each.
"$python" -I -c '
import json, sys
from routerdebian.rsc import parse_export
paths = dict.fromkeys(c.path for c in parse_export(open(sys.argv[1], encoding="ascii").read()).commands)
print("\n".join(paths))' "$out/export-default.rsc" | while read -r path; do
	printf '%s\t' "$path"
	ssh -n "$@" "$target" ":put [:serialize to=json [$path print as-value]]" | tr -d '\r'
done > "$out/oracle.tsv"
wc -l "$out"/* >&2
