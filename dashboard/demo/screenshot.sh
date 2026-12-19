#!/bin/sh
# Make the picture of the dashboard page with example data (README.md of this directory).
# usage: screenshot.sh [OUT.png]   (run from any directory)
set -eu
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../.." && pwd)
out=${1:-$here/dashboard.png}
port=18190
debug=9333
profile=$(mktemp -d)
"$root/.venv/bin/python" "$here/demo.py" serve --port "$port" &
server=$!
chromium --headless=new --disable-gpu --hide-scrollbars --remote-debugging-port="$debug" --user-data-dir="$profile" \
    about:blank 2>/dev/null &
browser=$!
# The child processes of Chromium can still write to the profile for a moment after the main process ends.
cleanup() {
    kill "$server" "$browser" 2>/dev/null || true
    wait "$browser" 2>/dev/null || true
    for _ in 1 2 3 4 5; do
        rm -rf "$profile" 2>/dev/null && return
        sleep 1
    done
    echo "could not remove $profile" >&2
}
trap cleanup EXIT
sleep 2
node "$here/shot.mjs" "$debug" "http://127.0.0.1:$port/" 1920 dark "$out"
echo "wrote $out" >&2
