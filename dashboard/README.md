# routerdebian-dashboard

`routerdebian-dashboard` is a read-only web page with the live state of a Debian router. It is a separate part of
the project: the skill does not install it.

The dashboard has two programs:

- `routerdebian-dashboard` serves the page. It needs no privilege.
- `routerdebian-collector` reads the state that needs a privilege (WireGuard, FRR, nftables counters) and sends it
  to the dashboard over a Unix socket. It is optional.

## What the page shows

| Section | Content | Source |
|---|---|---|
| WAN | The sum of the bit rates and the packet rates of the WAN interfaces, a graph of the last 300 samples, and the byte totals | rtnetlink link dump |
| Default routes | The IPv4 and IPv6 default routes of all routing tables, with their next hops | rtnetlink route dump |
| System | CPU use (total and per CPU), load average (1, 5 and 15 min), interrupts, softirqs and context switches per second, memory, conntrack entries, uptime, temperatures | `/proc`, `/sys/class/hwmon`, `/sys/class/thermal` |
| Disks | Read and write bytes per second, reads and writes per second, and busy time of each whole block device (no partitions, loop or RAM devices) | `/proc/diskstats`, `/sys/block` |
| VRRP | Each keepalived instance with `use_vmac`: VRID, family, MASTER or not, virtual addresses | rtnetlink link and address dumps |
| WireGuard | Each peer of each device: endpoint, allowed IPs, age of the latest handshake, rates (collector only) | generic netlink `wireguard` |
| Routing (FRR) | BGP peers (state, AS, uptime, prefixes in and out), OSPF and OSPFv3 neighbors, BFD sessions (collector only) | FRR vty sockets |
| Firewall counters | Each nftables rule with a counter: packets and bytes per second and in all, named by the rule comment (collector only) | nf_tables netlink rule dump |
| Interfaces | State, rates, packet rates, errors, drops, MAC and addresses of each interface | rtnetlink link and address dumps |

The page hides interfaces that are down, but it always shows the WAN interfaces. A check box shows all interfaces.
If the lower interface of an interface is in another network namespace (for example a veth of a container), the page
shows the namespace id instead of a name.

## Design

### Dashboard

- The program starts no other program. It reads the kernel through rtnetlink sockets, `/proc` and `/sys`.
- The program needs no capability. A user with no capability can read the rtnetlink dumps of links, addresses and
  routes (lab, Debian 13, Linux 6.12.122+deb13-amd64).
- The HTTP server is hyper on a single-thread tokio runtime.
- One task takes the samples. All connections receive the same sample through Server-Sent Events (`/events`).
  A connection receives only the newest sample, so a slow client does not make a queue.
- The sample reads block, so they run on the blocking thread pool of tokio. A large route dump then does not stop
  the HTTP connections.
- If no connection waits for samples, the sampling task stops. It starts again at the next connection.
- The program reads the link counters at each sample. It reads the addresses and the routes again only after a
  netlink notification about a change.
- The program keeps no history and writes no file. The page keeps the graph data in the browser.
- The HTTP server accepts only GET, with HTTP/1.1. If all connections of an address are in use, it replies 503.

The program asks for all routes of all tables and keeps the default routes. A router with a full BGP table therefore
makes a large dump after each route change.

### Collector

The page faces the network, so the program that serves it has no privilege. The state that needs a privilege comes
from a separate program with a small attack surface:

- The collector has CAP_NET_ADMIN and no other capability. It opens no network socket.
- On a router with FRR, the collector is also in the group `frrvty`, so that it can connect to the vty sockets of
  the FRR daemons. A vty accepts every command, also configuration commands. The collector sends only `enable` and
  four fixed `show ... json` commands. `enable` is necessary: bfdd has `show bfd peers` only in the enable node
  (production router, FRR 10.7.1).
- The collector reads the nftables rules with a counter at each sample. It names a counter by the comment of its
  rule, so a rule with a counter needs a comment that no other rule of its chain has ([routerdebian counters](../README.md)
  checks the files). A reload can give the rule a new handle, but the comment stays, so the rate continues over the
  reload. A rule without a comment shows its handle. The page hides rules with no packets; a check box shows them.
- The collector reads FRR at every fifth sample (`--frr-every`), because neighbor states change seldom. A daemon
  without a socket is not running, and gives no error.
- The collector only sends. It reads nothing from the connection, so the dashboard cannot give it a command.
- systemd makes the socket (`routerdebian-collector.socket`). Members of the group `routerdebian-socket` can connect.
- The collector serves one connection at a time. It samples only while a connection is open. The dashboard keeps
  the connection open only while the page has clients.
- The output types of the collector have no field for a private key or a preshared key.

Each message is one line of JSON:

```json
{"v": 1, "section": "wireguard", "time_ms": 0, "interval_ms": 1000.1, "data": {}}
```

