"""Regression tests for the case generator.

The evidence that a case does what its variant says comes from the rule counters of a RouterOS lab router
(lab/check-cases.py), not from these tests. These tests keep the generator stable: stable identifiers, the edges of
ranges, the statuses, and that messages carry no values.
"""

import json
import unittest

from routerdebian.cases import generate
from routerdebian.rsc import parse_export

EXPORT = """\
# 2026-12-16 00:00:00 by RouterOS 7.25.3
/interface list
add name=LAN
add name=WAN
add include=LAN name=INTERNAL
/interface list member
add interface=ether2 list=LAN
add interface=ether3 list=WAN
/ip address
add address=192.0.2.1/24 interface=ether2 network=192.0.2.0
add address=198.51.100.1/24 interface=ether3 network=198.51.100.0
add address=10.9.9.1/24 interface=ether1 network=10.9.9.0
/ip route
add dst-address=0.0.0.0/0 gateway=198.51.100.254
/ipv6 address
add address=2001:db8:1::1 advertise=no interface=ether2
/ip firewall address-list
add address=192.0.2.16/28 list=trusted
add address=example.com list=named
/ip firewall filter
add action=accept chain=input dst-port=8000-8080 in-interface-list=INTERNAL protocol=tcp
add action=drop chain=forward dst-address=!192.0.2.0/25 in-interface=ether3 protocol=udp
add action=accept chain=input limit=10,5:packet protocol=icmp
add action=accept chain=input src-address-list=named
add action=accept chain=input connection-state=established,related
add action=drop chain=input disabled=yes
add action=accept chain=orphan
add action=accept chain=input in-interface=ether2 protocol=vrrp
add action=accept chain=forward dst-port=5353 out-interface-list=all protocol=udp
/ipv6 firewall filter
add action=accept chain=input in-interface=ether2 protocol=udp dst-port=53
add action=accept chain=input dst-port=22,80,1000-1010 in-interface=ether2 protocol=tcp
add action=drop chain=input dst-port=!53,123 protocol=udp
"""


def _run(usable=None):
    cases, report = generate(parse_export(EXPORT), usable)
    return {c["id"]: c for c in cases}, {(e["menu"], e["line"]): e for e in report}


class GeneratorTests(unittest.TestCase):
    def setUp(self):
        self.cases, self.report = _run(["ether2", "ether3"])

    def test_port_range_edges(self):
        self.assertEqual(self.cases["ip4:L21:match"]["packet"]["dport"], 8001)
        self.assertEqual(self.cases["ip4:L21:miss:dst-port"]["packet"]["dport"], 7999)

    def test_include_resolves_list_members(self):
        self.assertEqual(self.cases["ip4:L21:match"]["ingress"], "ether2")
        self.assertEqual(self.cases["ip4:L21:miss:in-interface-list"]["ingress"], "ether3")

    def test_negated_address(self):
        self.assertEqual(self.cases["ip4:L22:match"]["packet"]["dst"], "192.0.2.128")
        self.assertEqual(self.cases["ip4:L22:miss:dst-address"]["packet"]["dst"], "192.0.2.126")
        self.assertEqual(self.cases["ip4:L22:match"]["route_egress"], "ether2")

    def test_statuses(self):
        status = {line: e["status"] for (menu, line), e in self.report.items() if menu == "/ip firewall filter"}
        self.assertEqual(
            status,
            {
                21: "covered",
                22: "covered",
                23: "not covered",
                24: "not covered",
                25: "partly covered",
                26: "disabled",
                27: "unreachable",
                28: "covered",
                29: "partly covered",
            },
        )

    def test_other_protocols_are_new_connections(self):
        packet = self.cases["ip4:L28:match"]["packet"]
        self.assertEqual((packet["protocol"], packet["sport"], packet["icmp_type"]), (112, None, None))

    def test_messages_have_names_only(self):
        notes = json.dumps([e["notes"] for e in self.report.values()])
        for value in ("10,5", "example.com", "192.0.2"):
            self.assertNotIn(value, notes)

    def test_ipv6_address_without_length_is_a_64(self):
        self.assertEqual(self.cases["ip6:L31:match"]["packet"]["dst"], "2001:db8:1::1")
        self.assertEqual(self.cases["ip6:L31:match"]["packet"]["src"], "2001:db8:1::2")

    def test_one_match_case_for_each_list_element(self):
        ports = {v: c["packet"]["dport"] for v, c in ((c["variant"], c) for c in self.cases.values() if "ip6:L32:" in c["id"])}
        self.assertEqual(ports["match"], 22)
        self.assertEqual(ports["match:dst-port#2"], 80)
        self.assertEqual(ports["match:dst-port#3"], 1001)
        self.assertNotIn("match:dst-port#1", ports)
        negated = {c["variant"]: c["packet"]["dport"] for c in self.cases.values() if c["id"].startswith("ip6:L33:")}
        self.assertEqual(negated["miss:dst-port"], 53)
        self.assertEqual(negated["miss:dst-port#2"], 123)
        self.assertFalse([v for v in negated if v.startswith("match:dst-port")])

    def test_forward_ingress_leaves_an_egress(self):
        # The element ether2 of out-interface-list needs a packet that enters on another interface.
        case = self.cases["ip4:L29:match:out-interface-list#1"]
        self.assertEqual((case["state"], case["ingress"], case["route_egress"]), ("new", "ether3", "ether2"))

    def test_usable_interfaces(self):
        self.assertTrue(all(c["ingress"] in ("ether2", "ether3") for c in self.cases.values()))
        cases, report = _run(["ether2"])
        self.assertTrue(all(c["ingress"] == "ether2" for c in cases.values()))
        self.assertEqual(report[("/ip firewall filter", 22)]["status"], "not covered")

    def test_stable_output(self):
        self.assertEqual(_run(["ether2", "ether3"])[0], self.cases)


