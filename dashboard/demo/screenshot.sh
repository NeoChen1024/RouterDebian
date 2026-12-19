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
trap 'kill "$server" "$browser" 2>/dev/null; wait "$browser" 2>/dev/null; rm -rf "$profile"' EXIT
sleep 2
node "$here/shot.mjs" "$debug" "http://127.0.0.1:$port/" 1920 dark "$out"
echo "wrote $out" >&2
