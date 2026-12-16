"""Compare the results of check-cases.py for the RouterOS router and the Debian router.

Each case of the two result files is compared:
- "action": the two routers took a different action (accept, drop, reject) for the packet.
- "rule": the action is the same, but a different rule took the packet.
- "verdict": the action and the rule are the same, but the verdicts are different.
The cases with a difference go to stdout as JSON lines; the summary goes to stderr.
"""

import json

import click


def load(file) -> dict[str, dict]:
    return {r["id"]: r for r in map(json.loads, file)}


@click.command()
@click.argument("routeros", type=click.File("r"))
@click.argument("debian", type=click.File("r"))
def main(routeros, debian) -> None:
    a, b = load(routeros), load(debian)
    counts = {"same": 0, "action": 0, "rule": 0, "verdict": 0, "missing": 0}
    for case_id in sorted(a.keys() | b.keys()):
        if case_id not in a or case_id not in b:
            kind = "missing"
        elif a[case_id].get("action") != b[case_id].get("action"):
            kind = "action"
        elif a[case_id].get("action_rule") != b[case_id].get("action_rule"):
            kind = "rule"
        elif a[case_id]["verdict"] != b[case_id]["verdict"]:
            kind = "verdict"
        else:
            kind = "same"
        counts[kind] += 1
        if kind != "same":
            click.echo(json.dumps({"id": case_id, "difference": kind, "routeros": a.get(case_id), "debian": b.get(case_id)}))
    click.echo("compare-results: " + ", ".join(f"{n} {k}" for k, n in counts.items()), err=True)


if __name__ == "__main__":
    main()