class SmallAddressTests(unittest.TestCase):
    def test_ipv6_address_with_a_small_value_stays_ipv6(self):
        # ::/128 is the address 0. As an integer, a small IPv6 address must not become IPv4 text.
        export = (
            "# 2026-12-16 00:00:00 by RouterOS 7.25.3\n"
            "/ipv6 address\nadd address=2001:db8:1::1/64 advertise=no interface=ether2\n"
            "/ipv6 firewall address-list\nadd address=::/128 list=bad\n"
            "/ipv6 firewall filter\nadd action=drop chain=input src-address-list=bad\n"
        )
        cases, _ = generate(parse_export(export), ["ether2"])
        addresses = [c["packet"][k] for c in cases for k in ("src", "dst")]
        self.assertIn("::", addresses)
        self.assertTrue(all(":" in a for a in addresses), addresses)


class UpperEdgeTests(unittest.TestCase):
    """A shorter prefix or port range keeps the lower edge; only a case at the upper edge finds it."""

    def setUp(self):
        export = (
            "# 2026-12-16 00:00:00 by RouterOS 7.25.3\n"
            "/ip address\nadd address=192.0.2.1/24 interface=ether2 network=192.0.2.0\n"
            "add address=198.51.100.1/24 interface=ether3 network=198.51.100.0\n"
            "/ip route\nadd dst-address=0.0.0.0/0 gateway=198.51.100.254\n"
            "/ip firewall filter\n"
            "add action=drop chain=forward dst-address=10.16.0.0/16\n"
            "add action=drop chain=forward dst-address=!10.32.0.0/16 in-interface=ether2\n"
            "add action=accept chain=forward dst-port=13232-13247 protocol=udp\n"
        )
        cases, _ = generate(parse_export(export), ["ether2", "ether3"])
        self.packets = {c["id"]: c["packet"] for c in cases}

    def test_address_prefix(self):
        # The values come from the prefix: 10.16.255.255 is its last address.
        self.assertEqual(self.packets["ip4:L8:match:dst-address:high"]["dst"], "10.16.255.254")
        self.assertEqual(self.packets["ip4:L8:miss:dst-address:high"]["dst"], "10.17.0.0")

    def test_negated_prefix(self):
        # A negated condition matches outside the prefix.
        self.assertEqual(self.packets["ip4:L9:match:dst-address:high"]["dst"], "10.33.0.0")
        self.assertEqual(self.packets["ip4:L9:miss:dst-address:high"]["dst"], "10.32.255.254")

    def test_port_range(self):
        self.assertEqual(self.packets["ip4:L10:match:dst-port:high"]["dport"], 13246)
        self.assertEqual(self.packets["ip4:L10:miss:dst-port:high"]["dport"], 13248)


if __name__ == "__main__":
    unittest.main()
