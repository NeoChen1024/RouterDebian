#!/usr/bin/python3
"""Send test packets on the probe. It runs as root on rd-probe with the scapy package of Debian.

Each line on stdin is a JSON object: {"id", "nic", "dst_mac", "family", "packet"}, where "packet" is the packet of a
case from "routerdebian cases". The script sends the packet once on "nic" to "dst_mac" and writes "sent <id>".
"""

import json
import sys

from scapy.all import ICMP, IP, TCP, UDP, Ether, ICMPv6EchoRequest, ICMPv6Unknown, IPv6, Raw, get_if_hwaddr, sendp


def build(family: int, p: dict, case_id: str):
    payload = Raw(case_id.encode())  # the case identifier, so that a rewritten packet still names its case
    ip = IP(src=p["src"], dst=p["dst"], ttl=64) if family == 4 else IPv6(src=p["src"], dst=p["dst"], hlim=64)
    proto = p["protocol"]
    if proto == 6:
        return ip / TCP(sport=p["sport"], dport=p["dport"], flags=p["tcp_flags"] or "S", seq=1000)
    if proto == 17:
        return ip / UDP(sport=p["sport"], dport=p["dport"]) / payload
    if proto == 1 and family == 4:
        return ip / ICMP(type=p["icmp_type"], code=p["icmp_code"], id=p["icmp_id"]) / payload
    if proto == 58 and family == 6:
        if p["icmp_type"] == 128:
            return ip / ICMPv6EchoRequest(code=p["icmp_code"], id=p["icmp_id"]) / payload
        return ip / ICMPv6Unknown(type=p["icmp_type"], code=p["icmp_code"]) / payload
    if family == 4:
        ip.proto = proto
    else:
        ip.nh = proto
    return ip / payload


def main() -> None:
    for line in sys.stdin:
        case = json.loads(line)
        frame = Ether(src=get_if_hwaddr(case["nic"]), dst=case["dst_mac"]) / build(case["family"], case["packet"], case["id"])
        sendp(frame, iface=case["nic"], verbose=False)
        print("sent", case["id"], flush=True)


if __name__ == "__main__":
    main()
