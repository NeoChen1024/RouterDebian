# routerdebian-dashboard

`routerdebian-dashboard` is a read-only web page with the live state of a Debian router. It is a separate part of
the project: the skill does not install it.

## What the page shows

| Section | Content | Source |
|---|---|---|
| WAN | The sum of the rates of the WAN interfaces, a graph of the last 300 samples, and the byte totals | rtnetlink link dump |
| Default routes | The IPv4 and IPv6 default routes of all routing tables, with their next hops | rtnetlink route dump |
| System | CPU use (total and per CPU), load, memory, conntrack entries, uptime, temperatures | `/proc`, `/sys/class/hwmon`, `/sys/class/thermal` |
| Interfaces | State, rates, packet rates, errors, drops and addresses of each interface | rtnetlink link and address dumps |

The page hides interfaces that are down, but it always shows the WAN interfaces. A check box shows all interfaces.
If the lower interface of an interface is in another network namespace (for example a veth of a container), the page
shows the namespace id instead of a name.

## Design

- The program starts no other program. It reads the kernel through rtnetlink sockets, `/proc` and `/sys`.
- The program needs no capability. A user with no capability can read the rtnetlink dumps of links, addresses and
  routes (lab, Debian 13, Linux 6.12.122+deb13-amd64).
- One thread takes the samples. All connections receive the same sample through Server-Sent Events (`/events`).
- If no connection waits for samples, the sampling thread stops. It starts again at the next connection.
- The program reads the link counters at each sample. It reads the addresses and the routes again only after a
  netlink notification about a change.
- The program keeps no history and writes no file. The page keeps the graph data in the browser.
- The HTTP server accepts only GET. It closes each connection after the reply, except `/events`.

The route dump contains all routes of all tables, because the kernel cannot filter a dump by prefix length. A router
with a full BGP table therefore makes a large dump after each route change.

## Build

The build needs Rust 1.88 or later. Build a static binary with musl. It runs on Debian without a matching glibc
version.

```sh
rustup target add x86_64-unknown-linux-musl
cargo build --release --target x86_64-unknown-linux-musl
```

For an arm64 router, use the target `aarch64-unknown-linux-musl` and a linker for that target.

## Use

```sh
routerdebian-dashboard --listen 192.0.2.1:8180 --wan ppp0
```

| Option | Default | Meaning |
|---|---|---|
| `--listen ADDR:PORT` | `127.0.0.1:8180` | Address to listen on. Give the option again for more addresses. |
| `--wan NAME` | none | Interface for the WAN total. Give the option again, or separate the names with commas. |
| `--interval-ms N` | 1000 | Time between two samples, from 200 to 60000 ms. |
| `--max-connections N` | 32 | Maximum number of open connections for each address. |
| `--once` | | Take two samples, write the second one as JSON to stdout, and stop. |

`/snapshot.json` gives one sample as JSON.

### WAN interfaces

Give the interfaces that carry the traffic to the provider, and no interface under them. For a PPPoE session, give
the PPP interface (for example `ppp0`), not its Ethernet or VLAN interface. Both carry the same packets, so the total
counts them two times. A tunnel that runs over the WAN also counts two times.

If a WAN interface does not exist, the page names it in red. If an interface has no rate in a sample, the page
names it too. This occurs after a PPPoE session starts again, because the new interface starts its counters at 0.

## Install

1. Copy the binary to `/usr/local/bin/routerdebian-dashboard`.
2. Copy [routerdebian-dashboard.service](routerdebian-dashboard.service) to `/etc/systemd/system/`.
3. Set `--listen` and `--wan` in `ExecStart`.
4. Run `systemctl enable --now routerdebian-dashboard`.

The unit runs the program as a dynamic user with no capability. It allows the execution of the binary only.

## Access

The page has no authentication. Listen on an address of the management network only.

For access from the internet, do not open the port. Use a tunnel or a proxy with its own access control, for example
`cloudflared` with Cloudflare Access. Then also listen on `127.0.0.1` for the tunnel. The program sends a comment line
on `/events` after 15 s without a sample, so a proxy does not close an idle stream.

## Tests

- `cargo test` runs the unit tests of the parsers and of the rate calculation.
- [lab/dashboard-check.py](../lab/dashboard-check.py) compares one sample with the output of iproute2 on a lab
  router.
