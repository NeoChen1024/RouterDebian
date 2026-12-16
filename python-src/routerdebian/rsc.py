"""Parser for the output of the RouterOS ``/export`` command.

The grammar comes from exports of RouterOS 7.25.3 (CHR) in the default, ``terse`` and ``verbose`` modes, and from the
values that the same router reports with ``:serialize to=json [... print as-value]``. The fixtures in
``tests/fixtures`` record both. A construct that these exports do not contain is a parse error, not a guess.

The parser keeps the commands in their order and does not interpret the menus.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# The verbs in exports of 7.25.3. A menu word never has these names, so the first of them ends the menu path.
VERBS = frozenset({"add", "set"})

# Single-character escapes in quoted strings, as observed in exports. Control characters and bytes above 0x7E are
# written as two upper-case hex digits ("\07", "\C3\A9"), so "\a", "\b" and similar forms do not occur.
_ESCAPES = {'"': '"', "\\": "\\", "$": "$", "?": "?", "_": " ", "t": "\t", "r": "\r", "n": "\n"}
_HEX = "0123456789ABCDEF"
_MENU_WORD = re.compile(r"[a-z0-9][a-z0-9-]*\Z")
# Items after "set" in verbose exports: a name ("clientid_duid") or an internal id ("*0" in /ppp profile).
# Quoted names were not observed.
_ITEM = re.compile(r"(\*[0-9A-F]+|[A-Za-z0-9_][A-Za-z0-9_.-]*)\Z")
# Attribute names. Verbose exports write an attribute that has no value as "!name", for example
# "!forced-mac-address" in /interface vlan and "!to-addresses" in /ip firewall nat.
_KEY = re.compile(r"[!.]?[a-z0-9][a-z0-9.-]*\Z")
_VERSION = re.compile(r"# .* by RouterOS (\S+)\Z")
# Each continuation line of a wrapped command starts with exactly this indentation.
_INDENT = "    "


class ExportParseError(ValueError):
    """The export holds a construct that the parser does not know."""

    def __init__(self, line: int, message: str):
        super().__init__(f"line {line}: {message}")
        self.line = line


@dataclass
class Command:
    """One command of an export, for example ``add chain=forward action=accept`` in ``/ip firewall filter``."""

    line: int
    path: str
    verb: str
    # Items that a "set" changes: the attributes of "[ find ... ]", or None if the command has no selector.
    selector: dict[str, str] | None
    # The item that a "set" changes in a verbose export: a name ("ftp" in "set ftp disabled=no") or an internal id
    # ("*0"). None if the command has no item.
    item: str | None
    # Attributes in their export order. A bare word (for example "fib") has the value None.
    args: list[tuple[str, str | None]]
    # Comment lines ("# ...") directly above the command, in the same menu.
    notes: list[str] = field(default_factory=list)

    def get(self, key: str, default: str | None = None) -> str | None:
        for k, v in self.args:
            if k == key:
                return v
        return default

    def to_json(self) -> dict:
        return {
            "line": self.line,
            "path": self.path,
            "verb": self.verb,
            "selector": self.selector,
            "item": self.item,
            "args": [[k, v] for k, v in self.args],
            "notes": self.notes,
        }


@dataclass
class Export:
    routeros_version: str | None
    header: list[str]
    commands: list[Command]
    # Comment lines in a menu that no command follows, as (line, path, text).
    menu_notes: list[tuple[int, str, str]]

    def menu(self, path: str) -> list[Command]:
        return [c for c in self.commands if c.path == path]

    def to_json(self) -> dict:
        return {
            "routeros_version": self.routeros_version,
            "header": self.header,
            "commands": [c.to_json() for c in self.commands],
            "menu_notes": [list(n) for n in self.menu_notes],
        }


def _logical_lines(text: str) -> list[tuple[int, str]]:
    """Join wrapped lines. A physical line that ends with a backslash continues on the next line.

    Inside a quoted string a literal backslash is written as two backslashes, and a string cannot end at a line end
    without its closing quote. So a final backslash is always a continuation mark. A space at the start of a
    continuation is written as the escape "\\_", so the indentation can be removed without loss.
    """
    physical = text.replace("\r\n", "\n").split("\n")
    if physical and physical[-1] == "":
        physical.pop()
    result: list[tuple[int, str]] = []
    i = 0
    while i < len(physical):
        start = i + 1
        line = physical[i]
        i += 1
        if line.startswith("#"):
            result.append((start, line))
            continue
        parts = []
        while line.endswith("\\"):
            parts.append(line[:-1])
            if i >= len(physical):
                raise ExportParseError(start, "the export ends inside a wrapped command")
            line = physical[i]
            if not line.startswith(_INDENT) or line[len(_INDENT) :].startswith(" "):
                raise ExportParseError(i + 1, f"a continuation line must start with {len(_INDENT)} spaces")
            line = line[len(_INDENT) :]
            i += 1
        parts.append(line)
        result.append((start, "".join(parts)))
    return result


def _split_tokens(line_no: int, text: str) -> list[str]:
    """Split a logical line at the spaces that are outside quoted strings. Quotes and escapes stay in the tokens."""
    tokens: list[str] = []
    current: list[str] = []
    in_string = False
    i = 0
    while i < len(text):
        ch = text[i]
        if in_string:
            current.append(ch)
            if ch == "\\":
                if i + 1 >= len(text):
                    raise ExportParseError(line_no, "a backslash ends the line inside a string")
                current.append(text[i + 1])
                i += 1
            elif ch == '"':
                in_string = False
        elif ch == " ":
            if current:
                tokens.append("".join(current))
                current = []
        else:
            if ch == '"':
                in_string = True
            current.append(ch)
        i += 1
    if in_string:
        raise ExportParseError(line_no, "a quoted string has no closing quote")
    if current:
        tokens.append("".join(current))
    return tokens


def decode_string(line_no: int, token: str) -> str:
    """Decode a quoted export string, quotes included. Bytes that are not valid UTF-8 become surrogate escapes."""
    if len(token) < 2 or token[0] != '"' or token[-1] != '"':
        raise ExportParseError(line_no, "not a quoted string")
    body = token[1:-1]
    out = bytearray()
    i = 0
    while i < len(body):
        ch = body[i]
        if ch == '"':
            raise ExportParseError(line_no, "an unescaped quote inside a string")
        if ch != "\\":
            out += ch.encode("utf-8", "surrogateescape")
            i += 1
            continue
        pair = body[i + 1 : i + 3]
        if len(pair) == 2 and pair[0] in _HEX and pair[1] in _HEX:
            out.append(int(pair, 16))
            i += 3
        elif pair[:1] in _ESCAPES:
            out += _ESCAPES[pair[0]].encode()
            i += 2
        else:
            raise ExportParseError(line_no, f"an unknown escape \\{pair[:1]}")
    return out.decode("utf-8", "surrogateescape")


def _value(line_no: int, raw: str) -> str:
    if raw.startswith('"'):
        return decode_string(line_no, raw)
    if '"' in raw or "\\" in raw:
        raise ExportParseError(line_no, "a quote or backslash in an unquoted value")
    return raw


def _attribute(line_no: int, token: str) -> tuple[str, str | None]:
    key, sep, raw = token.partition("=")
    if not _KEY.match(key):
        # Only the name: a value can be a secret.
        raise ExportParseError(line_no, f"not an attribute name: {key[:40]!r}")
    return key, (_value(line_no, raw) if sep else None)


def _selector(line_no: int, tokens: list[str]) -> dict[str, str]:
    """Decode the words of "[ find k=v ... ]" without the brackets."""
    if not tokens or tokens[0] != "find":
        raise ExportParseError(line_no, f"a selector other than find: {tokens[0][:20]!r}")
    selector: dict[str, str] = {}
    for token in tokens[1:]:
        key, value = _attribute(line_no, token)
        if value is None:
            raise ExportParseError(line_no, f"a selector word without a value: {token[:40]!r}")
        selector[key] = value
    return selector


def _path(line_no: int, words: list[str]) -> str:
    """Check a menu path such as "/ip firewall filter". Exports write it with spaces, not with slashes."""
    parts = [words[0][1:], *words[1:]]
    if not all(_MENU_WORD.match(part) for part in parts):
        raise ExportParseError(line_no, f"not a menu path: {' '.join(words)[:60]!r}")
    return "/" + " ".join(parts)


def _command(line_no: int, path: str, tokens: list[str]) -> Command:
    verb = tokens[0]
    rest = tokens[1:]
    selector = None
    item = None
    if rest[:1] == ["["]:
        try:
            end = rest.index("]")
        except ValueError:
            raise ExportParseError(line_no, "a selector has no closing bracket") from None
        selector = _selector(line_no, rest[1:end])
        rest = rest[end + 1 :]
    elif verb == "set" and rest and "=" not in rest[0]:
        if not _ITEM.match(rest[0]):
            raise ExportParseError(line_no, f"not an item name: {rest[0][:40]!r}")
        item = rest[0]
        rest = rest[1:]
    args: list[tuple[str, str | None]] = []
    for token in rest:
        key, value = _attribute(line_no, token)
        if key.startswith("."):
            # The export omits a prefix that the attribute before has: "local.address=x .role=ibgp" means
            # "local.role" (RouterOS reports this key in print as-value).
            previous = args[-1][0] if args else ""
            if "." not in previous:
                raise ExportParseError(line_no, f"{key!r} follows an attribute without a prefix")
            key = previous.rsplit(".", 1)[0] + key
        args.append((key, value))
    return Command(line_no, path, verb, selector, item, args)


def parse_export(text: str) -> Export:
    """Parse the text of a RouterOS export (default, terse or verbose mode)."""
    header: list[str] = []
    commands: list[Command] = []
    menu_notes: list[tuple[int, str, str]] = []
    pending: list[tuple[int, str]] = []
    path: str | None = None
    version = None

    def flush_notes() -> None:
        if path is not None:
            menu_notes.extend((n, path, t) for n, t in pending)
        pending.clear()

    for line_no, text_line in _logical_lines(text):
        if text_line.startswith("#"):
            if path is None:
                header.append(text_line)
                m = _VERSION.match(text_line)
                if m and version is None:
                    version = m.group(1)
            else:
                pending.append((line_no, text_line))
            continue
        if text_line.strip() == "":
            continue
        tokens = _split_tokens(line_no, text_line)
        if tokens[0].startswith("/"):
            verb_at = next((i for i, t in enumerate(tokens) if t in VERBS), None)
            new_path = _path(line_no, tokens if verb_at is None else tokens[:verb_at])
            if new_path != path:
                flush_notes()
            path = new_path
            if verb_at is None:
                continue
            tokens = tokens[verb_at:]
        elif path is None:
            raise ExportParseError(line_no, "a command before the first menu path")
        if tokens[0] not in VERBS:
            raise ExportParseError(line_no, f"an unknown verb {tokens[0]!r}")
        command = _command(line_no, path, tokens)
        command.notes = [t for _, t in pending]
        pending.clear()
        commands.append(command)
    flush_notes()
    return Export(version, header, commands, menu_notes)
