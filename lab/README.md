# Lab for the differential test

This directory builds the VMs of [differential-test.md](../docs/differential-test.md) on one Linux host with libvirt.

## Design

- Three VMs: `rd-chr` (RouterOS CHR), `rd-deb` (Debian DUT) and `rd-probe` (Debian, sends and receives the cases).
- `rd-chr` boots with UEFI (OVMF without secure boot) from the fat-chr image
  (<https://github.com/tikoci/fat-chr>, release `7.25.3`). That image is the official CHR image with its boot
  partition changed from ext2 to FAT16. In the 7.25.3 images, the partition table and the second partition are
  the same as in the official image. The Debian VMs boot with BIOS.
- The Debian VMs get a cloud-init NoCloud seed on a read-only virtio disk. `rd-chr` prints its login prompt on the
  serial console, and `chr-bootstrap.exp` uses that console.
- The test links are libvirt `udp` interfaces: point-to-point QEMU sockets on `127.0.0.1`. They do not use a Linux
  bridge, so the netfilter, conntrack and bridge settings of the host (for example `br_netfilter` from Docker) do not
  touch the test traffic.
- The management network `rd-mgmt` is a libvirt bridge with a host address, without DHCP and without DNS. The VMs have
  static addresses. The host connects to the VMs; the VMs do not get a default route.
- The VMs have no Internet access. `fetch-debs.sh` downloads Debian packages in a Docker container on the host, and
  `provision.sh` copies them into the Debian VMs.

| Link | `rd-chr` or `rd-deb` port | `rd-probe` port |
|---|---|---|
| A LAN (trunk) | 41011 (`rd-chr` ether2) | 41012 |
| A WAN | 41021 (`rd-chr` ether3) | 41022 |
| B LAN (trunk) | 41031 (`rd-deb` second NIC) | 41032 |
| B WAN | 41041 (`rd-deb` third NIC) | 41042 |

Management addresses: host `.1`, `rd-probe` `.10`, `rd-chr` `.11`, `rd-deb` `.12` in `RD_MGMT_NET` (default
`192.168.253.0/24`). Set `RD_MGMT_NET` to a range that the local network and the host do not use.

## Use

```sh
export RD_DIR=/path/to/image/dir          # base/ holds chr-<version>-fat.img.zip and the Debian image
export RD_SSH_KEY=$HOME/.ssh/id_ed25519.pub
./fetch-debs.sh                           # Debian packages for the probe and the Debian DUT
./build.sh                                # network, disks, seeds, VM definitions; starts the VMs
./provision.sh                            # packages in the Debian VMs, from the local repository
./chr-bootstrap.exp                       # first login on the CHR console: password, address and SSH key
```

`build.sh` stops if a file in `base/` does not match its line in [third-party.lock](../third-party.lock).

The VMs log in as `rd` (Debian) and `admin` (CHR) with the key of `RD_SSH_KEY`. `chr-bootstrap.exp` writes the CHR
admin password to `$RD_DIR/chr-admin-password`. Use `-o UserKnownHostsFile=$RD_DIR/known_hosts` for SSH.

## Check of the case generator

`check-cases.py` checks the cases of `routerdebian cases` against the rule counters of `rd-chr`, or against
`nft monitor trace` on `rd-deb`. For each case it resets the counters, sends the packet from `rd-probe`
(`send-cases.py`, scapy) and reads the counters. On `rd-deb`, a prerouting chain of the script (table
`rd_check_trace`) marks the packets from the probe links for the trace. The script removes it at the end.

- A match case passes if the counter of its rule rises.
- A miss case passes if the counter of its rule stays at zero and a later rule counts the packet.
- If an earlier rule on the path of the packet takes it, the case is "shadowed".
- If a case has setup packets, the script sends them first. If a drop or reject rule counts them, the case is
  "setup blocked", because the tested packet would not have its connection state.
- If an earlier and a later rule both count, a second packet counted too. The script sends the case again, at most
  three times, and then reports "ambiguous".
- If two terminal rules count, a second packet counted too. The script also sends the case again in this case.
- Before it sends a case again, the script deletes the connections of the router. The first attempt can have opened a
  connection, and the packet of the second attempt would then have another state.
- Before the cases, the script gives the router static neighbour entries for the case addresses and the route
  gateways, with the MAC address of the probe NIC. It removes them at the end. Without them, a reply of the router
  fails neighbour resolution. The router then sends an ICMP host-unreachable error to itself, through `lo`, and its
  input chain counts that error during a later case. Evidence: `lab`, 2026-12-17. A log rule on `lo` showed the errors
  on Debian 13 (kernel 6.12.121). On RouterOS 7.25.3 and on Debian, the counts stopped with the entries.
- Before the cases, the script reads the counters three times without a packet. Rules that count each time (the
  management rule counts the SSH traffic of the check) are left out of the verdicts. A case for such a rule is "noisy".
- Before the cases, the script deletes the connections of the router (`/ip firewall connection remove`,
  `conntrack -F`). The cases of each run have the same source ports, so a connection of an earlier run would change
  the connection state of a packet.

Each result also has the decision of the router: the action of the terminal rule that counted the packet
([differential-test.md](../docs/differential-test.md#comparison)).

```sh
ssh rd@<probe> 'for i in enp2s0 enp3s0; do sudo sysctl -qw net.ipv6.conf.$i.disable_ipv6=1; sudo ip link set $i up; done'
# import firewall-lab.rsc on rd-chr, then export the router to router.rsc
../.venv/bin/routerdebian cases --interfaces ether2,ether3,vlan10 router.rsc > cases.jsonl
../.venv/bin/python check-cases.py router.rsc cases.jsonl --router admin@<chr> --probe rd@<probe> \
    --links ether2=enp2s0,vlan10=enp2s0,ether3=enp3s0 --ssh-option=-oUserKnownHostsFile=$RD_DIR/known_hosts > routeros.jsonl
```

The probe NICs have no addresses and no IPv6, so the probe kernel sends no packets that the counters count.

A VLAN interface of the router uses the probe link of its parent interface. The probe sends the packets of its cases
with an 802.1Q tag. `check-cases.py` reads the VLAN id from the router. A packet on `vlan10` does not match a rule
for `ether2` or for an interface list that has only `ether2`: lab result on RouterOS 7.25.3 and on Debian 13 (Linux
6.12, nftables 1.1.3).

## Debian DUT and comparison

`firewall-lab.nft` is a translation of `firewall-lab.rsc` by hand. `deb-dut.sh` gives `rd-deb` the addresses, the
routes and the forwarding settings of `rd-chr`, and loads the nftables file. The configuration is not persistent.

```sh
ssh rd@<probe> 'for i in enp4s0 enp5s0; do sudo sysctl -qw net.ipv6.conf.$i.disable_ipv6=1; sudo ip link set $i up; done'
scp deb-dut.sh firewall-lab.nft rd@<deb>: && ssh rd@<deb> 'sudo sh deb-dut.sh firewall-lab.nft'
../.venv/bin/python check-cases.py router.rsc cases.jsonl --dut nftables --router rd@<deb> --probe rd@<probe> \
    --dut-interfaces ether2=enp2s0,vlan10=enp2s0.10,ether3=enp3s0 --links ether2=enp4s0,vlan10=enp4s0,ether3=enp5s0 \
    --ssh-option=-oUserKnownHostsFile=$RD_DIR/known_hosts > debian.jsonl
../.venv/bin/python compare-results.py routeros.jsonl debian.jsonl
```

`routeros.jsonl` is the output of the `rd-chr` run above, with the same `cases.jsonl`.

## Sanitized copy of an export

`sanitize-export.py` writes a copy of a real export for a language model or for a test case. The copy keeps the
structure and the line numbers, and it looks like a real configuration. The docstring of the script tells which values
change. Keep the key file and the table of names out of the repository.

## Start again

`build.sh` refuses to overwrite a VM or a disk that exists. To start again, remove the VMs with `virsh undefine` and
the files in `$RD_DIR/vm` and `$RD_DIR/seed` by hand. Use `virsh undefine --nvram rd-chr`, because `rd-chr`
has a UEFI variable store. Also remove the `rd-mgmt` network, `$RD_DIR/chr-admin-password` and
`$RD_DIR/known_hosts`. The new VMs have new host keys.