The dashboard reads `v` and `section` and copies `data` unchanged into the snapshot. A new section therefore changes
only the collector and the page. The dashboard refuses a line with another `v` or with a section name that is not
1 to 32 characters of `a-z`, `0-9`, `-` and `_`. A section name that the dashboard uses itself keeps the dashboard
data. If the connection fails, the dashboard tries again after 5 s, and the page shows the error.

### VRRP

The program finds a VRRP instance by the virtual router MAC address of its interface: `00:00:5e:00:01:VRID` (IPv4)
or `00:00:5e:00:02:VRID` (IPv6), from RFC 5798. keepalived uses these addresses only with `use_vmac`. An instance
without `use_vmac` is not on the page.

keepalived puts the virtual addresses on the interface only in the MASTER state (lab, keepalived on Debian 13). The
page therefore shows MASTER if the interface has an address of global scope. Otherwise it shows "BACKUP or FAULT":
the kernel state does not tell these two apart. The column of the interface state shows FAULT that a link failure
causes.

## Page files

The built-in page is the reference front end; its files are in [web/](web/). With `web-dir`, the program gives the
files of that directory instead, so another front end can use the same data:

- `/events`, `/snapshot.json` and the other endpoints of the program have priority over files of the same name.
- The program gives only regular files below the directory. It refuses `..`, names that start with `.`, and symlinks
  that lead out of the directory. It gives `index.html` for `/` and for a path that ends with `/`.
- The Content-Type comes from the file name extension. The Content-Security-Policy does not change: scripts and
  styles must come from the same directory.
- The program reads a file at each request, so a change in the directory needs no restart.

## Snapshot format

`/events` and `/snapshot.json` send one JSON document for each sample:

```json
{"v": 1, "host": "router", "time_ms": 0, "collector": null, "sections": {"wan": {"source": "dashboard", "time_ms": 0, "interval_ms": 1000.2, "data": {}}}}
```

- `v` is the version of the envelope. A new section or a new field in a section does not change it.
- `sections` has one entry for each section: `wan`, `routes`, `vrrp`, `interfaces`, `system` and `disks`, and
  `wireguard`, `frr` and `nft` from the collector.
- `collector` is the state of the connection to the collector (`connected`, `error`), or null if no collector is
  configured.
- `source` tells which program made the section. `interval_ms` is the time since the previous sample of the
  section, or null if the section has no rates in this sample.
- The program copies the `data` of a section unchanged. A reader ignores sections and fields that it does not know.

## Build

