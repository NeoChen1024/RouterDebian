# Synthetic firewall for the lab check of the case generator (lab/README.md).
# rd-chr: ether1 is management, ether2 is link "A LAN" (a trunk with VLAN 10) and ether3 is link "A WAN".
# Import it on a CHR that has only the management configuration of chr-bootstrap.exp.
/ip dhcp-client remove [find]
/interface vlan add name=vlan10 interface=ether2 vlan-id=10
/interface list add name=LAN
/interface list add name=WAN
/interface list add name=INTERNAL include=LAN
/interface list add name=MON
/interface list member add list=LAN interface=ether2
/interface list member add list=WAN interface=ether3
/interface list member add list=MON interface=ether2
/interface list member add list=MON interface=ether3
/ip address add address=192.0.2.1/24 interface=ether2
/ip address add address=198.51.100.1/24 interface=ether3
/ip address add address=172.16.10.1/24 interface=vlan10
/ip route add dst-address=0.0.0.0/0 gateway=198.51.100.254
/ipv6 address add address=2001:db8:1::1/64 interface=ether2 advertise=no
/ipv6 address add address=2001:db8:2::1/64 interface=ether3 advertise=no
/ipv6 address add address=fd00:10::1/64 interface=vlan10 advertise=no
/ipv6 route add dst-address=::/0 gateway=2001:db8:2::fe
/ip firewall address-list add list=trusted address=192.0.2.16/28
/ip firewall address-list add list=trusted address=192.0.2.100-192.0.2.110
/ip firewall address-list add list=blocked address=203.0.113.0/24
/ipv6 firewall address-list add list=trusted6 address=2001:db8:1::10/124
/ip firewall filter add chain=input action=accept in-interface=ether1 comment=mgmt
/ip firewall filter add chain=input action=accept connection-state=established,related comment=est
/ip firewall filter add chain=input action=accept protocol=icmp icmp-options=8:0 in-interface-list=LAN comment=ping
/ip firewall filter add chain=input action=accept protocol=tcp dst-port=22 src-address-list=trusted in-interface-list=INTERNAL comment=ssh
/ip firewall filter add chain=input action=drop protocol=udp dst-port=53,123 in-interface-list=WAN comment=wan-udp
/ip firewall filter add chain=input action=drop protocol=tcp dst-port=!8080,8443 in-interface-list=WAN comment=wan-tcp
/ip firewall filter add chain=input action=jump jump-target=lan-in in-interface-list=LAN comment=to-lan-in
/ip firewall filter add chain=lan-in action=accept protocol=tcp dst-port=8000-8080 comment=web-range
/ip firewall filter add chain=lan-in action=drop src-address=192.0.2.200-192.0.2.210 comment=bad-range
/ip firewall filter add chain=lan-in action=return comment=back
/ip firewall filter add chain=input action=accept protocol=vrrp in-interface-list=LAN comment=vrrp
/ip firewall filter add chain=input action=accept protocol=udp dst-port=161 in-interface-list=MON comment=snmp
/ip firewall filter add chain=input action=accept protocol=tcp dst-port=8291 in-interface=vlan10 comment=vlan-winbox
/ip firewall filter add chain=input action=drop comment=input-drop
/ip firewall filter add chain=forward action=drop connection-state=invalid comment=fwd-invalid
/ip firewall filter add chain=forward action=accept connection-state=related comment=fwd-rel
/ip firewall filter add chain=forward action=accept connection-state=established,untracked comment=fwd-est
/ip firewall filter add chain=forward action=drop src-address-list=blocked in-interface-list=WAN comment=blocked
/ip firewall filter add chain=forward action=accept protocol=tcp dst-port=443 dst-address=192.0.2.80 in-interface=ether3 connection-state=new comment=dnat-like
/ip firewall filter add chain=forward action=drop protocol=udp in-interface=ether3 dst-address=!192.0.2.0/25 comment=udp-high
/ip firewall filter add chain=forward action=accept protocol=udp dst-port=5353 out-interface-list=MON comment=mdns-out
/ip firewall filter add chain=forward action=accept in-interface=vlan10 out-interface-list=WAN comment=vlan-out
/ip firewall filter add chain=forward action=accept in-interface-list=LAN out-interface-list=WAN comment=lan-out
/ip firewall filter add chain=forward action=drop comment=fwd-drop
/ipv6 firewall filter add chain=input action=accept in-interface=ether1 comment=mgmt6
/ipv6 firewall filter add chain=input action=accept protocol=icmpv6 icmp-options=128:0 in-interface-list=LAN comment=ping6
/ipv6 firewall filter add chain=input action=accept protocol=tcp dst-port=22 src-address-list=trusted6 comment=ssh6
/ipv6 firewall filter add chain=input action=accept protocol=udp dst-port=547 in-interface=vlan10 comment=vlan-dhcp6
/ipv6 firewall filter add chain=input action=drop comment=input-drop6
/ipv6 firewall filter add chain=forward action=accept connection-state=related comment=fwd-rel6
/ipv6 firewall filter add chain=forward action=accept connection-state=established comment=fwd-est6
/ipv6 firewall filter add chain=forward action=accept protocol=tcp dst-port=80 dst-address=2001:db8:1::80/128 in-interface-list=WAN comment=web6
/ipv6 firewall filter add chain=forward action=accept protocol=udp src-port=5000-5010 in-interface-list=LAN comment=udp6-out
/ipv6 firewall filter add chain=forward action=accept in-interface-list=LAN out-interface-list=WAN comment=lan-out6
/ipv6 firewall filter add chain=forward action=drop comment=fwd-drop6
