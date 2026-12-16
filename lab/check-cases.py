"""Send the cases of "routerdebian cases" through a lab router and read its rule counters.

For each case the script resets the counters of the filter menu, sends the packet from the probe and reads the
counters. A "match" case passes if the counter of its rule rises. A "miss" case passes if that counter stays at zero
and another rule counts the packet.
A match case whose packet an earlier rule takes is "shadowed". The counters are the reference, so this check does not
depend on the generator's own matcher model.

Before the cases, the script gives the router static neighbour entries (ARP and IPv6) for the addresses of the cases,
with the MAC address of the probe NIC. Without them, a reply of the router fails neighbour resolution, and the router
sends an ICMP error to itself that its input chain counts during a later case. The script removes the entries at the
end.

The router is the RouterOS router of the export (--dut routeros) or a Debian router with nftables (--dut nftables).
An nftables rule is mapped to the RouterOS rule that has its comment as comment. The "action" of a result is the
action of the terminal rule that counted the packet, as the router under test has it.

Run it with the repository .venv. The export must be the configuration that is loaded on the RouterOS router.
Results go to stdout as JSON lines; the summary goes to stderr.
"""

import ipaddress
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import click
from routerdebian.cases import build_model
from routerdebian.rsc import parse_export

BLOCKING = {"drop", "reject", "tarpit"}
# Actions that end the evaluation of the packet in the filter.
FINAL = {"accept", "drop", "reject", "tarpit", "fasttrack-connection"}
NFT_FAMILY = {"/ip firewall filter": "ip", "/ipv6 firewall filter": "ip6"}
NFT_VERDICTS = ("accept", "drop", "reject", "jump", "goto", "return")
# The comment of the RouterOS neighbour entries of this script.
TAG = "rd-check"


class Ssh:
    def __init__(self, target: str, options: list[str]):
        self.target = target
        self.options = options

    def run(self, command: str, stdin: str | None = None) -> str:
        result = subprocess.run(
            ["ssh", *self.options, self.target, command], input=stdin, capture_output=True, text=True, check=True
        )
        return result.stdout.replace("\r", "")


class RouterOs:
    """Counters of a RouterOS router. A rule is (export line, chain, action)."""

    def __init__(self, ssh: Ssh, lines_of: dict, chain_of: dict, actions: dict):
        self.ssh, self.lines_of, self.chain_of, self.actions = ssh, lines_of, chain_of, actions

    def macs(self) -> dict[str, str]:
        return {
            i["name"]: i["mac-address"]
            for i in json.loads(self.ssh.run(":put [:serialize to=json [/interface ethernet print as-value]]"))
        }

    def flush(self) -> None:
        self.ssh.run("/ip firewall connection remove [find]; /ipv6 firewall connection remove [find]")

    def set_neighbours(self, entries: list[tuple]) -> None:
        self.clear_neighbours()
        commands = [
            f"{'/ip arp' if family == 4 else '/ipv6 neighbor'} add address={address} mac-address={mac} interface={iface} "
            f"comment={TAG}"
            for family, iface, address, mac in entries
        ]
        for start in range(0, len(commands), 50):
            self.ssh.run("; ".join(commands[start : start + 50]))

    def clear_neighbours(self) -> None:
        self.ssh.run(f"/ip arp remove [find comment={TAG}]; /ipv6 neighbor remove [find comment={TAG}]")

    def reset(self, menu: str) -> None:
        self.ssh.run(f"{menu} reset-counters-all")

    def counted(self, menu: str) -> list[tuple]:
        stats = json.loads(self.ssh.run(f":put [:serialize to=json [{menu} print stats as-value]]"))
        static = [s for s in stats if not s.get("dynamic")]
        if len(static) != len(self.lines_of[menu]):
            raise SystemExit(f"check-cases: {menu} on the router does not match the export")
        return [
            (line, self.chain_of[(menu, line)], self.actions[(menu, line)])
            for line, s in zip(self.lines_of[menu], static)
            if s.get("packets", 0) > 0
        ]


