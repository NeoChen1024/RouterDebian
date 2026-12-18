# RouterDebian

RouterDebian helps an operator move a router from MikroTik RouterOS to Debian in one migration. A language model agent
uses it as a skill. After the cutover, the Debian files are the only source of truth.

Status: draft. The rule cards come from one migration (RouterOS 7.25.3 to Debian 13, December 2026). The export parser
is tested against RouterOS 7.25.3. The case generator makes cases for the filter menus. The lab compares the rule
counters of RouterOS and of a Debian router with nftables for these cases.

## Scope

- One migration, one direction. The project does not generate RouterOS configuration and does not keep a model of the
  router after the cutover.
- The target is Debian stable with plain Debian tools: ifupdown, nftables, FRR, keepalived, pppd, dhcpcd and dnsmasq.
  Other tools are possible when a rule card says why.
- The output is native configuration that a person can read and change. Linux functions that RouterOS does not have
  (nftables sets and maps, flowtables, systemd dependencies, dhcpcd hooks) are allowed and expected.

## Method

1. Inventory: read the RouterOS export and list each function with its intent.
2. Translation: map each function to a Debian component. The rule cards give the known semantic differences.
3. Verification: static checks, a lab, a shadow run next to the production router, a gated cutover with a rollback
   path, and failover tests.
4. After the cutover: run the checks again after each reboot and keep RouterOS as VRRP backup, if one is available.

The agent does the reading, the writing and the planning. A person approves each change to a real device.

## Layout

| Path | Content |
|---|---|
| `skill/router-debian/SKILL.md` | The skill: process and safety rules for the agent. |
| `skill/router-debian/references/process.md` | The migration stages, with their entry and exit conditions. |
| `skill/router-debian/references/rule-cards.md` | The format and the evidence levels of a rule card. |
| `skill/router-debian/references/rules/` | Rule cards, one file for each area. |
| `skill/router-debian/references/checks.md` | Checks before the cutover, after each boot and after a failover. |
| `docs/prior-art.md` | Existing tools that were examined, and what the project takes from them. |
| `docs/unknowns.md` | Open questions about the behaviour of RouterOS and Debian, with the test that can decide each. |
| `docs/differential-test.md` | The test that compares RouterOS and Debian on the same packets, in VMs. |
| `docs/roadmap.md` | The milestones of the project and their completion conditions. |
| `lab/` | Scripts that build the VMs of the differential test, and the scripts that send the cases and compare the results. |
| `python-src/routerdebian/` | Python package: the export parser (`rsc.py`), the case generator (`cases.py`) and the `routerdebian` command. |
| `third-party.lock` | SHA-256 and source URL of the external files of the lab. |
| `tests/` | Tests, and fixtures recorded from a lab RouterOS router (`tests/fixtures/capture.sh`). |

## Use

Link the skill directory into the skill directory of the agent, for example:

```sh
ln -s "$PWD/skill/router-debian" ~/.claude/skills/router-debian
```

The parser reads a RouterOS export (default, `terse` or `verbose` mode) and writes its commands as JSON. It keeps
the order of the commands and does not interpret the menus. If the export has a construct that the recorded exports do
not have, the parser stops with the line number.

```sh
uv venv && uv pip install -e .
.venv/bin/routerdebian parse --indent 2 export.rsc > export.json
```
