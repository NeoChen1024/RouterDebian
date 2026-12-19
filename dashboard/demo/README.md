# Example picture of the dashboard

[dashboard.png](dashboard.png) shows the built-in page with example data. The data is invented: it is not from a
router. It uses documentation addresses (RFC 5737, RFC 3849), documentation AS numbers (RFC 5398) and documentation
MAC addresses (RFC 7042). The WireGuard keys are hashes of fixed texts.

Each section has a small number of rows. Each section also has one row that is not in the normal state, so the
picture shows how the page marks it: an interface that is down, a VRRP instance that is not MASTER, a BGP peer that is
not Established, a BFD session that is down, a WireGuard peer without a handshake and a firewall rule without packets.

## Files

| File | Content |
|---|---|
| `demo.py` | Makes the example snapshots and serves them with the page files of [../web/](../web/). |
| `shot.mjs` | Takes a picture of the whole page through the DevTools protocol of a headless Chromium. |
| `screenshot.sh` | Starts the two programs and writes `dashboard.png`. |

## Make the picture again

The script needs the repository `.venv` (Click), `chromium` and Node.js with a built-in `WebSocket` (Node.js 22 or
later).

1. Run `dashboard/demo/screenshot.sh`.
2. Read the line that the script writes to stderr. `status` must be `live`, and `hidden` must be empty. An item in
   `overflow` is a section that is wider than its box.
3. Look at the picture before you commit it.

If the data contract changes, check the example data against it:

```sh
.venv/bin/python dashboard/demo/demo.py dump /tmp/demo.json
cd dashboard && RD_SNAPSHOTS=/tmp/demo.json cargo test --test contract -- --ignored recorded
```