class Nftables:
    """Counters of a Debian router. A rule is (export line or "nft:<chain>:<handle>", chain, nftables verdict)."""

    def __init__(self, ssh: Ssh, line_of_comment: dict, interfaces: dict[str, str]):
        self.ssh, self.line_of_comment, self.interfaces = ssh, line_of_comment, interfaces

    def macs(self) -> dict[str, str]:
        address = {i["ifname"]: i["address"] for i in json.loads(self.ssh.run("ip -j link show"))}
        return {name: address[dut_name] for name, dut_name in self.interfaces.items()}

    def flush(self) -> None:
        self.ssh.run("sudo /usr/sbin/conntrack -F && sudo /usr/sbin/conntrack -F -f ipv6")

    def set_neighbours(self, entries: list[tuple]) -> None:
        self.entries = entries
        batch = [f"neigh replace {a} lladdr {mac} dev {self.interfaces[i]} nud permanent" for _, i, a, mac in entries]
        self.ssh.run("sudo ip -batch -", "\n".join(batch) + "\n")

    def clear_neighbours(self) -> None:
        batch = [f"neigh del {a} dev {self.interfaces[i]}" for _, i, a, _ in getattr(self, "entries", [])]
        self.ssh.run("sudo ip -force -batch -", "\n".join(batch) + "\n")

    def reset(self, menu: str) -> None:
        self.ssh.run(f"sudo /usr/sbin/nft reset rules {NFT_FAMILY[menu]} >/dev/null")

    def counted(self, menu: str) -> list[tuple]:
        family = NFT_FAMILY[menu]
        hits = []
        for item in json.loads(self.ssh.run(f"sudo /usr/sbin/nft -j list ruleset {family}"))["nftables"]:
            rule = item.get("rule")
            if not rule:
                continue
            packets = sum(e["counter"]["packets"] for e in rule["expr"] if "counter" in e)
            if packets == 0:
                continue
            verdicts = [v for e in rule["expr"] for v in NFT_VERDICTS if v in e]
            label = self.line_of_comment.get((menu, rule.get("comment")), f"nft:{rule['chain']}:{rule['handle']}")
            hits.append((label, rule["chain"], verdicts[-1] if verdicts else "continue"))
        return hits


def neighbour_entries(parsed, cases: list[dict], links: dict[str, str], probe_macs: dict[str, str]) -> list[tuple]:
    """(family, interface, address, MAC) for each case address and route gateway in a subnet of a probe link."""
    entries = set()
    for family, route_menu in ((4, "/ip route"), (6, "/ipv6 route")):
        make = ipaddress.IPv4Address if family == 4 else ipaddress.IPv6Address
        model = build_model(parsed, family)
        addresses = set()
        for c in parsed.menu(route_menu):
            try:
                addresses.add(int(make(c.get("gateway") or "")))
            except ValueError:
                pass  # no gateway, an interface name, or an address of the other family
        for case in cases:
            if case["family"] == family:
                for packet in [case["packet"]] + [o["packet"] for o in case.get("setup", [])]:
                    addresses |= {int(make(packet["src"])), int(make(packet["dst"]))}
        for address in addresses - model.local:
            for lo, hi, length, iface in model.connected:
                # The network and broadcast addresses of an IPv4 subnet are not hosts.
                edge = family == 4 and length < 31 and address in (lo, hi)
                if lo <= address <= hi and iface in links and not edge:
                    entries.add((family, iface, str(make(address)), probe_macs[links[iface]]))
    return sorted(entries)


