"""Command-line entry point for RouterDebian."""

import json
import sys

import click
from routerdebian.cases import generate
from routerdebian.comments import compare
from routerdebian.counters import check as check_counters
from routerdebian.iflists import compare as compare_lists
from routerdebian.ifnames import check, read_map
from routerdebian.rsc import ExportParseError, parse_export


@click.group()
@click.version_option(package_name="routerdebian")
def cli() -> None:
    """Tools for a one-time migration of a router from RouterOS to Debian."""


@cli.command("parse")
@click.argument("export", type=click.File("rb"))
@click.option("--indent", type=int, default=None, help="Indent the JSON output by this number of spaces.")
def parse_command(export, indent: int | None) -> None:
    """Parse a RouterOS export file (or - for stdin) and write its commands as JSON to stdout."""
    text = export.read().decode("utf-8", "surrogateescape")
    try:
        parsed = parse_export(text)
    except ExportParseError as e:
        click.echo(f"{export.name}: {e}", err=True)
        sys.exit(1)
    json.dump(parsed.to_json(), sys.stdout, indent=indent, ensure_ascii=True)
    sys.stdout.write("\n")
    click.echo(f"{export.name}: {len(parsed.commands)} commands, RouterOS {parsed.routeros_version}", err=True)


@cli.command("cases")
@click.argument("export", type=click.File("rb"))
@click.option("--report", type=click.File("w"), help="Write the status of each rule as JSON to this file.")
@click.option("--interfaces", help="Comma-separated router interfaces that the probe can reach (default: all).")
def cases_command(export, report, interfaces: str | None) -> None:
    """Make test packets from the firewall filter rules of an export; write them as JSON lines to stdout."""
    try:
        parsed = parse_export(export.read().decode("utf-8", "surrogateescape"))
    except ExportParseError as e:
        click.echo(f"{export.name}: {e}", err=True)
        sys.exit(1)
    cases, statuses = generate(parsed, interfaces.split(",") if interfaces else None)
    for case in cases:
        sys.stdout.write(json.dumps(case, ensure_ascii=True) + "\n")
    if report:
        json.dump(statuses, report, indent=1)
        report.write("\n")
    counts: dict[str, int] = {}
    for entry in statuses:
        counts[entry["status"]] = counts.get(entry["status"], 0) + 1
    summary = ", ".join(f"{n} {status}" for status, n in sorted(counts.items()))
    click.echo(f"{export.name}: {len(cases)} cases; rules: {summary}", err=True)


@cli.command("comments")
@click.argument("export", type=click.File("rb"))
@click.argument("nft_files", nargs=-1, required=True, type=click.File("r"))
def comments_command(export, nft_files) -> None:
    """Check that each enabled firewall filter rule of EXPORT has its comment verbatim in NFT_FILES.

    Writes JSON to stdout: the missing comments with their export lines, and the nftables comments that the export
    does not have. Exits 1 if a comment is missing.
    """
    try:
        parsed = parse_export(export.read().decode("utf-8", "surrogateescape"))
    except ExportParseError as e:
        click.echo(f"{export.name}: {e}", err=True)
        sys.exit(1)
    result = compare(parsed, [f.read() for f in nft_files])
    json.dump(result, sys.stdout, indent=1, ensure_ascii=False)
    sys.stdout.write("\n")
    click.echo(
        f"{export.name}: {result['export_comments']} filter rule comments, {len(result['missing'])} missing in the "
        f"nftables files, {len(result['extra'])} nftables comments not in the export",
        err=True,
    )
    sys.exit(1 if result["missing"] else 0)


@cli.command("counters")
@click.argument("nft_files", nargs=-1, required=True, type=click.File("r"))
def counters_command(nft_files) -> None:
    """Check that each rule with a counter in NFT_FILES has a comment, unique in its chain.

    routerdebian-dashboard names a counter by this comment. Writes JSON to stdout: the rules without a comment and the
    rules whose comment another rule of the chain has. Exits 1 if there is one.
    """
    result = check_counters([(f.name, f.read()) for f in nft_files])
    json.dump(result, sys.stdout, indent=1, ensure_ascii=False)
    sys.stdout.write("\n")
    click.echo(f"{result['counter_rules']} rules with a counter, {len(result['problems'])} problems", err=True)
    sys.exit(1 if result["problems"] else 0)


@cli.command("ifnames")
@click.argument("interface_map", type=click.File("r"))
@click.argument("nft_files", nargs=-1, required=True, type=click.File("r"))
@click.option("--known", multiple=True, help="A Debian interface name that the map does not have (repeatable).")
def ifnames_command(interface_map, nft_files, known: tuple[str, ...]) -> None:
    """Check that each interface name in NFT_FILES is a Debian name of INTERFACE_MAP.

    INTERFACE_MAP has one line for each RouterOS interface: the RouterOS name, a space, the Debian name. Writes JSON
    to stdout: the RouterOS names that the Debian side renamed, and the names that the map does not have. Exits 1 if
    there is one.
    """
    result = check(read_map(interface_map.read()), [(f.name, f.read()) for f in nft_files], list(known))
    json.dump(result, sys.stdout, indent=1, ensure_ascii=False)
    sys.stdout.write("\n")
    click.echo(
        f"{result['names']} interface names, {len(result['routeros_names'])} RouterOS names with another Debian name, "
        f"{len(result['unknown'])} names not in the map",
        err=True,
    )
    sys.exit(1 if result["routeros_names"] or result["unknown"] else 0)


@cli.command("iflists")
@click.argument("export", type=click.File("rb"))
@click.argument("interface_map", type=click.File("r"))
@click.argument("nft_files", nargs=-1, required=True, type=click.File("r"))
def iflists_command(export, interface_map, nft_files) -> None:
    """Check that each interface list of EXPORT has the same members in NFT_FILES.

    It compares the list with the ifname sets of the same name, and with the iifname or oifname match of each nftables
    rule that has the comment of a RouterOS rule with the list. INTERFACE_MAP is the map of `routerdebian ifnames`.
    Writes JSON to stdout. Exits 1 if a set or a rule differs.
    """
    try:
        parsed = parse_export(export.read().decode("utf-8", "surrogateescape"))
    except ExportParseError as e:
        click.echo(f"{export.name}: {e}", err=True)
        sys.exit(1)
    result = compare_lists(parsed, read_map(interface_map.read()), [f.read() for f in nft_files])
    for d in result["rules_differ"]:
        d["nft_file"] = nft_files[d["nft_file"]].name
    json.dump(result, sys.stdout, indent=1, ensure_ascii=False)
    sys.stdout.write("\n")
    click.echo(
        f"{result['lists']} interface lists: {result['sets_same']} sets the same, {len(result['differ'])} sets differ, "
        f"{len(result["no_set"])} lists without a set, "
        f"{len(result['unresolved'])} lists with a built-in list; rules: {result['rules_same']} the same, "
        f"{len(result['rules_differ'])} differ, {len(result['rules_unchecked'])} lists of a rule without an nftables match",
        err=True,
    )
    sys.exit(1 if result["differ"] or result["rules_differ"] else 0)
