# Checks

Run these checks at the points that [process.md](process.md) names. Record the output in the change record of the
operator, not in this repository.

## Package audit

Do this before a package runs on the router, and again after each upgrade of the package.

- List what the package installs: `dpkg -L <package>`. Look for files in `/usr/lib/sysctl.d`, `/usr/lib/udev/rules.d`,
  `/usr/lib/systemd/system`, `/etc/default` and helper scripts in `/usr/share/<package>`.
- Read the start scripts of the unit (`systemctl cat <unit>`). Look for `nft`, `iptables`, `sysctl` and `ip` commands.
- In a namespace or on a lab host, compare `nft list ruleset` and `sysctl -a` before and after the first start.
- Known cases: PKG-01 (miniupnpd), HOST-01 (`linux-sysctl-defaults`), VRRP-03 (keepalived).

## Host residue audit

Do this on a Debian host that becomes a router.

- Global IPv6 addresses and their routes on each interface (HOST-02).
- Services that bind every new address, for example overlay network agents.
- Firewall tables from the host era. Disable them or merge them into the router firewall.
- Static routes, DNS settings and DHCP clients from the host era.
- Other hosts that allow this host by its address: firewalls, SNMP, SSH.
- Network managers that run next to the router tools, for example systemd-networkd of a cloud image (HOST-06).

## Before the cutover

- All syntax checks of the deploy manifest pass.
- Each router unit that is ordered before `network-pre.target` has `DefaultDependencies=no` (HOST-09). Only a
  reboot and `boot-check` show an ordering cycle of the boot: `systemd-analyze verify` does not show it.
- The gate keeps keepalived in FAULT when the gate file is missing (VRRP-06).
- The RouterOS backup accepts VRRP from the Debian real addresses on every VLAN (VRRP-05).
- The RouterOS PPPoE clients can be disabled cleanly, and the DUIDs and prefix hints are in dhcpcd (PD-01, PD-02).
- A path from the agent to the devices does not depend on the router under change.

## After a cutover or a boot

Take the same snapshot before and after, and compare them.

| Item | Command |
|---|---|
| Boot state and ordering cycles | `boot-check` (HOST-09, FRR-04) |
| Interfaces, MTU, link-local addresses | `ip -d link`, `ip addr` (IF-01, IF-02, IF-03) |
| Routes and policy rules | `ip route`, `ip -6 route`, `ip rule`, `ip -6 rule` (HOST-06) |
| Failed route installs | `vtysh -c 'show ip route' -c 'show ipv6 route'`, look for `>r` (FRR-02) |
| nftables tables and run-time sets | `nft list tables`, `nft list set ...` (PD-04) |
| Firewall in the packet path | `nft list chains`: each translated built-in chain has a `hook`; a test packet hits a drop rule (FW-06) |
| Forwarding and per-interface sysctls | `sysctl -a`, filtered for `forwarding`, `accept_ra`, `autoconf`, `rp_filter` |
| Unit states | `systemctl --failed`, and each router unit |
| Owner and mode of deployed files | `deploy-manifest --check`; `find /etc /usr /var/lib -xdev -user <deploying user>` (HOST-07) |
| VRRP state on both sides | `journalctl -u keepalived`, RouterOS `/interface vrrp print` |
| Routing protocol neighbours | `vtysh -c 'show ip ospf neighbor' -c 'show ipv6 ospf6 neighbor' -c 'show bgp summary'` |
| WAN and prefixes | `ip addr show` on the PPPoE interfaces, the dhcpcd lease |
| UPnP | `natpmpc -g <VIP>` and `upnpc -l` from a client (PKG-02) |

## After a failover test

- Stop keepalived on Debian for 90 s, then start it. Run pings from two clients on different VLANs, IPv4 and IPv6,
  with timestamps (`ping -D -O`).
- Capture RAs on one client during the test (RA-01, RA-02).
- Count the gaps above 1.2 s for each client and protocol.
- Check that the services that follow the VRRP state came back (PKG-02).
- Check that the RouterOS emergency functions are off again.