@click.command()
@click.argument("export", type=click.Path(exists=True, dir_okay=False))
@click.argument("cases", type=click.File("r"))
@click.option("--router", required=True, help="SSH target of the router under test.")
@click.option("--dut", type=click.Choice(["routeros", "nftables"]), default="routeros", help="The kind of router under test.")
@click.option("--dut-interfaces", help="nftables: RouterOS interface to Debian interface, for example ether2=enp2s0.")
@click.option("--probe", required=True, help="SSH target of the probe.")
@click.option("--links", required=True, help="RouterOS interface to probe NIC, for example ether2=enp2s0,ether3=enp3s0.")
@click.option("--ssh-option", "ssh_options", multiple=True, help="An option for ssh, for example -oBatchMode=yes.")
@click.option("--settle", default=0.3, help="Seconds between the packet and the counter read.")
def main(export, cases, router, dut, dut_interfaces, probe, links, ssh_options, settle) -> None:
    # A short socket path: a Unix socket path has a length limit of about 100 bytes.
    control = ["-oControlMaster=auto", "-oControlPersist=120", f"-oControlPath=/run/user/{os.getuid()}/rd-ssh-%C"]
    options = [*ssh_options, *control]
    link_map = dict(item.split("=", 1) for item in links.split(","))

    parsed = parse_export(Path(export).read_bytes().decode("utf-8", "surrogateescape"))
    lines_of = {
        menu: [c.line for c in parsed.menu(menu) if c.verb == "add"] for menu in ("/ip firewall filter", "/ipv6 firewall filter")
    }
    actions = {(c.path, c.line): c.get("action", "accept") for c in parsed.commands}
    chain_of = {(c.path, c.line): c.get("chain", "") for c in parsed.commands}

    if dut == "routeros":
        router_counters = RouterOs(Ssh(router, options), lines_of, chain_of, actions)
    else:
        if not dut_interfaces:
            raise click.UsageError("--dut nftables needs --dut-interfaces")
        line_of_comment = {}
        for c in parsed.commands:
            if c.path in lines_of and c.verb == "add" and c.get("comment"):
                if (c.path, c.get("comment")) in line_of_comment:
                    raise SystemExit(f"check-cases: two rules of {c.path} have the same comment")
                line_of_comment[(c.path, c.get("comment"))] = c.line
        router_counters = Nftables(Ssh(router, options), line_of_comment, dict(i.split("=", 1) for i in dut_interfaces.split(",")))
    macs = router_counters.macs()
    case_list = [json.loads(raw) for raw in cases]
    probe_macs = {i["ifname"]: i["address"] for i in json.loads(Ssh(probe, options).run("ip -j link show"))}
    neighbours = neighbour_entries(parsed, case_list, link_map, probe_macs)
    router_counters.set_neighbours(neighbours)
    click.echo(f"check-cases: {len(neighbours)} static neighbour entries", err=True)

    sender_path = Path(__file__).with_name("send-cases.py")
    subprocess.run(["scp", "-q", *options, str(sender_path), f"{probe}:send-cases.py"], check=True)
    sender = subprocess.Popen(
        ["ssh", *options, probe, "sudo python3 -u send-cases.py"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
    )

    # The source ports of the cases are the same in each run. A connection of an earlier run would give a packet of
    # this run another connection state.
    router_counters.flush()
    # Rules that count in each of three samples without a test packet, for example the management rule that counts
    # the SSH traffic of this check. They are left out of every verdict. A rule that counts only sometimes is not left
    # out: if it counts during a case, two terminal rules count and the case is sent again.
    noise: dict[str, set] = {}
    for menu in lines_of:
        samples = []
        for _ in range(3):
            router_counters.reset(menu)
            time.sleep(settle)
            samples.append({label for label, _, _ in router_counters.counted(menu)})
        noise[menu] = set.intersection(*samples)
    click.echo(f"check-cases: rules with background traffic: {sorted(str(n) for v in noise.values() for n in v)}", err=True)

    def transmit(case_id: str, family: int, ingress: str, packet: dict) -> None:
        request = {"id": case_id, "nic": link_map[ingress], "dst_mac": macs[ingress], "family": family, "packet": packet}
        sender.stdin.write(json.dumps(request) + "\n")
        sender.stdin.flush()
        if sender.stdout.readline().strip() != f"sent {case_id}":
            raise SystemExit(f"check-cases: the probe did not send {case_id}")

    def send(case: dict, packets: list[tuple[str, dict]]) -> list[tuple]:
        """Reset the counters, send packets and return the rules that counted, as (label, chain, action)."""
        menu = case["rule"]["menu"]
        router_counters.reset(menu)
        for ingress, packet in packets:
            transmit(case["id"], case["family"], ingress, packet)
            time.sleep(0.05)
        time.sleep(settle)
        return [hit for hit in router_counters.counted(menu) if hit[0] not in noise[menu]]

    counts: dict[str, int] = {}
    for case in case_list:
        menu = case["rule"]["menu"]
        target = case["rule"]["line"]
        # The chains that the packet passes on its way to the rule; only their rules can shadow it.
        chains = {case["path"]["chain"], case["rule"]["chain"]} | {chain_of[(menu, n)] for n in case["path"]["jump_lines"]}
        detail: dict = {}
        setup = [(o["ingress"], o["packet"]) for o in case.get("setup", [])]
        blocked = []
        if any(ingress not in link_map for ingress in [case["ingress"]] + [i for i, _ in setup]):
            verdict = "skipped"
            detail["reason"] = "an ingress has no probe link"
        elif target in noise[menu]:
            verdict = "noisy"
            detail["reason"] = "the rule counts background traffic"
        else:
            for attempt in range(1, 4):
                if attempt > 1:
                    # The packets of the attempt before can have opened a connection. Then the packet of this attempt
                    # would have another connection state.
                    router_counters.flush()
                if setup and (blocked := [label for label, _, action in send(case, setup) if action in BLOCKING]):
                    break
                hits = send(case, [(case["ingress"], case["packet"])])
                hit = [label for label, _, _ in hits]
                # A rule that the export does not have (label "nft:...") has no position, so it is on the path but is
                # neither earlier nor later than the rule under test.
                on_path = [label for label, chain, _ in hits if chain in chains]
                lines = [(label, action) for label, chain, action in hits if chain in chains and isinstance(label, int)]
                # An earlier rule that ends the evaluation: the packet did not reach the rule under test.
                earlier = [n for n, action in lines if n < target and action in FINAL]
                later = [n for n, _ in lines if n > target]
                final = [(label, action) for label, chain, action in hits if chain in chains and action in FINAL]
                # One packet ends at one rule. If an earlier and a later rule both counted, or two terminal rules
                # counted, a second packet (background traffic) counted too.
                if not (earlier and later) and len(final) < 2:
                    break
            detail["attempts"] = attempt
            if blocked:
                # The packets that open the connection did not pass, so the tested packet would not have its state.
                verdict = "setup blocked"
                detail["setup_counted_lines"] = blocked
            else:
                # The decision of the router: the action of the one terminal rule that counted the packet.
                detail["action"] = final[0][1] if len(final) == 1 else "none" if not final else "several"
                detail["action_rule"] = final[0][0] if len(final) == 1 else None
                detail["counted"] = hit
                if (earlier and later) or len(final) > 1:
                    verdict = "ambiguous"
                elif case["variant"].startswith("match"):
                    verdict = "pass" if target in hit else "shadowed" if earlier else "fail"
                elif target in hit:
                    verdict = "fail"
                elif earlier:
                    verdict = "shadowed"
                else:
                    # A zero counter is evidence only if the packet reached the filter: another rule must count it.
                    verdict = "pass" if on_path else "not received"
        counts[verdict] = counts.get(verdict, 0) + 1
        sys.stdout.write(json.dumps({"id": case["id"], "verdict": verdict, **detail}) + "\n")
        sys.stdout.flush()
    sender.stdin.close()
    sender.wait(timeout=30)
    router_counters.clear_neighbours()
    click.echo("check-cases: " + ", ".join(f"{n} {v}" for v, n in sorted(counts.items())), err=True)


if __name__ == "__main__":
    main()
