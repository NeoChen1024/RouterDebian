"""Compare the frr section of routerdebian-collector with the JSON output of vtysh on the same host.

vtysh output, read by this script, gives the expected values: the collector reads the same daemons through its own
vty client and parser. Take the collector line first and the vtysh output right after it:

    routerdebian-collector --once > collector.jsonl
    vtysh -c "show bgp summary json" > bgp.json
    vtysh -c "show ip ospf neighbor json" > ospf.json
    vtysh -c "show ipv6 ospf6 neighbor json" > ospf6.json
    vtysh -c "show bfd peers json" > bfd.json

Give an empty file for a daemon that does not run. Values that change between two reads (uptimes, prefix counts) are
not compared. The script prints one line for each difference and exits with 1 if there is one.
"""

import json
import os
import sys

import click


def load(directory, name):
    path = os.path.join(directory, name)
    with open(path, encoding="utf-8") as f:
        text = f.read().strip()
    return json.loads(text) if text else None


def expected(directory):
    bgp, ospf, ospf6, bfd = (load(directory, f"{n}.json") for n in ("bgp", "ospf", "ospf6", "bfd"))
    out = {"bgp": set(), "ospf": set(), "ospf6": set(), "bfd": set()}
    for family, af in (bgp or {}).items():
        for peer, p in af.get("peers", {}).items():
            out["bgp"].add((family, peer, p.get("state"), p.get("remoteAs"), p.get("desc")))
    for router_id, entries in (ospf or {}).get("neighbors", {}).items():
        for n in entries:
            out["ospf"].add((router_id, n.get("ifaceName"), n.get("nbrState")))
    for n in (ospf6 or {}).get("neighbors", []):
        out["ospf6"].add((n.get("neighborId"), n.get("interfaceName"), n.get("state")))
    for p in bfd or []:
        out["bfd"].add((p.get("peer"), p.get("interface"), p.get("status")))
    return out


def ours(section):
    return {
        "bgp": {(p["family"], p["peer"], p["state"], p["remote_as"], p["description"]) for p in section["bgp"]},
        "ospf": {(n["router_id"], n["interface"], n["state"]) for n in section["ospf"]},
        "ospf6": {(n["router_id"], n["interface"], n["state"]) for n in section["ospf6"]},
        "bfd": {(p["peer"], p["interface"], p["status"]) for p in section["bfd"]},
    }


@click.command()
@click.argument("collector", type=click.Path(exists=True, dir_okay=False))
@click.argument("vtysh_dir", type=click.Path(exists=True, file_okay=False))
def main(collector, vtysh_dir) -> None:
    with open(collector, encoding="utf-8") as f:
        lines = [json.loads(line) for line in f if line.strip()]
    section = next(line["data"] for line in lines if line["section"] == "frr")
    errors = [f"collector error: {e}" for e in section["errors"]]
    mine, theirs = ours(section), expected(vtysh_dir)
    for kind in ("bgp", "ospf", "ospf6", "bfd"):
        errors += [f"{kind} {x}: only in collector" for x in sorted(mine[kind] - theirs[kind], key=str)]
        errors += [f"{kind} {x}: only in vtysh" for x in sorted(theirs[kind] - mine[kind], key=str)]
    for e in errors:
        click.echo(e)
    counts = ", ".join(f"{len(mine[k])} {k}" for k in ("bgp", "ospf", "ospf6", "bfd"))
    click.echo(f"{counts}, {len(errors)} differences", err=True)
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
