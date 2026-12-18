# Rule cards: PPPoE and DHCPv6 prefix delegation

The `prod` observations in this file come from one ISP (HiNet, Taiwan, FTTH with PPPoE). Another ISP can behave
differently. The `lab` observations of 2026-12-17 come from `rd-peer` ([lab/README.md](../../../../lab/README.md)), a
PPPoE and DHCPv6 server that does not copy the behaviour of an ISP.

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
  at the cutover, parallel design (same prefixes, 2026-12-16).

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

## PD-05: the `ia_pd` form of dhcpcd for one /64 on one LAN interface

- Applies to: dhcpcd 10.1.0, RouterOS `/ipv6 dhcp-client` with `pool-name` and `/ipv6 address ... from-pool`.
- Observation:
  - dhcpcd.conf(5) gives the form `ia_pd [iaid [/prefix/prefix_len]] [interface [/sla_id [/prefix_len [/suffix]]]]`.
    A prefix hint is `<iaid>/<prefix>/<length>`. The page says that `ia_pd` must be in an `interface` block.
  - With a delegated /64, `ia_pd 1/64 eth0/64` gave `<prefix>:4000::1/72` on eth0: 64 was the SLA ID.
  - `ia_pd 1 eth0/0/64` gave `<prefix>::1/64` on eth0, the same address as RouterOS `address=::1 from-pool=...`.
  - Both lines worked outside an `interface` block, with `allowinterfaces` for the PPP interface.
  - An `interface` block of dhcpcd.conf has no braces. It is the lines after `interface <name>`, up to the next
    `interface` line. With `interface pppoe0 {` on one line, dhcpcd gave no error and sent no DHCPv6 request. With
    `{` and `}` on their own lines, it logged "unknown option: {" and worked. Without braces,
    `ia_pd 1/<prefix>/64 eth0/0/64` gave `<prefix>::1/64` on eth0.
- Rule: write `ia_pd <iaid>/<hint>/64 <interface>/0/64` for one /64 on one interface, in an `interface` block without
  braces. A /72 on a LAN stops SLAAC.
- Check: `ip -6 addr show dev <lan> scope global` after the lease. `dhcpcd -6 -d -f <file> <wan>` must log
  "delegated prefix".
- Evidence: `read`, dhcpcd.conf(5) of dhcpcd 10.1.0. `lab`, dhcpcd 10.1.0 on Debian 13, 2026-12-17 (the two lines
  without a hint, the form with a hint, and the `interface` block with and without braces).

## PD-06: dhcpcd has no `hook` option; `script` sets the hook

- Applies to: a dhcpcd configuration that calls a hook script for prefix delegation.
- Observation: with `hook /path`, dhcpcd 10.1.0 logged "unknown option: hook" and did not run the script. With
  `script /path`, the script ran on the lease. dhcpcd.conf(5): `script` is used instead of the default
  `/usr/lib/dhcpcd/dhcpcd-run-hooks`, so the default hooks do not run.
- Rule: use `script /path` in the configuration file of a dhcpcd instance that needs no default hooks. Look for
  "unknown option" in the journal.
- Check: `journalctl -u <dhcpcd unit> | grep -i unknown`; the state that the hook writes.
- Evidence: `lab`, dhcpcd 10.1.0 on Debian 13, 2026-12-17. `read`, dhcpcd.conf(5) of dhcpcd 10.1.0.

## PD-07: the IPv6 default route of RouterOS does not come from RAs; that of dhcpcd does

- Applies to: RouterOS `/ipv6 dhcp-client add-default-route=yes` and `/interface pppoe-client add-default-route=yes`,
  dhcpcd on the PPP interface.
