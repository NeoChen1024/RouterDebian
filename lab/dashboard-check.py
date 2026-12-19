"""Compare one sample of routerdebian-dashboard with the output of iproute2 on the same host.

iproute2 is a separate implementation of the same netlink requests, so it gives the expected values. Take the
dashboard sample first and the ip output right after it:

    routerdebian-dashboard --once > dash.json
    ip -j -s link > link.json; ip -j addr > addr.json
    ip -N -4 -j route show table all > route4.json; ip -N -6 -j route show table all > route6.json

The counters of iproute2 are then later, so each one must be equal or larger, and not larger by more than the
tolerance. The script prints one line for each difference and exits with 1 if there is one.
"""

import json
import sys

import click

COUNTERS = [("rx", "bytes"), ("rx", "packets"), ("rx", "errors"), ("rx", "dropped")]
COUNTERS += [("tx", k) for _, k in COUNTERS]


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def compare_links(dash, links, tolerance):
    errors = []
    ours = {i["index"]: i for i in dash["interfaces"]}
    theirs = {link["ifindex"]: link for link in links}
    for index in sorted(set(ours) ^ set(theirs)):
        name = (ours.get(index) or {}).get("name") or theirs[index]["ifname"]
        errors.append(f"interface {index} {name}: only in {'dashboard' if index in ours else 'ip'}")
    for index in sorted(set(ours) & set(theirs)):
        o, t = ours[index], theirs[index]
        name = t["ifname"]
        if o["name"] != name:
            errors.append(f"interface {index}: name {o['name']} != {name}")
        if o["oper"] != t["operstate"].lower():
            errors.append(f"{name}: oper {o['oper']} != {t['operstate'].lower()}")
        for flag, key in (("UP", "up"), ("LOWER_UP", "lower_up")):
            if o[key] != (flag in t["flags"]):
                errors.append(f"{name}: {key} {o[key]} != {flag in t['flags']}")
        expected_mac = t.get("address") if t.get("link_type") in ("ether", "loopback") else None
        if o["mac"] != expected_mac:
            errors.append(f"{name}: mac {o['mac']} != {expected_mac}")
        if o["mtu"] != t.get("mtu"):
            errors.append(f"{name}: mtu {o['mtu']} != {t.get('mtu')}")
        if o["parent"] != t.get("link"):
            errors.append(f"{name}: parent {o['parent']} != {t.get('link')}")
        if o["parent_netnsid"] != t.get("link_netnsid"):
            errors.append(f"{name}: parent_netnsid {o['parent_netnsid']} != {t.get('link_netnsid')}")
        stats = t.get("stats64")
        for direction, key in COUNTERS:
            mine = o[f"{direction}_{key}"]
            if stats is None:
                if mine is not None:
                    errors.append(f"{name}: {direction}_{key} {mine}, but ip has no counters")
                continue
            later = stats[direction][key]
            if mine is None or not 0 <= later - mine <= tolerance:
                errors.append(f"{name}: {direction}_{key} {mine}, ip later {later}")
    return errors


def compare_addrs(dash, addrs):
    ours = set()
    for i in dash["interfaces"]:
        for a in i["addrs"]:
            ours.add((i["name"], a["addr"], a["prefix"], a["peer"], a["deprecated"]))
    theirs = set()
    for link in addrs:
        for a in link.get("addr_info", []):
            peer = a.get("address") if a.get("address") not in (None, a["local"]) else None
            theirs.add((link["ifname"], a["local"], a["prefixlen"], peer, bool(a.get("deprecated"))))
    return [f"address {x}: only in dashboard" for x in sorted(ours - theirs, key=str)] + [
        f"address {x}: only in ip" for x in sorted(theirs - ours, key=str)
    ]


def compare_routes(dash, routes):
    ours = set()
    for r in dash["routes"]:
        hops = tuple(sorted((h["dev"], h["gateway"]) for h in r["hops"]))
        ours.add((r["family"], r["table"], r["metric"], r["nh_id"], hops))
    theirs = set()
    for family, table in routes:
        for r in table:
            if r.get("dst") != "default":
                continue
            if "nexthops" in r:
                hops = tuple(sorted((h.get("dev"), h.get("gateway")) for h in r["nexthops"]))
            else:
                hops = ((r.get("dev"), r.get("gateway")),) if r.get("dev") or r.get("gateway") else ()
            theirs.add((family, int(r.get("table", 254)), r.get("metric"), r.get("nhid"), hops))
    return [f"default route {x}: only in dashboard" for x in sorted(ours - theirs, key=str)] + [
        f"default route {x}: only in ip" for x in sorted(theirs - ours, key=str)
    ]


def compare_vrrp(dash, links, addrs):
    """The VRRP list must hold each interface with a virtual router MAC, with its global addresses."""
    errors = []
    global_addrs = {
        a["ifname"]: sorted(f"{x['local']}/{x['prefixlen']}" for x in a.get("addr_info", []) if x.get("scope") == "global")
        for a in addrs
    }
    expected = {}
    for link in links:
        mac = link.get("address", "")
        if mac.startswith(("00:00:5e:00:01:", "00:00:5e:00:02:")):
            expected[link["ifname"]] = (int(mac[-2:], 16), global_addrs.get(link["ifname"], []))
    ours = {v["interface"]: (v["vrid"], sorted(v["addresses"])) for v in dash["vrrp"]}
    for name in sorted(set(ours) | set(expected)):
        if ours.get(name) != expected.get(name):
            errors.append(f"vrrp {name}: {ours.get(name)} != {expected.get(name)}")
    for v in dash["vrrp"]:
        if v["master"] != bool(v["addresses"]):
            errors.append(f"vrrp {v['interface']}: master {v['master']} with {len(v['addresses'])} addresses")
    return errors


@click.command()
@click.argument("dash", type=click.Path(exists=True, dir_okay=False))
@click.argument("link", type=click.Path(exists=True, dir_okay=False))
@click.argument("addr", type=click.Path(exists=True, dir_okay=False))
@click.argument("route4", type=click.Path(exists=True, dir_okay=False))
@click.argument("route6", type=click.Path(exists=True, dir_okay=False))
@click.option("--tolerance", default=100000, show_default=True, help="Largest counter increase between the two reads.")
def main(dash, link, addr, route4, route6, tolerance) -> None:
    snapshot = load(dash)
    # The checks use a flat view: one key for the data of each section.
    d = {name: section["data"] for name, section in snapshot["sections"].items()}
    errors = compare_links(d, load(link), tolerance)
    errors += compare_addrs(d, load(addr))
    errors += compare_routes(d, [(4, load(route4)), (6, load(route6))])
    errors += compare_vrrp(d, load(link), load(addr))
    for e in errors:
        click.echo(e)
    n_addrs = sum(len(i["addrs"]) for i in d["interfaces"])
    click.echo(
        f"{len(d['interfaces'])} interfaces, {n_addrs} addresses, {len(d['routes'])} default routes, {len(errors)} differences",
        err=True,
    )
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
