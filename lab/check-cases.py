"""Check the cases of "routerdebian cases" against the rule counters of a RouterOS lab router.

For each case the script resets the counters of the filter menu, sends the packet from the probe and reads the
counters. A "match" case passes if the counter of its rule rises. A "miss" case passes if that counter stays at zero
and another rule counts the packet.
A match case whose packet an earlier rule takes is "shadowed". The counters are the reference, so this check does not
depend on the generator's own matcher model.

Run it with the repository .venv. The export must be the configuration that is loaded on the router.
Results go to stdout as JSON lines; the summary goes to stderr.
"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import click
from routerdebian.rsc import parse_export

BLOCKING = {"drop", "reject", "tarpit"}
TERMINAL = {"accept", "drop", "reject", "tarpit", "return", "jump", "fasttrack-connection"}


class Ssh:
    def __init__(self, target: str, options: list[str]):
        self.target = target
        self.options = options

    def run(self, command: str) -> str:
        result = subprocess.run(["ssh", *self.options, self.target, command], capture_output=True, text=True, check=True)
        return result.stdout.replace("\r", "")


@click.command()
@click.argument("export", type=click.Path(exists=True, dir_okay=False))
@click.argument("cases", type=click.File("r"))
@click.option("--router", required=True, help="SSH target of the RouterOS router.")
@click.option("--probe", required=True, help="SSH target of the probe.")
@click.option("--links", required=True, help="Router interface to probe NIC, for example ether2=enp2s0,ether3=enp3s0.")
@click.option("--ssh-option", "ssh_options", multiple=True, help="An option for ssh, for example -oBatchMode=yes.")
@click.option("--settle", default=0.3, help="Seconds between the packet and the counter read.")
def main(export, cases, router, probe, links, ssh_options, settle) -> None:
    # A short socket path: a Unix socket path has a length limit of about 100 bytes.
    control = ["-oControlMaster=auto", "-oControlPersist=120", f"-oControlPath=/run/user/{os.getuid()}/rd-ssh-%C"]
    options = [*ssh_options, *control]
    chr_ssh = Ssh(router, options)
    link_map = dict(item.split("=", 1) for item in links.split(","))

    parsed = parse_export(Path(export).read_bytes().decode("utf-8", "surrogateescape"))
    lines_of = {
        menu: [c.line for c in parsed.menu(menu) if c.verb == "add"] for menu in ("/ip firewall filter", "/ipv6 firewall filter")
    }
    actions = {(c.path, c.line): c.get("action", "accept") for c in parsed.commands}
    chain_of = {(c.path, c.line): c.get("chain", "") for c in parsed.commands}

    macs = {
        i["name"]: i["mac-address"]
        for i in json.loads(chr_ssh.run(":put [:serialize to=json [/interface ethernet print as-value]]"))
    }

    sender_path = Path(__file__).with_name("send-cases.py")
    subprocess.run(["scp", "-q", *options, str(sender_path), f"{probe}:send-cases.py"], check=True)
    sender = subprocess.Popen(
        ["ssh", *options, probe, "sudo python3 -u send-cases.py"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
    )

    # Rules that count without a test packet, for example the management rule that counts the SSH traffic of this
    # check. They are left out of every verdict.
    noise: dict[str, set[int]] = {}
    for menu, lines in lines_of.items():
        chr_ssh.run(f"{menu} reset-counters-all")
        time.sleep(settle)
        stats = [
            s for s in json.loads(chr_ssh.run(f":put [:serialize to=json [{menu} print stats as-value]]")) if not s.get("dynamic")
        ]
        noise[menu] = {line for line, s in zip(lines, stats) if s.get("packets", 0) > 0}
    click.echo(f"check-cases: rules with background traffic: {sorted(n for v in noise.values() for n in v)}", err=True)

    def transmit(case_id: str, family: int, ingress: str, packet: dict) -> None:
        request = {"id": case_id, "nic": link_map[ingress], "dst_mac": macs[ingress], "family": family, "packet": packet}
        sender.stdin.write(json.dumps(request) + "\n")
        sender.stdin.flush()
        if sender.stdout.readline().strip() != f"sent {case_id}":
            raise SystemExit(f"check-cases: the probe did not send {case_id}")

    def send(case: dict, packets: list[tuple[str, dict]]) -> list[int]:
        """Reset the counters, send packets and return the lines of the rules that counted."""
        menu = case["rule"]["menu"]
        chr_ssh.run(f"{menu} reset-counters-all")
        for ingress, packet in packets:
            transmit(case["id"], case["family"], ingress, packet)
            time.sleep(0.05)
        time.sleep(settle)
        stats = json.loads(chr_ssh.run(f":put [:serialize to=json [{menu} print stats as-value]]"))
        static = [s for s in stats if not s.get("dynamic")]
        if len(static) != len(lines_of[menu]):
            raise SystemExit(f"check-cases: {menu} on the router does not match the export")
        return [line for line, s in zip(lines_of[menu], static) if s.get("packets", 0) > 0 and line not in noise[menu]]

    counts: dict[str, int] = {}
    for raw in cases:
        case = json.loads(raw)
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
        elif setup and (blocked := [n for n in send(case, setup) if actions[(menu, n)] in BLOCKING]):
            # The packets that open the connection did not pass, so the tested packet would not have its state.
            verdict = "setup blocked"
            detail["setup_counted_lines"] = blocked
        else:
            for attempt in range(1, 4):
                hit = send(case, [(case["ingress"], case["packet"])])
                on_path = [n for n in hit if chain_of[(menu, n)] in chains]
                # An earlier rule that ends the evaluation: the packet did not reach the rule under test.
                earlier = [n for n in on_path if n < target and actions[(menu, n)] in TERMINAL - {"jump", "return"}]
                later = [n for n in on_path if n > target]
                # An earlier and a later rule both counted: a second packet (background traffic) counted too.
                if not (earlier and later):
                    break
            detail["counted_lines"] = hit
            detail["attempts"] = attempt
            if earlier and later:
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
    click.echo("check-cases: " + ", ".join(f"{n} {v}" for v, n in sorted(counts.items())), err=True)


if __name__ == "__main__":
    main()
