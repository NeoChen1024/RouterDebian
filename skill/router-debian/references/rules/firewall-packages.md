# Rule cards: firewall, and packages that change it

## PKG-01: the miniupnpd-nftables package can stop all forwarding

- Applies to: the Debian package `miniupnpd-nftables` with its default settings.
- Observation: at start, the package script created `table inet filter` with a forward chain with `policy drop`. The
  router forwarded nothing for about 4 minutes, until the table was deleted.
- Rule: give miniupnpd its own table and chains in `miniupnpd.conf` (`upnp_table_name`, `upnp_nat_table_name`,
  `upnp_forward_chain`, `upnp_nat_chain`, `upnp_nat_postrouting_chain`). Create and delete that table with your own
  script through `MiniUPnPd_PRESTART_COMMAND` and `MiniUPnPd_POSTSTOP_COMMAND` in `/etc/default/miniupnpd`. The
  forward base chain of that table has `policy accept` and only jumps to the miniupnpd chain.
- Check: `nft list tables` and `nft list chain inet <table> forward` after `systemctl restart miniupnpd`.
- Evidence: `prod`, miniupnpd-nftables 2.3.9 on Debian 13, 2026-12-16.

## PKG-02: miniupnpd and VRRP interfaces

- Applies to: miniupnpd on a router where the clients use VRRP VIPs as gateway.
- Observation:
  - miniupnpd exits if a `listening_ip` interface does not exist. It runs with a warning if the interface has no
    address. A missing `ext_ifname` interface is not fatal.
  - miniupnpd checks the interface index of the packets that it receives. NAT-PMP clients send to the gateway VIP,
    so their packets arrive on the `vrrpN` macvlan interface.
  - With `PartOf=keepalived.service`, a keepalived stop also stopped miniupnpd. A keepalived start did not start it
    again, and `systemctl try-restart` does not start a stopped unit.
- Rule: add the `vrrpN` interfaces of the client VLANs as `listening_ip`. Order miniupnpd after keepalived and wait for
  those interfaces in `ExecStartPre`. In the keepalived notify script, run `systemctl --no-block restart miniupnpd` on
  MASTER.
- Check: `natpmpc -g <VIP>` and `upnpc -l` from a client on each VLAN, also after a failover test.
- Evidence: `lab` (namespace tests) and `prod`, miniupnpd-nftables 2.3.9 and keepalived 2.3.3, 2026-12-16.

## FW-01: a unicast SSDP reply needs its own accept rule on the client

- Applies to: clients with a host firewall that accepts only `ct state established,related` from the router.
- Observation: an SSDP search goes to `239.255.255.250:1900`. The router answers by unicast from its own address. The
  reply does not match the conntrack entry of the multicast search, so the host firewall dropped it.
- Rule: on hosts that use UPnP discovery, accept `udp sport 1900` from the router addresses. After the cutover, the
  router address can differ from the old one.
- Check: `upnpc -l` on the client; the host firewall log.
- Evidence: `prod`, Linux hosts with nftables, 2026-12-16.

## FW-02: connection tracking settings

- Applies to: RouterOS `/ip firewall connection tracking`.
- Observation: the RouterOS timeouts map to `net.netfilter.nf_conntrack_*_timeout*` sysctls. `loose-tcp-tracking=yes`
  maps to `net.netfilter.nf_conntrack_tcp_loose = 1`. `icmp-errors-use-inbound-interface-address` maps to
  `net.ipv4.icmp_errors_use_inbound_ifaddr`.
- Rule: copy the values that the operator changed from the RouterOS defaults. Do not copy defaults without a reason.
- Check: `sysctl -a | grep nf_conntrack`.
- Evidence: mapping used in production since 2026-12-16. The equivalence of each value is `recalled`, not tested.

## FW-03: dropping IPv6 Destination Options breaks ip6tnl

- Applies to: raw rules that drop IPv6 extension headers.
- Observation: an `ip6tnl` tunnel adds a Destination Options header for its encapsulation limit.
- Rule: if the router drops Destination Options, exempt the tunnel endpoints, or create the tunnels with
  `encaplimit none`.
- Check: a ping through the tunnel after the raw rules load.
- Evidence: `recalled` (RFC 2473 encapsulation limit option); the raw rules are in production on RouterOS since
  2026-11-20 and on Debian since 2026-12-16.

## FW-04: RouterOS neighbour discovery traffic in the logs

- Applies to: a Debian router in a network with other MikroTik devices.
- Observation: the only logged drops of the shadow firewall were MNDP broadcasts (UDP 5678) from MikroTik devices.
- Rule: drop UDP 5678 without a log rule, or the log fills with them.
- Check: the firewall drop log after one hour.
- Evidence: `lab` (shadow run), 2026-12-15.

## FW-05: `meta ipsec` does not load in a postrouting chain; outgoing traffic needs `rt ipsec`

- Applies to: RouterOS `ipsec-policy=in,...` and `ipsec-policy=out,...` in filter, NAT and mangle rules.
- Observation:
  - `meta ipsec exists` and `meta ipsec missing` loaded in filter chains of the input and forward hooks.
  - In a postrouting chain, of type `nat` or `filter`, `nft -f` failed: "Could not process rule: Operation not
    supported".
  - `rt ipsec exists`, `rt ipsec missing` and `ipsec out reqid 1` loaded in a `nat` postrouting chain. `rt ipsec
    missing` also loaded in filter chains of the output and postrouting hooks.
  - nft(8): `meta ipsec` is "true if packet was ipsec encrypted"; `rt ipsec` is "route via ipsec tunnel or transport".
- Rule: translate `ipsec-policy=in,...` with `meta ipsec` in a prerouting, input or forward chain. Translate
  `ipsec-policy=out,...` with `rt ipsec`, for example `out,none` with `rt ipsec missing`. If the router has no
  active IPsec policy, the matcher has no effect; write this in the report.
- Check: `nft -c -f <file>`. With IPsec on the router, send traffic through a policy and outside it.
- Evidence: `lab`, nftables 1.1.3-1, kernel 6.12.121+deb13-cloud-amd64, network namespace, 2026-12-17. `read`, nft(8)
  of nftables 1.1.3-1. The match of `rt ipsec missing` with IPsec traffic was not tested.

## FW-06: a chain without a `type ... hook` line loads, but no packet reaches it

- Applies to: the nftables chains that replace the RouterOS built-in chains (`input`, `forward`, `output`, and the
  NAT, mangle and raw chains).
- Observation:
  - A translation had chains `input` and `forward` with all the rules, but without a `type filter hook ...` line.
    `nft -f` loaded the file without an error. The chains had no hook, and nothing jumped to them.
  - The router ran with that ruleset: no packet reached the filter rules. The lab cases got no trace for any packet.
  - With the four `type filter hook ... priority filter; policy accept;` lines added, the same rules gave the same
    results as another translation.
- Rule: give each chain that replaces a RouterOS built-in chain a `type ... hook ... priority ...` line, or a `jump`
  from such a chain. A clean load does not show that the rules are in the packet path.
- Check: `nft list chains` shows a `hook` for each translated built-in chain. Send one packet that a drop rule must
  drop, and see the counter of that rule (`counter`) or a trace (`nft monitor trace`).
- Evidence: `lab`, nftables 1.1.3-1, rd-deb with a trial translation and the lab cases, 2026-12-17.
