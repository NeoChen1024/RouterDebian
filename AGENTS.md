# Instructions for agents in this repository

## Content rules

- Files are in English. Use simple technical English (ASD-STE100 writing rules, at about 80 %).
- Do not write host names, user names, home paths, real IP or MAC addresses, serial numbers or account names.
  Examples use documentation ranges: `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` and `2001:db8::/32`.
  Private ranges (RFC 1918 and `fd00::/8`) are allowed in examples and as lab defaults.
- Exception: an export in [examples/](examples/README.md) can have addresses outside these ranges. Such an export is a
  real export that `lab/sanitize-export.py` changed and that the owner of the router read. Do not add an export to
  `examples/` without these two steps.
- A lab address range is a parameter, because another site can use the same range on its LAN. The operator sets it
  to a range that the local network does not use.
- Product names, versions and ISP names are allowed when they are part of the evidence.
- Exception: `LICENSE` names the copyright holder.
- Do not copy third-party code or long quotes. Refer to it by URL and version or commit.

## Sources of truth

Use the sources in this order. A lower source cannot overrule a higher source.

1. The behaviour of the software, seen on the version in question: on a lab router or VM, or on a production
   router. RouterOS is closed source, so this is the only primary source for RouterOS.
2. The source code and the man pages of the Debian version in use.
3. Documents: the MikroTik manual, the Debian documents, RFCs.
4. Other tools, other translations, articles and memory. They find cases to examine. Their agreement does not decide
   a case.

If two sources disagree, do not select one silently. Add the case to `docs/discrepancies.md` with both statements and
their versions, then use the higher source. Create that file with its first case.

## Evidence

- A statement about RouterOS, Linux or a Debian package has an evidence level of
  [rule-cards.md](skill/router-debian/references/rule-cards.md#evidence-levels): `recalled`, `read`, `lab` or `prod`.
  This applies to documents, code comments and lab files. Give the version, and the document or the method.
- Code does not use a `recalled` value as a fact. Put the value into `docs/unknowns.md`, with the test that can
  decide it, or do the test.
- Do not write a value that only looks correct.
- Apply these rules to a text when it is written or next changed.

## Rule cards

- Every rule card has an evidence level ([rule-cards.md](skill/router-debian/references/rule-cards.md)). Do not raise
  a level without the evidence that the level needs.
- A card states the versions it was observed with. A result from another version is a new observation, not a
  confirmation.
- When a later observation contradicts a card, change the card and keep the date of each observation.
- Do not write a URL that was not opened.

## Python

- The package is in `python-src/routerdebian/`. `requirements.txt` is the only dependency list. Use minimum versions
  and no lockfile.
- Use the repository-root `.venv`, managed by uv. Format with Black and isort at 132 columns.
- Commands use Click. JSON output goes to stdout; progress and errors go to stderr.
- Run the tests with `.venv/bin/python -m unittest discover -s tests`.
- Record a new fixture with `tests/fixtures/capture.sh` on a lab router that has a lab-only SSH key.

## Rust

- The dashboard is in `dashboard/`. `dashboard/Cargo.toml` is its dependency list, with minimum versions.
  `dashboard/Cargo.lock` is committed, because the dashboard is a program.
- Install the toolchain with rustup. `rust-version` in `Cargo.toml` is the oldest version that was seen to build.
- Format with rustfmt at 132 columns (`dashboard/rustfmt.toml`). Clippy warnings are errors.
- Neither dashboard program starts another program. `routerdebian-dashboard` needs no capability.
  `routerdebian-collector` has CAP_NET_ADMIN only, opens no network socket and reads nothing from its connection.
  Keep these properties.
- Build the binary for a router with a musl target, so that it does not depend on the glibc version of the router.
- The data contract is in `dashboard/contract/`. A change of a section changes its JSON Schema in the same commit; a
  removed member or a member with a new meaning needs the next schema version (`dashboard/contract/README.md`).

## Build and verification

| Change | Run before the commit |
|---|---|
| A Python file or a test | The unit tests, and `black --check` and `isort --check` on `python-src`, `tests` and `lab` |
| The case generator (`cases.py`) | Also the check on `rd-chr` ([lab/README.md](lab/README.md#check-of-the-case-generator)) |
| A lab script that sends cases, reads counters or compares results, or a lab firewall file | Also the run on `rd-chr` and on `rd-deb`, the comparison, and a negative control (see "Tests") |
| A Rust file of `dashboard/` | `cargo fmt --check`, `cargo clippy --all-targets -- -D warnings` and `cargo test` in `dashboard/`. For a change to the samples, also `lab/dashboard-check.py` on a lab router, `lab/wireguard-check.py` for the WireGuard section, `lab/frr-check.py` for the FRR section, and `lab/nft-check.py` for the nft section |
| A lab build script | `sh -n`. A full build needs the removal of the lab VMs ([lab/README.md](lab/README.md#start-again)) |
| A rule card | The evidence that its level needs |

- State in the commit message which rows you ran. Do not state a result that you did not see.
- If a row did not run, the commit message says so.

## Tests

- An expected result comes from a different implementation or from recorded data: a RouterOS router, a Debian VM,
  or a published value. It does not come from the code under test.
- Two parts of this repository can have the same error. Their agreement is not evidence that one of them is correct.
  For example, the case generator and the lab check do not share a model of the rules: the router counters are the
  reference.
- A regression test must fail without its fix. Make sure of this before the commit.
- Do not change a test to make it pass, unless the test is wrong. Then give the source that shows the error.
- Do not add a special case for the input of a test.
- A change to a comparison or a check needs a negative control: put errors into a copy of the input, and run the
  check on it. Report each planted error that the check does not find.

## Lab and outside effects

- Work only on the lab VMs and the lab networks of [lab/](lab/README.md). The lab VMs are disposable: a change to
  them needs no permission.
- Do not change other VMs, other networks, or the netfilter settings of the host.
- A connection to a production router or a write to a real network needs the permission of the owner in that
  session.
- Automatic tests do not use an outside network.

## Third-party files

- Images, packages and manuals stay out of the repository.
- `third-party.lock` has the SHA-256, the source URL and the local name of each external file that the lab uses.
  `lab/build.sh` checks the files against it.
- A new version of a file gets a new line. Write only a URL that you opened.

## Documents

- One topic has one primary file. Link to it; do not repeat it.
- Documents describe the present state of the project. Test logs and raw data do not go into the repository.
- Documents do not keep a list of design decisions. The reason for a change goes into the commit message.

## Commit messages

- The subject has the form `type(scope): summary`, in the imperative mood, with no period at the end. Types:
  `feat`, `fix`, `docs`, `test`, `refactor` and `chore`. Use `chore` for repository settings and tool configuration.
  The scope is a part of the repository, for example `rsc`, `cases`, `lab`, `skill`, `agents` or `repo`.
- The body tells why, and which rows of "Build and verification" ran.
