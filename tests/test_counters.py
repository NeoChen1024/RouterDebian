import unittest

from routerdebian.counters import check, counter_rules

# Rules in the documentation ranges. Line numbers start at 1.
NFT = """table inet filter {
\tchain input {
\t\ttype filter hook input priority 0; policy drop;
\t\tcomment "chain comment, not a rule"
\t\tct state established counter accept comment "established"
\t\tip saddr { 192.0.2.1,
\t\t           192.0.2.2 } counter drop comment "two hosts # not a line comment"
\t\ttcp dport 22 counter accept	# SSH: a line comment is not a rule comment
\t\tudp dport 53 accept comment "no counter"
\t\tcounter name "named" drop comment "established"
\t}
\tchain forward {
\t\ttype filter hook forward priority 0; policy drop; counter comment "established"
\t}
}
add rule ip6 raw pre ip6 saddr 2001:db8::/32 counter drop
"""


class CountersTest(unittest.TestCase):
    def test_rules_with_counters_and_their_comments(self):
        rules = counter_rules(NFT)
        got = [(r["table"], r["chain"], r["line"], r["comment"]) for r in rules]
        self.assertEqual(
            got,
            [
                ("inet filter", "input", 5, "established"),
                ("inet filter", "input", 6, "two hosts # not a line comment"),
                ("inet filter", "input", 8, None),
                ("inet filter", "input", 10, "established"),
                ("inet filter", "forward", 13, "established"),
                ("ip6 raw", "pre", 16, None),
            ],
        )

    def test_problems_are_missing_and_repeated_comments_in_one_chain(self):
        result = check([("a.nft", NFT)])
        problems = sorted((p["line"], p["problem"]) for p in result["problems"])
        # Line 10 repeats line 5 in chain input. Line 13 has the same text in another chain: no problem.
        self.assertEqual(problems, [(8, "no comment"), (10, "same comment as line 5 of a.nft"), (16, "no comment")])
        self.assertEqual(result["counter_rules"], 6)


if __name__ == "__main__":
    unittest.main()
