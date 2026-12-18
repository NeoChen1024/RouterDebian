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
- Evidence: `prod`, Debian 13, 2026-12-16 (seen after the cutover, parallel design).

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

## HOST-05: a oneshot unit has no start timeout, and `systemctl start` waits for it

- Applies to: units of `Type=oneshot` that wait for a condition, for example the translation of a RouterOS script
  that waits for an interface.
- Observation:
  - A unit of `Type=oneshot` had `TimeoutStartUSec=infinity`.
  - `systemctl start` waited until the unit ended. `systemctl start --no-block` returned at once.
  - A deploy manifest started such a unit, which waited for a PPP session, with `systemctl enable --now`. The step
    that starts PPP came later, so the deployment stopped at that command.
- Rule: give a oneshot unit that waits a `TimeoutStartSec`, or let it wait in a long-running service. In a manifest,
  start the condition first, or start the waiting unit with `--no-block`.
- Check: `systemctl show -p TimeoutStartUSec <unit>`; after a boot, `systemctl list-jobs` shows no job.
- Evidence: `lab`, systemd 257.13-1~deb13u1, 2026-12-17.

## HOST-06: systemd-networkd removes policy rules and routes that it does not manage

- Applies to: a Debian router where systemd-networkd runs next to ifupdown, pppd, dhcpcd or FRR. In the lab, the
  Debian 13 cloud image ran systemd-networkd for the interface of its cloud-init network configuration (netplan).
- Observation:
  - When systemd-networkd started, it removed the IPv4 and IPv6 policy rules that no `.network` file configures. It
    also removed routes without a device (blackhole routes) of each protocol, in the main table and in other tables.
  - Routes through an interface that systemd-networkd does not manage stayed.
  - With `ManageForeignRoutingPolicyRules=no` and `ManageForeignRoutes=no` in a `networkd.conf.d` file, the rules and
    the routes stayed.
  - The postinst of the systemd package runs `systemctl try-restart systemd-networkd.service` when the package is
    configured, and when the libc package is upgraded.
  - At boot, a unit that adds policy rules before systemd-networkd starts loses them (deduced from the restart test;
    two trial agents reported it).
- Rule: if systemd-networkd runs, select one option with the operator:
  - Set `ManageForeignRoutingPolicyRules=no` and `ManageForeignRoutes=no` in `/etc/systemd/networkd.conf.d/`.
  - Configure all interfaces with one tool, and disable systemd-networkd. Then move the interface that it managed.
  - Put the rules and the routes into `.network` files.
- Check: `ip rule`, `ip -6 rule` and `ip route show table all type blackhole`, before and after
  `systemctl restart systemd-networkd` (on a lab host).
- Evidence: `lab`, systemd 257.13-1~deb13u1 on Debian 13, 2026-12-18 (rules, routes, the drop-in).
  `read`, networkd.conf(5) and the postinst of the same version. The loss at boot was not tested.

## HOST-07: `tar -x` as root keeps the owner of the archive

- Applies to: a deployment that copies files to the router as an archive.
- Observation:
  - As root, GNU tar gave the extracted directories and files the user and group of the archive. This included
    directories that existed before, for example `/usr`. tar also gave such a directory the mode of the archive.
  - With `--no-same-owner`, the files belonged to root, but an existing directory still got the mode of the archive.
  - With `--no-overwrite-dir`, an existing directory kept its owner and its mode.
  - A trial agent reported that keepalived then refused its notify script, because the path was writable by a normal
    user (VRRP-07).
- Rule: deploy with `deploy-manifest` (SKILL.md, Scripts), or each file with `install -o root -g root -m MODE`. If you
  extract an archive as root, use `--no-same-owner --no-overwrite-dir`. `install -d` also changes the owner and the
  mode of an existing directory: make only missing directories.
- Check: `find /etc /usr /var/lib -xdev -user <deploying user>` lists no file. `stat -c '%A %U' /etc /usr` shows the
  values from before the deployment.
- Evidence: `lab`, GNU tar 1.35 (tar 1.35+dfsg-3.1) on Debian 13, 2026-12-18.

## HOST-08: the rollback timer of `systemd-run` starts late, and a failed run blocks its name

