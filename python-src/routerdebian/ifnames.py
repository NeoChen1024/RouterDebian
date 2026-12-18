"""Check the interface names of nftables files against the interface map of a translation.

The map has one line for each RouterOS interface: the RouterOS name and the Debian name. If the two names differ, a
rule that keeps the RouterOS name matches no packet, and nft accepts it without an error, because an interface name
is a string match.
"""

import re

# A name list: one quoted name, or a brace list whose quoted strings are the names (also the keys of a verdict map).
_VALUE = r'(?:"([^"]*)"|\{([^}]*)\})'
_MATCH = re.compile(r"\b(?:iifname|oifname|iif|oif)\s+(?:!=\s*|==\s*)?(?:vmap\s+)?" + _VALUE)
_DEVICES = re.compile(r"\bdevices\s*=\s*" + _VALUE)
_SET = re.compile(r"\b(?:set|map)\s+(\S+)\s*\{")
_QUOTED = re.compile(r'"([^"]*)"')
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


def nft_ifnames(text: str) -> list[tuple[str, int]]:
    """The interface names in an nftables file, with their line numbers: the names of iifname, oifname, iif, oif and
    flowtable devices, and the elements of the sets and maps whose type has ifname."""
    text = _COMMENT.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)
    text = "\n".join(line if not line.lstrip().startswith("#") else "" for line in text.split("\n"))

    def line_of(pos: int) -> int:
        return text.count("\n", 0, pos) + 1

    found = []
    for pattern in (_MATCH, _DEVICES):
        for m in pattern.finditer(text):
            if m.group(1) is not None:
                found.append((m.group(1), line_of(m.start(1))))
            else:
                found.extend((q.group(1), line_of(m.start(2) + q.start())) for q in _QUOTED.finditer(m.group(2)))
    for m in _SET.finditer(text):
        body_start = m.end()
        body = text[body_start : _block_end(text, body_start)]
        type_line = re.search(r"\btype\s+([^;\n]*)", body)
        if not type_line or "ifname" not in type_line.group(1):
            continue
        elements = re.search(r"\belements\s*=\s*\{", body)
        if elements:
            start = elements.end()
            inner = body[start : _block_end(body, start) - 1]
            found.extend((q.group(1), line_of(body_start + start + q.start())) for q in _QUOTED.finditer(inner))
    return sorted(set(found), key=lambda x: (x[1], x[0]))


def check(names: dict[str, str], nft_texts: list[tuple[str, str]], known: list[str]) -> dict:
    """Names that are a RouterOS name with another Debian name, and names that are not a Debian name of the map or in
    ``known``. A name that ends with "*" is a prefix (an nftables wildcard): it is correct if a Debian name starts
    with it."""
    debian = set(names.values()) | set(known)
    renamed: dict[str, dict] = {}
    unknown: dict[str, dict] = {}
    count = 0
    for file_name, text in nft_texts:
        for name, line in nft_ifnames(text):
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
