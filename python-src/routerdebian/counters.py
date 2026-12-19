"""Check that each nftables rule with a counter has a comment, and that the comment is unique in its chain.

routerdebian-dashboard names a counter by the comment of its rule. A reload can give the rule a new handle, but the
comment stays, so the comment also joins the counter values from before and after a reload. A "# text" line comment
of the file does not count: nft drops it when it loads the file.
"""

import re

from routerdebian.ifnames import _TABLE, _block_end

_CHAIN = re.compile(r"\bchain\s+(\S+)\s*\{")
_ADD_RULE = re.compile(r"^\s*(?:add|insert)\s+rule\s+(?:(ip|ip6|inet|arp|bridge|netdev)\s+)?(\S+)\s+(\S+)\s+(.*)$")
# nftables has no escape in a quoted string, so a comment ends at the next double quote.
_COMMENT = re.compile(r'\bcomment\s+"([^"]*)"')
_COUNTER = re.compile(r"\bcounter\b")
_QUOTED = re.compile(r'"[^"]*"')
# Statements of a chain body that are not rules.
_CHAIN_PROPERTY = re.compile(r"^(type|policy|comment|devices|priority)\b")


def _strip_line_comment(line: str) -> str:
    """The line without a "# ..." comment. A # in a quoted string stays."""
    quoted = False
    for i, ch in enumerate(line):
        if ch == '"':
            quoted = not quoted
        elif ch == "#" and not quoted:
            return line[:i]
    return line


def _statements(body: str, first_line: int) -> list[tuple[int, str]]:
    """Statements of a chain body with their line numbers. A statement ends at a newline or a semicolon outside braces
    and quotes; an anonymous set can span lines."""
    out = []
    current, start, depth = "", first_line, 0
    for n, raw in enumerate(body.split("\n")):
        line = _strip_line_comment(raw)
        if line.rstrip().endswith("\\"):
            line = line.rstrip()[:-1]
        quoted = False
        for ch in line:
            if ch == '"':
                quoted = not quoted
            if not quoted and ch == "{":
                depth += 1
            elif not quoted and ch == "}":
                depth -= 1
            if ch == ";" and not quoted and depth == 0:
                if current.strip():
                    out.append((start, current.strip()))
                current, start = "", first_line + n
                continue
            if not current.strip():
                start = first_line + n
            current += ch
        if depth == 0 and not raw.rstrip().endswith("\\"):
            if current.strip():
                out.append((start, current.strip()))
            current = ""
        else:
            current += " "
    if current.strip():
        out.append((start, current.strip()))
    return out


def counter_rules(text: str) -> list[dict]:
    """Rules with a counter statement: table, chain, line, comment (or None) and rule text."""
    rules = []

    def add(table: str, chain: str, line: int, statement: str) -> None:
        # The word "counter" in a quoted string, for example in a comment, is not a counter statement.
        unquoted = _QUOTED.sub('""', statement)
        if _CHAIN_PROPERTY.match(unquoted) or not _COUNTER.search(unquoted):
            return
        m = _COMMENT.search(statement)
        rules.append({"table": table, "chain": chain, "line": line, "comment": m.group(1) if m else None, "rule": statement})

    for t in _TABLE.finditer(text):
        table = f"{t.group(1) or 'ip'} {t.group(2)}"
        table_end = _block_end(text, t.end())
        for c in _CHAIN.finditer(text, t.end(), table_end):
            chain_end = _block_end(text, c.end())
            body = text[c.end() : chain_end - 1]
            first_line = text.count("\n", 0, c.end()) + 1
            for line, statement in _statements(body, first_line):
                add(table, c.group(1), line, statement)
    for n, raw in enumerate(text.split("\n"), 1):
        m = _ADD_RULE.match(_strip_line_comment(raw))
        if m:
            add(f"{m.group(1) or 'ip'} {m.group(2)}", m.group(3), n, m.group(4).strip())
    return rules


def check(nft_texts: list[tuple[str, str]]) -> dict:
    """Problems of the counter rules of all files: a rule without a comment, and a comment that two rules of one chain
    have. ``nft_texts`` holds (file name, text)."""
    rules = []
    for name, text in nft_texts:
        rules += [dict(r, file=name) for r in counter_rules(text)]
    problems = [dict(r, problem="no comment") for r in rules if r["comment"] is None]
    seen: dict[tuple[str, str, str], dict] = {}
    for r in rules:
        if r["comment"] is None:
            continue
        key = (r["table"], r["chain"], r["comment"])
        if key in seen:
            problems.append(dict(r, problem=f"same comment as line {seen[key]['line']} of {seen[key]['file']}"))
        else:
            seen[key] = r
    return {"counter_rules": len(rules), "problems": problems}
