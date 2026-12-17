#!/bin/sh
# The far end of the PPPoE clients of one DUT, on rd-peer: a PPPoE server on a VLAN of one DUT link, with DHCPv6
# prefix delegation for each session. Each DUT link gets its own network namespace, so both DUTs see the same
# addresses. The state is not persistent.
#
# Run it as root on rd-peer:
#   sh peer-pppoe.sh NIC NETNS VLAN ACCOUNTS
#   NIC:      the rd-peer NIC of the DUT link (enp2s0: rd-chr, enp3s0: rd-deb)
#   ACCOUNTS: lines "user password prefix [ipv4]"; the session of the user gets that prefix and that IPv4 address,
#             for example "lab0@example.net lab-secret 2001:db8:1:100::/64 198.51.100.20". Without an IPv4 address,
#             the account of line n gets ISP_NET.(9+n).
# Environment:
#   RA=yes   send router advertisements on each session, with the contents of the HiNet RAs (default)
#   RA=no    send no router advertisements
#   AUTH=pap or AUTH=chap   the authentication that the server requires (default pap)
#   ISP_NET=A.B.C   the /24 of the server address (.1) and of the default client addresses (default 198.51.100).
#            The example drops 198.51.100.0/24 as a bogon on its WAN: a test of the translated firewall needs a
#            network outside its bogon lists.
# Stop: ip netns pids NETNS | xargs -r kill; ip netns del NETNS
set -eu
PATH=/usr/sbin:/usr/bin:/sbin:/bin
[ $# -eq 4 ] || { echo "usage: peer-pppoe.sh NIC NETNS VLAN ACCOUNTS" >&2; exit 2; }
nic=$1 ns=$2 vid=$3 accounts=$4
ra=${RA:-yes} auth=${AUTH:-pap} isp=${ISP_NET:-198.51.100}
case $ra in yes | no) ;; *) echo "peer-pppoe.sh: RA must be yes or no" >&2; exit 2 ;; esac
case $auth in pap | chap) ;; *) echo "peer-pppoe.sh: AUTH must be pap or chap" >&2; exit 2 ;; esac
run=/run/rd-peer/$ns
here=$(dirname "$0")

# After "ip netns del", the NIC comes back to the main namespace some time later.
i=0
until ip link show "$nic" > /dev/null 2>&1; do
	i=$((i + 1))
	[ $i -le 10 ] || { echo "peer-pppoe.sh: no NIC $nic" >&2; exit 1; }
	sleep 1
done
ip netns add "$ns"
mkdir -p "$run"
ip link set "$nic" netns "$ns"
x() { ip netns exec "$ns" "$@"; }
x ip link set lo up
x ip link set "$nic" up
x ip link add link "$nic" name "$nic.$vid" type vlan id "$vid"
x ip link set "$nic.$vid" up
# radvd sends router advertisements only if the host forwards IPv6.
x sysctl -qw net.ipv6.conf.all.forwarding=1

# The session scripts read the accounts and the RA setting from the run directory of the namespace.
awk 'NF && $1 !~ /^#/ { print $1, $3 }' "$accounts" > "$run/accounts"
echo "$ra" > "$run/ra"
# The secrets files are shared by all namespaces; the lines of a namespace end with its marker.
for f in pap-secrets chap-secrets; do
	grep -v "# rd-peer $ns\$" "/etc/ppp/$f" > "/etc/ppp/$f.new" || true
	# pppd gives the client the only address of its secrets line (pppoe-server -R 0.0.0.0).
	awk -v ns="$ns" -v isp="$isp" 'NF && $1 !~ /^#/ { n++; a = $4 != "" ? $4 : isp "." (9 + n)
		printf "\"%s\" * \"%s\" %s # rd-peer %s\n", $1, $2, a, ns }' "$accounts" >> "/etc/ppp/$f.new"
	chmod 600 "/etc/ppp/$f.new"
	mv "/etc/ppp/$f.new" "/etc/ppp/$f"
done
install -m 755 "$here/peer-pppoe-ipv6-up" /etc/ppp/ipv6-up.d/rd-peer
install -m 755 "$here/peer-pppoe-ipv6-down" /etc/ppp/ipv6-down.d/rd-peer

# The AppArmor profile of dhcpd allows one PID file only, and this peer runs one dhcpd for each session. rd-peer
# emulates a provider and is not a system under test, so the profile is removed until the next boot.
apparmor_parser -R /etc/apparmor.d/usr.sbin.dhcpd 2>/dev/null || true

cat > "$run/options" <<EOF
require-$auth
lcp-echo-interval 10
lcp-echo-failure 3
+ipv6
ipv6 ::1,
nodefaultroute
ipparam $ns
logfile $run/pppd.log
EOF
plugin=$(ls /usr/lib/pppd/*/pppoe.so | head -n 1)
# -k: kernel-mode PPPoE. -R 0.0.0.0: pppd selects the address of the client from the secrets line.
x pppoe-server -k -g "$plugin" -I "$nic.$vid" -L "$isp.1" -R 0.0.0.0 -N 8 -O "$run/options" \
	-X "$run/pppoe-server.pid"
echo "peer-pppoe.sh: PPPoE server on $nic.$vid in namespace $ns (RA=$ra, AUTH=$auth)"
