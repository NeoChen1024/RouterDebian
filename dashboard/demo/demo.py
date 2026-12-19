"""Example data for a picture of the dashboard page.

The tool makes snapshots that follow the data contract (../contract/), with documentation addresses only, and serves
them with the built-in page. screenshot.sh uses it. The data is invented: it is not from a router.
"""

import base64
import hashlib
import http.server
import json
import math
import random
import time
from functools import partial
from pathlib import Path

import click

rng = random.Random(1)
START = time.time()
DAY = 86400


def key(name):
    """A text in the form of a WireGuard key. It is not a key of a real device."""
    return base64.b64encode(hashlib.sha256(b"demo key " + name.encode()).digest()).decode()


def addr(a, prefix, scope=0):
    return {"addr": a, "prefix": prefix, "peer": None, "scope": scope, "deprecated": False, "tentative": False, "dad_failed": False}


def iface(index, name, kind, mac, parent, up, oper, rx_bps, tx_bps, addrs, total_rx, total_tx, errors=0, drops=0, mtu=1500):
    pkt = 900
    return {
        "index": index,
        "name": name,
        "kind": kind,
        "mac": mac,
        "parent": parent,
        "parent_netnsid": None,
        "mtu": mtu,
        "up": up,
        "lower_up": up and oper != "down",
        "oper": oper,
        "rx_bytes": total_rx,
        "tx_bytes": total_tx,
        "rx_packets": total_rx // pkt,
        "tx_packets": total_tx // pkt,
        "rx_errors": errors,
        "tx_errors": 0,
        "rx_dropped": drops,
        "tx_dropped": 0,
        "rx_bps": rx_bps,
        "tx_bps": tx_bps,
        "rx_pps": rx_bps / 8 / pkt,
        "tx_pps": tx_bps / 8 / pkt,
        "addrs": addrs,
    }


