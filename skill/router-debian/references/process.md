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

For a replacement or a reinstallation, list the identity items: what other devices know about the RouterOS router.
For each item, decide: move it to Debian, or change the other side. Items to examine:

- the MAC addresses of the LAN and VLAN interfaces, and of the WAN interface if the ISP binds to it;
- the DHCPv6 DUIDs and IAIDs (PD-01), and the PPPoE sessions at the ISP (PD-02);
- the leases of the DHCP server;
- the keys that peers know: WireGuard private keys, the SSH host keys, an SNMP engine ID;
- the addresses that other devices use: static routes, tunnel endpoints, monitoring targets.

## 1. Inventory

- Entry: an export of the RouterOS router, and an export of each device that depends on it.
- Work: list each function in a table. Columns: function, RouterOS objects, intent, proposed Debian component, notes.
  Include functions that the operator wants to drop, with the reason.
- Also list the state outside the router that depends on it: static routes on other devices, firewall address lists,
  DNS names, port forwards, monitoring.
- List the paths to the router that do not use its network configuration: a serial console, the console or the
  QEMU guest agent of a VM, IPMI or another BMC. After a lockout (safety rules 8 and 9 of SKILL.md), the operator
  restores the router through such a path. If the router has none, the rollback timer of rule 8 is the only
  recovery; write this into the report.
- List the decisions of the operator as open questions. The skill does not make them. Examples:
  - the cutover design ([Cutover designs](#cutover-designs));
  - the role and the priority of each VRRP router, and what happens to the RouterOS devices that stay;
  - RouterOS scripts and netwatch entries: keep the behaviour, or replace it with a Debian design;
  - the Debian components, if the operator wants other components than those of the rule cards;
  - the functions to drop;
  - a path that does not use the network, if the router has none, and what to keep of the existing paths. Costs: a
    guest agent runs commands as root for each user who controls the VM on the host (lab, qemu-guest-agent
    10.0.13); a serial console needs a console server or a person at the router.
- If nobody can answer, keep the behaviour of the export and write the question into the report.
- Exit: the operator has read the table and answered the open questions.

## 2. Translation

- Write native Debian files in a repository, with a deploy manifest (source, target, mode, owner, syntax check, action
  after the change).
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

- Keep a path to the agent that does not use the router under change (for example, routes to the agent host
  through the backup router, or a console path from the inventory).
- Stop the RouterOS WAN sessions cleanly (PADT), then start them on Debian. See PD-02.
- Agree with the operator, before the cutover, on the time limit and the conditions for a rollback.
- Exit: the checks after a cutover pass ([checks.md](checks.md#after-a-cutover-or-a-boot)).

Parallel:

- Debian keepalived stays in FAULT until a gate opens. The gate needs the WAN address and the firewall and routing
  units active for a set time. Without a gate file, keepalived must fail closed. See VRRP-06.
- Keep RouterOS installed and stopped, as rollback, for an agreed time.

Replacement:

- Do not change the RouterOS configuration. The rollback is to connect RouterOS again.
- Move the identity items of the inventory before Debian connects.
- Keep RouterOS ready to connect again for an agreed time.

Reinstallation:

- Before the window, make an image of the RouterOS disk, or a VM snapshot. Restore it once in the lab, to show that
  the rollback works.
- Move the identity items of the inventory.

## 6. After the cutover

- Reboot the Debian router when the operator agrees. Compare a snapshot before and after.
- If the design keeps VRRP, run a failover test: stop keepalived for 90 s, then start it. Measure IPv4 and IPv6 from
  at least two clients.
- If a RouterOS device stays in the network as a VRRP backup, see VRRP-04 and VRRP-05.
