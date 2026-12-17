# Differential test of RouterOS and Debian

Status: the lab of [lab/README.md](../lab/README.md) is built. The cases of the filter menus are built. The
comparison of the filter decisions is built and tested on a synthetic rule set. The outcome that the probe observes,
the random cases and the cases of the other menus are proposed and not built.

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
| Decision | The action of the terminal filter rule that counted the packet (accept, drop or reject), and that rule. |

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

A condition with a list gets a case for each element: a value or a range of a port list, an entry of an address
list, a member of an interface list. A plain list gets a match case for each element, and a negated list gets a miss
case for each element. A translation can lose one element of a list.

The first cases of an address or port range use its lower edge. Each range with more than one value also gets two
cases at its upper edge: the value just inside (variant suffix `:high`) and the value just above it. A translation
with a shorter prefix or a shorter port range keeps the lower edge, so only these cases find it. If the value at the
edge is not usable, for example because it routes back to the ingress, the report of the rule has a note.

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
NAT, mangle and raw menus. A forwarded packet needs a destination host in a connected subnet of the egress interface.
Thus, an egress interface without such a subnet (a PPPoE interface, a /32 address) gets no case.

## Comparison

The comparison uses the decision of each DUT, not the outcome. The probe does not record the packets that a DUT
sends.

- `lab/check-cases.py` sends each case to one DUT and finds the rules that took the packet. On RouterOS it reads
  the rule counters (`print stats`). On Debian it reads `nft monitor trace`.
- The trace gives the verdict "drop" for a reject rule. The script reads "reject" from the rule. Evidence: `lab`,
  2026-12-17, nftables 1.1.3, Linux 6.12.
- The Debian side needs no form of the translation: any table family, chain names, verdict maps and chain policies
  work. The decision is the verdict of the rule that took the packet, or the policy of the chain.
- If an nftables rule has the comment of a RouterOS rule, the script uses that RouterOS rule as the name of the
  nftables rule. Other nftables rules keep their own names.
- The action of the Debian decision comes from the nftables rule, not from the RouterOS rule. A wrong action in the
  translation is a difference.
- `lab/compare-results.py` lists each case with a different action, a different rule or a different verdict. A
  different action is a different behaviour. A different rule with the same action can come from a different form of
  the translation.
- The operator decides for each difference: a translation error, an intended change, or a known difference that a
  rule card records.

Proposed: the probe records the outcome of each case. The DUTs already send their packets to the probe NICs, because
`lab/check-cases.py` gives them static neighbour entries for the case addresses. Evidence: `lab`, 2026-12-17, a
capture on the probe WAN NICs of both sets showed a forwarded case packet.

## Limits

- The cases come from the RouterOS rules. If the translation accepts a packet that no RouterOS rule mentions, a case
  finds it only by chance.
- In the lab, each interface of an export is a VLAN with the same name on one probe link (`lab/lab-config.py`). The
  filter sees only the interface name, so the filter decisions are the same. The case check does not check the
  behaviour of the interface types. `rd-peer` checks PPPoE sessions, DHCPv6 prefix delegation and WireGuard by hand
  ([lab/README.md](../lab/README.md#interface-types-with-rd-peer)). GRE, VRRP and IPv6 RAs on the LAN are not checked. An address from a
  pool is not in the lab, and a default route of a client is a route through its interface.
- Hardware offload, FastTrack and flowtables are not compared. Only the decision for the tested packet of a case is compared.
- Timeouts of connection tracking are compared only if a case waits for them.

## Data

The repository holds the test tools, synthetic examples and the sanitized real exports of
[examples/](../examples/README.md). Another real configuration and its cases stay in the repository of the operator,
because they hold addresses and names.
