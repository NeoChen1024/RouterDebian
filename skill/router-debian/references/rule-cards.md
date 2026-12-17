# Rule cards: format and evidence levels

A rule card records one difference between RouterOS and Debian, or one trap on the Debian side. It tells the agent
what to do and how to check it.

## Format

```markdown
## AREA-NN: short title

- Applies to: the RouterOS object or the Debian component.
- Observation: what the software does. Facts only.
- Rule: what to do in a migration.
- Check: the command that shows the state.
- Evidence: level, versions, date, method.
```

A card that a cutover step observed names the cutover design of that migration
([process.md](process.md#cutover-designs)). The `prod` observations of December 2026 come from the parallel design.
With another design, such a card is a lead: observe it again.

The identifier does not change when the card changes. A removed card keeps its identifier with the text "Removed" and
the reason.

## Evidence levels

| Level | Meaning |
|---|---|
| `recalled` | Known from memory or from an older project record, not read or tested again. Research it before you rely on it. |
| `read` | Read in a manual, a man page or a source file. The card names the document and its version. |
| `lab` | Seen in a test outside the production network: a namespace, a lab VLAN or a lab device. |
| `prod` | Seen on a production router, in normal operation, a cutover or a failover test. |

A card can have more than one level, each with its own versions and date. A level from one version does not apply to
another version without a new test.
