"""Make a lab configuration from a RouterOS export: each interface of the export becomes a VLAN on one probe link.

The firewall filter sees only the name of an interface, not its type. So a VLAN with the name of a WireGuard, PPPoE,
GRE or VRRP interface gets the same filter decisions as that interface. The probe reaches each VLAN on its trunk.
The lab does not check the behaviour of the interface types (tunnels, PPPoE sessions, VRRP); see
docs/differential-test.md.

--routeros writes a script for rd-chr. Import lab/chr-clean.rsc first. The script has:
- a VLAN on the trunk for each interface of the export (ether1, the management interface, is not used);
- the routing tables, interface lists and list members, IPv4 and IPv6 addresses, static routes and address lists;
- a route for each "add-default-route=yes" of a PPPoE client or an IPv6 DHCP client, through that interface;
- two management rules (input and output on ether1) before the filter rules of the export;
- the filter rules of the export;
- a passthrough rule at the end of the input and forward chains (comment rd-lab-policy). A RouterOS chain accepts a
  packet that no rule takes, without a counter. This rule counts it, and check-cases.py reports it as the policy.
Other menus (NAT, mangle, raw, routing protocols, services) are not in the script. Generate the cases from an export
of rd-chr after the import, not from the source export: the lab check finds the rules by their position.

--debian writes a shell script for rd-deb. It moves the trunk NIC into the network namespace "dut", so that the
translation under test cannot block the management connection. It makes the same VLANs, addresses and routes, with
the Debian interface names of --names. Load the nftables file of the translation in that namespace.

The summary and the options for check-cases.py go to stderr. Run it with the repository .venv.
"""

import ipaddress
import re
import shlex
from pathlib import Path

import click
from routerdebian.rsc import _logical_lines, parse_export

# Interface menus that do not make an interface.
NOT_INTERFACES = {"/interface list", "/interface list member", "/interface wireguard peers", "/interface detect-internet"}
# Interfaces that each RouterOS router has.
BUILTIN = {"lo"}
COPIED = [
    "/routing table",
    "/interface list",
    "/interface list member",
    "/ip address",
    "/ipv6 address",
    "/ip route",
    "/ipv6 route",
    "/ip firewall address-list",
    "/ipv6 firewall address-list",
]


def _interfaces(parsed) -> list[str]:
    names = []
    for c in parsed.commands:
        if re.fullmatch(r"/interface [a-z0-9-]+", c.path) and c.path not in NOT_INTERFACES and c.get("name"):
            names.append(c.get("name"))
    return names


def _raw_lines(text: str, parsed) -> dict[int, str]:
    """The text of each command, with its menu path, by line number."""
    raw = dict(_logical_lines(text))
    out = {}
    for c in parsed.commands:
        line = raw[c.line]
        if line.startswith("/"):
            line = line[len(c.path) :].lstrip()
        out[c.line] = f"{c.path} {line}"
    return out


def _addresses(parsed, emulated: set[str]) -> tuple[list, list[str]]:
    """(family, address/length, interface, command) of each address to copy, and the reasons of the skipped ones."""
    keep, skipped = [], []
    for family, menu in ((4, "/ip address"), (6, "/ipv6 address")):
        for c in parsed.menu(menu):
            if c.verb != "add":
                continue
            iface = c.get("interface")
            if c.get("from-pool") is not None or not c.get("address"):
                skipped.append(f"line {c.line}: {menu} from a pool (DHCPv6 prefix delegation)")
            elif iface not in emulated and iface not in BUILTIN:
                skipped.append(f"line {c.line}: {menu} on {iface}, an interface that the lab does not make")
            elif c.get("eui-64") == "yes":
                skipped.append(f"line {c.line}: {menu} with eui-64=yes")
            else:
                keep.append((family, c.get("address"), iface, c))
    return keep, skipped