- Applies to: the rollback timer of safety rule 8.
- Observation:
  - A timer from `systemd-run --on-active=8` started its service after 12 s. With
    `--timer-property=AccuracySec=1s`, it started after 8 s. systemd.timer(5) gives 1 min as the default accuracy.
  - After the service of the timer failed, `systemd-run --unit=rollback` refused a new timer with "Unit
    rollback.service was already loaded or has a fragment file". After `systemctl reset-failed rollback.service`,
    a new timer started.
  - The transient units are in `/run/systemd/transient` (tmpfs). A reboot removes them.
  - In three lab trials, `sudo nft list ruleset > /root/before.nft` failed with "Permission denied", because the
    shell of the user opens the file. The trial agents armed the timer without a snapshot.
- Rule: use `rollback-apply` (safety rule 8). It takes the snapshot as root, arms nothing if the snapshot fails, sets
  `AccuracySec=1s`, and frees the unit name with `reset-failed`.
- Check: `systemctl show -p AccuracyUSec rollback.timer` shows `1s`; `systemctl list-timers rollback.timer` shows the
  time.
- Evidence: `lab`, systemd 257.13-1~deb13u1 on Debian 13, 2026-12-18. `read`, systemd.timer(5) of the same version.

## HOST-09: a unit before `network-pre.target` needs `DefaultDependencies=no`

- Applies to: a unit that loads the firewall or other settings before the network, for example a firewall service.
- Observation:
  - systemd.service(5): without `DefaultDependencies=no`, a service is ordered after `sysinit.target` and
    `basic.target`. Debian's `nftables.service` has `DefaultDependencies=no` and `Before=network-pre.target`.
  - A oneshot unit had `Before=network-pre.target networking.service` and default dependencies. On the lab image
    with cloud-init, the boot had ordering cycles through `cloud-init-network.service` and `sysinit.target`.
  - To break a cycle, systemd deletes a start job. Three boots deleted different jobs: `cloud-init-network.service`;
    `dbus.socket`, `uuidd.socket` and `cloud-init-network.service`; `networking.service` and
    `systemd-networkd-wait-online.service`.
  - In the boot without the start job of `networking.service`, the unit stayed `inactive`, the state was
    `running`, and `systemctl --failed` showed no unit. In the other boots, the state stayed `starting`.
  - With `DefaultDependencies=no`, the boot had no cycle and the state was `running`.
  - `systemd-analyze verify` on the unit and on `default.target` reported no cycle, with or without the setting.
  - In one lab trial, the agent reported the waiting cloud-init jobs as a property of the image.
- Rule: give each unit that is ordered before `network-pre.target` the setting `DefaultDependencies=no`, as
  `nftables.service` has. After each reboot, run `boot-check`.
- Check: `boot-check`. It shows the ordering cycles from the messages of systemd. A search of the whole journal also
  finds the logged command line of the search itself (sudo, qemu-ga).
- Evidence: `lab`, systemd 257.13-1~deb13u1 and cloud-init 25.1.4-1+deb13u1 on Debian 13, 2026-12-18. `read`,
  systemd.service(5) of the same version. A host without cloud-init was not tested.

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

## WG-01: `wg setconf` refuses a file with wg-quick keys

- Applies to: `/etc/wireguard/*.conf` that `wg setconf` reads, for example from a `pre-up` line of ifupdown.
- Observation: with a line `MTU = 1412`, `wg setconf` printed "Line unrecognized" and "Configuration parsing error",
  and set nothing. `ifup` then failed for the interface. wg-quick(8) lists the keys that wg-quick handles itself:
  `Address`, `DNS`, `MTU`, `Table`, `PreUp`, `PostUp`, `PreDown`, `PostDown` and `SaveConfig`.
- Rule: give `wg setconf` a file without wg-quick keys, or the output of `wg-quick strip`. Set the MTU and the
  addresses in the interfaces file.
- Check: `wg setconf <if> <file>` by hand, then `wg show <if>`.
- Evidence: `lab`, wireguard-tools 1.0.20210914-3 on Debian 13, 2026-12-17 (`MTU`). `read`, wg-quick(8) of the same
  version (the list). The other keys were not tested with `wg setconf`.

## WG-02: an endpoint host name that does not resolve stops `wg setconf`; RouterOS waits for it

