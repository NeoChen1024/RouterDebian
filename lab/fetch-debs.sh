#!/bin/sh
# Make a local apt repository with the packages that the lab VMs need, with their dependencies, in a container of
# the same Debian release. The VMs have no Internet access. provision.sh copies the repository into each Debian VM and
# apt then installs only what is missing; packages of the image are not downgraded by a dpkg -i of every file.
set -eu
: "${RD_DIR:?set RD_DIR to the image directory}"
release=${RD_RELEASE:-trixie}
out=$RD_DIR/debs
mkdir -p "$out"

# Probe: packet tools. DUT: router components of the translated configuration. Peer: the far end of the interface
# types (PPPoE server, DHCPv6 server, router advertisements, tunnels, VRRP).
pkgs="python3-scapy tcpdump nftables conntrack ifupdown iproute2 ppp dhcpcd-base wireguard-tools keepalived"
pkgs="$pkgs pppoe isc-dhcp-server radvd"
# The kernel of the Debian cloud image has no PPP (CONFIG_PPP is not set; lab, 6.12.121+deb13-cloud-amd64).
pkgs="$pkgs linux-image-amd64 vlan"
# The guest agent lets the host run commands in a VM when its network or firewall blocks SSH.
pkgs="$pkgs qemu-guest-agent"
# Packages that a translation of examples/home-router-1.rsc can install on rd-deb, and the tools and manuals that a
# model uses to check its result there. provision.sh does not install them. They come with their recommended
# packages, as on a default Debian installation (for example dns-root-data for the DNSSEC trust anchor of unbound).
target="frr unbound chrony miniupnpd-nftables snmpd rsyslog openssh-server curl jq ethtool bind9-dnsutils"
target="$target man-db manpages iputils-ping traceroute keepalived ppp dhcpcd-base wireguard-tools nftables vlan"

docker run --rm -v "$out:/out" "debian:$release" sh -c "
	set -e
	apt-get update -qq
	apt-get install -y -qq --download-only --no-install-recommends $pkgs >/dev/null
	apt-get install -y -qq --download-only $target >/dev/null
	cp /var/cache/apt/archives/*.deb /out/
	apt-get install -y -qq --no-install-recommends dpkg-dev >/dev/null
	cd /out && dpkg-scanpackages . /dev/null 2>/dev/null | gzip -9 > Packages.gz
	chown -R $(id -u):$(id -g) /out"
ls "$out"/*.deb | wc -l
