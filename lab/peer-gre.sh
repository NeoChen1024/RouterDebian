#!/bin/sh
# Far ends of the two GRE interfaces of examples/home-router-1.rsc, on the host in the namespace inet-NS (see
# peer-wg.sh): gre-orion (fixed local address on the DUT) and gre-nightowl (no local address on the DUT).
# Usage: sh peer-gre.sh NS DUT_WAN_IPV4
set -eu
ns=$1 dut=$2 in=inet-$1
x() { ip netns exec "$in" "$@"; }
for a in 103.62.153.254 89.19.222.68; do
	x ip addr replace $a/32 dev lo
	ip -n "$ns" route replace $a/32 via "$(x ip -4 -o addr show dev v-isp | awk '{ sub("/.*", "", $4); print $4; exit }')" dev v-inet
done
for t in far-orion far-nightowl; do x ip link del $t 2>/dev/null || true; done
x ip tunnel add far-orion mode gre local 103.62.153.254 remote "$dut" ttl 64
x ip addr add 10.16.47.133/32 peer 10.16.47.132/32 dev far-orion
x ip link set far-orion up
x ip tunnel add far-nightowl mode gre local 89.19.222.68 remote "$dut" ttl 64
x ip addr add 10.16.47.110/30 dev far-nightowl
x ip link set far-nightowl mtu 1468 up
echo "peer-gre: $in far-orion and far-nightowl to $dut"
