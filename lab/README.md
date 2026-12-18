# Lab for the differential test

This directory builds the VMs of [differential-test.md](../docs/differential-test.md) on one Linux host with libvirt.

## Design

- Four VMs: `rd-chr` (RouterOS CHR), `rd-deb` (Debian DUT), `rd-probe` (Debian, sends and receives the cases) and
  `rd-peer` (Debian). `rd-peer` is the far end of the interface types: a PPPoE server, a DHCPv6 server, router
  advertisements, tunnel ends and a VRRP router. It has one link to each DUT.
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

| Link | DUT port | `rd-peer` port |
|---|---|---|
| C | 41051 (`rd-chr` ether4) | 41052 (first NIC) |
| D | 41061 (`rd-deb` fourth NIC) | 41062 (second NIC) |

Management addresses: host `.1`, `rd-probe` `.10`, `rd-chr` `.11`, `rd-deb` `.12`, `rd-peer` `.13` in `RD_MGMT_NET` (default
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

## More than one lab on one host

Each lab copy needs its own names, its own management range and its own UDP ports. Set these variables for
`build.sh`, `provision.sh` and `chr-bootstrap.exp`. The defaults give the first lab.

| Variable | Default | Use |
|---|---|---|
| `RD_LAB` | `rd` | Prefix of the VM names, the network (`RD_LAB-mgmt`) and the bridge (`RD_LABmgmt`). |
| `RD_MGMT_NET` | `192.168.253` | Management /24. |
| `RD_PORT_BASE` | `41000` | The UDP link ports are this number plus the last two digits of the ports in the tables above. |

```sh
RD_LAB=rd2 RD_MGMT_NET=192.168.252 RD_PORT_BASE=42000 ./build.sh
```

- The guest host names and the MAC addresses are the same in each lab copy. The copies share `base/`, the local
  package repository and `known_hosts`.
- `chr-bootstrap.exp` writes the password of another copy to `$RD_DIR/RD_LAB-chr-admin-password`.
- `chr-bootstrap.exp` does not add the CHR host key to `known_hosts`. Connect once with
  `-o StrictHostKeyChecking=accept-new` before a script uses `BatchMode`.

## Access without SSH

Each VM has a QEMU guest agent on a virtio serial channel. A firewall or a network change in the VM does not stop the
agent, so the host can inspect or restore a VM that SSH cannot reach. `vm-exec.py` runs one command and returns its
output and its exit code. On `rd-chr`, the command is a RouterOS script.

```sh
.venv/bin/python lab/vm-exec.py rd-deb 'nft list tables'
.venv/bin/python lab/vm-exec.py --routeros rd-chr '/interface vrrp print'
```

The agent is a part of the lab, not of the router. A translation on `rd-deb` must not stop it.

## Check of the case generator

`check-cases.py` checks the cases of `routerdebian cases` against the rule counters of `rd-chr`, or against
`nft monitor trace` on `rd-deb`. For each case it resets the counters, sends the packet from `rd-probe`
(`send-cases.py`, scapy) and reads the counters. On `rd-deb`, a prerouting chain of the script (table
`rd_check_trace`) marks the packets from the probe links for the trace. The script removes it at the end.

- A match case passes if the counter of its rule rises.
- A miss case passes if the counter of its rule stays at zero and a later rule counts the packet.
- If an earlier rule on the path of the packet takes it, the case is "shadowed".
- "Earlier" and "later" follow the order of evaluation, not the line numbers. A rule in a chain that a jump
  reaches has the position of that jump.
- If a case has setup packets, the script sends them first. If a drop or reject rule counts them, the case is
  "setup blocked", because the tested packet would not have its connection state.
- If an earlier and a later rule both count, a second packet counted too. The script sends the case again, at most
  three times, and then reports "ambiguous".
- If two terminal rules count, a second packet counted too. The script also sends the case again in this case.
- Before it sends a case again, the script deletes the connections of the router. The first attempt can have opened a
  connection, and the packet of the second attempt would then have another state.
- After a TCP SYN, the script sends a TCP RST with the same ports. A SYN to a service of the router opens a socket.
  The socket sends the SYN-ACK again and makes the deleted connection again. Evidence: `lab`, 2026-12-17, RouterOS
  7.25.3, WinBox port. The script reads the counters before the RST.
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

## Lab configuration from an export

`lab-config.py` makes the lab configuration of a real export. Each interface of the export becomes a VLAN with the
same name on the probe link of `rd-chr` (`ether2`) and of `rd-deb`. The docstring tells which menus it copies.

1. Import `chr-clean.rsc` and the `--routeros` output on `rd-chr`. Check that no filter rule has the flag "I".
   The output adds a passthrough rule at the end of each base chain, with the comment `rd-lab-policy`. RouterOS
   counts no packet that the implicit accept of a chain takes. The check reports the count of this rule as the
   policy of the chain, and skips the cases of these rules.
2. Export `rd-chr`, and make the cases from that export with the `--interfaces` list that the script prints.
   The lab check finds the rules by their position in the export of `rd-chr`.
3. On `rd-deb`, delete `enp2s0.10` of `deb-dut.sh`, then run the `--debian` output. It moves `enp2s0` into the namespace `dut`. Load the nftables file of
   the translation with `ip netns exec dut nft -f`. The `--names` file gives the Debian name of each interface.
4. Run `check-cases.py` with the `--links` list that the script prints, and with `--netns dut` on `rd-deb`.

To go back to `firewall-lab.rsc`, import `chr-clean.rsc` first. On `rd-deb`, delete the namespace with
`ip netns del dut`. Then `enp2s0` is in the root namespace again, down and without VLAN interfaces. Run
`deb-dut.sh` again.

## Interface types with rd-peer

The kernel of the Debian cloud image has no PPP (`# CONFIG_PPP is not set`; `lab`, 2026-12-17,
6.12.121+deb13-cloud-amd64). `provision.sh` installs the generic kernel on `rd-deb` and `rd-peer`, and boots it.

`peer-pppoe.sh` runs a PPPoE server on `rd-peer` for one DUT link. The link goes into its own network namespace, so
both DUTs see the same addresses. Each account gets a fixed delegated prefix. The usage is in the head of the script.

```sh
scp peer-pppoe.sh peer-pppoe-ipv6-up peer-pppoe-ipv6-down accounts rd@<peer>:peer/
ssh rd@<peer> 'cd peer && sudo sh peer-pppoe.sh enp2s0 side-chr 20 accounts && sudo sh peer-pppoe.sh enp3s0 side-deb 20 accounts'
```

- `RA=no` makes a peer that sends no router advertisements. Use it to see where a DUT gets its IPv6 default route.
- To stop a peer, stop the processes of the namespace and delete the namespace (see the script).
- `peer-wg.sh` adds the far ends of two WireGuard interfaces of the example, behind a PPPoE namespace. Give the
  DUTs a static name for the endpoint host (`/ip dns static`, `/etc/hosts`), so that no query leaves the lab.
- `peer-gre.sh` adds the far ends of the two GRE interfaces of the example on the same host. `gre-keepalive.py`
  sends GRE keepalives in RouterOS form from that host, to see if a DUT returns them.
- `peer-lan.sh` puts one LAN VLAN of both DUTs into one segment, for VRRP between `rd-chr` and `rd-deb`. Give
  `rd-chr` the role and the address of the other VRRP router of the export, because both DUTs have the same
  addresses.
- An account with a fixed IPv4 address in the export gets that address in the fourth column of the accounts file.
  The GRE tunnels with a fixed local address need it.
- `rd-chr` gets the PPPoE and DHCPv6 lines of the export, with `ether4` as the parent interface. `rd-deb` gets the
  files of the translation, with its NIC to `rd-peer` renamed to the name in the translation.

## Start again

`build.sh` refuses to overwrite a VM or a disk that exists. To start again, remove the VMs with `virsh undefine` and
the files in `$RD_DIR/vm` and `$RD_DIR/seed` by hand. Use `virsh undefine --nvram rd-chr`, because `rd-chr`
has a UEFI variable store. Also remove the `rd-mgmt` network (`RD_LAB-mgmt` for another copy),
`$RD_DIR/chr-admin-password` and `$RD_DIR/known_hosts`. The new VMs have new host keys. If a VM has snapshots, also give `--snapshots-metadata`.

## Snapshots

After `provision.sh` and `chr-bootstrap.exp`, each VM gets an internal snapshot `base`. A revert to `base` removes
all the state of an experiment, so the next experiment starts from the same state. Make the snapshot while the VM is
shut off. Make `base` only from new VMs. `provision.sh` adds packages but does not remove the state of an experiment,
so after a change of the local repository, start again ([Start again](#start-again)).

```sh
virsh -c qemu:///system snapshot-create-as rd-deb base --atomic   # rd-deb is shut off
virsh -c qemu:///system snapshot-revert rd-deb base                # before the next experiment
```

libvirt 12.10.0 makes and reverts this snapshot for `rd-chr` too, which boots with UEFI (`lab`, 2026-12-17).