def _default_routes(parsed) -> tuple[list[tuple[int, str]], list[str]]:
    """(family, interface) of each add-default-route=yes that the lab can make, and the reasons of the others."""
    routes, skipped = [], []
    for family, menu in ((4, "/interface pppoe-client"), (6, "/ipv6 dhcp-client")):
        for c in parsed.menu(menu):
            if c.get("add-default-route") != "yes" or c.get("disabled") == "yes":
                continue
            iface = c.get("name") if family == 4 else c.get("interface")
            if c.get("default-route-tables") or c.get("default-route-distance"):
                skipped.append(f"line {c.line}: {menu} with default-route-tables or default-route-distance")
            else:
                routes.append((family, iface))
    return routes, skipped


def routeros_script(text: str, parsed, source: str, trunk: str, first_vlan: int, mgmt: str) -> tuple[str, list[str]]:
    names = _interfaces(parsed)
    raw = _raw_lines(text, parsed)
    addresses, skipped = _addresses(parsed, set(names))
    routes, route_skipped = _default_routes(parsed)
    out = [f"# Made by lab/lab-config.py from {source}. Import lab/chr-clean.rsc first."]
    for i, name in enumerate(names):
        out.append(f'/interface vlan add name="{name}" interface={trunk} vlan-id={first_vlan + i} comment=rd-lab')
    address_lines = {c.line for *_, c in addresses}
    for menu in COPIED:
        for c in parsed.menu(menu):
            if c.verb != "add":
                continue
            if menu in ("/ip address", "/ipv6 address") and c.line not in address_lines:
                continue
            out.append(raw[c.line])
        if menu == "/ipv6 route":
            for family, iface in routes:
                menu_of = "/ip route" if family == 4 else "/ipv6 route"
                dst = "0.0.0.0/0" if family == 4 else "::/0"
                out.append(f'{menu_of} add dst-address={dst} gateway="{iface}" comment="rd-lab: add-default-route of {iface}"')
    out.append(f"/ip firewall filter add chain=input action=accept in-interface={mgmt} comment=rd-lab-mgmt")
    out.append(f"/ip firewall filter add chain=output action=accept out-interface={mgmt} comment=rd-lab-mgmt")
    for menu in ("/ip firewall filter", "/ipv6 firewall filter"):
        out += [raw[c.line] for c in parsed.menu(menu) if c.verb == "add"]
        out += [f"{menu} add chain={chain} action=passthrough comment=rd-lab-policy" for chain in ("input", "forward")]
    return "\n".join(out) + "\n", skipped + route_skipped


def debian_script(parsed, trunk: str, first_vlan: int, names: dict[str, str]) -> tuple[str, list[str]]:
    emulated = _interfaces(parsed)
    missing = [n for n in emulated if n not in names]
    if missing:
        raise click.UsageError(f"--names has no Debian name for: {', '.join(missing)}")
    long = [names[n] for n in emulated if len(names[n]) > 15]
    if long:
        raise click.UsageError(f"Linux interface names have at most 15 characters: {', '.join(long)}")
    addresses, skipped = _addresses(parsed, set(emulated))
    routes, route_skipped = _default_routes(parsed)
    q = shlex.quote
    out = [
        "#!/bin/sh",
        "# Made by lab/lab-config.py. Run it as root on rd-deb. Delete the namespace first: ip netns del dut",
        "set -eu",
        "PATH=/usr/sbin:/usr/bin:/sbin:/bin",
        f"trunk={q(trunk)}",
        "ip netns add dut",
        'ip link set "$trunk" netns dut',
        'x() { ip netns exec dut "$@"; }',
        "# RouterOS forwards by default and has rp-filter=no (/ip settings).",
        "x sysctl -qw net.ipv4.ip_forward=1 net.ipv6.conf.all.forwarding=1",
        "x sysctl -qw net.ipv4.conf.all.rp_filter=0 net.ipv4.conf.default.rp_filter=0",
        "x ip link set lo up",
        'x ip link set "$trunk" up',
    ]
    for i, name in enumerate(emulated):
        dev = q(names[name])
        out.append(f'x ip link add link "$trunk" name {dev} type vlan id {first_vlan + i}')
        # The slash form: a Linux interface name can have a dot.
        out.append(f"x sysctl -qw net/ipv4/conf/{names[name]}/rp_filter=0")
        out.append(f"x ip link set {dev} up")
    for family, address, iface, c in addresses:
        dev = "lo" if iface in BUILTIN else q(names[iface])
        # nodad: the probe does not answer neighbour solicitations, and the addresses must work at once.
        extra = " nodad" if family == 6 else ""
        peer = f" peer {q(c.get('network'))}" if family == 4 and c.get("network") and "/" not in address else ""
        if family == 6 and "/" not in address:
            # RouterOS gives an IPv6 address without a length the length 64 (lab: RouterOS 7.25.3, the connected
            # route of such an address is a /64). Linux would give it 128.
            address += "/64"
        out.append(f"x ip -{family} addr add {q(address)}{peer} dev {dev}{extra}")
    for menu, family in (("/ip route", 4), ("/ipv6 route", 6)):
        for c in parsed.menu(menu):
            if c.verb == "add":
                skipped.append(f"line {c.line}: {menu} (copy static routes to Debian by hand)")
    for family, iface in routes:
        dst = "0.0.0.0/0" if family == 4 else "::/0"
        out.append(f"x ip -{family} route add {dst} dev {q(names[iface])}")
    return "\n".join(out) + "\n", skipped + route_skipped


