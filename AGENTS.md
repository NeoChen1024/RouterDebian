# Instructions for agents in this repository

## Content rules

- Files are in English. Use simple technical English (ASD-STE100 writing rules, at about 80 %).
- Do not write host names, user names, home paths, real IP or MAC addresses, serial numbers or account names.
  Examples use documentation ranges: `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` and `2001:db8::/32`.
  Private ranges (RFC 1918 and `fd00::/8`) are allowed in examples and as lab defaults.
- A lab address range is a parameter, because another site can use the same range on its LAN. The operator sets it
  to a range that the local network does not use.
- Product names, versions and ISP names are allowed when they are part of the evidence.
- Do not copy third-party code or long quotes. Refer to it by URL and version or commit.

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
- The reference values of a test come from a RouterOS router, not from the parser. Record a new fixture with
  `tests/fixtures/capture.sh` on a lab router that has a lab-only SSH key.

## Documents

- One topic has one primary file. Link to it; do not repeat it.
- Documents describe the present state of the project. Test logs and raw data do not go into the repository.
