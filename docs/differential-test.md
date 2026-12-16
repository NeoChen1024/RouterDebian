# Differential test of RouterOS and Debian (proposed)

Status: the lab of [lab/README.md](../lab/README.md) is built and its links are tested. The single-packet cases of
the filter menus and the connection-state sequences are built. The other cases and the comparison are proposed and
not built.

The test sends the same packets through a RouterOS router and through the translated Debian router. It compares what
comes out on the other side. Each difference is a semantic difference or a translation error. The two routers are
different implementations, so an agreement is independent evidence.

## Terms

| Term | Meaning |
|---|---|
| DUT | Device under test: the RouterOS VM or the Debian VM. |
| Probe | The VM that sends and receives the test packets on all sides of a DUT. |
| Case | One packet or one packet sequence, with an identifier in its payload. |
| Outcome | What the probe sees for a case: delivered or not, on which side, with which addresses and ports, and any ICMP error. |

## Host and links

- One Linux host with KVM and libvirt runs all VMs.
- Each DUT has its own test links to the probe, so both DUTs can run at the same time.
- A test link is a point-to-point QEMU UDP socket on `127.0.0.1`. It does not use a Linux bridge, so the
  netfilter, conntrack and bridge settings of the host do not touch the test traffic.
- A separate management network connects the host to the VMs. It does not carry test traffic.

```
            set A (RouterOS)                     set B (Debian)
 probe ── A LAN ── CHR ── A WAN ── probe    probe ── B LAN ── Debian ── B WAN ── probe
```

- The LAN link is a VLAN trunk, so one link can carry the zones of the configuration under test.
- [lab/README.md](../lab/README.md) gives the ports, the addresses and the build steps.

## VMs

| VM | Image | Notes |
|---|---|---|
| RouterOS DUT | CHR of the same version as the source router | The license limits of CHR are not checked yet. The test sends few packets. |
| Debian DUT | Debian stable cloud image | The translated files, installed with the deploy tool of the operator. |
| Probe | Debian stable | One interface for each network. Each interface is in its own network namespace. |

## Cases

- Generate cases from the parsed RouterOS rules. For each match condition, make one packet that matches and one
  that is just outside: the edge of an address list, a port range, an interface pair, a connection state.
- Stateful cases are sequences: a TCP handshake from inside, then a reply from outside; a reply without a request.
- Add random cases from the address and port space of the configuration.
- The payload holds the case identifier, so a rewritten packet can still be matched to its case.

`routerdebian cases` makes the cases of the filter menus (`python-src/routerdebian/cases.py`). It gives each rule a
status: covered, partly covered, not covered (with the reason), disabled or unreachable. The rule counters of a
RouterOS lab router check the cases ([lab/README.md](../lab/README.md#check-of-the-case-generator)).

A rule with `connection-state` gets one match case for each state that it accepts. The setup packets of a case put
the tested packet in its state:

| State | Setup packets | Tested packet |
|---|---|---|
| new | none | the first packet of a connection |
| established, forward | the opposite packet from the other side (TCP SYN, UDP, ICMP echo request) | its first reply |
| established, input | an ICMP echo request; the router replies | the same echo request again |
| related, forward | a UDP packet from the other side | an ICMP destination-unreachable error that quotes it |
| invalid | none | a TCP packet with the flags SYN and FIN |

The generator does not make cases for `untracked`, for related packets to the router, for random cases, or for the
NAT, mangle and raw menus.

## Comparison

- The probe records the outcome of each case on each DUT.
- The report lists each case with a different outcome, with the RouterOS rule and the Debian rule that matched, if
  the counters or the trace show them (`/ip firewall ... print stats`, `nft monitor trace`).
- The operator decides for each difference: a translation error, an intended change, or a known difference that a
  rule card records.

## Limits

- The WAN is a plain Ethernet network at first. PPPoE, DHCPv6 prefix delegation and IPv6 RAs come later.
- Hardware offload, FastTrack and flowtables are not compared. Only the outcome of single packets is compared.
- Timeouts of connection tracking are compared only if a case waits for them.

## Data

The repository holds the test tools and synthetic examples only. A real configuration and its cases stay in the
repository of the operator, because they hold addresses and names.