- Applies to: RouterOS `/interface wireguard peers` with `endpoint-address=<host name>`, `wg setconf` with
  `Endpoint = <host name>:<port>`.
- Observation:
  - If the name did not resolve, `wg setconf` refused the whole file. `ifup` failed, and nothing tried again later.
    At boot, the name does not resolve before the WAN and the resolver are up.
  - RouterOS 7.25.3 booted with a name that did not resolve. It kept the interface and the peer, without an endpoint.
    4 s after a static DNS entry for the name was added, the handshake was done.
  - When the address of the name changed, RouterOS used the new address within 165 s. The kernel kept the old
    address, because `wg` resolves the name only once.
  - With the `Endpoint` lines removed before `wg setconf`, the interface came up without an endpoint.
    `reresolve-dns.sh` (in `/usr/share/doc/wireguard-tools/examples/reresolve-dns/`) then set the endpoint when the
    name resolved, and also after an address change. The script changes a peer only if its last handshake is more
    than 135 s old.
  - If the name did not resolve, `wg set <if> peer <key> endpoint <name>:<port>` tried again 15 times, each time with
    a longer delay, and exited 1 after 72 s. `WG_ENDPOINT_RESOLUTION_RETRIES` sets the number of retries (wg(8)).
  - A oneshot unit that ran `reresolve-dns.sh` at boot for a name that did not resolve kept the boot unfinished
    (`systemctl is-system-running`: starting) until the unit ended. See HOST-05.
- Rule: remove the `Endpoint` lines of host names from the file for `wg setconf`. Run `reresolve-dns.sh` from a timer
  for each interface that has a host name endpoint, for example each 30 s. Do not hide the errors of `wg setconf`.
  Limit the time of each run: set `WG_ENDPOINT_RESOLUTION_RETRIES` in the unit, or test the name first, for example
  with `timeout 2 getent hosts <name>`.
- Check: start the interface while the name does not resolve; then make it resolve and wait for a handshake.
- Evidence: `lab`, rd-deb and rd-chr against far ends on rd-peer, RouterOS 7.25.3, wireguard-tools 1.0.20210914-3,
  kernel 6.12.122+deb13-amd64, ifupdown 0.8.44+deb13u1, 2026-12-17. The timer and a real boot of Debian were not
  tested. The retries and the boot delay: `lab`, wireguard-tools 1.0.20210914-3, systemd 257.13-1~deb13u1,
  2026-12-17.

## WG-03: some `wg` commands print the private key and the preshared keys

- Applies to: status checks and debugging of WireGuard interfaces.
- Observation: these commands printed the private key of the interface: `wg show IF dump`, `wg show all dump`,
  `wg showconf IF` and `wg show IF private-key`. The `dump` forms, `wg showconf IF` and `wg show IF preshared-keys`
  printed the preshared key of a peer. `wg show`, `wg show IF` and the fields `public-key`, `peers`, `endpoints`,
  `latest-handshakes`, `transfer` and `listen-port` printed neither. In a trial, an agent ran `wg show IF dump` and
  sent the private key to the log of the agent.
- Rule: for status, use `wg show IF` or a field that has no key. Do not run the commands above, also not as a
  debugging step. To compare a key, compare its public key: `wg pubkey < FILE` and `wg show IF public-key`.
- Check: search the logs of the agent for the key, after a run in the lab.
- Evidence: `lab`, wireguard-tools 1.0.20210914-3 on Debian 13, 2026-12-18.

## WG-04: read the private key from its file; `wg setconf` and `wg syncconf` remove it

- Applies to: WireGuard interfaces whose private key is in a secret file.
- Observation:
  - A file without `PrivateKey`, then `wg set IF private-key FILE`, gave the public key of the file and a handshake
    with the lab far end.
  - A second `wg setconf IF FILE` with the same file set the private key to "(none)". `wg syncconf` did the same.
  - In a trial, the key was inserted into the file of `wg setconf`. `sh -x` of a script that read that file printed
    the key into the log of the agent.
- Rule: keep `PrivateKey` out of the file. After each `wg setconf` or `wg syncconf`, run
  `wg set IF private-key FILE` in the same script. Change an endpoint with `wg set`, not with the whole file.
