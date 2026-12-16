"""The export parser must give the values that RouterOS itself reports for the same configuration.

The reference is recorded data from a RouterOS router: ``oracle.tsv`` holds ``:serialize to=json [... print as-value]``
for each menu of the export, captured together with the export (``fixtures/capture.sh``).
"""

import json
import unittest
from pathlib import Path
from typing import Any

from routerdebian.rsc import ExportParseError, decode_string, parse_export

FIXTURES = Path(__file__).parent / "fixtures"

# Attributes that the export writes but "print as-value" does not report.
EXPORT_ONLY = {
    ("/user ssh-keys", "key"),
}
# Commands without a reference item: "print as-value" of /interface ethernet does not report default-name.
UNMATCHED_SETS = {("/interface ethernet", "default-name")}
# The number of attribute values compared with the reference in the chr-7.25.3 fixture.
COMPARED = 136


def _read(path: Path) -> str:
    return path.read_bytes().decode("ascii")


def _oracle(directory: Path) -> dict[str, Any]:
    result = {}
    for line in (directory / "oracle.tsv").read_text(encoding="utf-8").splitlines():
        path, _, document = line.partition("\t")
        result[path] = json.loads(document)
    return result


def _as_export_text(value: Any) -> str | None:
    """Write an oracle value as the export writes it. None if the comparison is not exact (fractions)."""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str):
        return value
    if isinstance(value, list) and all(isinstance(v, str) for v in value):
        return ",".join(value)
    return None


def _static_items(document: Any) -> list[dict]:
    items = document if isinstance(document, list) else [document]
    return [i for i in items if not i.get("dynamic") and not i.get("builtin")]


class OracleTests(unittest.TestCase):
    directory = FIXTURES / "chr-7.25.3"

    def setUp(self):
        self.export = parse_export(_read(self.directory / "export-default.rsc"))
        self.oracle = _oracle(self.directory)

    def test_version(self):
        self.assertEqual(self.export.routeros_version, "7.25.3")

    def test_every_menu_has_a_reference(self):
        # The menu lines of the export text, read without the parser.
        text = _read(self.directory / "export-default.rsc")
        menus = [line.rstrip("\r") for line in text.split("\n") if line.startswith("/")]
        self.assertEqual(menus, list(self.oracle))
        self.assertEqual(list(dict.fromkeys(c.path for c in self.export.commands)), menus)

    def test_values_match_routeros(self):
        compared = 0
        unmatched = set()
        for path, document in self.oracle.items():
            commands = self.export.menu(path)
            adds = [c for c in commands if c.verb == "add"]
            items = _static_items(document)
            pairs = list(zip(adds, items))
            if adds:
                self.assertEqual(len(adds), len(items), path)
            for command in commands:
                if command.verb == "set" and command.selector is None and isinstance(document, dict):
                    pairs.append((command, document))
                elif command.verb == "set" and command.selector:
                    matches = [i for i in items if all(i.get(k) == v for k, v in command.selector.items())]
                    if len(matches) == 1:
                        pairs.append((command, matches[0]))
                    else:
                        unmatched.update((path, k) for k in command.selector)
            for command, item in pairs:
                for key, value in command.args:
                    with self.subTest(path=path, line=command.line, key=key):
                        if key not in item:
                            self.assertIn((path, key), EXPORT_ONLY)
                            continue
                        expected = _as_export_text(item[key])
                        if expected is None:
                            continue
                        # A bare word in the export (for example "fib") is a flag that is on.
                        self.assertEqual("yes" if value is None else value, expected)
                        compared += 1
        self.assertEqual(unmatched, UNMATCHED_SETS)
        self.assertEqual(compared, COMPARED)


class ModeTests(unittest.TestCase):
    """The terse and verbose exports of the same state give the same commands as the default export."""

    directory = FIXTURES / "chr-7.25.3"

    def setUp(self):
        self.modes = {m: parse_export(_read(self.directory / f"export-{m}.rsc")) for m in ("default", "terse", "verbose")}

    @staticmethod
    def _key(command):
        return (command.path, command.verb, json.dumps(command.selector), command.item)

    def test_terse_equals_default(self):
        strip = lambda e: [(self._key(c), c.args) for c in e.commands]
        self.assertEqual(strip(self.modes["terse"]), strip(self.modes["default"]))

    def test_verbose_contains_default(self):
        verbose = {}
        for command in self.modes["verbose"].commands:
            verbose.setdefault(self._key(command), []).append(dict(command.args))
        for command in self.modes["default"].commands:
            with self.subTest(line=command.line):
                candidates = verbose.get(self._key(command), [])
                self.assertTrue(any(dict(command.args).items() <= c.items() for c in candidates))


class ErrorTests(unittest.TestCase):
    """Constructs that the recorded exports do not contain are errors, not guesses."""

    def test_unknown_escape(self):
        with self.assertRaises(ExportParseError):
            decode_string(1, r'"bell \a"')

    def test_unterminated_string(self):
        with self.assertRaises(ExportParseError):
            parse_export('/ip address\nadd comment="open\n')

    def test_bad_continuation_indent(self):
        with self.assertRaises(ExportParseError):
            parse_export("/ip address\nadd address=192.0.2.1/24 \\\n  interface=ether1\n")

    def test_command_before_path(self):
        with self.assertRaises(ExportParseError):
            parse_export("add address=192.0.2.1/24\n")

    def test_omitted_prefix_needs_a_prefix_before(self):
        with self.assertRaises(ExportParseError):
            parse_export("/routing bgp connection\nadd name=x .role=ibgp\n")

    def test_line_numbers_point_at_the_first_physical_line(self):
        export = parse_export("# header\n/ip address\nadd address=192.0.2.1/24 \\\n    interface=ether1\nadd address=x\n")
        self.assertEqual([c.line for c in export.commands], [3, 5])


if __name__ == "__main__":
    unittest.main()