Install the Rust toolchain with [rustup](https://rustup.rs/). The build needs Rust 1.88 or later and a musl target.
The musl build is a static binary, so it runs on Debian without a matching glibc version.

```sh
rustup target add x86_64-unknown-linux-musl
cargo build --release --locked --target x86_64-unknown-linux-musl
```

The build makes both programs. `Cargo.lock` is in the repository. `--locked` builds with the dependency versions of
that file.

For an arm64 router, use the target `aarch64-unknown-linux-musl` and a linker for that target.

## Use

The program reads its settings from a TOML file, then from the command line. An option on the command line replaces
the key of the file with the same name. If the program has no value from either, it uses the default.

```sh
routerdebian-dashboard                                    # reads /etc/routerdebian/dashboard.toml, if it exists
routerdebian-dashboard --config site.toml --wan ppp0,ppp1 # replaces "wan" of site.toml
```

[dashboard.toml](dashboard.toml) is an example file. An unknown key or a value of the wrong type stops the program
with exit code 2.

| Key | Option | Default | Meaning |
|---|---|---|---|
| | `--config PATH` | `/etc/routerdebian/dashboard.toml` | Configuration file. A file that `--config` names must exist. |
| `listen` | `--listen ADDR:PORT` | `["127.0.0.1:8180"]` | Addresses to listen on. Give the option again for more addresses. |
| `wan` | `--wan NAME` | `[]` | Interfaces for the WAN total. Give the option again, or separate the names with commas. |
| `interval-ms` | `--interval-ms N` | 1000 | Time between two samples, from 200 to 60000 ms. |
| `max-connections` | `--max-connections N` | 32 | Maximum number of open connections for each address. |
| `collector` | `--collector PATH` | none | Unix socket of the collector. Without it, the page has no collector sections. |
| `web-dir` | `--web-dir PATH` | none | Directory of the page files. Without it, the program gives its built-in page. |
| `disable` | `--disable NAME` | `[]` | Sections that the program does not read: `wan`, `routes`, `vrrp`, `interfaces`, `system`, `disks`. |
| `exclude-interfaces` | `--exclude-interfaces PATTERN` | `[]` | Interfaces that the interfaces section leaves out. The WAN total still counts them. |
| `exclude-disks` | `--exclude-disks PATTERN` | `[]` | Block devices that the disks section does not read. |
| `exclude-sensors` | `--exclude-sensors PATTERN` | `[]` | Temperature sensors that the system section does not read. |
| | `--once` | | Take two samples, write the second one as JSON to stdout, and stop. |

`/snapshot.json` gives one sample as JSON.

`routerdebian-collector` reads `/etc/routerdebian/collector.toml` if it exists ([collector.toml](collector.toml) is an
example), then its options. The same rules apply as for the dashboard.

| Key | Option | Default | Meaning |
|---|---|---|---|
| | `--config PATH` | `/etc/routerdebian/collector.toml` | Configuration file. A file that `--config` names must exist. |
| | `--listen PATH` | none | Socket path, if systemd does not pass a socket. |
| `interval-ms` | `--interval-ms N` | 1000 | Time between two samples, from 200 to 60000 ms. |
| `frr-dir` | `--frr-dir PATH` | `/run/frr` | Directory of the FRR vty sockets. |
| `frr-every` | `--frr-every N` | 5 | Read FRR at every Nth sample. |
| `nft-exclude` | `--nft-exclude PATTERN` | `[]` | Leave out the counter rules that match `FAMILY TABLE` or `FAMILY TABLE CHAIN`. `*` matches any value. |
| `disable` | `--disable NAME` | `[]` | Sections that the collector does not read: `wireguard`, `frr`, `nft`. |
| `exclude-wireguard` | `--exclude-wireguard PATTERN` | `[]` | WireGuard devices that the collector does not read. |
| | `--once` | | Write the lines of one sample, with FRR, to stdout and stop. |

### Sections and exclusions

- A disabled section is not read: the program opens none of its files and sends none of its netlink requests. The
  snapshot then has no entry for it, and the page hides its box.
- An exclude pattern is a name with `*` (any text) and `?` (one character). There are no other special characters.
- The collector reads its own sections, so `wireguard`, `frr`, `nft` and their exclusions are settings of the
  collector, in `/etc/routerdebian/collector.toml`.
- On the command line, a list option replaces the list of the file. Separate names with commas, or give the option
  again.

### WAN interfaces

Give the interfaces that carry the traffic to the provider, and no interface under them. For a PPPoE session, give
the PPP interface (for example `ppp0`), not its Ethernet or VLAN interface. Both carry the same packets, so the total
counts them two times. A tunnel that runs over the WAN also counts two times.

If a WAN interface does not exist, the page names it in red. If an interface has no rate in a sample, the page
names it too. This occurs after a PPPoE session starts again, because the new interface starts its counters at 0.

## Install

1. Copy the binaries to `/usr/local/bin/`.
2. Copy [routerdebian-socket.sysusers](routerdebian-socket.sysusers) to
   `/etc/sysusers.d/routerdebian-socket.conf` (make the directory if it does not exist), then run
   `systemd-sysusers`. The dashboard unit needs this group, also without the collector.
3. Copy [dashboard.toml](dashboard.toml) to `/etc/routerdebian/dashboard.toml`. Set `listen` and `wan`, and
   `collector` if you install the collector. For the collector, also copy [collector.toml](collector.toml) to
   `/etc/routerdebian/collector.toml` if you change a default.
4. Copy the units to `/etc/systemd/system/`: [routerdebian-dashboard.service](routerdebian-dashboard.service), and
   for the collector [routerdebian-collector.socket](routerdebian-collector.socket) and
   [routerdebian-collector.service](routerdebian-collector.service).
5. On a router with FRR, copy [routerdebian-collector-frr.conf](routerdebian-collector-frr.conf) to
   `/etc/systemd/system/routerdebian-collector.service.d/frr.conf`. The main unit does not name the group
   `frrvty`: without FRR the group does not exist, and the unit would not start.
6. Run `systemctl enable --now routerdebian-collector.socket` (collector only), then
   `systemctl enable --now routerdebian-dashboard`.

Both units run their program as a dynamic user, and allow the execution of their binary only. The group of the
socket has a name of its own: systemd makes a dynamic user and a group with the name of the unit, so a static group
`routerdebian-dashboard` stops the dashboard unit (lab, Debian 13: "User or group with specified name already
exists").

## Access

The page has no authentication. Listen on an address of the management network only.

For access from the internet, do not open the port. Use a tunnel or a proxy with its own access control, for example
`cloudflared` with Cloudflare Access. Then also listen on `127.0.0.1` for the tunnel. The program sends a comment line
on `/events` after 15 s without a sample, so a proxy does not close an idle stream.

## Tests

- `cargo test` runs the unit tests of the parsers and of the rate calculation.
- [lab/dashboard-check.py](../lab/dashboard-check.py) compares one sample with the output of iproute2 on a lab
  router.
- [lab/wireguard-check.py](../lab/wireguard-check.py) compares the WireGuard section with the output of
  `wg show all` on a lab router. It does not ask wg for private keys.
- [lab/frr-check.py](../lab/frr-check.py) compares the FRR section with the JSON output of vtysh.
- [lab/nft-check.py](../lab/nft-check.py) compares the nft section with `nft -j list ruleset`.
