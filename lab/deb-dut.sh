#!/bin/sh
# Lab configuration of rd-deb that matches the configuration of firewall-lab.rsc on rd-chr:
# addresses, default routes, forwarding and the translated firewall. Run it as root on rd-deb:
#   sudo sh deb-dut.sh firewall-lab.nft
# The configuration is not persistent. Run the script again after a reboot of rd-deb.
set -eu
PATH=/usr/sbin:/usr/bin:/sbin:/bin
lan=enp2s0
wan=enp3s0

# RouterOS forwards by default (/ip settings ip-forward, /ipv6 settings forward).
sysctl -qw net.ipv4.ip_forward=1 net.ipv6.conf.all.forwarding=1
# RouterOS /ip settings rp-filter=no. Debian sets rp_filter=2 on each interface (50-default.conf of systemd).
for i in "$lan" "$wan"; do
	sysctl -qw "net.ipv4.conf.$i.rp_filter=0"
	ip link set "$i" up
done

ip addr replace 192.0.2.1/24 dev "$lan"
ip addr replace 198.51.100.1/24 dev "$wan"
# nodad: the probe does not answer neighbour solicitations, and the addresses must work at once.
ip addr replace 2001:db8:1::1/64 dev "$lan" nodad
ip addr replace 2001:db8:2::1/64 dev "$wan" nodad
ip route replace default via 198.51.100.254 dev "$wan"
ip -6 route replace default via 2001:db8:2::fe dev "$wan"

nft -f "$1"
