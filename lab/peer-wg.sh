#!/bin/sh
# Far ends of two WireGuard interfaces of examples/home-router-1.rsc: wg-usvps (the DUT dials) and wg-laptop-vpn
# (the far end dials). They are on a host in the namespace inet-NS, behind the PPPoE namespace NS of rd-peer, like a
# host on the internet. The tunnel addresses are those of the example. The DUT gets the keys dut-usvps and
# dut-laptop, and the public keys of the far ends in place of those of the export.
# Usage: sh peer-wg.sh NS DUT_WAN_IPV4   (keys in /run/rd-peer/keys, made once)
# Environment: FAR_NET=A.B.C   the /24 of the host (default 192.0.2): the host is .52, the ISP side is .1. The example
#   drops 192.0.2.0/24 as a bogon on its WAN, so a test of the translated firewall needs a network outside its
#   bogon lists. Give the DUT a static name for the host in that network.
set -eu
umask 077
ns=$1 dut=$2 in=inet-$1 net=${FAR_NET:-192.0.2}
k=/run/rd-peer/keys
mkdir -p $k
for n in far-usvps far-laptop dut-usvps dut-laptop; do
	[ -f $k/$n ] || { wg genkey > $k/$n; wg pubkey < $k/$n > $k/$n.pub; }
done
ip netns pids "$in" 2>/dev/null | xargs -r kill
ip netns del "$in" 2>/dev/null || true
ip -n "$ns" addr del "$net.52/32" dev lo 2>/dev/null || true
ip netns add "$in"
ip -n "$ns" link add v-inet type veth peer name v-isp netns "$in"
ip -n "$ns" addr add "$net.1/24" dev v-inet
ip -n "$ns" link set v-inet up
ip -n "$ns" route replace "$net.0/24" dev v-inet
ip netns exec "$ns" sysctl -q net.ipv4.ip_forward=1
x() { ip netns exec "$in" "$@"; }
x ip link set lo up
x ip addr add "$net.52/24" dev v-isp
x ip link set v-isp up
x ip route add default via "$net.1"
x ip link add far-usvps type wireguard
x wg set far-usvps private-key $k/far-usvps listen-port 10052 peer "$(cat $k/dut-usvps.pub)" allowed-ips 10.16.78.1/32
x ip addr add 10.16.47.2/32 peer 10.16.78.1/32 dev far-usvps
x ip link set far-usvps mtu 1412 up
x ip link add far-laptop type wireguard
x wg set far-laptop private-key $k/far-laptop peer "$(cat $k/dut-laptop.pub)" allowed-ips 10.16.47.128/30 \
	endpoint "$dut:13232" persistent-keepalive 10
x ip addr add 10.16.47.130/30 dev far-laptop
x ip link set far-laptop mtu 1400 up
echo "peer-wg: $in far-usvps pub $(cat $k/far-usvps.pub), far-laptop pub $(cat $k/far-laptop.pub), dials $dut:13232"
