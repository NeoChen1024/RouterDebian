"""The interface name check must find each RouterOS name that a translation kept where the Debian name differs.

The expected results come from the text of the inputs, not from the code. The nftables text has one rule that keeps
the RouterOS name of an untagged VLAN, as a trial translation did: nft loaded it, and the rule matched no packet.
"""

import unittest

from routerdebian.ifnames import check, nft_ifnames, read_map

MAP = """# RouterOS Debian
VLAN1-Kaihome enp4s0
VLAN10-Home VLAN10-Home
wg-usvps wg-usvps
lo lo
"""

NFT = """# VLAN1-Kaihome is enp4s0 on Debian
table inet filter {
    set lan_in {
        type ifname
        elements = { "enp4s0", "eth9" }
    }
    chain forward {
        type filter hook forward priority filter; policy drop;
        iifname { "enp4s0", "VLAN10-Home" } oifname "VLAN1-Kaihome" ct state invalid accept comment "iifname x"
        iifname != "wg-*" oifname "wg-usvps" accept comment "oifname VLAN1-Kaihome"
        iifname vmap { "VLAN10-Home" : accept, "VLAN1-Kaihome" : drop }
        iifname "gre-*" drop
        oifname "mgmt" accept
    }
}
table inet ft {
    flowtable f {
        hook ingress priority 0; devices = { "ether1" };
    }
}
"""

# A second file: a variable, a set declared with typeof, and "add element" into a set of the first file.
NFT2 = """define UPLINKS = { "ether1", "enp4s0" }
define HOME = "VLAN10-Home"
table inet extra {
    set guests {
        typeof meta iifname
        elements = { "VLAN1-Kaihome" }
    }
    chain input {
        iifname $UPLINKS drop
        oifname { $HOME, "wg-usvps" } accept
        iifname $NOT_DEFINED drop
    }
}
add element inet filter lan_in { "VLAN1-Kaihome" }
"""


class IfnamesTest(unittest.TestCase):
    def test_names_and_lines(self):
        self.assertEqual(
            nft_ifnames(NFT),
            [
                ("enp4s0", 5),
                ("eth9", 5),
                ("VLAN1-Kaihome", 9),
                ("VLAN10-Home", 9),
                ("enp4s0", 9),
                ("wg-*", 10),
                ("wg-usvps", 10),
                ("VLAN1-Kaihome", 11),
                ("VLAN10-Home", 11),
                ("gre-*", 12),
                ("mgmt", 13),
                ("ether1", 18),
            ],
        )

    def test_check(self):
        result = check(read_map(MAP), [("filter.nft", NFT)], ["mgmt"])
        self.assertEqual(result["names"], 12)
        self.assertEqual(
            result["routeros_names"],
            [
                {
                    "name": "VLAN1-Kaihome",
                    "debian": "enp4s0",
                    "places": [{"file": "filter.nft", "line": 9}, {"file": "filter.nft", "line": 11}],
                }
            ],
        )
        self.assertEqual(
            sorted(e["name"] for e in result["unknown"]),
            ["eth9", "ether1", "gre-*"],
        )

    def test_mgmt_without_known(self):
        result = check(read_map(MAP), [("filter.nft", NFT)], [])
        self.assertIn("mgmt", [e["name"] for e in result["unknown"]])

    def test_defines_typeof_and_add_element(self):
        self.assertEqual(
            nft_ifnames(NFT2, {"lan_in"}),
            [
                ("enp4s0", 1),
                ("ether1", 1),
                ("VLAN10-Home", 2),
                ("VLAN1-Kaihome", 6),
                ("wg-usvps", 10),
                ("$NOT_DEFINED", 11),
                ("VLAN1-Kaihome", 14),
            ],
        )
        result = check(read_map(MAP), [("filter.nft", NFT), ("extra.nft", NFT2)], ["mgmt"])
        renamed = {e["name"]: e["places"] for e in result["routeros_names"]}
        self.assertIn({"file": "extra.nft", "line": 14}, renamed["VLAN1-Kaihome"])
        self.assertIn({"file": "extra.nft", "line": 6}, renamed["VLAN1-Kaihome"])
        self.assertIn("$NOT_DEFINED", [e["name"] for e in result["unknown"]])


if __name__ == "__main__":
    unittest.main()
