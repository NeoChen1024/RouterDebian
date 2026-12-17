# Rule cards: VRRP with keepalived and RouterOS

The roles and the priorities of the VRRP routers are a decision of the operator (see
[process.md](../process.md#1-inventory)). Some designs:

- Debian gets the roles and the priorities of the RouterOS router in the export.
- Debian is master with a higher priority. A RouterOS device is a permanent backup with the same VRIDs.
- No VRRP peer stays. Debian holds the gateway addresses without VRRP.

The cards apply to each design. They come from a migration with the second design. Each observation gives the
priorities of its test.

## VRRP-01: keepalived and RouterOS interoperate with VRRPv3

- Applies to: keepalived `vrrp_instance` with `version 3`, RouterOS `/interface vrrp` with `version=3`.
- Observation: each side accepted the adverts of the other side. keepalived logged no checksum or version error.
  RouterOS showed the keepalived priorities.
- Rule: use VRRPv3 without authentication on both sides; protect the VRRP traffic with switch or firewall rules.
- Check: `journalctl -u keepalived`; RouterOS `/interface vrrp print detail`.
- Evidence: `lab`, keepalived 2.3.3 and RouterOS 7.25.3, 2026-12-15; `prod` since 2026-12-16.

## VRRP-02: a `use_vmac` backup without addresses drops the peer adverts

- Applies to: keepalived `use_vmac` when the backup removes the VIP from the macvlan interface.
- Observation: the backup `vrrpN` interface had no IPv4 address. With `rp_filter` not 0, the kernel rejected the
  adverts of the master in the reverse path check (`__fib_validate_source()` in `net/ipv4/fib_frontend.c`, Linux
  master, read on 2026-12-15).
- Rule: set `rp_filter = 0` on the VRRP interfaces. See HOST-01 for how to do it on Debian.
- Check: `sysctl net.ipv4.conf.vrrp1.rp_filter`; the backup must stay BACKUP while the peer is master.
- Evidence: `lab` and `read`, keepalived 2.3.3, Debian 13, 2026-12-15.

## VRRP-03: keepalived owns an nftables table

- Applies to: keepalived 2.3.3 with `use_vmac`.
- Observation: keepalived creates `table ip keepalived` itself. Its output rule sends IGMP from a macvlan interface
  through the base interface. keepalived removes the table when it stops.
- Rule: the router firewall must not run `flush ruleset`. Flush and replace only the tables that the router file owns.
- Check: `nft list tables` while keepalived runs.
- Evidence: `lab`, keepalived 2.3.3, 2026-12-15.

## VRRP-04: a RouterOS VRRP instance needs about 9 s from enable to first advert

- Applies to: RouterOS designs that enable a backup instance only when the master fails (netwatch, scripts).
- Observation: a RouterOS instance needed 8.8 s (3 runs) from enable to its first advert. With a permanently enabled
  backup, the failover took 3.4 s in the lab, and 2 s to 3 s in production.
- Rule: a design that enables a backup instance only on a failure adds this delay to each failover. To remove the
  delay, keep the backup instances always enabled.
- Check: RouterOS `/interface vrrp print` shows all backup instances enabled and in backup.
- Evidence: `lab`, RouterOS 7.25.3, 2026-12-15; `prod`, 2026-12-16.

## VRRP-05: the RouterOS input firewall must accept the Debian adverts on every VLAN

- Applies to: RouterOS backup with an input chain that drops traffic from client VLANs.
- Observation: a rule that dropped input from a list of client VLANs came before the rule that accepted VRRP. The
  RouterOS backup did not hear the master on those VLANs and became a second master.
- Rule: accept IP protocol 112 from the Debian real addresses on every VRRP VLAN, before any drop rule.
- Check: RouterOS `/interface vrrp print`: every RouterOS instance is backup while the Debian instance is master.
- Evidence: `prod`, RouterOS 7.25.3, 2026-12-16.

## VRRP-06: keepalived fails open without a gate

- Applies to: a gate that keeps keepalived in FAULT until the router is ready (`track_file` with weight 0).
- Observation: if the gate file did not exist, keepalived went to MASTER at once. With an `ExecStartPre` that creates
  the file with a non-zero value, all instances stayed in FAULT until the gate wrote 0.
- Rule: create the gate file with a closed value in `ExecStartPre` of a keepalived drop-in. A separate unit opens the
  gate when the WAN address exists and the firewall and routing units were active for a set time.
- Check: stop the gate unit, restart keepalived: all instances must be FAULT.
- Observation (continued): with the gate at 1, the instance went to FAULT. A RouterOS 7.25.3 backup with priority 100
  became master within 1 s. With the gate at 0, keepalived with priority 150 became master after 3.4 s.
- Evidence: `lab`, keepalived 2.3.3, 2026-12-15; `prod` reboot test, 2026-12-16; `lab`, keepalived 2.3.3-1 and
  RouterOS 7.25.3 on one VLAN, 2026-12-17.

## VRRP-07: notify scripts need a root-owned path

- Applies to: keepalived `notify` scripts with `enable_script_security`.
- Observation: keepalived refused a script in a directory that a normal user can write ("Unsafe permissions"). It could
  not run a script from `/run` (mounted `noexec`, error 13).
- Rule: put notify scripts in a root-owned directory such as `/usr/local/lib/<name>`. Use `enable_script_security` and
  `script_user root`.
- Check: `journalctl -u keepalived | grep -i unsafe`.
- Evidence: `lab`, keepalived 2.3.3, Debian 13, 2026-12-15.

## VRRP-08: an unclean keepalived stop leaves the VIP

- Applies to: keepalived killed without a clean stop.
- Observation: the VIP stayed on the Debian host. A graceful stop sends priority 0 and the backup takes over in about
  2 s.
- Rule: plan for this case. What the clients and the RouterOS backup do then is not tested.
- Check: `ip addr show` on the `vrrpN` interfaces after a stop.
- Evidence: `lab`, keepalived 2.3.3, 2026-12-15. A real crash of the Debian router is not tested.

## VRRP-09: `track_file` in a `vrrp_instance` is a block

- Applies to: keepalived 2.3.3, a `vrrp_instance` that uses a gate file (VRRP-06).
- Observation:
  - keepalived.conf(5) gives `track_file { <name> [weight <n>] }` in a `vrrp_instance`. The one-line form
    `track_file chk_gate weight 0` gave "Block track_file has extra parameters". keepalived then read the next lines
    as part of the block, merged the instances and did not start.
  - `keepalived -t` with that file did not stop in 20 s with five instances, and stopped with a segmentation fault
    with two instances. With the block form it ended with exit 0.
  - The block holds the name of a track file, not a path. A path in the block gave "track file /run/... not found,
    ignoring...". The instance then ran with no gate: it became master while the gate file held 1. `keepalived -t`
    ended with exit 5 and printed only this message.
  - A top-level `track_file <name> { file <path> }` and `track_file { <name> weight 0 }` in the instance kept the
    instance in FAULT while the file held 1, and `keepalived -t` ended with exit 0. The older top-level keyword
    `vrrp_track_file` also worked, but keepalived logged that it is deprecated.
- Rule: define the gate once at the top level, and name it in a `track_file` block in each `vrrp_instance`:

  ```
  track_file gate {
      file /run/router/keepalived-gate
  }
  vrrp_instance vrrp1 {
      ...
      track_file {
          gate weight 0
      }
  }
  ```

  Run `keepalived -t` with `timeout`, and treat a timeout or a signal as a failure.
- Check: on the router, with all its interfaces present, `timeout 20 keepalived -t -f /etc/keepalived/keepalived.conf;
  echo $?` must print 0. Exit 5 can also come from a missing track file, so read each message. On a host without the
  interfaces of the router, the result is not a pass.
- Evidence: `read`, keepalived.conf(5) of keepalived 2.3.3-1. `lab`, keepalived 2.3.3-1 on Debian 13, 2026-12-17 (the
  block form, the path in the block, and the top-level definition).

## VRRP-10: with `use_vmac`, a virtual address with `dev <vmac name>` disables the instance

- Applies to: keepalived `use_vmac <name>` and the entries of `virtual_ipaddress`.
- Observation:
  - With `dev vrrp10` on the virtual address, where `vrrp10` is the name of `use_vmac`, `keepalived -t` exited 5:
    "interface vrrp10 for ip address ... doesn't exist".
  - keepalived itself logged the same line, made no `vrrp10` interface and entered no state.
  - Without `dev`, keepalived made `vrrp10`, became master, and put the address on `vrrp10`.
- Rule: do not give `dev` to the virtual addresses of an instance with `use_vmac`. keepalived puts them on the
  macvlan interface.
- Check: `keepalived -t` exits 0; on the master, `ip -br addr show dev vrrp10` shows the address.
- Evidence: `lab`, keepalived 1:2.3.3-1, network namespace with a dummy interface, 2026-12-17.
