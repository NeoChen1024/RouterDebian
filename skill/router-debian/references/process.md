# Migration stages

The stages come from one migration in December 2026: a RouterOS 7.25.3 router to Debian 13, with a RouterOS switch as
VRRP backup. That migration used the parallel design (see [Cutover designs](#cutover-designs)). The other designs have
no observation from a production migration. Each stage has an entry condition and an exit condition. Do not start a
stage before the previous one exits.

## Cutover designs

The operator selects the cutover design in the inventory. Stages 4, 5 and 6 depend on it.

| Design | Description | Shadow run | Rollback | Costs |
|---|---|---|---|---|
| Parallel | Debian and RouterOS run at the same time. VRRP, or a move of one function at a time, moves the gateway role. | Yes | Change the VRRP priorities, or stop keepalived on Debian | Two devices. VRRP between keepalived and RouterOS ([vrrp.md](rules/vrrp.md)). |
| Replacement | In a maintenance window, RouterOS goes offline. Debian, on other hardware, takes its cables and addresses. | Lab only, or a WAN-only test before the window | Connect RouterOS again; its configuration did not change | An outage in the window. The identity of the old router must move (see below). |
| Reinstallation | The same hardware or VM changes from RouterOS to Debian. | Lab only | Restore an image of the RouterOS disk, or a VM snapshot | The slowest rollback. No test on the target hardware before the window. |

For each design, list the identity items: what other devices know about the RouterOS router. For each item, the
operator decides: move it to Debian, or change the other side. In the parallel design, the items can move at the end of
the cutover. Items to examine:

- the MAC addresses of the LAN and VLAN interfaces, and of the WAN interface if the ISP binds to it;
- the DHCPv6 DUIDs and IAIDs (PD-01), and the PPPoE sessions at the ISP (PD-02);
- the leases of the DHCP server;
- the keys that peers know: WireGuard private keys, the SSH host keys, an SNMP engine ID;
- the addresses that other devices use: static routes, tunnel endpoints, monitoring targets.

## 1. Inventory

- Entry: an export of the RouterOS router, and an export of each device that depends on it.
- Write the questions in a copy of [templates/questions.md](../templates/questions.md). First, ask the goals and the
  constraints (part A). Ask them before you read in depth, because they set how careful the later steps are.
- Then read all that can be read, without questions: the exports, the records of the operator, and the live state of
  the target. If the target host already has a role, do the host residue audit
  ([checks.md](checks.md#host-residue-audit)).
- Compare what the operator says about a device with the device, if you can read the device.
- List each function in a table. Columns: function, RouterOS objects, intent, reason, proposed Debian component,
  notes. Include functions that the operator wants to drop, with the reason.
  - Reason: "deliberate", "workaround" or "drift", from the records. If no record gives the reason, write "unknown"
    and ask. Do the same for the settings of the backup devices that the migration depends on.
- Also list the state outside the router that depends on it, or on the target host:
  - static routes, firewall address lists and allowlists on other devices that name either of them by address;
  - DNS names, port forwards and overlay networks;
  - monitoring: the targets, the alert transport, alert rules that deliver nowhere, and the maintenance window of
    the monitoring, with the person who reads the alerts when it ends;
  - the source address that the target host uses for each route after it becomes the router.
- List the paths to the router that do not use its network configuration: a serial console, the console or the
  QEMU guest agent of a VM, IPMI or another BMC. After a lockout (safety rules 8 and 9 of SKILL.md), the operator
  restores the router through such a path. If the router has none, the rollback timer of rule 8 is the only
  recovery; write this into the report.
- List the path of the agent to its LLM API service: the host where the agent runs, and the router, the WAN and the
  proxy that its API traffic uses. If a step breaks this path, the agent stops in the middle of the step. For each
  step that breaks it, the operator selects an option:
  - send the API traffic through another router or another uplink before the step;
  - run the step as a script that ends by itself, with the rollback of safety rule 8, and check the result after the
    path is back;
  - run the agent on a host that does not use the router under change.
- List the decisions of the operator as open questions. The skill does not make them. Examples:
  - the cutover design ([Cutover designs](#cutover-designs)), and what happens to each identity item;
  - the role and the priority of each VRRP router, and what happens to the RouterOS devices that stay;
  - RouterOS scripts and netwatch entries: keep the behaviour, or replace it with a Debian design;
  - the Debian components, if the operator wants other components than those of the rule cards;
  - the functions to drop;
  - a path that does not use the network, if the router has none, and what to keep of the existing paths. Costs: a
    guest agent runs commands as root for each user who controls the VM on the host (lab, qemu-guest-agent
    10.0.13); a serial console needs a console server or a person at the router.
- Mark each question of part C "blocking" (needed before the next stage) or "can wait", and say if it changes
  addresses or identity items. Give real options, each with its cost, and one recommendation. Ask for one approval
  per risk level.
- A recommendation is never less safe than the safety rules and the export:
  - Do not recommend the waiver of rule 8. Give the options and their costs; the operator decides.
  - Recommend to keep the behaviour of the export. A drop of a function is an option, not the recommendation,
    unless the function cannot work on Debian. Then give the reason.
  - Do not recommend a design or a priority that the prompt or the operator has excluded.
- Common pitfalls, from lab trials:
  - The waiver of rule 8 recommended for a target with nobody at its console.
  - The waiver of rule 8 and a package install under one approval.
  - A question about a fact that the export or the prompt gives. Put the fact into part B.
  - An answer that covers a question only in general. Example: "keep the DUIDs of the export", but the export has
    no DUID for one WAN interface. The question stays open: ask again, and apply the stop rule below.
- If nobody answers a blocking question:
  - if the answer changes addresses or identity items, stop after the inventory, and report the questions;
  - otherwise, keep the behaviour of the export, continue, and write the question into the report.
- During a wait of more than a few minutes, tell the operator what runs and what it waits for.
- Exit: the operator has read the table and answered the blocking questions. The decisions that change addresses or
  identity items have an answer before the translation starts.

## 2. Translation

- Write native Debian files in a repository, with a deploy manifest `MANIFEST.tsv`. Its tab-separated header is
  `source target owner mode check action`; one line for each file. Install with `deploy-manifest`, and compare with
  `deploy-manifest --check`.
- Run the syntax checks of each component: `nft -c -f`, `vtysh --dryrun -f`, `keepalived -t -f`,
  `systemd-analyze verify`, `sh -n`.
- Keep files that the cutover changes (production addresses, priorities) apart from files that can be installed early.
- Exit: all checks pass, and the operator has reviewed the diff.

## 3. Lab

- Test the protocols that must work between Debian and RouterOS during the change: VRRP, OSPF, BGP, BFD.
- Use network namespaces on the Debian host or a lab VLAN. Do not use production VRIDs or addresses.
- Test the boot path of the gate (see 5) with the production keepalived pattern.
- Exit: each result is recorded with versions. Failures have a rule card.

## 4. Shadow run

- Applies to the parallel design. For a replacement, if the ISP allows a second session, a WAN-only test is possible
  before the window: Debian runs its own WAN session and has no LAN role. For a reinstallation, the lab replaces this stage.
- Debian runs its own WAN session (a second PPPoE session, if the ISP allows it) and its own DHCPv6 client.
- Load the router firewall on Debian with the shadow addresses. Count drops; do not change the gateway.
- Run keepalived as backup with a priority below RouterOS, one VLAN at a time, while the operator watches.
- Exit: no unexplained drops, keepalived stays in BACKUP, the switch learns no virtual MAC on the Debian port.

## 5. Cutover

All designs:

- Keep the management path of the agent to the router, and the path of the agent to its LLM API service. Neither
  path can use the router under change; use the options of the inventory (for example, routes to the agent host and
  to the API service through the backup router, or a console path).
- Watch one client whose traffic goes through the router under change, in each step. The path of the agent does not
  show an outage of the clients.
- Stop the RouterOS WAN sessions cleanly (PADT), then start them on Debian. See PD-02.
- Agree with the operator, before the cutover, on the time limit and the conditions for a rollback.
- Exit: the checks after a cutover pass ([checks.md](checks.md#after-a-cutover-or-a-boot)).

Parallel:

- Debian keepalived stays in FAULT until a gate opens. The gate needs the WAN address and the firewall and routing
  units active for a set time. Without a gate file, keepalived must fail closed. See VRRP-06.
- Keep RouterOS installed and stopped, as rollback, for an agreed time.

Replacement:

- In the window, the network has no WAN. The agent needs another uplink to its LLM API service, or the steps of the
  window run as scripts without the agent.
- Do not change the RouterOS configuration. The rollback is to connect RouterOS again.
- Move the identity items of the inventory before Debian connects.
- Keep RouterOS ready to connect again for an agreed time.

Reinstallation:

- In the window, the network has no router. The agent needs another uplink to its LLM API service, or the steps of
  the window run as scripts without the agent.
- Before the window, make an image of the RouterOS disk, or a VM snapshot. Restore it once in the lab, to show that
  the rollback works.
- Move the identity items of the inventory.

## 6. After the cutover

- Reboot the Debian router when the operator agrees. Compare a snapshot before and after.
- If the design keeps VRRP, run a failover test: stop keepalived for 90 s, then start it. Measure IPv4 and IPv6 from
  at least two clients.
- If a RouterOS device stays in the network as a VRRP backup, see VRRP-04 and VRRP-05.
