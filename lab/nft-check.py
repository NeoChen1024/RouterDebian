"""Compare the nft section of routerdebian-collector with "nft -j list ruleset" on the same host.

nft (libnftables) is a separate implementation of the same netlink dump, so it gives the expected values. Take the
collector line first and the nft output right after it:

    routerdebian-collector --once > collector.jsonl
    nft -j list ruleset > ruleset.json

Give the same exclude patterns as the collector with --exclude. The counters of nft are later, so each one must be
equal or larger, and not larger by more than the tolerance. The script prints one line for each difference and exits
with 1 if there is one.
"""

import json
import sys

import click


def excluded(family, table, chain, patterns):
    for p in patterns:
        f = p.split()
        values = (family, table, chain)
        if len(f) >= 2 and all(x == "*" or x == v for x, v in zip(f, values)):
            return True
    return False


def expected(ruleset, patterns):
    rules = {}
    for item in ruleset["nftables"]:
        r = item.get("rule")
        if not r:
            continue
        counters = [e["counter"] for e in r["expr"] if "counter" in e]
        if not counters or excluded(r["family"], r["table"], r["chain"], patterns):
            continue
        key = (r["family"], r["table"], r["chain"], r["handle"])
        rules[key] = {"comment": r.get("comment"), "packets": counters[0]["packets"], "bytes": counters[0]["bytes"]}
    return rules


@click.command()
@click.argument("collector", type=click.Path(exists=True, dir_okay=False))
@click.argument("ruleset", type=click.Path(exists=True, dir_okay=False))
@click.option("--exclude", multiple=True, help="Exclude pattern of the collector (repeatable).")
@click.option("--tolerance", default=1000000, show_default=True, help="Largest byte counter increase between the reads.")
def main(collector, ruleset, exclude, tolerance) -> None:
    with open(collector, encoding="utf-8") as f:
        lines = [json.loads(line) for line in f if line.strip()]
    section = next(line["data"] for line in lines if line["section"] == "nft")
    with open(ruleset, encoding="utf-8") as f:
        theirs = expected(json.load(f), exclude)
    ours = {(r["family"], r["table"], r["chain"], r["handle"]): r for r in section["rules"]}
    errors = [f"collector error: {section['error']}"] if section["error"] else []
    for key in sorted(set(ours) ^ set(theirs), key=str):
        errors.append(f"rule {key}: only in {'collector' if key in ours else 'nft'}")
    for key in sorted(set(ours) & set(theirs), key=str):
        o, t = ours[key], theirs[key]
        if o["comment"] != t["comment"]:
            errors.append(f"rule {key}: comment {o['comment']!r} != {t['comment']!r}")
        if not 0 <= t["packets"] - o["packets"] <= tolerance or not 0 <= t["bytes"] - o["bytes"] <= tolerance:
            errors.append(f"rule {key}: counter {o['packets']}/{o['bytes']}, nft later {t['packets']}/{t['bytes']}")
    for e in errors:
        click.echo(e)
    click.echo(f"{len(ours)} rules, {section['excluded']} excluded, {len(errors)} differences", err=True)
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
