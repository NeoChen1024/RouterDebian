# Unknowns

This file lists the questions about the behaviour of RouterOS and Debian that are open. Each entry gives what was
seen, the versions, and the test that can decide it. When a test decides an entry, remove the entry and put the
result where it applies: a rule card, a document or a code comment.

## Background counts in the lab check

- Seen (`lab`, 2026-12-16): during `lab/check-cases.py` runs, a rule sometimes counts a packet that is not the test
  packet.
  - On RouterOS 7.25.3: the input rule that accepts `connection-state=established,related`.
  - On Debian 13 (kernel 6.12.121, nftables 1.1.3): the IPv6 input rule that drops all other packets.
- On Debian, a log rule on the input chains saw no such packet in 90 s without test traffic, and none while the check
  commands ran.
- Possible cause (`recalled`, not tested): the DUT cannot resolve the address of the probe with ARP or neighbour
  discovery, and makes an ICMP error for itself. That error enters the input chain on `lo`.
- Test: log the packets with `iifname "lo"` on `rd-deb` while a case gets a reply from the DUT, for example an SSH
  SYN. Then add static neighbour entries for the probe addresses, and run the check again.
- Effect now: the check sends a case again if two terminal rules count ([lab/README.md](../lab/README.md)).
