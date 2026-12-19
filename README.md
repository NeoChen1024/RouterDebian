# RouterDebian

RouterDebian is a set of tools for a router that runs Debian. It has two uses:

- The migration of a router from MikroTik RouterOS to Debian, in one step. A language model agent does the work with
  the skill of this repository, and a person supervises it. After the cutover, the Debian files are the only source
  of truth.
- The live monitoring of the Debian router with a web dashboard.

The repository has four parts:

- **The skill** ([skill/router-debian/](skill/router-debian/SKILL.md)): the process, the safety rules, rule cards with
  known semantic differences and traps, a question template for the inventory, and scripts for the fixed procedures.
- **Tools** ([python-src/routerdebian/](python-src/routerdebian/)): a parser for RouterOS exports, a generator of
  firewall test cases, and checks of a translation.
- **A lab** ([lab/](lab/README.md)): VMs that compare RouterOS and Debian on the same packets, and that hold a target
  for trial migrations.
- **A dashboard** ([dashboard/](dashboard/README.md)): a read-only web page with the live state of the Debian router.
  It is separate from the skill. It keeps no history and sends no alarms. For these, install an SNMP agent on the
  router and use a network management system.

[![The dashboard page with example data](dashboard/demo/dashboard.png)](dashboard/demo/dashboard.png)

The picture shows the dashboard with example data, not with the data of a real router
([dashboard/demo/](dashboard/demo/README.md)).

## Status

- In the lab, an agent with a low-cost model (DeepSeek V4.1 Flash) migrated the example export from RouterOS 7.25.3 to
  Debian 13. Three trials on one revision of the skill passed: the inventory, the translation, the deployment, a reboot
  and the checks ([roadmap](docs/roadmap.md), milestone M1).
- The rule cards come from one router. A second, different export was not tried yet (milestone M4).
- The work on the inventory questions continues (milestone M2).

## Safety

The skill changes routers. Read [SKILL.md](skill/router-debian/SKILL.md) before you use it.

- The skill expects a person to watch the agent and to approve each change to a production device.
- The skill tells the agent to keep each secret in its own file and never to print it, so that secrets do not reach
  the language model.
- On the router, each change of the firewall, the addresses or the routes runs with an automatic rollback
  (`rollback-apply`), unless the operator waives this for a device with a console path.
- The software comes without warranty ([LICENSE](LICENSE)). Test a translation in a lab or next to the production
  router before the cutover.

## Scope

- One migration, one direction. The project does not generate RouterOS configuration and does not keep a model of the
  router after the cutover.
- The target is Debian stable with plain Debian tools, for example ifupdown, nftables, FRR, keepalived, pppd and
  dhcpcd. Other tools are possible when a rule card says why.
- The output is native configuration that a person can read and change. Linux functions that RouterOS does not have
  (nftables sets and maps, flowtables, systemd dependencies, dhcpcd hooks) are allowed and expected.

## Method

1. Inventory: ask the goals and the constraints, read the RouterOS export, list each function with its intent, and
   ask the operator the open decisions ([template](skill/router-debian/templates/questions.md)).
2. Translation: map each function to a Debian component. The rule cards give the known semantic differences.
3. Verification: static checks, a lab, a shadow run next to the production router, a gated cutover with a rollback
   path, and failover tests.
4. After the cutover: run the checks again after each reboot, and keep RouterOS as the VRRP backup if the design
   has one.

## Use

### The skill

Link the skill directory into the skill directory of the agent. For Claude Code:

```sh
ln -s "$PWD/skill/router-debian" ~/.claude/skills/router-debian
```

Other agents that read skills in this format can use the same directory. Before the first change, the agent installs
the scripts of [skill/router-debian/scripts/](skill/router-debian/scripts/) on the router.

### The tools

Python 3.11 or later. With uv:

```sh
uv venv && uv pip install -e .
```

| Command | Use |
|---|---|
| `routerdebian parse EXPORT` | Write the commands of an export as JSON, in their order. |
| `routerdebian cases EXPORT` | Make the test cases of the firewall filter rules ([differential-test.md](docs/differential-test.md)). |
| `routerdebian comments EXPORT NFT...` | List the filter rule comments that the nftables files do not have. |
| `routerdebian ifnames MAP NFT...` | List the interface names of the nftables files that are not in the interface map. |
| `routerdebian iflists EXPORT MAP NFT...` | List the interface list members that the nftables sets and rules lost or added. |
| `routerdebian counters NFT...` | List the rules with a counter that have no comment, or a comment that another rule of the chain has. |

If an export has a construct that the recorded exports do not have, the parser stops with the line number.

## Layout

| Path | Content |
|---|---|
| `skill/router-debian/SKILL.md` | The skill: the safety rules, the stages and the tools. |
| `skill/router-debian/references/` | The stages (`process.md`), the checks (`checks.md`) and the rule cards (`rules/`). |
| `skill/router-debian/templates/` | The question template of the inventory. |
| `skill/router-debian/scripts/` | `rollback-apply`, `deploy-manifest` and `boot-check`, for the router. |
| `python-src/routerdebian/` | The `routerdebian` command and its modules. |
| `tests/` | Unit tests, and fixtures recorded from a lab RouterOS router (`tests/fixtures/capture.sh`). |
| `lab/` | The scripts that build the lab VMs, send the test cases and compare the results. |
| `dashboard/` | `routerdebian-dashboard` and `routerdebian-collector`, in Rust, with example systemd units. |
| `examples/` | Sanitized real exports ([examples/README.md](examples/README.md)). |
| `docs/` | The differential test, the roadmap, open questions about behaviour, and prior art. |
| `third-party.lock` | SHA-256 and source URL of the external files of the lab. |

## Contributing

[AGENTS.md](AGENTS.md) has the rules for each change, by a person or by an agent: the language of the documents, the
evidence levels of the rule cards, and the checks to run before a commit.

## License

MIT ([LICENSE](LICENSE)). MikroTik, RouterOS and Debian are trademarks of their owners. This project is not affiliated
with them.
