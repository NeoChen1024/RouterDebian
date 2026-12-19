---
name: router-debian
description: Plan and carry out a one-time migration of a router from MikroTik RouterOS to Debian (nftables, FRR, keepalived, pppd, dhcpcd, ifupdown). Use it to inventory a RouterOS export, translate a RouterOS function to Debian, research a RouterOS or Linux behaviour that a rule card does not cover, write a staged cutover plan, or check a Debian router after a reboot or a failover.
---

# RouterOS to Debian migration

This skill moves one router from RouterOS to Debian. After the cutover, the Debian files are the source of truth.
Do not build a model that generates both systems.

## Safety rules

These rules apply in every stage.

1. Export the configuration of a device before you change it. Keep secrets on the device or in a private store.
2. Change a real device only when the operator asks for that change. A plan, a dry run or a lab is not such a request.
3. Write secrets as placeholders (`@@NAME@@`). Never print a secret, an `export show-sensitive` file or a key.
   Keep each secret in its own file, and let the program read that file by its path: `wg set IF private-key FILE`
   (WG-04), `@FILE` in the pppd secrets files (PPP-04). A secret inside another file leaks through each tool that
   shows that file, also `sh -x`; insert one (`deploy-manifest --secrets`) only for a program that cannot read a
   file. Some status commands print keys (WG-03).
4. Give every claim its source: a command output, a document, a source file or a rule card. Say what was not checked.
5. A round trip through the same code is not independent evidence. Compare RouterOS and Debian behaviour on real
   packets, or compare with a published value.
