# Differential test of RouterOS and Debian (proposed)

Status: proposed, not built. This document describes the design. Nothing in it is tested.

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

## Host and networks

- One Linux host with KVM and libvirt runs all VMs.
- Each DUT has its own set of libvirt networks, so both DUTs can run at the same time.
- The networks are isolated: no `<forward>` element and no `<ip>` element. The host has no address on them, and the
  host firewall does not see their traffic.

```
            set A (RouterOS)                        set B (Debian)
 probe ── rdA-lan1 ── CHR ── rdA-wan ── probe   probe ── rdB-lan1 ── Debian ── rdB-wan ── probe
 probe ── rdA-lan2 ──┘                          probe ── rdB-lan2 ──┘
```

- The number of LAN networks follows the zones of the configuration under test.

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