- Observation:
  - HiNet sent RAs on both production sessions: unicast to the link-local address of the client, about each 903 s.
    The RAs had flag O and not M, router lifetime 4500 s, MTU 1492, RDNSS, and a /64 with flag A. That /64 was not
    the delegated prefix.
  - RouterOS 7.25.3 had two IPv6 default routes over the session in `main`: one from the PPPoE client (route flag
    `v`) and one from the DHCPv6 client (flag `d`, gateway the link-local address of the server). With
    `default-route-tables=wan6-1`, the DHCPv6 route was only in `wan6-1`. With `forward: yes` and
    `accept-router-advertisements: yes-if-forwarding-disabled`, RAs made no difference.
  - dhcpcd 10.1.0 had an IPv6 default route only from RAs (`proto ra`), also with `accept_ra = 0`. Without RAs it had
    none. With RAs like those of HiNet, it put the default route of each session in `main`, also of the session that
    RouterOS routes in `wan6-1`. It also made a SLAAC address on each PPP interface; RouterOS made none.
  - `ip -6 route add default dev ppp0` without a gateway worked over the PPP session.
- Rule: add the IPv6 default route of each session yourself, in the table that RouterOS uses. Set `noipv6rs` in
  dhcpcd, so that it does not add RA routes or SLAAC addresses on the WAN.
- Check: `ip -6 route show default`, `ip -6 route show table <table>` and `ip -6 addr show dev <ppp> scope global`.
- Evidence: `prod`, HiNet RAs seen with tcpdump for 1810 s on a Debian router, 2026-12-17. `lab`, rd-peer with pppoe
  4.0-1, isc-dhcp-server 4.4.3-P1-8 and radvd 2.20, RAs with and without the contents of the HiNet RAs, RouterOS
  7.25.3, dhcpcd 10.1.0, 2026-12-17. `noipv6rs` in this use: `prod` on the same router (default route from a hook,
  no RA route).

## PD-08: a dhcpcd `script` gets its data in environment variables

- Applies to: a script for dhcpcd (`script` in dhcpcd.conf), for example the translation of the `script` of a
  RouterOS DHCPv6 client.
- Observation:
  - dhcpcd removes all environment variables except `PATH`. It then sets `interface`, `reason`, `protocol` and the
    lease variables (`new_*`, `old_*`), for example `new_delegated_dhcp6_prefix`. It gives no arguments.
  - The reason `DELEGATED6` reports a delegated prefix that dhcpcd put on an interface. `dhcpcd -V` lists the
    variables.
  - `script` replaces the default `/usr/lib/dhcpcd/dhcpcd-run-hooks`, so the hooks of the package do not run.
- Rule: read `$reason`, `$interface` and the `new_*` variables in the script, not positional arguments. Do not use
  variables of the systemd unit in the script.
- Check: log `$reason` and `$interface` with `logger` in the script, then renew the lease.
- Evidence: `read`, dhcpcd-run-hooks(8) and dhcpcd.conf(5) of dhcpcd-base 1:10.1.0-11+deb13u5, 2026-12-17.

## PPP-01: the PPPoE plugin of pppd 2.5 is `pppoe.so`

- Applies to: `/etc/ppp/peers/*` for PPPoE sessions.
- Observation: pppd 2.5.2 on Debian 13 connected with `plugin pppoe.so`, `nic-<interface>` and `ifname <name>`. The
  plugin name in older guides (`rp-pppoe.so`) was not tested.
- Rule: use `plugin pppoe.so` and give each session a fixed name with `ifname`. Firewall rules and hooks use that name.
- Check: `journalctl -t pppd`.
- Evidence: `lab` and `prod`, ppp 2.5.2 on Debian 13, 2026-12-15 and 2026-12-16.

## PPP-02: pppd does not dial again, and nothing starts it at boot by itself

