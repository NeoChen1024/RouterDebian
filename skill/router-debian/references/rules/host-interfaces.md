# Rule cards: host and interfaces

## HOST-01: systemd sets rp_filter = 2 on every interface

- Applies to: Debian with systemd, any interface that the router creates (VLAN, PPPoE, VRRP `use_vmac`, tunnels).
- Observation: `/usr/lib/sysctl.d/50-default.conf` (package `linux-sysctl-defaults`) sets `net.ipv4.conf.*.rp_filter = 2`.
  The udev rule in `99-systemd.rules` applies it also to interfaces that appear later. A file that sets only `all` and
  `default` to 0 does not change these per-interface values, so the interfaces kept 2. (The kernel uses the higher of
  `all` and the interface value: `recalled`.)
- Rule: if the router needs `rp_filter = 0`, add a file in `/etc/sysctl.d` that sorts after `50-default.conf` and sets
  `all`, `default` and the glob `net.ipv4.conf.*.rp_filter = 0`. Asymmetric routing (VRRP backup paths, policy routing) needs this. See VRRP-02.
- Check: `sysctl -a 2>/dev/null | grep '\.rp_filter'` after a boot and after keepalived starts.
- Evidence: `lab`, Debian 13, 2026-12-15 (values read on the host after interface creation).

## HOST-02: kernel RAs and SLAAC on a router interface

- Applies to: every interface of a Debian router that is not a DHCPv6 or RA client on purpose.
- Observation: the kernel accepts RAs when `forwarding = 0`, which is the state before the router firewall loads. An
  interface that was a host interface before the migration had SLAAC addresses from the old router. Their connected
  GUA route (metric 256) won against the route of the delegated prefix (metric 1005) and took the LAN traffic away.
- Rule: set `accept_ra = 0` and `autoconf = 0` for `default` and for each interface that exists at boot. Remove old
  SLAAC addresses and routes at the cutover. Let the router send RAs; do not let it take them.
- Check: `ip -6 addr show scope global` and `ip -6 route show proto kernel` on every interface; compare with the plan.
- Evidence: `prod`, Debian 13, 2026-12-16 (seen after the cutover).

## HOST-03: forwarding stays 0 until the firewall is loaded

- Applies to: `net.ipv4.ip_forward`, `net.ipv6.conf.all.forwarding`.
- Observation: a sysctl file that sets forwarding to 1 forwards before nftables loads. A file that sets it to 0 stops
  the router at each `sysctl --system`, which deploy tools run after a sysctl change.
- Rule: no sysctl file sets forwarding. The unit that loads the router firewall sets forwarding to 1 after a successful
  load. The kernel boots with forwarding 0, so the router fails closed.
- Check: `systemctl cat` of the firewall unit; `sysctl net.ipv4.ip_forward` before and after the unit starts.
- Evidence: design used in production since 2026-12-16, Debian 13; reboot test passed 2026-12-16 (`prod`).

## HOST-04: the kernel of the Debian cloud image has no PPP

- Applies to: a Debian router with PPPoE sessions.
- Observation: the cloud kernel 6.12.121+deb13-cloud-amd64 has `# CONFIG_PPP is not set`. pppd stopped with
  "Couldn't open the /dev/ppp device". The generic kernel 6.12.122+deb13-amd64 connected.
- Rule: install `linux-image-amd64` on a router that uses PPP. Do not use the cloud image kernel.
- Check: `grep CONFIG_PPP= /boot/config-$(uname -r)`.
- Evidence: `lab`, Debian 13, ppp 2.5.2, 2026-12-17.

## IF-01: ifupdown follows the file order; a VLAN MTU needs its parent first

- Applies to: ifupdown 0.8.44, `/etc/network/interfaces` with `source /etc/network/interfaces.d/*`.
- Observation: ifupdown brings up the stanzas in file order. The kernel refuses a VLAN MTU above the parent MTU. With
  the `source` line at the top, a VLAN with MTU 9000 came up before its parent had MTU 9000 and kept a lower MTU.
- Rule: put the physical interfaces first and the `source` line last. Check `ifquery --list` for the order.
- Check: `ifquery --list`; `ip -d link show` for each VLAN after a boot.
- Evidence: `prod`, Debian 13 with ifupdown 0.8.44+deb13u1, 2026-12-16.

## IF-02: a GRE tunnel with `local any` gets many link-local addresses

- Applies to: Linux `ip gre` tunnels, RouterOS `/interface gre` without a local address.
- Observation: a GRE tunnel without a fixed local address got one `fe80::` address for each IPv4 address of the host
  (23 on the observed router).
- Rule: add `pre-up ip link set dev $IFACE addrgenmode none` to every GRE stanza. Add a link-local address by hand if a
  protocol on the tunnel needs one.
- Check: `ip -6 addr show dev <gre>`.
- Evidence: `prod`, Debian 13, kernel 6.12, 2026-12-16.

## IF-03: GRE MTU at boot when the tunnel comes up before PPPoE

- Applies to: GRE tunnels whose local address is on a PPPoE interface.
- Observation: at boot the tunnel came up before the PPPoE interface and got MTU 1476 (1500 − 24). The path through
  PPPoE (MTU 1492) allows 1468. A ping with a 1476-byte inner packet failed.
- Rule: set the tunnel MTU explicitly (`pre-up ip link set dev $IFACE mtu <value>`). Compute it from the WAN MTU.
- Check: `ip link show dev <gre>` after a boot; `ping -M do -s <mtu − 28>` to the far end.
- Evidence: `prod`, Debian 13, 2026-12-16 (reboot test).

## IF-04: ARP for loopback addresses and VIPs

- Applies to: a router with service addresses on `lo` and VRRP VIPs.
- Observation: RouterOS answers ARP only for addresses of the interface that receives the request. Linux answers for
  any local address on any interface by default.
- Rule: set `net.ipv4.conf.all.arp_ignore = 1` and `net.ipv4.conf.all.arp_announce = 2`.
- Check: `sysctl net.ipv4.conf.all.arp_ignore net.ipv4.conf.all.arp_announce`.
- Evidence: `recalled` for both the RouterOS and the Linux behaviour. The settings are in production since 2026-12-16
  without a found problem.

## IF-05: `vlan-raw-device` needs the vlan package

- Applies to: ifupdown 0.8.44, a VLAN stanza with a free name, for example `iface vlan10` with `vlan-raw-device eth0`.
- Observation: without the `vlan` package, `ifup vlan10` failed with "Cannot find device". With `vlan` 2.0.5+nmu3, the
  same stanza made an 802.1Q VLAN with the correct ID. A name of the form `<parent>.<id>` without the package was not
  tested.
- Rule: if the interfaces file uses `vlan-raw-device`, put `vlan` in the package list of the migration.
- Check: `ifquery --list`, then `ip -d link show <vlan>` after `ifup`.
- Evidence: `lab`, Debian 13 with ifupdown 0.8.44+deb13u1, 2026-12-17.
