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

- Applies to: BGP sessions with `capability extended-nexthop` to a peer address (not to an interface).
- Observation:
  - bgpd sent RAs on the interfaces of these sessions. `ipv6 nd suppress-ra` and a session clear did not stop them.
    `no bgp ipv6-auto-ra` under `router bgp` and a restart of bgpd stopped them. The RAs announced the prefixes of
    the interface with other lifetimes than the router (see RA-03).
  - In the source of FRR 10.7.1, each next-hop tracking update of the peer address enables RAs on the interface of
    each next hop (`bgp_nht.c`). This occurs also for a route that is there for a short time only. bgpd disables the
    RAs only when the configuration removes the peer or its `capability extended-nexthop` (`bgpd.c`), and only on
    the interfaces of the next hops at that time. A clean stop of bgpd does the same for each peer (`bgp_delete`).
    `no bgp ipv6-auto-ra` sets a flag and disables no RA (`bgp_vty.c`).
  - zebra keeps the BGP RA flag of an interface when bgpd stops (no client close handler in `zserv.c` and
    `rtadv.c`). `ipv6 nd suppress-ra` does not stop RAs while the flag is set (`zebra_nb_config.c`). zebra frees
    the flag with the interface, when the kernel deletes an interface that the FRR configuration does not name.
  - On a router with `Resolve via default: on` (`show ipv6 nht`) and an IPv6 default route over the PPPoE interface,
    zebra sent RAs on that interface to the ISP: each 10 s, router lifetime 30 s, `bgpRAConfigured` true. The peer
    addresses resolved through OSPFv3 on the LAN at the time of the check. The PPPoE interface has no other route to
    them, so the RAs started while OSPFv3 was not yet up after the boot (deduced from the code, not seen).
- Observation (continued): a host with `no bgp ipv6-auto-ra` inside `router bgp` had `bgpRAConfigured` false on each
  interface after a boot. On a router where the RAs had started on the PPPoE interface, the setting and two bgpd
  restarts cleared the flag on the LAN interface (the current next hop), but not on the PPPoE interface.
- Rule: on a router, set `no bgp ipv6-auto-ra` inside `router bgp` if no BGP peer is an interface (unnumbered).
  Configure the RAs of each LAN explicitly. Set it before FRR starts. On a running router, a bgpd restart is not
  sufficient: restart zebra, or delete and create the interface that still sends RAs (for a PPP interface: stop
  and start the session cleanly).
- Check: `bgpRAConfigured` in `show interface json` for each interface; capture RAs on the WAN for 30 s.
- Evidence: `prod`, FRR on Linux hosts (version not recorded), 2026-12-16. `read`, FRR 10.7.1 source (tag
  `frr-10.7.1`). `prod`, FRR 10.7.1 on Debian 13, RAs on the PPPoE interface, and the
  boot of a host with the setting, and the two bgpd restarts, 2026-12-17. The removal of the flag by the deletion of
  the interface is read in the code, not tested.

## FRR-04: `After=network-online.target` in an FRR drop-in makes an ordering cycle

- Applies to: systemd drop-ins for `frr.service`.
- Observation: `frr.service` has `Before=network.target`. A drop-in with `After=network-online.target` made a cycle.
  At boot systemd deleted the start job of `network.target`, and a unit that needed `network.target` did not start.
- Rule: do not order FRR after `network-online.target`. Wait for the needed addresses in `ExecStartPre`. Run
  `systemd-analyze verify` on the unit set before a reboot.
- Check: `journalctl -b | grep -i 'ordering cycle'`.
- Evidence: `prod`, systemd on a Linux host, 2026-10-14.

For the RA lifetime that a notify script sets through `vtysh`, see RA-01.