6. A Debian package can change the system when it is installed. Inspect it before it runs on the router
   ([checks.md](references/checks.md#package-audit)).
7. Stop only the processes that you started.
8. Before you change the firewall, the addresses or the routes of a router that you reach over the network, keep your
   management path: accept it at the top of the input chain. Make each such change through
   [rollback-apply](scripts/rollback-apply). This includes the first start of the firewall (it is not a test) and
   each reload or restart of a firewall unit. Use `sudo rollback-apply -- COMMAND` for the firewall, and
   `sudo rollback-apply --mode reboot -- COMMAND` for addresses, routes and interfaces.
   Confirm from a new connection: `ssh -o ControlPath=none ROUTER sudo rollback-apply --confirm`.
   Enable a change for the boot only after the confirmation. The operator can waive this rule in the inventory for
   named devices that have a path that does not use the network, while a person can use it; write the waiver into
   the report. Rule 9 stays.
9. If you lose the connection to a router, stop. Do not try other hosts, other accounts or other ways in. Report the
   last change; the operator restores the router through a path that does not use the network
   ([process.md](references/process.md#1-inventory)).

## Scripts

The scripts in [scripts/](scripts/) do the fixed procedures. Each script has its usage in its first lines. Before the
first change, install them on the router: `install -o root -g root -m 755 rollback-apply deploy-manifest
boot-check /usr/local/sbin/`.

- `rollback-apply`: a change with an automatic rollback (rule 8, HOST-08).
- `deploy-manifest`: installs the files of the manifest with their owner and mode, and inserts the secrets from a
  directory; `--check` compares them with the router (HOST-07).
- `boot-check`: after a boot, shows the system state, failed units, queued jobs and ordering cycles (HOST-09).
- `routerdebian comments` (repository tool): lists the filter rule comments that the nftables files do not have.
- `routerdebian ifnames` (repository tool): lists the interface names of the nftables files that are not a Debian
  name of the interface map, for example a RouterOS name that kept its place in a rule.
- `routerdebian iflists` (repository tool): lists the interface list members that the nftables sets and rules lost or
  added.
- `routerdebian counters` (repository tool): lists the rules with a counter that have no comment, or the comment of
  another rule in the same chain.

## Stages

Follow [process.md](references/process.md). In short:

| Stage | Output | Device changes |
|---|---|---|
| Inventory | Goals and constraints; a table: function, RouterOS objects, intent, reason, proposed Debian component; questions ([template](templates/questions.md)), cutover design | None |
| Translation | Native Debian files and a deploy manifest, in a repository | None |
| Lab | Interoperability results (VRRP, routing protocols) on isolated VLANs or namespaces | Lab only |
| Shadow | Debian runs next to RouterOS with its own WAN session and no gateway role (parallel design) | Debian host |
| Cutover | RouterOS releases the WAN, Debian takes the gateway role: by VRRP, or by a replacement in a window | Both |
| After cutover | Reboot test, checks, and a failover test if VRRP stays | As agreed |

## Rule cards

The cards in [references/rules/](references/rules/) record semantic differences and traps. Each card has an evidence
level ([rule-cards.md](references/rule-cards.md)).

- Before you translate a function, read the cards of its area.
- If no card covers a function, research it. Read the RouterOS manual for the installed version and the Linux man page
  or source. Write a new card with level `read`.
- A card reaches level `lab` or `prod` only from a test or an observation. Record the versions and the date.
- Compare the versions on the router with the versions of a card. If they are different, the card is a lead, not a
  fact: test it again on the router, or read the source of the installed version (`apt-get source PACKAGE=VERSION`).

| Area | File |
|---|---|
| Host and interfaces (sysctl, ifupdown, systemd-networkd, deployment, tunnels, WireGuard) | [host-interfaces.md](references/rules/host-interfaces.md) |
| VRRP with keepalived and RouterOS | [vrrp.md](references/rules/vrrp.md) |
| IPv6 router advertisements and failover | [ipv6-ra.md](references/rules/ipv6-ra.md) |
| PPPoE and DHCPv6 prefix delegation | [pppoe-pd.md](references/rules/pppoe-pd.md) |
| Firewall and packages that touch it | [firewall-packages.md](references/rules/firewall-packages.md) |
| FRR | [frr.md](references/rules/frr.md) |

## Translation guidance

- The operator decides the design: VRRP roles, components, what to keep and what to drop. A design that a rule card
  or a stage describes is one option. See the decisions in [process.md](references/process.md#1-inventory).
- Translate intent, not syntax. A RouterOS rule list often holds workarounds for RouterOS limits. Ask the operator
  before you drop or merge rules.
- RouterOS scripts, schedulers and netwatch entries become systemd units, timers or hook scripts. Write each one so that
  it is idempotent and safe to run at boot.
- Keep the RouterOS object names in comments of the Debian files when this helps the reviewer.
- Copy keys, addresses and DUIDs from their source with a tool (`sed`, `awk`, `cut`), not by hand. In a lab trial, a
  WireGuard public key copied by hand had two characters in the wrong order. The handshake failed, and WireGuard
  logged nothing without dynamic debug.
- Do not flush the whole nftables ruleset in a router file. Other programs (keepalived, miniupnpd) own their own tables.

## Tools for the firewall filter

The repository has a parser and a differential test for the filter rules
([differential-test.md](../../docs/differential-test.md)). They check the translation with RouterOS as the reference,
so they find errors that a review by the same agent can miss: a lost list element, a lost negation, a wrong port.

- `routerdebian parse` reads an export and writes its commands as JSON. Use it for the inventory when a menu is long.
- `routerdebian cases --report` makes the test cases of `/ip firewall filter` and `/ipv6 firewall filter`. The report
  gives each rule a status.
- Copy the RouterOS comment of each filter rule byte for byte into the nftables comment: the lab check finds the rule
  by it. Before the check, run `routerdebian comments EXPORT FILE.nft...`; it must list no missing comment.
- Give each rule with a `counter` a `comment` that no other rule of the chain has. A rule from RouterOS already has
  the RouterOS comment; write one for a new rule. The dashboard names the counter by it, and a "# ..." line comment
  is lost when nft loads the file. Run `routerdebian counters FILE.nft...`; it must list no problem.
- Keep an interface map: one line for each RouterOS interface, with the RouterOS name, a space and the Debian name.
  nft loads a rule with a wrong interface name without an error, and the rule matches no packet. Run `routerdebian
  ifnames MAP FILE.nft...` on all nftables files; it must list no name. Give a Debian-only interface with `--known`.
- An interface list can get members from lines far apart in the export, and from other lists. Run `routerdebian
  iflists EXPORT MAP FILE.nft...`: it compares each list with the sets of the same name and with the rules that have
  the comment of a rule with the list. It must list no difference.
- The rules with the status "covered" are checked in the lab. Review the other rules by hand: "partly covered", "not
  covered", "disabled" and "unreachable". List them, with the result of the review, in the translation output.
- The tools do not make cases for the NAT, mangle and raw menus. Review those rules by hand, and test each port
  forward in the shadow run.