- Applies to: RouterOS `/interface pppoe-client`, pppd 2.5.2 with `/etc/ppp/peers/<name>`.
- Observation:
  - When the peer ended the session, RouterOS 7.25.3 dialled again after 6 s. pppd without `persist` stopped. pppd
    with `persist`, `maxfail 0` and `holdoff 5` connected again after about 1 s.
  - `ifup ppp0` without an `iface ppp0` stanza failed with "unknown interface ppp0".
  - The ppp package has the unit `ppp@.service`: `pppd call %I nodetach nolog up_sdnotify` with
    `Restart=on-failure`.
  - `%I` is the unescaped instance name, and systemd unescapes `-` to `/`. `ppp@hinet-pppoe0.service` ran
    `pppd call hinet/pppoe0` and failed with "Can't open options file /etc/ppp/peers/hinet/pppoe0".
  - `ppp@hinet\x2dpppoe0.service` (from `systemd-escape`) dialled, and dialled again after a reboot. A unit with
    `BindsTo=ppp@hinet\x2dpppoe0.service` started after the session.
- Rule: put `persist` and `maxfail 0` in each peers file. Start each session with an `iface <name> inet ppp` stanza and
  `provider <name>`, or with `ppp@<instance>.service`. Make the instance with `systemd-escape <name>` if the peer name
  has a `-`. Use the same escaped name in each unit that refers to the session.
- Check: stop the session on the peer side and look for a new `Connect:` line; reboot and look for the session.
  `systemctl status` of the unit shows the peers file in the `Description` line.
- Evidence: `lab`, pppd 2.5.2 on Debian 13 and RouterOS 7.25.3, 2026-12-17 (`persist` and the restart). `read`,
  `ppp@.service` of ppp 2.5.2-1+1 (the unit). `lab`, ppp 2.5.2-1+1 and systemd 257.13-1~deb13u1 on Debian 13,
  2026-12-17 (the unit, the escaped name and the boot). `lab`, ifupdown 0.8.44 on Debian 13, 2026-12-17 (an
  `iface pppoe0 inet ppp` stanza with `provider pppoe0` and `auto`: it dialled with `ifup -a` and after a reboot).

## PPP-03: the PPPoE secret must work for PAP

- Applies to: RouterOS `/interface pppoe-client` with no `allow=` in the export, pppd 2.5.2.
- Observation:
  - The HiNet PPPoE server authenticated a Debian 13 pppd session with PAP ("Login ok").
  - The lab server required PAP. pppd with the secret only in `/etc/ppp/chap-secrets` did not authenticate. The server
    ended each attempt with "peer refused to authenticate", and pppd tried again in a loop.
  - The same line in `/etc/ppp/pap-secrets` gave "PAP authentication succeeded". RouterOS 7.25.3 with the export
    settings connected to the same server.
  - Debian 13 `/etc/ppp/options` has `auth`. The `noauth` of the peers file lets the client skip the authentication
    of the server.
- Rule: put the secret into `/etc/ppp/pap-secrets` and `/etc/ppp/chap-secrets`, or use `password` in the peers file
  (mode 600). Do not rely on CHAP alone.
- Check: `journalctl -t pppd` shows "PAP authentication succeeded" or "CHAP authentication succeeded".
- Evidence: `prod`, ppp 2.5.2 on Debian 13 against the HiNet server, 2026-12-15 (PAP). `lab`, ppp 2.5.2 on Debian 13
  and RouterOS 7.25.3 against a pppd PPPoE server with `require-pap`, 2026-12-17.

## PPP-04: pppd reads a secret from a file with `@FILE`

- Applies to: `/etc/ppp/pap-secrets` and `/etc/ppp/chap-secrets` for a PPPoE account.
- Observation: with the line `"USER" * @/path/to/file`, pppd read the password from the file, and PAP
  authentication against the lab ISP server succeeded. With a file that does not exist, pppd logged "can't open
  indirect secret file" and exited 16. pppd(8) documents a secret that starts with `@` as a file name.
- Rule: write `@FILE` into both secrets files (PPP-03) instead of the password.
- Check: dial once; `journalctl -u <ppp unit>` shows "PAP authentication succeeded" or "Login ok".
- Evidence: `lab`, ppp 2.5.2-1+1 on Debian 13, 2026-12-18. `read`, pppd(8) of the same version.

