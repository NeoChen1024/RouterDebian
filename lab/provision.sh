#!/bin/sh
# Install the lab packages in the Debian VMs from the local repository that fetch-debs.sh made.
# apt uses only that repository (the VMs have no Internet access) and installs only what is missing.
set -eu
: "${RD_DIR:?set RD_DIR to the image directory}"
NET=${RD_MGMT_NET:-192.168.253}
KH=$RD_DIR/known_hosts
SSH="ssh -o UserKnownHostsFile=$KH -o StrictHostKeyChecking=accept-new -o ConnectTimeout=5 -o BatchMode=yes"

install_vm() {
	host=rd@$NET.$1
	shift
	i=0
	until $SSH "$host" true 2>/dev/null; do
		i=$((i + 1))
		[ $i -gt 60 ] && { echo "provision.sh: no SSH to $host" >&2; exit 1; }
		sleep 5
	done
	# apt reads the repository as the user _apt, so the copy belongs to root and everyone can read it.
	tar -C "$RD_DIR" -cf - debs | $SSH "$host" 'sudo rm -rf /opt/rd-debs /opt/debs && sudo mkdir -p /opt &&
		sudo tar -C /opt --no-same-owner -xf - && sudo chmod -R u=rwX,go=rX /opt/debs && sudo mv /opt/debs /opt/rd-debs'
	$SSH "$host" "echo 'deb [trusted=yes] file:/opt/rd-debs ./' | sudo tee /etc/apt/rd-local.list >/dev/null &&
		apt_opts='-o Dir::Etc::sourcelist=/etc/apt/rd-local.list -o Dir::Etc::sourceparts=- -o APT::Get::List-Cleanup=0' &&
		sudo apt-get \$apt_opts update -qq &&
		sudo DEBIAN_FRONTEND=noninteractive apt-get \$apt_opts install -y -qq --no-install-recommends $* >/dev/null &&
		dpkg-query -W $*"
}

install_vm 10 python3-scapy tcpdump nftables conntrack iproute2
install_vm 12 nftables tcpdump conntrack iproute2 ppp dhcpcd-base wireguard-tools keepalived
install_vm 13 nftables tcpdump iproute2 ppp pppoe isc-dhcp-server radvd wireguard-tools keepalived
# The packages start their services. The lab starts each daemon by hand, with the configuration of the experiment.
for addr in 12 13; do
	$SSH "rd@$NET.$addr" 'for s in isc-dhcp-server radvd keepalived; do
		if systemctl cat "$s.service" >/dev/null 2>&1; then sudo systemctl disable -q --now "$s.service"; fi; done'
done