def snapshot(i):
    """Sample number i. Rates change with i, so the WAN graph has a shape."""
    now = time.time()
    t = i / 300
    down = 180e6 * (0.55 + 0.35 * math.sin(t * 6.3) + 0.1 * rng.random())
    up = 42e6 * (0.5 + 0.3 * math.sin(t * 9.1 + 1) + 0.2 * rng.random())
    base_rx, base_tx = 412 * 2**30 + int(i * down / 8), 97 * 2**30 + int(i * up / 8)
    interfaces = [
        iface(
            1,
            "lo",
            None,
            "00:00:00:00:00:00",
            None,
            True,
            "unknown",
            2.1e5,
            2.1e5,
            [addr("127.0.0.1", 8, 254), addr("::1", 128, 254)],
            3 * 2**30,
            3 * 2**30,
            mtu=65536,
        ),
        iface(
            2,
            "wan0",
            None,
            "00:00:5e:00:53:01",
            None,
            True,
            "up",
            down,
            up,
            [addr("203.0.113.2", 24), addr("2001:db8:1::2", 64)],
            base_rx,
            base_tx,
            drops=12,
        ),
        iface(
            3,
            "lan0",
            None,
            "00:00:5e:00:53:02",
            None,
            True,
            "up",
            up * 0.98,
            down * 0.97,
            [addr("192.0.2.1", 24), addr("2001:db8:10::1", 64)],
            base_tx,
            base_rx,
        ),
        iface(
            4,
            "lan0.20",
            "vlan",
            "00:00:5e:00:53:02",
            "lan0",
            True,
            "up",
            3.2e6,
            1.8e7,
            [addr("198.51.100.1", 25)],
            21 * 2**30,
            88 * 2**30,
        ),
        iface(5, "eth3", None, "00:00:5e:00:53:03", None, False, "down", 0.0, 0.0, [], 0, 0),
        iface(
            6,
            "wg0",
            "wireguard",
            None,
            None,
            True,
            "unknown",
            2.4e5,
            1.1e6,
            [addr("198.51.100.129", 25), addr("2001:db8:ff::1", 64)],
            2 * 2**30,
            9 * 2**30,
            mtu=1420,
        ),
        iface(7, "vrrp4-lan0", "macvlan", "00:00:5e:00:01:14", "lan0", True, "up", 0.0, 0.0, [addr("192.0.2.254", 32)], 0, 0),
        iface(8, "vrrp6-lan0", "macvlan", "00:00:5e:00:02:14", "lan0", True, "up", 0.0, 0.0, [], 0, 0),
    ]
    cpus = [min(100.0, max(0.0, 9 + 6 * math.sin(t * 20 + k) + 4 * rng.random())) for k in range(4)]
    cpu = sum(cpus) / len(cpus)
    system = {
        "cpu_percent": cpu,
        "cpu_modes_percent": {
            "user": cpu * 0.35,
            "nice": 0.0,
            "system": cpu * 0.25,
            "iowait": 0.1,
            "irq": 0.4,
            "softirq": cpu * 0.35,
            "steal": 0.0,
        },
        "cpus_percent": cpus,
        "load": [0.42, 0.37, 0.31],
        "memory": {"total_kib": 16 * 2**20, "available_kib": 13 * 2**20, "swap_total_kib": 4 * 2**20, "swap_free_kib": 4 * 2**20},
        "uptime_s": 12 * DAY + 3 * 3600 + 17 * 60 + (now - START),
        "conntrack_count": 2412 + int(30 * math.sin(t * 5)),
        "conntrack_max": 262144,
        "temperatures": [
            {"name": "coretemp Package id 0", "celsius": 47.0},
            {"name": "nvme Composite", "celsius": 39.9},
            {"name": "drivetemp temp1", "celsius": 33.0},
        ],
        "interrupts_per_s": 18400 + 900 * rng.random(),
        "softirqs_per_s": 24100 + 1200 * rng.random(),
        "context_switches_per_s": 3900 + 300 * rng.random(),
        "procs_running": 2,
        "procs_total": 214,
        "root_fs_total_bytes": 64 * 2**30,
        "root_fs_available_bytes": 51 * 2**30,
    }
    wan = {
        "interfaces": ["wan0"],
        "missing": [],
        "no_rate": [],
        "rx_bps": down,
        "tx_bps": up,
        "rx_pps": down / 8 / 900,
        "tx_pps": up / 8 / 900,
        "rx_bytes": base_rx,
        "tx_bytes": base_tx,
    }
    vrrp = [
        {
            "interface": "vrrp4-lan0",
            "parent": "lan0",
            "family": 4,
            "vrid": 20,
            "master": True,
            "up": True,
            "addresses": ["192.0.2.254/32"],
        },
        {
            "interface": "vrrp6-lan0",
            "parent": "lan0",
            "family": 6,
            "vrid": 20,
            "master": False,
            "up": True,
            "addresses": ["2001:db8:10::fe/128"],
        },
    ]
    routes = [
        {
            "family": 4,
            "table": 254,
            "type": 1,
            "protocol": 3,
            "metric": None,
            "nh_id": None,
            "hops": [{"dev": "wan0", "gateway": "203.0.113.1"}],
        },
        {
            "family": 6,
            "table": 254,
            "type": 1,
            "protocol": 3,
            "metric": 1024,
            "nh_id": None,
            "hops": [{"dev": "wan0", "gateway": "2001:db8:1::1"}],
        },
    ]
    disks = [
        {
            "name": "nvme0n1",
            "read_bytes_per_s": 0.0,
            "write_bytes_per_s": 61440.0 + 4096 * (i % 3),
            "reads_per_s": 0.0,
            "writes_per_s": 6.0,
            "busy_percent": 0.2,
        },
        {
            "name": "sda",
            "read_bytes_per_s": 0.0,
            "write_bytes_per_s": 0.0,
            "reads_per_s": 0.0,
            "writes_per_s": 0.0,
            "busy_percent": 0.0,
        },
    ]
    peers = [
        {
            "public_key": key("peer laptop"),
            "endpoint": "203.0.113.50:51820",
            "allowed_ips": ["198.51.100.130/32", "2001:db8:ff::2/128"],
            "latest_handshake_s": int(now) - 41,
            "persistent_keepalive_s": 25,
            "rx_bytes": 2 * 2**30,
            "tx_bytes": 9 * 2**30,
            "rx_bps": 2.4e5,
            "tx_bps": 1.1e6,
        },
        {
            "public_key": key("peer phone"),
            "endpoint": None,
            "allowed_ips": ["198.51.100.131/32"],
            "latest_handshake_s": None,
            "persistent_keepalive_s": None,
            "rx_bytes": 0,
            "tx_bytes": 0,
            "rx_bps": 0.0,
            "tx_bps": 0.0,
        },
    ]
    wireguard = {
        "devices": [{"name": "wg0", "ifindex": 6, "public_key": key("wg0"), "listen_port": 51820, "fwmark": None, "peers": peers}],
        "error": None,
    }
    frr = {
        "bgp": [
            {
                "family": "ipv4Unicast",
                "peer": "203.0.113.1",
                "description": "upstream",
                "hostname": None,
                "remote_as": 64496,
                "state": "Established",
                "uptime_ms": (5 * DAY + 7200) * 1000,
                "prefixes_received": 1,
                "prefixes_sent": 2,
            },
            {
                "family": "ipv6Unicast",
                "peer": "2001:db8:1::1",
                "description": "upstream",
                "hostname": None,
                "remote_as": 64496,
                "state": "Established",
                "uptime_ms": (5 * DAY + 7100) * 1000,
                "prefixes_received": 1,
                "prefixes_sent": 1,
            },
            {
                "family": "ipv4Unicast",
                "peer": "192.0.2.2",
                "description": "backup router",
                "hostname": None,
                "remote_as": 64511,
                "state": "Active",
                "uptime_ms": None,
                "prefixes_received": None,
                "prefixes_sent": None,
            },
        ],
        "ospf": [
            {
                "router_id": "192.0.2.3",
                "state": "Full/DR",
                "interface": "lan0",
                "address": "192.0.2.3",
                "uptime_ms": (2 * DAY) * 1000,
            }
        ],
        "ospf6": [{"router_id": "192.0.2.3", "state": "Full", "interface": "lan0", "duration": "2d00:04:11"}],
        "bfd": [
            {
                "peer": "203.0.113.1",
                "local": "203.0.113.2",
                "interface": "wan0",
                "vrf": "default",
                "status": "up",
                "uptime_s": 5 * DAY + 7200,
                "diagnostic": "ok",
            },
            {
                "peer": "192.0.2.2",
                "local": "192.0.2.1",
                "interface": "lan0",
                "vrf": "default",
                "status": "down",
                "uptime_s": None,
                "diagnostic": "control detection time expired",
            },
        ],
        "errors": [],
    }

    def rule(table, chain, handle, comment, pps, size, family="inet"):
        return {
            "family": family,
            "table": table,
            "chain": chain,
            "handle": handle,
            "comment": comment,
            "packets": int(pps * 400000),
            "bytes": int(pps * 400000 * size),
            "pps": pps,
            "bps": pps * size * 8,
        }

    nft = {
        "rules": [
            rule("filter", "input", 11, "drop invalid", 0.4, 60),
            rule("filter", "input", 14, "ssh from lan", 1.2, 90),
            rule("filter", "forward", 21, "lan to wan", 4100.0, 700),
            rule("filter", "forward", 22, "guest to lan drop", 0.0, 0),
            rule("nat", "postrouting", 5, "masquerade wan", 210.0, 300, family="ip"),
        ],
        "excluded": 0,
        "error": None,
    }
    now_ms = int(now * 1000)
    sections = {
        "wan": ("dashboard", wan),
        "system": ("dashboard", system),
        "interfaces": ("dashboard", interfaces),
        "vrrp": ("dashboard", vrrp),
        "routes": ("dashboard", routes),
        "disks": ("dashboard", disks),
        "wireguard": ("collector", wireguard),
        "frr": ("collector", frr),
        "nft": ("collector", nft),
    }
    return {
        "v": 1,
        "host": "router",
        "time_ms": now_ms,
        "collector": {"connected": True, "error": None},
        "sections": {
            k: {"source": src, "schema": 1, "time_ms": now_ms, "interval_ms": 1000.0, "data": d} for k, (src, d) in sections.items()
        },
    }


class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/events":
            return super().do_GET()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        # 300 samples at once fill the WAN graph (the page keeps 300 points); then one sample each second.
        i = 0
        while True:
            self.wfile.write(b"data: " + json.dumps(snapshot(i)).encode() + b"\n\n")
            self.wfile.flush()
            time.sleep(0.005 if i < 300 else 1.0)
            i += 1

    def log_message(self, *args):
        pass


@click.group()
def cli():
    """Example data for a picture of the dashboard page."""


@cli.command()
@click.argument("path", type=click.Path(dir_okay=False, path_type=Path))
def dump(path):
    """Write one snapshot to PATH, for example to check it with the contract test (RD_SNAPSHOTS)."""
    path.write_text(json.dumps(snapshot(300)))


@cli.command()
@click.option("--port", default=18190, show_default=True)
@click.option("--web", "web_dir", type=click.Path(file_okay=False, exists=True), default=str(Path(__file__).parent.parent / "web"))
def serve(port, web_dir):
    """Serve the page files and an event stream of example snapshots on 127.0.0.1."""
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), partial(Handler, directory=web_dir))
    click.echo(f"serving http://127.0.0.1:{port}/", err=True)
    server.serve_forever()


if __name__ == "__main__":
    cli()
