"""Check the interface names of nftables files against the interface map of a translation.

The map has one line for each RouterOS interface: the RouterOS name and the Debian name. If the two names differ, a
rule that keeps the RouterOS name matches no packet, and nft accepts it without an error, because an interface name
is a string match.
"""

import re

# A name list: one quoted name, a variable, or a brace list whose quoted strings and variables are the names (also
# the keys of a verdict map).
_VALUE = r'(?:"([^"]*)"|\{([^}]*)\}|\$([\w-]+))'
_MATCH = re.compile(r"\b(?:iifname|oifname|iif|oif)\s+(?:!=\s*|==\s*)?(?:vmap\s+)?" + _VALUE)
_DEVICES = re.compile(r"\bdevices\s*=\s*" + _VALUE)
_DEFINE = re.compile(r"\bdefine\s+([\w-]+)\s*=\s*(\{[^}]*\}|\"[^\"]*\")")
_SET = re.compile(r"\b(?:set|map)\s+(\S+)\s*\{")
_TYPE = re.compile(r"\b(?:type|typeof)\s+([^;\n]*)")
_ELEMENTS = re.compile(r"\belements\s*=\s*\{")
_ADD_ELEMENT = re.compile(r"\badd\s+element\s+([^{\n]*?)\s*\{([^}]*)\}")
_QUOTED = re.compile(r'"([^"]*)"')
_VARIABLE = re.compile(r"\$([\w-]+)")
_COMMENT = re.compile(r'\bcomment\s+"[^"]*"')


def read_map(text: str) -> dict[str, str]:
    """RouterOS name to Debian name, from the lines "ROUTEROS DEBIAN" of the map. Blank lines and # lines are skipped."""
    names = {}
    for line in text.splitlines():
        fields = line.split()
        if len(fields) >= 2 and not fields[0].startswith("#"):
            names[fields[0]] = fields[1]
    return names


def _block_end(text: str, start: int) -> int:
    """The index after the brace that closes the brace before ``start``."""
    depth = 1
    i = start
    while i < len(text) and depth:
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
        i += 1
    return i


def _clean(text: str) -> str:
    """The text without comments and # lines, with the same line numbers."""
    text = _COMMENT.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)
    return "\n".join(line if not line.lstrip().startswith("#") else "" for line in text.split("\n"))


def ifname_sets(text: str) -> set[str]:
    """The names of the sets and maps whose type or typeof has ifname (also iifname and oifname)."""
    text = _clean(text)
    found = set()
    for m in _SET.finditer(text):
        body = text[m.end() : _block_end(text, m.end())]
        declared = _TYPE.search(body)
        if declared and "ifname" in declared.group(1):
            found.add(m.group(1))
    return found


_TABLE = re.compile(r"\btable\s+(?:(ip|ip6|inet|arp|bridge|netdev)\s+)?(\S+)\s*\{")


def _collect(text: str, sets: set[str] | None) -> tuple[list[tuple[str, int]], dict[str, set[str]]]:
    """The interface names with their lines, and the elements of each ifname set, keyed "FAMILY TABLE SET"."""
    text = _clean(text)
    sets = ifname_sets(text) | (sets or set())

    def line_of(pos: int) -> int:
        return text.count("\n", 0, pos) + 1

    tables = []
    for m in _TABLE.finditer(text):
        tables.append((m.end(), _block_end(text, m.end()), f"{m.group(1) or 'ip'} {m.group(2)}"))

    def table_at(pos: int) -> str:
        inside = [t for t in tables if t[0] <= pos < t[1]]
        return inside[-1][2] if inside else "?"

    defines: dict[str, list[tuple[str, int]]] = {}
    for m in _DEFINE.finditer(text):
        defines[m.group(1)] = [(q.group(1), line_of(m.start(2) + q.start())) for q in _QUOTED.finditer(m.group(2))]

    found: list[tuple[str, int]] = []
    per_set: dict[str, set[str]] = {}

    def add_list(inner: str, offset: int, key: str | None = None) -> None:
        names = [(q.group(1), line_of(offset + q.start())) for q in _QUOTED.finditer(inner)]
        for v in _VARIABLE.finditer(inner):
            names.extend(defines.get(v.group(1), [("$" + v.group(1), line_of(offset + v.start()))]))
        found.extend(names)
        if key is not None:
            per_set.setdefault(key, set()).update(n for n, _ in names)

    for pattern in (_MATCH, _DEVICES):
        for m in pattern.finditer(text):
            if m.group(1) is not None:
                found.append((m.group(1), line_of(m.start(1))))
            elif m.group(2) is not None:
                add_list(m.group(2), m.start(2))
            else:
                add_list("$" + m.group(3), m.start(3) - 1)
    for m in _SET.finditer(text):
        if m.group(1) not in sets:
            continue
        key = f"{table_at(m.start())} {m.group(1)}"
        per_set.setdefault(key, set())
        body_start = m.end()
        body = text[body_start : _block_end(text, body_start)]
        elements = _ELEMENTS.search(body)
        if elements:
            start = elements.end()
            add_list(body[start : _block_end(body, start) - 1], body_start + start, key)
    for m in _ADD_ELEMENT.finditer(text):
        words = m.group(1).split()
        if words and words[-1] in sets:
            family = words[0] if len(words) == 3 else "ip"
            key = f"{family} {words[-2]} {words[-1]}" if len(words) >= 2 else f"? {words[-1]}"
            add_list(m.group(2), m.start(2), key)
    return found, per_set


def nft_ifnames(text: str, sets: set[str] | None = None) -> list[tuple[str, int]]:
    """The interface names in an nftables file, with their line numbers: the names of iifname, oifname, iif, oif and
    flowtable devices, the elements of the sets and maps whose type has ifname, and the elements that ``add
    element`` puts into such a set. ``sets`` gives more set names of that kind, for example from another file. A
    variable gives the names of its ``define``, with the line of the define."""
    return sorted(set(_collect(text, sets)[0]), key=lambda x: (x[1], x[0]))


def set_elements(text: str, sets: set[str] | None = None) -> dict[str, set[str]]:
    """The elements of each set or map whose type has ifname, keyed "FAMILY TABLE SET"."""
    return _collect(text, sets)[1]


def check(names: dict[str, str], nft_texts: list[tuple[str, str]], known: list[str]) -> dict:
    """Names that are a RouterOS name with another Debian name, and names that are not a Debian name of the map or in
    ``known``. A name that ends with "*" is a prefix (an nftables wildcard): it is correct if a Debian name starts
    with it."""
    debian = set(names.values()) | set(known)
    renamed: dict[str, dict] = {}
    unknown: dict[str, dict] = {}
    count = 0
    sets: set[str] = set()
    for _, text in nft_texts:
        sets |= ifname_sets(text)
    for file_name, text in nft_texts:
        for name, line in nft_ifnames(text, sets):
            count += 1
            where = {"file": file_name, "line": line}
            if name.endswith("*"):
                if any(d.startswith(name[:-1]) for d in debian):
                    continue
            elif name in debian:
                continue
            if name in names and names[name] != name:
                renamed.setdefault(name, {"name": name, "debian": names[name], "places": []})["places"].append(where)
            else:
                unknown.setdefault(name, {"name": name, "places": []})["places"].append(where)
    return {"names": count, "routeros_names": list(renamed.values()), "unknown": list(unknown.values())}
