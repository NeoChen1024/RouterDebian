# Instructions for agents in this repository

## Content rules

- Files are in English. Use simple technical English (ASD-STE100 writing rules, at about 80 %).
- Do not write host names, user names, home paths, real IP or MAC addresses, serial numbers or account names.
  Examples use documentation ranges: `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` and `2001:db8::/32`.
  Private ranges (`10.0.0.0/8`, `fd00::/8`) are allowed in examples.
- Product names, versions and ISP names are allowed when they are part of the evidence.
- Do not copy third-party code or long quotes. Refer to it by URL and version or commit.

## Rule cards

- Every rule card has an evidence level ([rule-cards.md](skill/router-debian/references/rule-cards.md)). Do not raise
  a level without the evidence that the level needs.
- A card states the versions it was observed with. A result from another version is a new observation, not a
  confirmation.
- When a later observation contradicts a card, change the card and keep the date of each observation.
- Do not write a URL that was not opened.

## Documents

- One topic has one primary file. Link to it; do not repeat it.
- Documents describe the present state of the project. Test logs and raw data do not go into the repository.
