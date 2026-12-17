#!/bin/sh
# One LAN VLAN that both DUTs share, for the VRRP checks: a bridge in each PPPoE namespace of rd-peer (see
# peer-pppoe.sh), with the VLAN of the DUT link, and a veth pair between the two bridges.
# Usage: sh peer-lan.sh VLAN   (after peer-pppoe.sh for side-chr on enp2s0 and side-deb on enp3s0)
# Stop: ip -n side-chr link del br$VLAN; ip -n side-deb link del br$VLAN; ip -n side-chr link del lan$VLAN
set -eu
vid=$1
for s in side-chr:enp2s0 side-deb:enp3s0; do
	ns=${s%%:*} nic=${s#*:}
	ip -n "$ns" link add link "$nic" name "$nic.$vid" type vlan id "$vid"
	ip -n "$ns" link add "br$vid" type bridge
	ip -n "$ns" link set "$nic.$vid" master "br$vid" up
	ip -n "$ns" link set "br$vid" up
done
ip -n side-chr link add "lan$vid" type veth peer name "lan$vid" netns side-deb
ip -n side-chr link set "lan$vid" master "br$vid" up
ip -n side-deb link set "lan$vid" master "br$vid" up
echo "peer-lan: VLAN $vid of rd-chr and rd-deb in one segment"
