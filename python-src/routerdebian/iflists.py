"""Compare the interface lists of an export with the ifname sets of nftables files.

A RouterOS interface list can get its members from lines far apart in an export, and from other lists (include and
exclude). A translation that misses one member loads without an error, and the rules of the list do not match the
traffic of that interface.
"""

import re

from routerdebian.ifnames import ifname_sets, set_elements
from routerdebian.rsc import Export

RULE_MENUS = tuple(f"/{f} firewall {t}" for f in ("ip", "ipv6") for t in ("filter", "nat", "mangle", "raw"))
_COMMENT = re.compile(r'\bcomment\s+"([^"]*)"')

# RouterOS fills these lists itself; the export does not give their members.
BUILTIN_LISTS = {"all", "dynamic", "none", "static"}


def export_lists(export: Export) -> tuple[dict[str, set[str]], set[str]]:
    """The members of each interface list (with include and exclude applied), and the lists that include a built-in
    list, whose members the export does not give. Disabled entries are skipped."""
    direct: dict[str, set[str]] = {}
    include: dict[str, list[str]] = {}
    exclude: dict[str, list[str]] = {}
    for c in export.commands:
        if c.verb != "add" or c.get("disabled") == "yes":
            continue
        if c.path == "/interface list":
            name = c.get("name")
            if name:
                direct.setdefault(name, set())
                include[name] = [x for x in (c.get("include") or "").split(",") if x]
                exclude[name] = [x for x in (c.get("exclude") or "").split(",") if x]
        elif c.path == "/interface list member":
            list_name, interface = c.get("list"), c.get("interface")
            if list_name and interface:
                direct.setdefault(list_name, set()).add(interface)

    unresolved: set[str] = set()

    def members(name: str, seen: tuple[str, ...]) -> set[str]:
        if name in BUILTIN_LISTS or name in seen:
            unresolved.add(seen[0] if seen else name)
            return set()
        result = set(direct.get(name, set()))
        for other in include.get(name, []):
            result |= members(other, seen + (name,))
        for other in exclude.get(name, []):
            result -= members(other, seen + (name,))
        return result

    return {name: members(name, ()) for name in direct}, unresolved


def _norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def matches(list_name: str, set_name: str) -> bool:
    """A set has the name of the list, also with other case or separators, or with an "if" prefix or suffix."""
    n, s = _norm(list_name), _norm(set_name)
    return s in (n, "if" + n, "iflist" + n, n + "if", n + "ifs")


def compare(export: Export, names: dict[str, str], nft_texts: list[str]) -> dict:
    """For each interface list: its Debian members (through the interface map ``names``) against each nftables
    ifname set of the same name. A list member without a line in the map keeps its RouterOS name."""
    lists, unresolved = export_lists(export)
    sets: set[str] = set()
    for text in nft_texts:
        sets |= ifname_sets(text)
    elements: dict[str, set[str]] = {}
    for text in nft_texts:
        for key, value in set_elements(text, sets).items():
            elements.setdefault(key, set()).update(value)

    differ, no_set, same = [], [], 0
    for name in sorted(lists):
        if name in unresolved:
            continue
        want = {names.get(m, m) for m in lists[name]}
        keys = [k for k in elements if matches(name, k.split()[-1])]
        if not keys:
            no_set.append(name)
            continue
        for key in sorted(keys):
            have = elements[key]
            if want == have:
                same += 1
            else:
                differ.append({"list": name, "set": key, "missing": sorted(want - have), "extra": sorted(have - want)})
    rules = _rules(export, names, lists, unresolved, nft_texts, elements)
    return {
        "lists": len(lists),
        "sets_same": same,
        "differ": differ,
        "no_set": no_set,
        "unresolved": sorted(unresolved),
        "rules_same": rules["same"],
        "rules_differ": rules["differ"],
        "rules_unchecked": rules["unchecked"],
    }


def _names_in(line: str, field: str, elements: dict[str, set[str]]) -> set[str] | None:
    """The interface names of the iifname or oifname matches of one nftables rule, or None without such a match. A
    negated list can be a chain of matches ('oifname != "a" oifname != "b"'), so all matches of the rule count."""
    matches = list(re.finditer(r"\b" + field + r"\s+(?:!=\s*|==\s*)?(?:\"([^\"]*)\"|\{([^}]*)\}|@(\S+))", line))
    if not matches:
        return None
    found: set[str] = set()
    for m in matches:
        if m.group(1) is not None:
            found.add(m.group(1))
        elif m.group(2) is not None:
            found |= set(re.findall(r'"([^"]*)"', m.group(2)))
        else:
            for key, value in elements.items():
                if key.split()[-1] == m.group(3):
                    found |= value
    return found


def _rules(export, names, lists, unresolved, nft_texts, elements) -> dict:
    """Each nftables rule whose comment is the comment of a RouterOS rule with an interface list: its iifname or
    oifname names must be the members of the list of one RouterOS rule with that comment. Each line counts, because a
    translation can split one rule into an IPv4 and an IPv6 rule. A RouterOS rule with an interface instead of a list
    gives that interface as a possible match, because two rules can have the same comment."""
    lines: dict[str, list[tuple[int, int, str]]] = {}
    for i, text in enumerate(nft_texts):
        for n, line in enumerate(text.splitlines(), 1):
            m = _COMMENT.search(line)
            if m:
                lines.setdefault(m.group(1), []).append((i, n, line))
    same, differ, unchecked = 0, [], []
    for field, list_key, if_key in (
        ("iifname", "in-interface-list", "in-interface"),
        ("oifname", "out-interface-list", "out-interface"),
    ):
        expected: dict[str, list[tuple[object, set[str] | None]]] = {}
        for c in export.commands:
            if c.path not in RULE_MENUS or c.verb != "add" or c.get("disabled") == "yes" or not c.get("comment"):
                continue
            value = c.get(list_key)
            if value:
                list_name = value.lstrip("!")
                if list_name in unresolved or list_name not in lists:
                    want = None
                else:
                    want = {names.get(m, m) for m in lists[list_name]}
                expected.setdefault(c.get("comment"), []).append((c, want))
            elif c.get(if_key):
                single = c.get(if_key).lstrip("!")
                expected.setdefault(c.get("comment"), []).append((None, {names.get(single, single)}))
        for comment, rules in expected.items():
            listed = [(c, want) for c, want in rules if c is not None and want is not None]
            if not listed:
                continue
            wants = [want for _, want in rules if want is not None]
            checked = False
            for i, n, line in lines.get(comment, []):
                found = _names_in(line, field, elements)
                if found is None:
                    continue
                checked = True
                if any(found == want for want in wants):
                    same += 1
                    continue
                c, want = min(listed, key=lambda r: len(found ^ r[1]))
                differ.append(
                    {
                        "menu": c.path,
                        "line": c.line,
                        "list": c.get(list_key).lstrip("!"),
                        "field": field,
                        "nft_file": i,
                        "nft_line": n,
                        "missing": sorted(want - found),
                        "extra": sorted(found - want),
                    }
                )
            if not checked:
                unchecked.extend(
                    {"menu": c.path, "line": c.line, "list": c.get(list_key).lstrip("!"), "field": field} for c, _ in listed
                )
    return {"same": same, "differ": differ, "unchecked": unchecked}
