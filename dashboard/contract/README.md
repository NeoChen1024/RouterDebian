# Dashboard data contract

This document is the interface between `routerdebian-dashboard` and a front end. A front end is a set of static files
that the dashboard gives from `web-dir` ([../README.md](../README.md#page-files)). The built-in page in
[../web/](../web/) is the reference front end.

The JSON Schemas of this directory are the specification. `cargo test` checks the output of the programs against
them.

## Endpoints

| Path | Content |
|---|---|
| `/events` | Server-Sent Events. Each `data:` line is one snapshot. A line that starts with `:` is a keepalive comment. |
| `/snapshot.json` | One snapshot. After an idle period, the reply waits for the second sample, which has rates. |
| `/contract.json` | The sections of the next snapshot with their source and schema version ([contract.schema.json](contract.schema.json)). |

The dashboard accepts only GET. Other paths are files of the front end.

If the request accepts gzip (`Accept-Encoding`), the reply to `/events` has `Content-Encoding: gzip`. The stream has
no gzip trailer, because it ends only when the connection closes. A browser decodes the stream itself.

## Snapshot

The envelope is in [envelope.schema.json](envelope.schema.json):

| Member | Content |
|---|---|
| `v` | Version of the envelope: 1. |
| `host` | Host name of the router, or null. |
| `time_ms` | Time of the sample, in ms since the epoch. |
| `collector` | null if no collector is configured, else `connected` (boolean) and `error` (text or null). |
| `sections` | One member for each section that this router sends. |

Each section has `source` (`dashboard` or `collector`), `schema` (the version of its data), `time_ms`, `interval_ms`
(time since the previous sample of the section, or null if the section has no rates in this sample) and `data`.

## Sections

| Section | Source | Schema | Data |
|---|---|---|---|
| `wan` | dashboard | 1 | [sections/wan.schema.json](sections/wan.schema.json) |
| `routes` | dashboard | 1 | [sections/routes.schema.json](sections/routes.schema.json) |
| `vrrp` | dashboard | 1 | [sections/vrrp.schema.json](sections/vrrp.schema.json) |
| `interfaces` | dashboard | 1 | [sections/interfaces.schema.json](sections/interfaces.schema.json) |
| `system` | dashboard | 1 | [sections/system.schema.json](sections/system.schema.json) |
| `disks` | dashboard | 1 | [sections/disks.schema.json](sections/disks.schema.json) |
| `wireguard` | collector | 1 | [sections/wireguard.schema.json](sections/wireguard.schema.json) |
| `frr` | collector | 1 | [sections/frr.schema.json](sections/frr.schema.json) |
| `nft` | collector | 1 | [sections/nft.schema.json](sections/nft.schema.json) |

Units are in the field names (`_bps` bit/s, `_pps` packets/s, `_ms`, `_s`, `_kib`, `_percent`) or in the schema
descriptions.

## Rules for a front end

- A section can be absent: the operator disabled it, the collector is not installed, or the router does not have
  the function. Show nothing for an absent section.
- Ignore sections and members that you do not know. A new section or a new member does not change a version.
- Read `schema` before you read `data`. A higher version than the one that you know means that a member was removed
  or changed its meaning. Do not show such a section.
- A value can be null: the first sample after an idle period has no rates, and some values do not exist on every
  router.
- Scripts and styles must come from the same directory: the Content-Security-Policy is fixed.

## Rules for a change of the programs

- Add a member or a section without a version change. Add it to the schema in the same commit.
- To remove a member or to change its meaning, give the section the next schema version, and write a new schema
  file `sections/NAME.vN.schema.json`. The table above lists the version that the programs send.
- The tests in [../tests/contract.rs](../tests/contract.rs) validate a live sample, the collector sections and
  planted errors. `RD_SNAPSHOTS="FILE..." cargo test -- --ignored` validates snapshots recorded on routers.
