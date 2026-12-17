#!/bin/sh
# Install the lab packages in the Debian VMs from the local repository that fetch-debs.sh made.
# apt uses only that repository (the VMs have no Internet access) and installs only what is missing.
set -eu
: "${RD_DIR:?set RD_DIR to the image directory}"
NET=${RD_MGMT_NET:-192.168.253}
KH=$RD_DIR/known_hosts
SSH="ssh -o UserKnownHostsFile=$KH -o StrictHostKeyChecking=accept-new -o ConnectTimeout=5 -o BatchMode=yes"

wait_ssh() {
	i=0
	until $SSH "$1" true 2>/dev/null; do
		i=$((i + 1))
		[ $i -gt 60 ] && { echo "provision.sh: no SSH to $1" >&2; exit 1; }
		sleep 5
	done
}

install_vm() {
	host=rd@$NET.$1
	shift
	wait_ssh "$host"
	# apt reads the repository as the user _apt, so the copy belongs to root and everyone can read it.
	tar -C "$RD_DIR" -cf - debs | $SSH "$host" 'sudo rm -rf /opt/rd-debs /opt/debs && sudo mkdir -p /opt &&
		sudo tar -C /opt --no-same-owner -xf - && sudo chmod -R u=rwX,go=rX /opt/debs && sudo mv /opt/debs /opt/rd-debs'
	$SSH "$host" "echo 'deb [trusted=yes] file:/opt/rd-debs ./' | sudo tee /etc/apt/rd-local.list >/dev/null &&
		apt_opts='-o Dir::Etc::sourcelist=/etc/apt/rd-local.list -o Dir::Etc::sourceparts=- -o APT::Get::List-Cleanup=0' &&
		sudo apt-get \$apt_opts update -qq &&
		sudo DEBIAN_FRONTEND=noninteractive apt-get \$apt_opts install -y -qq --no-install-recommends $* >/dev/null &&
		dpkg-query -W $*"
}

# qemu-guest-agent: the host reaches each VM without SSH (README.md, "Access without SSH").
install_vm 10 python3-scapy tcpdump nftables conntrack iproute2 qemu-guest-agent
# ifupdown: a default Debian installation has it, the cloud image does not. The lab does not install the vlan package
# on rd-deb: a translation that needs it must say so.
install_vm 12 nftables tcpdump conntrack iproute2 ifupdown ppp dhcpcd-base wireguard-tools keepalived linux-image-amd64 \
	qemu-guest-agent
install_vm 13 nftables tcpdump iproute2 ppp pppoe isc-dhcp-server radvd wireguard-tools keepalived linux-image-amd64 \
	qemu-guest-agent
# The guest agent starts when udev sees its device, not when the package is installed (lab, qemu-guest-agent
# 1:10.0.13+ds-0+deb13u1). Start it now in the VMs that do not reboot below.
for addr in 10 12 13; do
	$SSH "rd@$NET.$addr" 'sudo systemctl start qemu-guest-agent.service'
done
# The packages start their services. The lab starts each daemon by hand, with the configuration of the experiment.
for addr in 12 13; do
	$SSH "rd@$NET.$addr" 'for s in isc-dhcp-server radvd keepalived; do
		if systemctl cat "$s.service" >/dev/null 2>&1; then sudo systemctl disable -q --now "$s.service"; fi; done'
done
# The kernel of the cloud image has no PPP. Boot the generic kernel, and check that it runs.
for addr in 12 13; do
	host=rd@$NET.$addr
	case $($SSH "$host" uname -r) in
	*-cloud-*)
		$SSH "$host" 'sudo systemctl reboot' || true
		sleep 10
		wait_ssh "$host"
		;;
	esac
	kernel=$($SSH "$host" uname -r)
	case $kernel in
	*-cloud-*) echo "provision.sh: $host still runs the cloud kernel $kernel" >&2; exit 1 ;;
	esac
	echo "$host: kernel $kernel"
done
