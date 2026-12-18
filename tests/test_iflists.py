"""The interface list check must find a member that a translation lost, in a named set and in a rule.

The expected results come from the text of the inputs, not from the code. The export has a list with one member far
from the others, as in the example export; a list that includes another list, one that excludes one, a disabled
member, and a list that includes a built-in list. The nftables text loses the far member in the set, keeps a list
inline in one rule and as a chain of negations in another, and splits one rule into an IPv4 and an IPv6 rule.
"""

import unittest

from routerdebian.iflists import compare, export_lists, matches
from routerdebian.ifnames import read_map
from routerdebian.rsc import parse_export

EXPORT = """# 2026-12-18 00:00:00 by RouterOS 7.25.3
/interface list add name=HOSTING
/interface list add name=WAN
/interface list add include=WAN name=QOS
/interface list add include=WAN exclude=OLD name=SAFE
/interface list add name=OLD
/interface list add include=dynamic name=DYN
/interface list member add interface=vlan3 list=HOSTING
/interface list member add interface=pppoe0 list=WAN
/interface list member add interface=pppoe1 list=WAN
/interface list member add interface=pppoe1 list=OLD
/interface list member add disabled=yes interface=vlan9 list=HOSTING
/interface list member add interface=vrrp3 list=HOSTING
/ip firewall filter
add action=accept chain=forward comment="hosting to atlas" in-interface-list=HOSTING
add action=drop chain=forward comment="not to wan" out-interface-list=!WAN
add action=accept chain=input comment="qos in" in-interface-list=QOS
/ipv6 firewall filter
add action=accept chain=forward comment="hosting to atlas" in-interface-list=HOSTING
"""

MAP = """vlan3 VLAN3
vrrp3 vrrp3
pppoe0 ppp0
pppoe1 ppp1
"""

NFT = """table ip f {
    set HOSTING {
        type ifname
        elements = { "VLAN3" }
    }
    chain forward {
        iifname @HOSTING accept comment "hosting to atlas"
        oifname != "ppp0" oifname != "ppp1" drop comment "not to wan"
    }
    chain input {
        iifname { "ppp0" } accept comment "qos in"
    }
}
table ip6 f6 {
    set if_hosting {
        type ifname
        elements = { "VLAN3", "vrrp3" }
    }
    chain forward {
        iifname @if_hosting accept comment "hosting to atlas"
    }
}
"""


class IflistsTest(unittest.TestCase):
    def test_export_lists(self):
        lists, unresolved = export_lists(parse_export(EXPORT))
        self.assertEqual(lists["HOSTING"], {"vlan3", "vrrp3"})
        self.assertEqual(lists["QOS"], {"pppoe0", "pppoe1"})
        self.assertEqual(lists["SAFE"], {"pppoe0"})
        self.assertEqual(unresolved, {"DYN"})

    def test_matches(self):
        self.assertTrue(matches("LAN-IN", "LAN_IN"))
        self.assertTrue(matches("HOSTING", "if_HOSTING"))
        self.assertFalse(matches("LAN", "LAN_IN"))

    def test_compare(self):
        result = compare(parse_export(EXPORT), read_map(MAP), [NFT])
        self.assertEqual(result["differ"], [{"list": "HOSTING", "set": "ip f HOSTING", "missing": ["vrrp3"], "extra": []}])
        self.assertEqual(result["sets_same"], 1)
        self.assertEqual(
            [(d["line"], d["list"], d["nft_line"], d["missing"], d["extra"]) for d in result["rules_differ"]],
            [(15, "HOSTING", 7, ["vrrp3"], []), (17, "QOS", 11, ["ppp1"], [])],
        )
        self.assertEqual(result["rules_same"], 2)
        self.assertEqual(result["unresolved"], ["DYN"])


if __name__ == "__main__":
    unittest.main()
