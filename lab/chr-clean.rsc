# Remove the lab configuration from rd-chr and keep only the management configuration of chr-bootstrap.exp
# (the address of ether1). Import it before firewall-lab.rsc or before an output of lab-config.py.
/ip firewall filter remove [find dynamic=no]
/ipv6 firewall filter remove [find dynamic=no]
/ip firewall address-list remove [find dynamic=no]
/ipv6 firewall address-list remove [find dynamic=no]
/ip route remove [find dynamic=no]
/ipv6 route remove [find dynamic=no]
/ip arp remove [find dynamic=no]
/ipv6 neighbor remove [find dynamic=no]
/interface list member remove [find dynamic=no]
/interface list remove [find builtin=no]
/ip address remove [find dynamic=no interface!=ether1]
/ipv6 address remove [find dynamic=no]
/interface vlan remove [find]
# A static routing table has no "dynamic" attribute (RouterOS 7.25.3), so "find dynamic=no" does not find it.
/routing table remove [find name!=main]