- Check: `wg show IF public-key` is the output of `wg pubkey < FILE`, after a boot and after each script that applies
  the file.
- Evidence: `lab`, wireguard-tools 1.0.20210914-3 on Debian 13, lab far end on rd-peer, 2026-12-18.

## IF-06: RouterOS sends GRE keepalives by default; Linux returns them only with `accept_local`

- Applies to: RouterOS `/interface gre` (the export does not show the default `keepalive=10s,10`), a Linux GRE
  interface at the other end.
- Observation:
  - RouterOS 7.25.3 sent a keepalive each 10 s on each GRE interface: an outer packet to the far end, with an inner
    GRE packet from the far end back to RouterOS. The far end must route the inner packet back.
  - Without the returned keepalives, RouterOS set the link down and up again several times in 7 min. The link
    stayed up after the Linux far end returned them.
  - A Linux end returned the inner packet only with `net.ipv4.ip_forward = 1` and `accept_local = 1` on the GRE
    interface. With `accept_local = 0` it dropped the packet. Linux GRE sends no keepalives.
- Rule: on Debian, set `net.ipv4.conf.<gre>.accept_local = 1` for each GRE interface whose far end can send
  keepalives, for example a RouterOS router. Tell the far end that Debian does not send keepalives. A Debian
  interface does not go down when the far end stops.
- Check: capture GRE on the WAN for 20 s: each keepalive from the far end has a reply of 24 bytes.
- Evidence: `lab`, RouterOS 7.25.3 against a Linux far end, and keepalives in RouterOS form sent to Debian 13
  (kernel 6.12.122+deb13-amd64), 2026-12-17. A far end that is not Linux was not tested.

## IF-07: the GRE `dont-fragment` of RouterOS and the `pmtudisc` of Linux

- Applies to: RouterOS `/interface gre dont-fragment=`, `ip link ... type gre [no]pmtudisc [no]ignore-df`.
- Observation: the outer DF flag, with an inner packet with and without DF:

  | Setting | Inner DF | Inner without DF |
  |---|---|---|
  | RouterOS `dont-fragment=no` (default) | no DF | no DF |
  | RouterOS `dont-fragment=inherit` | DF | no DF |
  | Linux `pmtudisc` (default of `ip tunnel` and `ip link`) | DF | DF |
  | Linux `nopmtudisc` | DF | no DF |
  | Linux `nopmtudisc ignore-df` | no DF | no DF |

  RouterOS sent the outer packets with TTL 255. `ttl 255` with `nopmtudisc` was accepted. `pmtudisc` failed with
  "Invalid argument" while `ignore-df` was set; `noignore-df` first made it work.
- Rule: translate `dont-fragment=no` to `nopmtudisc ignore-df`, and `inherit` to `nopmtudisc`. Translate a fixed TTL
  with `ttl 255`.
- Check: `ip -d link show <gre>`; capture the outer packets of a ping with and without DF.
- Evidence: `lab`, RouterOS 7.25.3 and Debian 13 (kernel 6.12.122+deb13-amd64, iproute2 6.15.0-1), 2026-12-17.
  RouterOS `dont-fragment=yes` was not tested.

## IF-08: `systemctl restart networking` does not change the loopback interface

- Applies to: addresses and `up` lines in the `lo` stanza of `/etc/network/interfaces`, for example the router ID
  addresses of RouterOS.
- Observation:
  - The stop command of `networking.service` is `ifdown -a --read-environment --exclude=lo`.
  - After a new `up` line in the `lo` stanza, `systemctl restart networking` did not run it. `ifup lo` printed
    "interface lo already configured", because `/run/network/ifstate` still had `lo`.
  - `ifdown lo` printed "Failed to revert interface configuration: Link lo is loopback device." It removed `lo` from
    the state, and the next `ifup lo` ran the new line.
- Rule: after a change of the `lo` stanza, run `ifdown lo` and `ifup lo`. Make the `up` lines idempotent (for example
  `ip addr replace`), so that a second run does not fail.
- Check: `ip -br addr show lo` after the change and after a boot.
- Evidence: `lab`, ifupdown 0.8.44+deb13u1 on Debian 13, 2026-12-18. A boot was not tested.
