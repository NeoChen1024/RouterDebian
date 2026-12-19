"""Compare the wireguard section of routerdebian-collector with the output of wireguard-tools on the same host.

wireguard-tools is a separate implementation of the same netlink request, so it gives the expected values. Take the
collector line first and the wg output right after it. Do not use "wg show all dump" or "private-key": they print
private keys.

    routerdebian-collector --once > collector.jsonl
    for f in public-key listen-port endpoints allowed-ips latest-handshakes transfer persistent-keepalive; do
        wg show all $f > wg-$f.txt
    done

The script prints one line for each difference and exits with 1 if there is one.
"""

import json
import os
import sys

import click


def table(directory, name):
    """Lines of "wg show all NAME", split at tabs."""
    with open(os.path.join(directory, f"wg-{name}.txt"), encoding="utf-8") as f:
        return [line.rstrip("\n").split("\t") for line in f if line.strip()]


def expected(directory):
    devices = {}
    for ifname, key in table(directory, "public-key"):
        devices.setdefault(ifname, {"peers": {}})["public_key"] = None if key == "(none)" else key
    for ifname, port in table(directory, "listen-port"):
        devices.setdefault(ifname, {"peers": {}})["listen_port"] = None if port == "0" else int(port)

    def peer(ifname, key):
        return devices.setdefault(ifname, {"peers": {}})["peers"].setdefault(key, {})

    for ifname, key, endpoint in table(directory, "endpoints"):
        peer(ifname, key)["endpoint"] = None if endpoint == "(none)" else endpoint
    for ifname, key, ips in table(directory, "allowed-ips"):
        peer(ifname, key)["allowed_ips"] = [] if ips == "(none)" else ips.split(" ")
    for ifname, key, when in table(directory, "latest-handshakes"):
        peer(ifname, key)["latest_handshake_s"] = None if when == "0" else int(when)
    for ifname, key, rx, tx in table(directory, "transfer"):
        peer(ifname, key)["rx_bytes"], peer(ifname, key)["tx_bytes"] = int(rx), int(tx)
    for ifname, key, interval in table(directory, "persistent-keepalive"):
        peer(ifname, key)["persistent_keepalive_s"] = None if interval == "off" else int(interval)
    return devices


def compare(section, devices, tolerance):
    errors = []
    ours = {d["name"]: d for d in section["devices"]}
    for name in sorted(set(ours) ^ set(devices)):
        errors.append(f"device {name}: only in {'collector' if name in ours else 'wg'}")
    for name in sorted(set(ours) & set(devices)):
        o, t = ours[name], devices[name]
        for key in ("public_key", "listen_port"):
            if o[key] != t.get(key):
                errors.append(f"{name}: {key} {o[key]} != {t.get(key)}")
        peers = {p["public_key"]: p for p in o["peers"]}
        for key in sorted(set(peers) ^ set(t["peers"])):
            errors.append(f"{name} peer {key[:8]}: only in {'collector' if key in peers else 'wg'}")
        for key in sorted(set(peers) & set(t["peers"])):
            p, q = peers[key], t["peers"][key]
            label = f"{name} peer {key[:8]}"
            for field in ("endpoint", "persistent_keepalive_s"):
                if p[field] != q.get(field):
                    errors.append(f"{label}: {field} {p[field]} != {q.get(field)}")
            if sorted(p["allowed_ips"]) != sorted(q.get("allowed_ips", [])):
                errors.append(f"{label}: allowed_ips {p['allowed_ips']} != {q.get('allowed_ips')}")
            # wg reads later: a new handshake or new traffic can come between the two reads.
            ours_hs, theirs_hs = p["latest_handshake_s"], q.get("latest_handshake_s")
            if ours_hs != theirs_hs and (ours_hs is None or theirs_hs is None or not 0 <= theirs_hs - ours_hs <= 300):
                errors.append(f"{label}: latest_handshake_s {ours_hs} != {theirs_hs}")
            for field in ("rx_bytes", "tx_bytes"):
                if not 0 <= q[field] - p[field] <= tolerance:
                    errors.append(f"{label}: {field} {p[field]}, wg later {q[field]}")
    return errors


@click.command()
@click.argument("collector", type=click.Path(exists=True, dir_okay=False))
@click.argument("wg_dir", type=click.Path(exists=True, file_okay=False))
@click.option("--tolerance", default=100000, show_default=True, help="Largest counter increase between the two reads.")
def main(collector, wg_dir, tolerance) -> None:
    with open(collector, encoding="utf-8") as f:
        lines = [json.loads(line) for line in f if line.strip()]
    section = next(line["data"] for line in lines if line["section"] == "wireguard")
    errors = compare(section, expected(wg_dir), tolerance)
    for e in errors:
        click.echo(e)
    n_peers = sum(len(d["peers"]) for d in section["devices"])
    click.echo(f"{len(section['devices'])} devices, {n_peers} peers, {len(errors)} differences", err=True)
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
