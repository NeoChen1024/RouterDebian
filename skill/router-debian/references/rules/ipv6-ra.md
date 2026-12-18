# Rule cards: IPv6 router advertisements and failover

VRRP moves the IPv4 gateway. IPv6 clients use the router that RAs announce, by its link-local address. In these cards
each router sends its own RAs, and the router lifetime tells the clients which router to use.

## RA-01: change the RA router lifetime with the VRRP state

- Applies to: FRR zebra RAs on a Debian router with keepalived.
- Observation: a keepalived notify script set `ipv6 nd ra-lifetime 180` on MASTER and `0` in all other states, through
  `vtysh`. The change to 0 went out at once, as a burst of RAs about 1 s after the notify. The change to 180 s went
  out only with the next periodic RA. With `ipv6 nd ra-interval 30`, IPv6 came back 23 s after keepalived was MASTER.
  With `ra-interval 10`, the first RA with lifetime 180 s came 2 s after the backup RA with lifetime 0 (one test).
- Rule: use a short RA interval (10 s) on the client VLANs. Set the lifetime from the keepalived notify script, and
  again after an FRR restart.
- Check: capture RAs on a client: `tcpdump -vv 'icmp6 and ip6[40] == 134'`.
- Evidence: `prod`, FRR 10.7.1 and keepalived 2.3.3 on Debian 13, 2026-12-16.

## RA-02: RouterOS sent no RA while it had no prefix to announce

- Applies to: a RouterOS backup router that must announce itself only while it is VRRP master.
- Observation:
  - With `advertise=no` on all IPv6 addresses and no `/ipv6 nd prefix` entry, RouterOS sent no RA. This was so also
    with a non-zero `/ipv6 nd ra-lifetime` and as an answer to a router solicitation.
  - After static `/ipv6 nd prefix` entries were added, RouterOS sent periodic RAs on the interfaces of those entries.
    On one VLAN this started while all its addresses still had `advertise=no`.
  - The first RA came more than 75 s after the change that started the RAs. Which change starts them (the prefix
    entry, `advertise=yes`, or another change) is not isolated.
  - A change in `/ipv6 nd` sent one RA at once (0.7 s). A change of `advertise` sent no RA.
  - Disabling the static prefix entries did not stop the RAs. RouterOS sent 3 RAs at once and then periodic RAs that
    announced the prefixes with preferred lifetime 0 and valid lifetime 30 d, for the whole test (200 s). Enabling
    the entries sent 3 RAs at once with the configured lifetimes.
- Rule: give the backup static `/ipv6 nd prefix` entries with the same prefixes and lifetimes as the Debian RAs (see
  RA-03). Keep the router lifetime at `none` while the backup is not master. On VRRP master, set `advertise=yes` and
  then the lifetime; the lifetime change sends an RA at once. On backup, set the lifetime to `none` first.
- Rule: do not disable or remove a static prefix entry while clients use the prefix. The deprecation RAs conflict with
  the Debian RAs (RA-03).
- Documents: the RouterOS reference for `/ipv6 nd prefix` (page of version 7.26) has `prefix=none`: "RouterOS
  advertises only options and does not include a specific prefix". This suggests that RouterOS sends RAs only for
  prefix entries, and that an RA without a prefix needs such an entry. Support in 7.25.3 is not tested. RFC 9096
  section 3.5 asks a CE router to advertise a stale prefix with valid and preferred lifetime 0, for at least the
  previous valid lifetime. RouterOS used preferred 0 but valid 30 d.
- Proposed: a `prefix=none` entry on the backup gives an RA that only announces the router, without the risks of
  shared prefixes. Not tested.
- Open: whether the static prefix entries alone start the RAs after a RouterOS boot. The RAs never stopped after they
  had started, so the trigger could not be isolated without a reboot. Keep `advertise=yes` on master until this is
  known; it did no harm in the tests.
- Check: capture the RouterOS RAs on a client during a failover test.
- Evidence: `prod`, RouterOS 7.25.3, 2026-12-16; `read`, RouterOS manual (7.26 page) and RFC 9096, 2026-12-16.
  Before the fix, IPv6 failed for the whole outage (117.3 s in a
  90 s keepalived stop test). After the fix the gap was 1.5 s at the takeover and 2.6 s at the return.

## RA-03: two routers must announce a prefix with the same lifetimes

- Applies to: a prefix that more than one router announces, such as a ULA prefix on the backup and the master.
- Observation: two routers announced the same ULA prefix with different lifetimes (infinite and 30 d / 7 d).
  NetworkManager changed the address flags at each RA. Chrome reported `ERR_NETWORK_CHANGED` at each change.
- Rule: announce a shared prefix with the same valid and preferred lifetimes from every router, or from one router only.
- Check: `ip -6 addr show` on a client at two times; the lifetimes of the shared prefix must not jump.
- Evidence: `prod`, NetworkManager and Chrome on a Linux desktop (versions not recorded), 2026-12-07.

## RA-04: hosts that forward keep a dead router until its lifetime ends

- Applies to: clients with `forwarding = 1`, for example hosts that run FRR.
- Observation: when the router stopped without an RA with lifetime 0, these hosts kept the dead router as IPv6
  default until the RA lifetime ended. Linux checks router reachability only when forwarding is 0.
- Rule: send an RA with lifetime 0 when the router leaves MASTER (RA-01). Use a short router lifetime (180 s) on the
  client VLANs. A crash of the router still gives an IPv6 gap up to that lifetime.
- Check: `ip -6 route show default` on such a host during a failover test.
- Evidence: the outage `prod` 2026-10-18 (RouterOS router, host with FRR); the kernel reason `recalled`.

## RA-05: FRR refuses an RA router lifetime that is shorter than the RA interval

- Applies to: `ipv6 nd ra-lifetime` in FRR zebra, for example from a notify script (RA-01).
- Observation:
  - With the default RA interval, `ipv6 nd ra-lifetime 180` failed in `vtysh` with the YANG error
    `Must condition ". = 0 or . * 1000 >= ../max-rtr-adv-interval" not satisfied`. The lifetime did not change, and
    `vtysh` exited 1.
  - After `ipv6 nd ra-interval 10` on the same interface, the same command worked.
  - In `frr.conf`, the order of the two lines in the interface block did not matter at the start of FRR.
- Rule: set `ipv6 nd ra-interval` in `frr.conf` on each interface where a script sets the lifetime. The lifetime is 0
  or not shorter than the interval. Check the exit status of `vtysh` in the script (FRR-05).
- Check: `vtysh -c 'show interface IF'` shows "ND router advertisements live for N seconds".
- Evidence: `lab`, FRR 10.3-3+deb13u1 and FRR 10.7.1-0~deb13u1 (deb.frrouting.org), both with libyang3 3.12.2-1 on
  Debian 13, 2026-12-18. The order of the lines in `frr.conf` was tested with 10.3 only.
