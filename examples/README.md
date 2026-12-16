# Examples

The files in this directory are real RouterOS exports. `lab/sanitize-export.py` changed their addresses, keys,
identifiers and names (see its docstring), and the owner of each router read the copy.

| File | RouterOS | Contents |
|---|---|---|
| `home-router-1.rsc` | 7.25.3 | A home router with 8 VLANs on one trunk, two PPPoE uplinks, WireGuard, GRE, VRRP, BGP and OSPF |

- The structure, the rule order, the comments and the line numbers are those of the real export.
- The addresses are not documentation ranges, so that a language model sees a configuration that looks real.
- Use an example as the input of a trial translation or of `routerdebian cases`. Do not use it on a real network.
