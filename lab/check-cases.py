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
On Debian, the script reads the rules of each packet from "nft monitor trace", not from counters (class Nftables).
An nftables rule is mapped to the RouterOS rule that has its comment as comment. The "action" of a result is the
action of the terminal rule that took the packet, or the policy of the chain, as the router under test has it.

Run it with the repository .venv. The export must be the configuration that is loaded on the RouterOS router.
Results go to stdout as JSON lines; the summary goes to stderr.
"""

import ipaddress
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import click
from routerdebian.cases import build_model
from routerdebian.rsc import parse_export

BLOCKING = {"drop", "reject", "tarpit"}
# Actions that end the evaluation of the packet in the filter. fasttrack-connection does not: the rule after it counts
# the same packet (lab: RouterOS 7.25.3, a fasttrack-connection rule and the next accept rule count each packet).
FINAL = {"accept", "drop", "reject", "tarpit"}
# The comment of the passthrough rules that lab-config.py puts at the end of the input and forward chains on RouterOS.
# Such a rule counts the packets that no rule takes, which the chain accepts: the "policy" of a RouterOS chain.
POLICY_COMMENT = "rd-lab-policy"
NFT_VERDICTS = ("accept", "drop", "reject", "jump", "goto", "return")
# The comment of the RouterOS neighbour entries of this script.
TAG = "rd-check"
# The nftables table that sets nftrace on the test packets.
TRACE_TABLE = "rd_check_trace"
MONITOR_PID = "/run/rd-check-monitor.pid"
# One line of "nft monitor trace": a rule with its verdict, or the policy of a chain.
TRACE_LINE = re.compile(
    r"trace id \S+ (?P<family>\S+) (?P<table>\S+) (?P<chain>\S+) "
    r"(?:rule (?P<rule>.*) \(verdict (?P<verdict>\S+)(?: \S+)?\)|policy (?P<policy>\S+))$"
)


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

    def __init__(self, ssh: Ssh, lines_of: dict, chain_of: dict, actions: dict, policy_lines: set):
        self.ssh, self.lines_of, self.chain_of, self.actions = ssh, lines_of, chain_of, actions
        self.policy_lines = policy_lines

    def ports(self) -> dict[str, tuple[str, int | None]]:
        """The MAC address and the VLAN id (None: untagged) of each Ethernet and VLAN interface."""
        ports = {}
        for menu in ("/interface ethernet", "/interface vlan"):
            for i in json.loads(self.ssh.run(f":put [:serialize to=json [{menu} print as-value]]")):
                ports[i["name"]] = (i["mac-address"], i.get("vlan-id"))
        return ports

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

    def start(self) -> None:
        pass

    def stop(self) -> None:
        self.clear_neighbours()

    def reset(self, menu: str) -> None:
        self.ssh.run(f"{menu} reset-counters-all")

    def counted(self, menu: str) -> list[tuple]:
        stats = json.loads(self.ssh.run(f":put [:serialize to=json [{menu} print stats as-value]]"))
        static = [s for s in stats if not s.get("dynamic")]
        if len(static) != len(self.lines_of[menu]):
            raise SystemExit(f"check-cases: {menu} on the router does not match the export")
        hits = []
        for line, s in zip(self.lines_of[menu], static):
            if s.get("packets", 0) > 0:
                chain = self.chain_of[(menu, line)]
                if (menu, line) in self.policy_lines:
                    hits.append((f"policy:{chain}", chain, "accept"))
                else:
                    hits.append((line, chain, self.actions[(menu, line)]))
        return hits


def _jump_targets(node) -> list[str]:
    if isinstance(node, dict):
        found = [node[v]["target"] for v in ("jump", "goto") if isinstance(node.get(v), dict) and "target" in node[v]]
        return found + [t for value in node.values() for t in _jump_targets(value)]
    if isinstance(node, list):
        return [t for value in node for t in _jump_targets(value)]
    return []


class Nftables:
    """Decisions of a Debian router, read with "nft monitor trace".

    The script does not require a form of the translation: any table family, chain names, verdict maps and policies
    work. A prerouting chain of its own (table TRACE_TABLE) sets nftrace on the packets from the probe links, so the
    trace holds only the test packets. Each traced rule and policy of a chain that an input or forward base chain
    reaches is a hit.

    A hit is (label, hook, action). The label is the export line of the RouterOS rule that has the same comment, or
    "nft:<family> <table> <chain>: <rule>", or "policy:<hook>" for the policy of a base chain. The hook is "input" or
    "forward", the hook of the base chain that reaches the chain, so that it compares with the RouterOS chain names.
    """

    def __init__(self, ssh: Ssh, line_of_comment: dict, interfaces: dict[str, str], netns: str | None = None):
        self.ssh, self.line_of_comment, self.interfaces = ssh, line_of_comment, interfaces
        # The commands that see the interfaces and the ruleset of the router under test run as root, in its namespace.
        self.root = f"sudo ip netns exec {netns} " if netns else "sudo "
        self.lines: queue.Queue = queue.Queue()

    def ports(self) -> dict[str, tuple[str, int | None]]:
        """The MAC address and the VLAN id (None: untagged) of each interface of --dut-interfaces."""
        links = {i["ifname"]: i for i in json.loads(self.ssh.run(f"{self.root}ip -j -d link show"))}
        ports = {}
        for name, dut_name in self.interfaces.items():
            info = links[dut_name].get("linkinfo", {})
            vlan = info.get("info_data", {}).get("id") if info.get("info_kind") == "vlan" else None
            ports[name] = (links[dut_name]["address"], vlan)
        return ports

    def flush(self) -> None:
        self.ssh.run(f"{self.root}/usr/sbin/conntrack -F && {self.root}/usr/sbin/conntrack -F -f ipv6")

    def set_neighbours(self, entries: list[tuple]) -> None:
        self.entries = entries
        batch = [f"neigh replace {a} lladdr {mac} dev {self.interfaces[i]} nud permanent" for _, i, a, mac in entries]
        self.ssh.run(f"{self.root}ip -batch -", "\n".join(batch) + "\n")

    def start(self) -> None:
        self._hooks()
        names = ", ".join(f'"{n}"' for n in sorted(set(self.interfaces.values())))
        self.ssh.run(
            f"{self.root}/usr/sbin/nft -f -",
            f"destroy table inet {TRACE_TABLE}\ntable inet {TRACE_TABLE} {{\n chain pre {{\n"
            f"  type filter hook prerouting priority -400;\n  iifname {{ {names} }} meta nftrace set 1\n }}\n}}\n",
        )
        # Not through the shared SSH connection: a session that stays open there keeps that connection open.
        options = [o for o in self.ssh.options if not o.startswith("-oControl")] + ["-oControlPath=none"]
        self.monitor = subprocess.Popen(
            [
                "ssh",
                *options,
                self.ssh.target,
                f"sudo sh -c 'echo $$ > {MONITOR_PID}; exec {self.root.removeprefix('sudo ')}/usr/sbin/nft monitor trace'",
            ],
            stdout=subprocess.PIPE,
            stdin=subprocess.DEVNULL,
            text=True,
        )
        threading.Thread(target=lambda: [self.lines.put(line) for line in self.monitor.stdout], daemon=True).start()
        time.sleep(1)  # the monitor has no ready message

    def stop(self) -> None:
        batch = [f"neigh del {a} dev {self.interfaces[i]}" for _, i, a, _ in getattr(self, "entries", [])]
        self.ssh.run(f"{self.root}ip -force -batch -", "\n".join(batch) + "\n")
        self.ssh.run(f"{self.root}/usr/sbin/nft destroy table inet {TRACE_TABLE}")
        # The remote monitor does not stop when the local ssh stops, so stop it on the router.
        self.ssh.run(f"sudo sh -c 'kill $(cat {MONITOR_PID}) && rm {MONITOR_PID}'")
        self.monitor.wait(timeout=10)

    def _hooks(self) -> None:
        """The hook of each chain: the hook of the base chain that jumps or goes to it, directly or through others."""
        self.policy, targets, hook_of = {}, {}, {}
        for item in json.loads(self.ssh.run(f"{self.root}/usr/sbin/nft -j list ruleset"))["nftables"]:
            if chain := item.get("chain"):
                key = (chain["family"], chain["table"], chain["name"])
                if chain.get("hook") in ("input", "forward") and chain.get("type") == "filter":
                    hook_of[key] = chain["hook"]
                    self.policy[key] = chain.get("policy", "accept")
            if rule := item.get("rule"):
                # A jump can also be the value of a verdict map, so search the whole expression.
                for target in _jump_targets(rule["expr"]):
                    targets.setdefault((rule["family"], rule["table"], rule["chain"]), set()).add(target)
        work = list(hook_of)
        while work:
            family, table, name = work.pop()
            for target in targets.get((family, table, name), ()):
                if (family, table, target) not in hook_of:
                    hook_of[(family, table, target)] = hook_of[(family, table, name)]
                    work.append((family, table, target))
        self.hook_of = hook_of

    def _drain(self) -> list[str]:
        lines = []
        while not self.lines.empty():
            lines.append(self.lines.get())
        return lines

    def reset(self, menu: str) -> None:
        self._drain()

    def counted(self, menu: str) -> list[tuple]:
        families = {"/ip firewall filter": ("ip", "inet"), "/ipv6 firewall filter": ("ip6", "inet")}[menu]
        hits = []
        for line in self._drain():
            m = TRACE_LINE.match(line.rstrip())
            if not m or m["family"] not in families:
                continue
            key = (m["family"], m["table"], m["chain"])
            if key not in self.hook_of:
                continue  # a chain of another hook, for example the trace chain or a NAT chain
            if m["policy"]:
                hits.append((f"policy:{self.hook_of[key]}", self.hook_of[key], m["policy"]))
                continue
            comment = re.search(r'comment "((?:[^"\\]|\\.)*)"', m["rule"])
            label = self.line_of_comment.get((menu, comment[1] if comment else None))
            label = label if label is not None else f"nft:{m['family']} {m['table']} {m['chain']}: {m['rule']}"
            # The trace gives "verdict drop" for a reject rule (lab: nftables 1.1.3, Linux 6.12).
            statements = re.sub(r'comment "(?:[^"\\]|\\.)*"', "", m["rule"])
            verdict = "reject" if m["verdict"] == "drop" and re.search(r"\breject\b", statements) else m["verdict"]
            hits.append((label, self.hook_of[key], verdict))
        return hits


def neighbour_entries(parsed, cases: list[dict], links: dict[str, str], probe_macs: dict[str, str]) -> list[tuple]:
    """(family, interface, address, MAC) for each case address and route gateway on a probe link.

    An address in a connected subnet gets an entry on the interface of that subnet. Another address gets an entry on
    the egress interface of its longest route.
    """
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
            subnets = [(lo, hi, length, iface) for lo, hi, length, iface in model.connected if lo <= address <= hi]
            for lo, hi, length, iface in subnets:
                # The network and broadcast addresses of an IPv4 subnet are not hosts.
                edge = family == 4 and length < 31 and address in (lo, hi)
                if iface in links and not edge:
                    entries.add((family, iface, str(make(address)), probe_macs[links[iface]]))
            if not subnets:
                # A route through an interface without a gateway (for example the default route of a PPPoE client):
                # the router asks for the address itself on that interface. An entry on the egress of a gateway route
                # is not used, so the longest route decides without a check of its gateway.
                routes = [r for r in model.routes if r[0] <= address <= r[1]]
                if routes:
                    iface = max(routes, key=lambda r: r[2])[3]
                    if iface in links:
                        entries.add((family, iface, str(make(address)), probe_macs[links[iface]]))
    return sorted(entries)


@click.command()
@click.argument("export", type=click.Path(exists=True, dir_okay=False))
@click.argument("cases", type=click.File("r"))
@click.option("--router", required=True, help="SSH target of the router under test.")
@click.option("--dut", type=click.Choice(["routeros", "nftables"]), default="routeros", help="The kind of router under test.")
@click.option("--dut-interfaces", help="nftables: RouterOS interface to Debian interface, for example ether2=enp2s0.")
@click.option("--netns", help="nftables: the network namespace of the router under test on the Debian host.")
@click.option("--probe", required=True, help="SSH target of the probe.")
@click.option(
    "--links",
    required=True,
    help="RouterOS interface to probe NIC, for example ether2=enp2s0,vlan10=enp2s0,ether3=enp3s0. A VLAN interface "
    "names the probe NIC of its parent; the script reads the VLAN id from the router.",
)
@click.option("--ssh-option", "ssh_options", multiple=True, help="An option for ssh, for example -oBatchMode=yes.")
@click.option("--settle", default=0.3, help="Seconds between the packet and the counter read.")
def main(export, cases, router, dut, dut_interfaces, netns, probe, links, ssh_options, settle) -> None:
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

    # The chains that each chain reaches by jumps, itself included.
    reach: dict[tuple, set] = {}
    jump_target = {(c.path, c.line): c.get("jump-target") for c in parsed.commands if c.get("action") == "jump"}
    for menu in lines_of:
        jumps: dict[str, set] = {}
        for c in parsed.menu(menu):
            if c.verb == "add" and c.get("action") == "jump" and c.get("disabled") != "yes":
                jumps.setdefault(c.get("chain"), set()).add(c.get("jump-target"))
        for start in {c.get("chain") for c in parsed.menu(menu)} | {"input", "forward"}:
            seen, work = {start}, [start]
            while work:
                for target in jumps.get(work.pop(), ()):
                    if target not in seen:
                        seen.add(target)
                        work.append(target)
            reach[(menu, start)] = seen
    policy_lines = {(c.path, c.line) for c in parsed.commands if c.path in lines_of and c.get("comment") == POLICY_COMMENT}

    def position(menu: str, case: dict, line: int, chain: str, counted_jumps: list[int]) -> int:
        """-1 if the router evaluates the rule before the rule under test, 1 if after, 0 if neither.

        The path is the base chain and the chains of its jumps to the rule under test. A rule of a path chain compares
        with the jump of that chain, or with the rule under test. A rule of another chain has the position of the
        counted jump of a path chain that leads to it: line numbers of different chains do not compare.
        """
        path = [case["path"]["chain"]] + [jump_target[(menu, j)] for j in case["path"]["jump_lines"]]
        cuts = list(case["path"]["jump_lines"]) + [case["rule"]["line"]]
        if chain in path:
            index = path.index(chain)
        else:
            via = [
                (path.index(chain_of[(menu, j)]), j)
                for j in counted_jumps
                if chain_of[(menu, j)] in path and chain in reach[(menu, jump_target[(menu, j)])]
            ]
            if not via:
                return 0
            index, line = min(via)
        return (line > cuts[index]) - (line < cuts[index])

    if dut == "routeros":
        router_counters = RouterOs(Ssh(router, options), lines_of, chain_of, actions, policy_lines)
    else:
        if not dut_interfaces:
            raise click.UsageError("--dut nftables needs --dut-interfaces")
        line_of_comment = {}
        for c in parsed.commands:
            if c.path in lines_of and c.verb == "add" and c.get("comment"):
                # A comment of two rules does not identify a rule: such rules get no label of the export.
                key = (c.path, c.get("comment"))
                line_of_comment[key] = None if key in line_of_comment else c.line
        interfaces = dict(i.split("=", 1) for i in dut_interfaces.split(","))
        router_counters = Nftables(Ssh(router, options), line_of_comment, interfaces, netns)
    ports = router_counters.ports()
    case_list = [json.loads(raw) for raw in cases]
    probe_macs = {i["ifname"]: i["address"] for i in json.loads(Ssh(probe, options).run("ip -j link show"))}
    neighbours = neighbour_entries(parsed, case_list, link_map, probe_macs)
    router_counters.set_neighbours(neighbours)
    router_counters.start()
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
        mac, vlan = ports[ingress]
        request = {"id": case_id, "nic": link_map[ingress], "dst_mac": mac, "vlan": vlan, "family": family, "packet": packet}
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

    def close(case: dict) -> None:
        """Reset the half-open connection that a SYN of the case can have opened to a service of the router.

        A removed conntrack entry does not remove the socket. The socket sends the SYN-ACK again, and the entry comes
        back. Then a later SYN with the same ports has the state "established" (lab: RouterOS 7.25.3, WinBox port).
        The counters are read before the reset, so the reset is in no verdict.
        """
        packet = case["packet"]
        if packet["protocol"] == 6 and (packet["tcp_flags"] or "S") == "S":
            reset = dict(packet, tcp_flags="R", tcp_seq=(packet["tcp_seq"] or 1000) + 1)
            transmit(case["id"], case["family"], case["ingress"], reset)
            # The router can count the reset late; the next case must not see it.
            time.sleep(settle)

    counts: dict[str, int] = {}
    for case in case_list:
        menu = case["rule"]["menu"]
        target = case["rule"]["line"]
        # The chains that the packet passes on its way to the rule; only their rules can shadow it.
        # The chains that the packet can pass: the base chain of the path and each chain that it reaches by jumps. A rule of
        # a chain that the rule under test does not follow can still take the packet first, or after it.
        chains = reach[(menu, case["path"]["chain"])]
        detail: dict = {}
        setup = [(o["ingress"], o["packet"]) for o in case.get("setup", [])]
        blocked = []
        if any(ingress not in link_map for ingress in [case["ingress"]] + [i for i, _ in setup]):
            verdict = "skipped"
            detail["reason"] = "an ingress has no probe link"
        elif (menu, target) in policy_lines:
            verdict = "skipped"
            detail["reason"] = "a rule of the lab configuration"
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
                close(case)
                hit = [label for label, _, _ in hits]
                # A rule that the export does not have (label "nft:...") or a policy has no position, so it is on the
                # path but is neither earlier nor later than the rule under test. The jumps that lead to the rule under
                # test count the packet too; they are not earlier or later rules.
                on_path = [label for label, chain, _ in hits if chain in chains]
                counted_jumps = [label for label, _, action in hits if isinstance(label, int) and action == "jump"]
                lines = [
                    # The RouterOS chain of the line: on Debian, "chain" is the hook of the base chain.
                    (label, action, position(menu, case, label, chain_of[(menu, label)], counted_jumps))
                    for label, chain, action in hits
                    if chain in chains and isinstance(label, int)
                ]
                # An earlier rule that ends the evaluation: the packet did not reach the rule under test.
                earlier = [n for n, action, where in lines if where < 0 and action in FINAL]
                later = [n for n, _, where in lines if where > 0]
                final = [(label, action) for label, chain, action in hits if chain in chains and action in FINAL]
                # One packet ends at one rule. If an earlier and a later rule both counted, or two terminal rules
                # counted, a second packet (background traffic) counted too.
                if not (earlier and later) and len(final) < 2:
                    break
                print(f"check-cases: {case['id']}: attempt {attempt} counted {hit}", file=sys.stderr)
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
                elif not on_path:
                    # No rule and no policy counted the packet: it did not reach the filter.
                    verdict = "not received"
                elif case["variant"].startswith("match"):
                    verdict = "pass" if target in hit else "shadowed" if earlier else "fail"
                elif target in hit:
                    verdict = "fail"
                elif earlier:
                    verdict = "shadowed"
                else:
                    # A zero counter is evidence only if the packet reached the filter: another rule counted it.
                    verdict = "pass"
        counts[verdict] = counts.get(verdict, 0) + 1
        sys.stdout.write(json.dumps({"id": case["id"], "verdict": verdict, **detail}) + "\n")
        sys.stdout.flush()
    sender.stdin.close()
    sender.wait(timeout=30)
    router_counters.stop()
    click.echo("check-cases: " + ", ".join(f"{n} {v}" for v, n in sorted(counts.items())), err=True)


if __name__ == "__main__":
    main()