@click.command()
@click.argument("export", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--routeros", "routeros_out", type=click.Path(dir_okay=False, path_type=Path), help="Write the rd-chr script here.")
@click.option("--debian", "debian_out", type=click.Path(dir_okay=False, path_type=Path), help="Write the rd-deb script here.")
@click.option("--names", type=click.Path(exists=True, dir_okay=False, path_type=Path), help="Lines 'routeros-name debian-name'.")
@click.option("--trunk", default="ether2", show_default=True, help="The rd-chr port of the probe link.")
@click.option("--debian-trunk", default="enp2s0", show_default=True, help="The rd-deb port of the probe link.")
@click.option("--probe-nic", default="enp2s0", show_default=True, help="The probe NIC of the link, for --links.")
@click.option("--first-vlan", default=100, show_default=True, help="The VLAN id of the first interface.")
@click.option("--mgmt", default="ether1", show_default=True, help="The management interface of rd-chr.")
@click.option("--mgmt-net", envvar="RD_MGMT_NET", default="192.168.253.0/24", show_default=True, help="The management network.")
def main(export, routeros_out, debian_out, names, trunk, debian_trunk, probe_nic, first_vlan, mgmt, mgmt_net) -> None:
    text = export.read_bytes().decode("utf-8", "surrogateescape")
    parsed = parse_export(text)
    emulated = _interfaces(parsed)
    if first_vlan + len(emulated) > 4095:
        raise click.UsageError("too many interfaces for the VLAN ids")
    management = ipaddress.ip_network(mgmt_net)
    addresses, _ = _addresses(parsed, set(emulated))
    for family, address, _, c in addresses:
        if ipaddress.ip_interface(address).network.overlaps(management) if family == management.version else False:
            raise SystemExit(f"lab-config: line {c.line}: {address} overlaps the management network; set RD_MGMT_NET")
    for path in (p for p in (routeros_out, debian_out) if p):
        if path.exists():
            raise SystemExit(f"lab-config: {path} exists")
    skipped: list[str] = []
    if routeros_out:
        script, skipped = routeros_script(text, parsed, export.name, trunk, first_vlan, mgmt)
        routeros_out.write_text(script, encoding="utf-8", errors="surrogateescape")
    if debian_out:
        table = dict(line.split() for line in names.read_text().splitlines() if line.strip()) if names else {}
        script, skipped = debian_script(parsed, debian_trunk, first_vlan, table)
        debian_out.write_text(script)
    for reason in skipped:
        click.echo(f"lab-config: not copied: {reason}", err=True)
    click.echo(f"lab-config: {len(emulated)} interfaces, VLAN {first_vlan} to {first_vlan + len(emulated) - 1}", err=True)
    click.echo(f"lab-config: --interfaces {','.join(emulated)}", err=True)
    click.echo(f"lab-config: --links {','.join(f'{n}={probe_nic}' for n in emulated)}", err=True)


if __name__ == "__main__":
    main()
