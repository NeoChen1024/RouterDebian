# Prior art

Examined on 2026-12-16. The project found no tool that translates a RouterOS configuration to Debian or to another
Linux router system.

| Tool | What it does | Use in this project | How it was checked |
|---|---|---|---|
| [routeros-diff](https://github.com/adamcharnock/routeros-diff) | Parses `/export` output into sections and expressions, finds natural keys, and makes diffs and patch scripts. MIT license. Archived and read-only since 2025-03-31. The README says that it cannot parse arbitrary RouterOS scripts. | Model for the parser data model (sections, expressions, natural keys). Not a dependency, because it is archived. | README read on GitHub. The PyPI page did not load. |
| [Batfish](https://batfish.readthedocs.io/en/latest/supported_devices.html) | Analyses network configurations. The device list has FRR, Cumulus and iptables on hosts. | Not usable: MikroTik RouterOS is not on the list, nftables is not on the list. | Supported devices page read. |
| [Aerleon](https://aerleon.readthedocs.io/en/latest/) | Generates firewall configurations (nftables, iptables and others) from a neutral policy model. | Not used: the project writes native files once and does not keep a neutral model. The documentation does not show an import of existing configurations. | Front page read. |
| [netsim-tools, now netlab](https://blog.ipspace.net/2021/11/netsim-tools-mikrotik-vyos/) | Builds lab topologies. Release 1.0.2 added RouterOS and VyOS. | Possible tool for the lab stage. Not tested. | Announcement read. |

## Gaps

- A parser for RouterOS export files that is maintained.
- A test that sends the same packets through RouterOS and through the Debian firewall and compares the results. The
  nftables project and the Linux kernel have namespace tests, but these check one implementation only. This was seen
  in search results only; the test sources were not read.
- RouterOS CHR in a lab is a candidate for the RouterOS side of such a test. The limits of the free CHR license were
  not checked in a primary source.
