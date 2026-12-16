"""Command-line entry point for RouterDebian."""

import json
import sys

import click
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
