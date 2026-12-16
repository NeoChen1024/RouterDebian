#!/usr/bin/python3
"""Send test packets on the probe. It runs as root on rd-probe with the scapy package of Debian.

Each line on stdin is a JSON object: {"id", "nic", "dst_mac", "vlan", "family", "packet"}, where "packet" is the packet
of a case from "routerdebian cases". The script sends the packet once on "nic" to "dst_mac", with an 802.1Q tag if
"vlan" is not null, and writes "sent <id>".
"""

import json
import sys

from scapy.all import (
    ICMP,
    IP,
    TCP,
    UDP,
    Dot1Q,
    Ether,
    ICMPv6DestUnreach,
    ICMPv6EchoReply,
    ICMPv6EchoRequest,
    ICMPv6Unknown,
    IPerror,
    IPerror6,
    IPv6,
    Raw,
    TCPerror,
    UDPerror,
    get_if_hwaddr,
    sendp,
)


def quoted(family: int, q: dict):
    """The header of the packet that an ICMP error refers to."""
    ip = (
        IPerror(src=q["src"], dst=q["dst"], proto=q["protocol"])
        if family == 4
        else IPerror6(src=q["src"], dst=q["dst"], nh=q["protocol"])
    )
    if q["protocol"] == 6:
        return ip / TCPerror(sport=q["sport"], dport=q["dport"], seq=q["tcp_seq"] or 0, flags=q["tcp_flags"] or "S")
    return ip / UDPerror(sport=q["sport"], dport=q["dport"])


def build(family: int, p: dict, case_id: str):
    payload = Raw(case_id.encode())  # the case identifier, so that a rewritten packet still names its case
    ip = IP(src=p["src"], dst=p["dst"], ttl=64) if family == 4 else IPv6(src=p["src"], dst=p["dst"], hlim=64)
    proto = p["protocol"]
    if proto == 6:
        tcp = TCP(sport=p["sport"], dport=p["dport"], flags=p["tcp_flags"] or "S", seq=p.get("tcp_seq") or 1000)
        if p.get("tcp_ack"):
            tcp.ack = p["tcp_ack"]
        return ip / tcp
    if proto == 17:
        return ip / UDP(sport=p["sport"], dport=p["dport"]) / payload
    if proto == 1 and family == 4:
        if p.get("quote"):
            return ip / ICMP(type=p["icmp_type"], code=p["icmp_code"]) / quoted(4, p["quote"])
        return ip / ICMP(type=p["icmp_type"], code=p["icmp_code"], id=p["icmp_id"]) / payload
    if proto == 58 and family == 6:
        if p.get("quote") and p["icmp_type"] == 1:
            return ip / ICMPv6DestUnreach(code=p["icmp_code"]) / quoted(6, p["quote"])
        if p["icmp_type"] == 128:
            return ip / ICMPv6EchoRequest(code=p["icmp_code"], id=p["icmp_id"]) / payload
        if p["icmp_type"] == 129:
            return ip / ICMPv6EchoReply(code=p["icmp_code"], id=p["icmp_id"]) / payload
        return ip / ICMPv6Unknown(type=p["icmp_type"], code=p["icmp_code"]) / payload
    if family == 4:
        ip.proto = proto
    else:
        ip.nh = proto
    return ip / payload


def main() -> None:
    for line in sys.stdin:
        case = json.loads(line)
        frame = Ether(src=get_if_hwaddr(case["nic"]), dst=case["dst_mac"])
        if case.get("vlan") is not None:
            frame = frame / Dot1Q(vlan=case["vlan"])
        frame = frame / build(case["family"], case["packet"], case["id"])
        sendp(frame, iface=case["nic"], verbose=False)
        print("sent", case["id"], flush=True)


if __name__ == "__main__":
    main()
