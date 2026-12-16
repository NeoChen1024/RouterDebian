# Rule cards: FRR

Some cards in this file come from FRR on hosts next to the router, not on the router. They apply to the router too.

## FRR-01: pin the OSPF and OSPFv3 router IDs

- Applies to: `router ospf` and `router ospf6` in FRR.
- Observation: ospf6d picked an automatic router ID at boot, before the final address existed, and later ran with
  another ID. Its Link-LSA stayed under the old ID. A neighbour then computed the prefixes of this host with
  "Nexthop count: 0" and did not install them. An iBGP session that depended on them flapped about every 4 minutes.
- Rule: set `ospf router-id` and `ospf6 router-id` explicitly. After a change, run `clear ipv6 ospf6 process`.
  RouterOS uses one routing ID for both; keep the same value on Debian if the neighbours expect it.
- Check: `show ipv6 ospf6 route intra-area detail` on a neighbour; no "Nexthop count: 0".
- Evidence: `prod`, FRR on a Linux host (version not recorded), 2026-10-18.

## FRR-02: a route with `set src` fails without a retry if the address is missing

- Applies to: route maps with `set src` for installed routes.
- Observation: FRR started before the source address existed. The kernel refused the routes (`O>r`, "Status: Failed"
  in `show ipv6 route`). zebra did not try again for 3 days.
- Rule: start FRR after the source addresses exist (an `ExecStartPre` wait is safer than ordering on
  `network-online.target`, see FRR-04). Look for failed installs in every health check.
- Check: `vtysh -c 'show ip route' -c 'show ipv6 route' | grep -E '^.>r'`.
- Evidence: `prod`, FRR on a Linux host (version not recorded), 2026-10-08.

## FRR-03: BGP starts RAs that `ipv6 nd suppress-ra` does not stop

- Applies to: BGP sessions with `capability extended-nexthop`.
- Observation: bgpd sent RAs on the interfaces of these sessions. `ipv6 nd suppress-ra` and a session clear did not
  stop them. `no bgp ipv6-auto-ra` under `router bgp` and a restart of bgpd stopped them. The RAs announced the
  prefixes of the interface with other lifetimes than the router (see RA-03).
- Rule: on hosts that must not send RAs, set `no bgp ipv6-auto-ra`. On the router, check that the RAs on each
  interface are the ones that the configuration intends.
- Check: capture RAs on the interface for 30 s.
- Evidence: `prod`, FRR on Linux hosts (version not recorded), 2026-12-16.

## FRR-04: `After=network-online.target` in an FRR drop-in makes an ordering cycle

- Applies to: systemd drop-ins for `frr.service`.
- Observation: `frr.service` has `Before=network.target`. A drop-in with `After=network-online.target` made a cycle.
  At boot systemd deleted the start job of `network.target`, and a unit that needed `network.target` did not start.
- Rule: do not order FRR after `network-online.target`. Wait for the needed addresses in `ExecStartPre`. Run
  `systemd-analyze verify` on the unit set before a reboot.
- Check: `journalctl -b | grep -i 'ordering cycle'`.
- Evidence: `prod`, systemd on a Linux host, 2026-10-14.

For the RA lifetime that a notify script sets through `vtysh`, see RA-01.
