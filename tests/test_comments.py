"""The comment check must find each filter rule comment that a translation changed, as the lab check would miss it.

The expected results come from the text of the inputs, not from the code: the export below has one comment on a
continued line, one disabled rule and one rule in another menu; the nftables text changes one comment by one
character ("->" to "-"), as a trial translation did.
"""

import unittest

from routerdebian.comments import compare, nft_comments
from routerdebian.rsc import parse_export

EXPORT = """# 2026-12-18 00:00:00 by RouterOS 7.25.3
/ip firewall filter
add action=accept chain=input comment="defconf: accept established,related, untracked" \\
    connection-state=established,related,untracked
add action=drop chain=forward comment="B1: Home -> IoT drop" in-interface=vlan10
add action=accept chain=forward comment="defconf: accept ipsec ESP" disabled=yes protocol=ipsec-esp
/ipv6 firewall filter
add action=drop chain=input comment="drop rest"
/ip firewall nat
add action=masquerade chain=srcnat comment="not a filter rule" out-interface=wan
"""

NFT = """table inet filter {
    chain input {
        type filter hook input priority filter; policy accept;
        ct state established,related,untracked accept comment "defconf: accept established,related, untracked"
        drop comment "drop rest"
        tcp dport 22 accept comment "management path"
    }
    chain forward {
        type filter hook forward priority filter; policy accept;
        iifname "vlan10" drop comment "B1: Home - IoT drop"
    }
}
"""


class CommentTest(unittest.TestCase):
    def setUp(self):
        self.result = compare(parse_export(EXPORT), [NFT])

    def test_changed_comment_is_missing(self):
        self.assertEqual([m["comment"] for m in self.result["missing"]], ["B1: Home -> IoT drop"])
        self.assertEqual(self.result["missing"][0]["rules"], [{"menu": "/ip firewall filter", "line": 5}])

    def test_counts_only_enabled_filter_rules(self):
        # Two IPv4 rules and one IPv6 rule are enabled filter rules; the disabled rule and the NAT rule are not.
        self.assertEqual(self.result["export_comments"], 3)

    def test_extra_lists_comments_not_in_export(self):
        self.assertEqual(self.result["extra"], ["B1: Home - IoT drop", "management path"])

    def test_verbatim_copy_passes(self):
        fixed = NFT.replace("Home - IoT", "Home -> IoT")
        self.assertEqual(compare(parse_export(EXPORT), [fixed])["missing"], [])

    def test_nft_comments_of_list_ruleset_output(self):
        self.assertEqual(nft_comments('set s {\n comment "a b"\n}\nip saddr @s drop comment "c"'), ["a b", "c"])


if __name__ == "__main__":
    unittest.main()
