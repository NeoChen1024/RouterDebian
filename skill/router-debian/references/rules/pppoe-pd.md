# Rule cards: PPPoE and DHCPv6 prefix delegation

The observations in this file come from one ISP (HiNet, Taiwan, FTTH with PPPoE). Another ISP can behave differently.

## PD-01: the ISP keys the delegated prefix on the DUID; keep the RouterOS DUID

- Applies to: RouterOS `/ipv6 dhcp-client` with `request=prefix`, dhcpcd on Debian.
- Observation:
  - The ISP ignored a second PD request with a DUID that was already bound, also with another IAID. With a different
    DUID it answered at once.
  - Each new PPPoE session got a new /64, unless the Solicit had the previous prefix as a hint. With the hint, the
    ISP returned the same prefix.
  - RouterOS has a hidden `custom-duid` option on the DHCPv6 client. Without it, all clients use one system DUID.
- Rule: copy the DUID of each RouterOS client to dhcpcd. Send the production prefixes as hints. Then the prefixes stay
  the same across the cutover.
- Check: compare the delegated prefixes before and after the cutover.
- Evidence: `prod` on RouterOS 7.24 (2026-10-17); `lab` with dhcpcd 10.1.0 on a second session (2026-12-15); `prod`
  at the cutover (same prefixes, 2026-12-16).

## PD-02: a hard kill of the PPPoE session blocks DHCPv6 for about 135 s

- Applies to: the cutover step that moves the WAN sessions from RouterOS to Debian.
- Observation: after a session ended without PADT, the ISP did not answer DHCPv6 for the same DUID for 134 s to
  138 s. IPv4 on a new session worked at once.
- Rule: stop the RouterOS PPPoE clients cleanly (disable them, so they send PADT) before Debian starts its sessions.
- Check: the time from the Debian Solicit to the Reply.
- Evidence: `lab` on the production line, pppd 2.5.2 and dhcpcd 10.1.0, 2026-12-15.

## PD-03: the dhcpcd hook variables for prefix delegation

- Applies to: a dhcpcd hook that places delegated prefixes (addresses, RA prefixes, firewall sets).
- Observation (dhcpcd 10.1.0):

  | `reason` | Prefix variables |
  |---|---|
  | `BOUND6`, `REBIND6` (on the WAN interface) | `new_dhcp6_ia_pd1_prefix1`, `_length`, `_pltime`, `_vltime` |
  | `DELEGATED6` (on the target interface) | `new_delegated_dhcp6_prefix`: the address on the target, not the prefix |
  | `STOP6`, `STOPPED` | only `old_dhcp6_ia_pd1_prefix1` |

  dhcpcd waited about 2.2 s between "soliciting a DHCPv6 lease" and the first Solicit.
- Rule: read the prefix from `new_dhcp6_ia_pd1_prefix1` on `BOUND6` and `REBIND6`. Record the hook environment in a
  lab before you write the hook.
- Check: run the hook with a recorded environment and a dry-run switch.
- Evidence: `lab`, dhcpcd 10.1.0 on Debian 13, 2026-12-15.

## PD-04: nftables sets that hold the delegated prefix are empty after a reload

- Applies to: firewall sets filled at run time (delegated prefixes, exposed hosts).
- Observation: after an nftables reload the set of delegated prefixes was empty. The anti-spoof rule then dropped all
  inbound IPv6 to the prefix.
- Rule: refill the run-time sets after each firewall load, from the current lease. A timer that reconciles the sets is
  a second safety.
- Check: `nft list set inet <table> <set>` after `systemctl reload` of the firewall unit.
- Evidence: `lab` (shadow run), nftables 1.1.3, 2026-12-15.

## PPP-01: the PPPoE plugin of pppd 2.5 is `pppoe.so`

- Applies to: `/etc/ppp/peers/*` for PPPoE sessions.
- Observation: pppd 2.5.2 on Debian 13 connected with `plugin pppoe.so`, `nic-<interface>` and `ifname <name>`. The
  plugin name in older guides (`rp-pppoe.so`) was not tested.
- Rule: use `plugin pppoe.so` and give each session a fixed name with `ifname`. Firewall rules and hooks use that name.
- Check: `journalctl -u pppd@<name>`.
- Evidence: `lab` and `prod`, ppp 2.5.2 on Debian 13, 2026-12-15 and 2026-12-16.
