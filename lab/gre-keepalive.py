#!/usr/bin/python3
"""Send GRE keepalives in the form that RouterOS uses, so that a lab check can see if the other end returns them.

A keepalive is a GRE packet from LOCAL to REMOTE. Its payload is an IPv4 packet from REMOTE to LOCAL with an empty GRE
header (protocol 0). The far end returns the keepalive if it routes this inner packet back. Run it as root on a host
that has the address LOCAL, for example in a namespace of rd-peer. It uses the standard library only, because the
lab VMs have no Click.

Usage: gre-keepalive.py LOCAL REMOTE [COUNT]
"""

import socket
import struct
import sys
import time


def checksum(data: bytes) -> int:
    total = sum(struct.unpack(f"!{len(data) // 2}H", data))
    total = (total >> 16) + (total & 0xFFFF)
    total += total >> 16
    return ~total & 0xFFFF


def keepalive(local: str, remote: str) -> bytes:
    inner_gre = struct.pack("!HH", 0, 0)
    header = struct.pack(
        "!BBHHHBBH4s4s",
        0x45,
        0,
        20 + len(inner_gre),
        0,
        0,
        255,
        socket.IPPROTO_GRE,
        0,
        socket.inet_aton(remote),
        socket.inet_aton(local),
    )
    header = header[:10] + struct.pack("!H", checksum(header)) + header[12:]
    return struct.pack("!HH", 0, 0x0800) + header + inner_gre


def main() -> None:
    if len(sys.argv) not in (3, 4):
        print("usage: gre-keepalive.py LOCAL REMOTE [COUNT]", file=sys.stderr)
        sys.exit(2)
    local, remote = sys.argv[1], sys.argv[2]
    count = int(sys.argv[3]) if len(sys.argv) == 4 else 3
    sock = socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_GRE)
    sock.bind((local, 0))
    packet = keepalive(local, remote)
    for _ in range(count):
        sock.sendto(packet, (remote, 0))
        time.sleep(1)
    print(f"gre-keepalive: sent {count} from {local} to {remote}", file=sys.stderr)


if __name__ == "__main__":
    main()
