# 2026-12-16 13:57:13 by RouterOS 7.25.3
# software id = UAFJ-5YW0
#
/interface list add comment=defconf name=WAN
/interface list add comment=defconf name=LAN
/interface list add name=tunnel
/interface list add name=passive-tunnel
/interface list add name=modem-if
/interface list add comment="VLAN3 Hosting/IoT/dad" name=HOSTING
/interface list add comment="B1 20261011" name=HOME
/interface list add comment="B1 20261011" name=IOT
/interface list add comment="B1 20261011" name=GUEST
/interface list add comment="B1 20261011 internet-only VLANs" include=IOT,GUEST name=RESTRICTED
/interface list add comment="B1 20261011 RB input limited to DNS/DHCP/NTP/ICMP" include=HOME,IOT,GUEST name=CLIENT-VLANS
/interface list add comment="B5 20261011" name=MGMT
/interface list add comment="MAC rescue 20261014: Core VLAN1 + Management" include=LAN,MGMT name=MAC-RESCUE
/interface list add comment="Router SSH allowed from" include=MGMT name=SSH-SOURCES
/interface list add comment="VRRP-C1: LAN + vrrp1 for in-interface matches (vrrp1 not in LAN: OSPF template)" include=LAN name=LAN-IN
/interface list add comment="MAPLE 20261118: internet-only tunnels" name=FRIEND
/ip firewall connection tracking set generic-timeout=30s tcp-established-timeout=1h tcp-max-retrans-timeout=30s tcp-unacked-timeout=30s udp-stream-timeout=10s udp-timeout=5s
/ip neighbor discovery-settings set discover-interface-list=MAC-RESCUE lldp-mac-phy-config=yes lldp-max-frame-size=yes lldp-vlan-info=yes
/ip settings set icmp-errors-use-inbound-interface-address=yes icmp-rate-limit=100 tcp-syncookies=yes
/interface detect-internet set detect-interface-list=WAN internet-interface-list=WAN lan-interface-list=LAN
/ip cloud set ddns-enabled=yes
/ip firewall address-list add address=59.130.14.214 list=wan_ipv4
/ip firewall address-list add address=10.16.78.63 list=pppoe_admin
/ip firewall address-list add address=10.16.78.74 list=pppoe_admin
/ip firewall address-list add address=10.16.78.88 list=pppoe_admin
/ip firewall address-list add address=10.16.78.80 list=pppoe_admin
/ip firewall address-list add address=10.16.78.0/24 list=srcnat_allowed
/ip firewall address-list add address=10.16.47.130 list=srcnat_allowed
/ip firewall address-list add address=10.16.47.110 list=srcnat_allowed
/ip firewall address-list add address=10.16.62.0/26 list=srcnat_allowed
/ip firewall address-list add address=10.16.44.0/24 list=kai_internal_v4
/ip firewall address-list add address=10.16.47.0/24 list=kai_internal_v4
/ip firewall address-list add address=10.16.62.0/24 list=kai_internal_v4
/ip firewall address-list add address=10.16.78.0/24 list=kai_internal_v4
/ip firewall address-list add address=10.16.44.0/25 comment="B1 Home" list=client_vlans_v4
/ip firewall address-list add address=10.16.44.128/26 comment="B1 IoT" list=client_vlans_v4
/ip firewall address-list add address=10.16.44.224/28 comment="B1 Guest" list=client_vlans_v4
/ip firewall address-list add address=10.16.44.0/25 comment="B1 Home" list=srcnat_allowed
/ip firewall address-list add address=10.16.44.128/26 comment="B1 IoT" list=srcnat_allowed
/ip firewall address-list add address=10.16.44.224/28 comment="B1 Guest" list=srcnat_allowed
/ip firewall address-list add address=10.16.44.3 comment="B3 20261011 Kaiportable" list=pppoe_admin
/ip firewall address-list add address=10.16.44.4 comment="B3 20261011 Kaiportable" list=pppoe_admin
/ip firewall address-list add address=10.16.44.192/27 comment="B5 Management (internet via IPv4 NAT)" list=srcnat_allowed
/ip firewall address-list add address=10.16.44.6 comment="VRRP: CRS real address VLAN10" list=vrrp_peers
/ip firewall address-list add address=10.16.44.134 comment="VRRP: CRS real address VLAN11" list=vrrp_peers
/ip firewall address-list add address=10.16.44.238 comment="VRRP: CRS real address VLAN12" list=vrrp_peers
/ip firewall address-list add address=10.16.47.137 comment="MAPLE 20261118" list=srcnat_allowed
/ip firewall address-list add address=10.16.47.137 comment="MAPLE 20261118: wg-maple" list=friend_src
/ip firewall address-list add address=10.16.47.110 comment="MAPLE 20261118: gre-nightowl" list=friend_src
/ip firewall address-list add address=10.16.47.139 comment="MAPLE 20261118 phone" list=srcnat_allowed
/ip firewall address-list add address=10.16.47.139 comment="MAPLE 20261118: wg-maple-phone" list=friend_src
/ip firewall address-list add address=0.0.0.0/8 comment="HARDEN 20261121: never valid as WAN source" list=bogon_v4
/ip firewall address-list add address=127.0.0.0/8 list=bogon_v4
/ip firewall address-list add address=169.254.0.0/16 list=bogon_v4
/ip firewall address-list add address=192.0.0.0/24 list=bogon_v4
/ip firewall address-list add address=192.0.2.0/24 list=bogon_v4
/ip firewall address-list add address=198.51.100.0/24 list=bogon_v4
/ip firewall address-list add address=203.0.113.0/24 list=bogon_v4
/ip firewall address-list add address=224.0.0.0/4 list=bogon_v4
/ip firewall address-list add address=240.0.0.0/4 list=bogon_v4
/ip firewall address-list add address=10.0.0.0/8 comment="HARDEN 20261121: private/CGNAT/benchmark, ICMP exempt" list=private_v4
/ip firewall address-list add address=100.64.0.0/10 list=private_v4
/ip firewall address-list add address=172.16.0.0/12 list=private_v4
/ip firewall address-list add address=192.168.0.0/16 list=private_v4
/ip firewall address-list add address=198.18.0.0/15 list=private_v4
/ip firewall address-list add address=10.16.47.133 comment="INPUT 20261121: ebgp-orion" list=bgp_peers
/ip firewall address-list add address=10.16.62.20 comment="HOSTLOG 20261121: HostingPVE" list=syslog_vlan3
/ip firewall address-list add address=10.16.62.4 comment="HOSTLOG 20261121: buildsrv" list=syslog_vlan3
/ip firewall address-list add address=10.16.78.6 comment="VRRP: CRS real address VLAN1 (20261215)" list=vrrp_peers
/ip firewall address-list add address=10.16.62.6 comment="VRRP: CRS real address VLAN3 (20261215)" list=vrrp_peers
/ip firewall address-list add address=10.16.78.86 comment="VRRP: KX310 real address VLAN1 (E3 20261215)" list=vrrp_peers
/ip firewall address-list add address=10.16.62.7 comment="VRRP: KX310 real address VLAN3 (E3 20261215)" list=vrrp_peers
/ip firewall address-list add address=10.16.44.7 comment="VRRP: KX310 real address VLAN10 (E3 20261215)" list=vrrp_peers
/ip firewall address-list add address=10.16.44.135 comment="VRRP: KX310 real address VLAN11 (E3 20261215)" list=vrrp_peers
/ip firewall address-list add address=10.16.44.237 comment="VRRP: KX310 real address VLAN12 (E3 20261215)" list=vrrp_peers
/ip ipsec profile set [ find default=yes ] dh-group=x25519,modp1024 enc-algorithm=aes-256 hash-algorithm=sha512 prf-algorithm=sha512
/ip ipsec peer add address=tnnrouter.kailab.cc disabled=yes exchange-mode=ike2 name=tnn
/ip ipsec peer add address=10.16.47.14/32 disabled=yes exchange-mode=ike2 name=dorm passive=yes send-initial-contact=no
/ip ipsec proposal set [ find default=yes ] auth-algorithms=sha512,sha256 enc-algorithms=aes-256-cbc,aes-256-ctr,aes-256-gcm
/ip ipsec settings set accounting=no
/ip socks access add
/ip socks users add name=kai_lin
/ip ssh set known-hosts-validation=no password-authentication=no strong-crypto=yes
/ip service set ftp disabled=yes
/ip service set ssh available-from=10.16.44.192/27,10.16.78.63/32,10.16.47.128/30,10.16.45.0/24
/ip service set telnet disabled=yes
/ip service set www disabled=yes
/ip service set reverse-proxy disabled=yes
/ip service set winbox available-from=10.16.44.192/27,10.16.78.63/32,10.16.47.128/30,10.16.45.0/24
/ip service set api available-from=10.16.78.0/24,10.16.44.192/27 disabled=yes
/ip service set api-ssl available-from=10.16.78.0/24,10.16.44.192/27 disabled=yes
/ip socks set auth-method=password version=5
/ipv6 firewall address-list add address=::/128 comment="defconf: unspecified address" list=bad_ipv6
/ipv6 firewall address-list add address=::1/128 comment="defconf: lo" list=bad_ipv6
/ipv6 firewall address-list add address=fec0::/10 comment="defconf: site-local" list=bad_ipv6
/ipv6 firewall address-list add address=::ffff:0.0.0.0/96 comment="defconf: ipv4-mapped" list=bad_ipv6
/ipv6 firewall address-list add address=::/96 comment="defconf: ipv4 compat" list=bad_ipv6
/ipv6 firewall address-list add address=100::/64 comment="defconf: discard only " list=bad_ipv6
/ipv6 firewall address-list add address=2001:db8::/32 comment="defconf: documentation" list=bad_ipv6
/ipv6 firewall address-list add address=2001:10::/28 comment="defconf: ORCHID" list=bad_ipv6
/ipv6 firewall address-list add address=3ffe::/16 comment="defconf: 6bone" list=bad_ipv6
/ipv6 firewall address-list add address=2001:9a40:2d5f:a14c:6eb3:11ff:fe86:5faa/128 comment=Atlas list=expose_ipv6_wan
/ipv6 firewall address-list add address=2001:9a40:2d5f:a14c:da3a:ddff:fe9e:3675/128 comment=Kairpi list=expose_ipv6_wan
/ipv6 firewall address-list add address=2001:9a40:2d5f:a14c::1/128 list=wan_ipv6
/ipv6 firewall address-list add address=2001:9a40:2d5f:a14c:ba59:9fff:fef2:e976/128 comment=NB17 list=expose_ipv6_wan
/ipv6 firewall address-list add address=fd6a:d057:5814:32fd::110:1/128 comment="OSPF origin explicit local prefix" list=NN-OSPF6-ORIGIN
/ipv6 firewall address-list add address=fd6a:d057:5814:32fd::/112 comment="OSPF origin local ZeroTier subnet" list=NN-OSPF6-ORIGIN
/ipv6 firewall address-list add address=fd6a:d057:5814:32fd:0:2::/96 comment="OSPF origin local tunnel subnet" list=NN-OSPF6-ORIGIN
/ipv6 firewall address-list add address=fd6a:d057:5814:32fd:0:2:130:0/127 comment="OSPF origin local VPN subnet" list=NN-OSPF6-ORIGIN
/ipv6 firewall address-list add address=fd6a:d057:5814:32fd:0:2:130:0/128 comment="OSPF origin local VPN host" list=NN-OSPF6-ORIGIN
/ipv6 firewall address-list add address=fd6a:d057:164d:21f0::/64 comment="OSPF origin Hosting subnet" list=NN-OSPF6-ORIGIN
/ipv6 firewall address-list add address=fd6a:d057:164d:21f0::1/128 comment="OSPF origin Hosting host" list=NN-OSPF6-ORIGIN
/ipv6 firewall address-list add address=fd6a:d057:164d:21dc::/64 comment="OSPF origin Home subnet (B1)" list=NN-OSPF6-ORIGIN
/ipv6 firewall address-list add address=fd6a:d057:164d:21dc::1/128 comment="OSPF origin Home host (B1)" list=NN-OSPF6-ORIGIN
/ipv6 firewall address-list add address=fd6a:d057:164d:20dc::/64 comment="OSPF origin Kaihome ULA subnet (20261015)" list=NN-OSPF6-ORIGIN
/ipv6 firewall address-list add address=fd6a:d057:164d:20dc::1/128 comment="OSPF origin Kaihome ULA host (20261015)" list=NN-OSPF6-ORIGIN
/ipv6 firewall address-list add address=fd00::/8 comment="MULTI-PD: never policy-route" list=INTERNAL6
/ipv6 firewall address-list add address=fe80::/10 comment="MULTI-PD: never policy-route" list=INTERNAL6
/ipv6 firewall address-list add address=fd6a:d057:5814:32fd:0:2:136:1/128 comment="MAPLE 20261118: wg-maple" list=friend_src6
/ipv6 firewall address-list add address=fe80::/10 comment="MAPLE 20261118: link-local" list=friend_src6
/ipv6 firewall address-list add address=fd6a:d057:5814:32fd:0:2:138:1/128 comment="MAPLE 20261118: wg-maple-phone" list=friend_src6
/ipv6 firewall address-list add address=fc00::/7 comment="HARDEN 20261121: ULA" list=wan6_bad_src
/ipv6 firewall address-list add address=ff00::/8 comment="HARDEN 20261121: multicast as source" list=wan6_bad_src
/ipv6 firewall address-list add address=3fff::/20 comment="HARDEN 20261121: documentation (RFC 9637)" list=wan6_bad_src
/ipv6 firewall address-list add address=fd6a:d057:5814:32fd::255:4/128 comment="INPUT 20261121: ibgp-borealis" list=bgp_peers6
/ipv6 firewall address-list add address=fd6a:d057:5814:32fd::2:22/128 comment="INPUT 20261121: ibgp-atlas" list=bgp_peers6
/ipv6 firewall address-list add address=fd6a:d057:5814:32fd::2:2/128 comment="INPUT 20261121: ibgp-usvps" list=bgp_peers6
/ipv6 firewall address-list add address=fd6a:d057:5814:32fd::110:132/128 comment="INPUT 20261121: ibgp-nb17-nas" list=bgp_peers6
/ipv6 firewall address-list add address=fd15:1ad:c44:db47::1/128 comment="INPUT 20261121: dn42-route-collector" list=bgp_peers6
/queue type set 0 kind=sfq
/queue type add cake-diffserv=diffserv8 cake-memlimit=1024.0KiB cake-nat=yes cake-overhead-scheme=raw cake-rtt=30ms cake-rtt-scheme=regional kind=cake name=wan-up
/queue type add cake-diffserv=diffserv8 cake-memlimit=1024.0KiB cake-nat=yes cake-overhead-scheme=raw cake-rtt=30ms cake-rtt-scheme=regional kind=cake name=wan-dl
/interface ethernet set [ find default-name=ether1 ] disable-running-check=no mtu=9000 name=VLAN1-Kaihome
/interface gre add clamp-tcp-mss=no dont-fragment=inherit local-address=59.130.14.214 name=gre-orion remote-address=103.62.153.254
/interface gre add allow-fast-path=no clamp-tcp-mss=no comment="MAPLE 20261118: friend tunnel, internet only (FRIEND)" mtu=1468 name=gre-nightowl remote-address=89.19.222.68
/interface vrrp add comment="VRRP VLAN1-Kaihome, CRS prio 100 (normally disabled)" interface=VLAN1-Kaihome name=vrrp1 priority=50
/interface wireguard add listen-port=13236 mtu=1412 name=wg-hz7qpx
/interface wireguard add comment="MAPLE 20261118: friend VPN, internet only" listen-port=13237 mtu=1412 name=wg-maple
/interface wireguard add comment="MAPLE 20261118: friend phone, internet only" listen-port=13238 mtu=1280 name=wg-maple-phone
/interface wireguard add listen-port=13233 mtu=1412 name=wg-borealis
/interface wireguard add listen-port=13232 mtu=1400 name=wg-laptop-vpn
/interface wireguard add listen-port=13234 mtu=1412 name=wg-usvps
/interface vlan add interface=VLAN1-Kaihome name=VLAN2-alternet vlan-id=2
/interface vlan add interface=VLAN1-Kaihome mtu=9000 name=VLAN3-Hosting vlan-id=3
/interface vlan add interface=VLAN1-Kaihome name=VLAN10-Home vlan-id=10
/interface vlan add interface=VLAN1-Kaihome name=VLAN11-IoT vlan-id=11
/interface vlan add interface=VLAN1-Kaihome name=VLAN12-Guest vlan-id=12
/interface vlan add interface=VLAN1-Kaihome name=VLAN20-Modem vlan-id=20
/interface vlan add interface=VLAN1-Kaihome name=VLAN80-OldNet vlan-id=80
/interface vlan add interface=VLAN1-Kaihome name=VLAN99-Mgmt vlan-id=99
/interface list member add comment=defconf interface=VLAN1-Kaihome list=LAN
/interface list member add interface=wg-laptop-vpn list=passive-tunnel
/interface list member add interface=wg-borealis list=tunnel
/interface list member add interface=wg-usvps list=tunnel
/interface list member add interface=wg-hz7qpx list=tunnel
/interface list member add interface=gre-orion list=passive-tunnel
/interface list member add interface=VLAN20-Modem list=modem-if
/interface list member add interface=VLAN3-Hosting list=HOSTING
/interface list member add interface=VLAN10-Home list=HOME
/interface list member add interface=VLAN11-IoT list=IOT
/interface list member add interface=VLAN12-Guest list=GUEST
/interface list member add interface=VLAN99-Mgmt list=MGMT
/interface list member add comment="B5 20261011 Kaiportable" interface=wg-laptop-vpn list=SSH-SOURCES
/interface list member add comment="VRRP-C1: VIP traffic has in-interface=vrrp1" interface=vrrp1 list=LAN-IN
/interface list member add comment="MAPLE 20261118" interface=wg-maple list=FRIEND
/interface list member add comment="MAPLE 20261118: nightowl internet only" interface=gre-nightowl list=FRIEND
/interface list member add comment="MAPLE 20261118: maple phone" interface=wg-maple-phone list=FRIEND
/interface wireguard peers add allowed-address=::/0,0.0.0.0/0 client-endpoint=kairouter.kailab.cc client-keepalive=10s interface=wg-laptop-vpn name=kaiportable-vpn persistent-keepalive=10s public-key="cUrpwHEuC52AdHoffAuC8XHcrKB4h7liVIiG9TTNJjo=" responder=yes
/interface wireguard peers add allowed-address=::/0,0.0.0.0/0 endpoint-address=borealis.kailab.cc endpoint-port=65401 interface=wg-borealis name=borealis persistent-keepalive=10s public-key="BmhK5uQ9APWe599Rg01FYJfFd8U2ixDQcGTbUIUkGug="
/interface wireguard peers add allowed-address=::/0,0.0.0.0/0 endpoint-address=usvps.kailab.cc endpoint-port=10052 interface=wg-usvps name=usvps persistent-keepalive=10s public-key="bgiSjtAjXEUx7myl5Xcgh6WoVBFaVb6mYiD4UPUG22o="
/interface wireguard peers add allowed-address=::/0,0.0.0.0/0 endpoint-address=92db07d922e6.sn.mynetname.net endpoint-port=13231 interface=wg-hz7qpx name=hz7qpx persistent-keepalive=10s public-key="dMPz1DHeonVDrOOYnOCO3ZFi3qbrcEHq390BVoPHvNI="
/interface wireguard peers add allowed-address=10.16.47.137/32,fd6a:d057:5814:32fd:0:2:136:1/128 !client-listen-port comment="MAPLE 20261118" interface=wg-maple name=maple persistent-keepalive=10s public-key="QhrTsSSdj1VUzs9vPUAee8o9l+dniFb1BDt2vve0Ek0=" responder=yes
/interface wireguard peers add allowed-address=10.16.47.139/32,fd6a:d057:5814:32fd:0:2:138:1/128 !client-listen-port comment="MAPLE 20261118" interface=wg-maple-phone name=maple-phone public-key="jlKgQ8GLL3YLLS92QH73APdYKEs+QAKae3liu7oLq6M=" responder=yes
/ip address add address=10.16.47.129/30 interface=wg-laptop-vpn network=10.16.47.128
/ip address add address=10.16.47.6/30 interface=wg-borealis network=10.16.47.4
/ip address add address=10.16.78.1 interface=lo network=10.16.78.1
/ip address add address=10.16.78.1 interface=wg-usvps network=10.16.47.2
/ip address add address=10.16.47.109/30 interface=gre-nightowl network=10.16.47.108
/ip address add address=10.16.78.1 interface=wg-hz7qpx network=10.16.62.193
/ip address add address=10.16.47.132 interface=gre-orion network=10.16.47.133
/ip address add address=192.168.100.2/24 interface=VLAN20-Modem network=192.168.100.0
/ip address add address=10.16.44.193/27 comment="B5 20261011 Management gateway" interface=VLAN99-Mgmt network=10.16.44.192
/ip address add address=10.16.44.226/28 comment="VRRP-C12 real address (VIP .225 on vrrp12)" interface=VLAN12-Guest network=10.16.44.224
/ip address add address=10.16.44.132/26 comment="VRRP-C11 real address (VIP 10.16.44.129 on vrrp11)" interface=VLAN11-IoT network=10.16.44.128
/ip address add address=10.16.44.5/25 comment="VRRP-C10 real address (VIP 10.16.44.1 on vrrp10)" interface=VLAN10-Home network=10.16.44.0
/ip address add address=10.16.62.2/26 comment="VRRP-C3 real address (VIP 10.16.62.1 on vrrp3)" interface=VLAN3-Hosting network=10.16.62.0
/ip address add address=10.16.44.222 comment="VRRP-READY: CRS netwatch target; enabled by vrrp-gate once hinet-pppoe0 is up 60s" interface=VLAN99-Mgmt network=10.16.44.222
/ip address add address=10.16.78.2/24 comment="VRRP-C1 real address (VIP .1 on vrrp1)" interface=VLAN1-Kaihome network=10.16.78.0
/ip address add address=10.16.78.1 comment="VRRP-C1 VIP" interface=vrrp1 network=10.16.78.1
/ip address add address=10.16.47.136/31 comment="MAPLE 20261118" interface=wg-maple network=10.16.47.136
/ip address add address=10.16.47.138/31 comment="MAPLE 20261118 phone" interface=wg-maple-phone network=10.16.47.138
/ip dns set allow-remote-requests=yes cache-max-ttl=2h servers=1.1.1.1,8.8.8.8 verify-doh-cert=yes
/ip ipsec identity add peer=tnn
/ip ipsec identity add peer=dorm
/ip ipsec policy set 0 protocol=gre
/ip ipsec policy add disabled=yes peer=tnn
/ip ipsec policy add disabled=yes peer=dorm tunnel=yes
/ip nat-pmp set enabled=yes
/ip nat-pmp interfaces add interface=VLAN1-Kaihome type=internal
/ip nat-pmp interfaces add interface=VLAN10-Home type=internal
/ip upnp set enabled=yes
/ip upnp interfaces add interface=VLAN1-Kaihome type=internal
/ip upnp interfaces add interface=VLAN10-Home type=internal
/ipv6 address add address=fd6a:d057:5814:32fd:0:2:130:0/127 advertise=no interface=wg-laptop-vpn
/ipv6 address add address=::1 from-pool=hinet_ipv6 interface=VLAN1-Kaihome
/ipv6 address add address=fd6a:d057:5814:32fd::110:1/128 advertise=no interface=lo
/ipv6 address add address=fd6a:d057:164d:21f0::1 comment="VLAN3 gateway, moved from CRS309 20261011" interface=VLAN3-Hosting
/ipv6 address add address=fd6a:d057:164d:21dc::1 comment="B1 20261011 Home ULA gateway" interface=VLAN10-Home
/ipv6 address add address=fd6a:d057:164d:20dc::1 comment="ULA 20261015 Kaihome VLAN1 stable ULA next to HiNet GUA" interface=VLAN1-Kaihome
/ipv6 address add address=::1 comment="MULTI-PD step3" from-pool=hinet1_ipv6 interface=VLAN10-Home
/ipv6 address add address=fd6a:d057:5814:32fd:0:2:136:0/127 advertise=no comment="MAPLE 20261118" interface=wg-maple
/ipv6 address add address=fd6a:d057:5814:32fd:0:2:138:0/127 advertise=no comment="MAPLE 20261118 phone" interface=wg-maple-phone
/ipv6 firewall raw add action=jump chain=prerouting comment="IPOPT 20261120 v6: extension header checks" jump-target=ipopt6
/ipv6 firewall raw add action=jump chain=prerouting comment="HARDEN 20261121: WAN anti-spoof" in-interface-list=WAN jump-target=wan6-spoof
/ipv6 firewall raw add action=notrack chain=prerouting comment="notrack IPv6 NTP requests to LAN server" dst-address-list=expose_ipv6_wan dst-port=123 in-interface-list=WAN protocol=udp
/ipv6 firewall raw add action=notrack chain=prerouting comment="notrack IPv6 NTP replies from LAN server" in-interface-list=LAN protocol=udp src-address-list=expose_ipv6_wan src-port=123
/ipv6 firewall raw add action=drop chain=prerouting comment="MAPLE 20261118: FRIEND anti-spoof" in-interface-list=FRIEND src-address-list=!friend_src6
/ipv6 nd set [ find default=yes ] ra-interval=5m-10m ra-preference=high
/ipv6 nd add interface=VLAN3-Hosting ra-interval=30s-1m ra-lifetime=3m ra-preference=high
/ipv6 nd add interface=VLAN10-Home ra-interval=30s-1m ra-lifetime=3m ra-preference=high
/ipv6 nd add interface=VLAN11-IoT ra-lifetime=none
/ipv6 nd add interface=VLAN12-Guest ra-lifetime=none
/ipv6 nd add interface=VLAN99-Mgmt ra-lifetime=none
/ipv6 nd add interface=VLAN1-Kaihome ra-interval=30s-1m ra-lifetime=3m ra-preference=high
/queue tree add bucket-size=0.01 comment="MULTI-PD 20261017: global, mark wan-up (was parent=hinet-pppoe0 no-mark)" max-limit=500M name=up-queue packet-mark=wan-up parent=global queue=wan-up
/queue tree add bucket-size=0.001 comment="QOS-DOWN 20261012" max-limit=500M name=down-queue packet-mark=wan-down parent=global queue=wan-dl
/routing bfd configuration add disabled=no interfaces=tunnel
/routing bfd configuration add comment="BFD VLAN1 20261018: FRR hosts, 1s x3" interfaces=VLAN1-Kaihome min-rx=1s min-tx=1s multiplier=3
/routing filter rule add chain=kailab-in disabled=no rule="set distance 15;\
    \nif (dst in 10.16.0.0/16) { accept; }\
    \nif (dst in fd6a:d057::/32) { accept; }\
    \n\
    \nreject;"
/routing filter rule add chain=NN-iBGP-AS4204020742-EXPORT disabled=yes rule="if (afi ipv4) { set gw 10.16.78.1 }"
/routing filter rule add chain=NN-iBGP-AS4204020742-EXPORT disabled=yes rule="if (afi ipv6) { set gw fd6a:d057:5814:32fd::110:1 }"
/routing filter rule add chain=NN-iBGP-EXPORT disabled=yes rule=accept
/routing filter rule add chain=NN-iBGP-IMPORT disabled=yes rule="if (afi ipv4) { set pref-src 10.16.78.1 }"
/routing filter rule add chain=NN-iBGP-IMPORT disabled=yes rule="if (afi ipv6) { set pref-src fd6a:d057:5814:32fd::110:1 }"
/routing filter rule add chain=NN-iBGP-IMPORT disabled=yes rule=accept
/routing filter rule add chain=NO-EXPORT disabled=yes rule=reject
/routing filter rule add chain=NO-IMPORT disabled=yes rule=reject
/routing filter rule add chain=NN-BGP-ORIGIN-EXPORT comment="Own AS only: NN origin guard; external transit unchanged" rule="if (dst in 10.16.0.0/16 && dst-len in 16-32) { accept; } if (dst in fd6a:d057::/32 && dst-len in 32-128) { accept; } if (bgp-path-len == 0) { reject; } if (bgp-as-path 4204020742\$) { reject; } accept;"
/routing id add disabled=no id=10.16.78.1 name=nn-main select-dynamic-id=""
/routing table add comment="MULTI-PD: v6 egress via hinet-pppoe1" fib name=wan6-1
/ip firewall filter add action=drop chain=forward comment="MAPLE 20261118: friend -> internet only" in-interface-list=FRIEND out-interface-list=!WAN
/ip firewall filter add action=drop chain=forward comment="MAPLE 20261118: no new conns into friend" connection-state=new out-interface-list=FRIEND
/ip firewall filter add action=accept chain=forward comment="PMTUD20261011: accept frag-needed" icmp-options=3:4 protocol=icmp
/ip firewall mangle add action=change-mss chain=forward comment="MSS20261011: SYN to PPPoE, clamp to egress MTU" new-mss=clamp-to-pmtu out-interface-list=WAN protocol=tcp tcp-flags=syn
/ip firewall mangle add action=change-mss chain=forward comment="MSS20261011: SYN from PPPoE" in-interface-list=WAN new-mss=1452 protocol=tcp tcp-flags=syn tcp-mss=1453-65535
/ip firewall mangle add action=change-mss chain=output comment="MSS20261011: router own SYN to PPPoE" new-mss=clamp-to-pmtu out-interface-list=WAN protocol=tcp tcp-flags=syn
/ip firewall nat add action=dst-nat chain=dstnat comment="KX310 NTP IPv4" dst-address-list=wan_ipv4 dst-port=123 protocol=udp to-addresses=10.16.78.86
/ip firewall nat add action=masquerade chain=srcnat comment="defconf: masquerade" ipsec-policy=out,none out-interface-list=WAN src-address-list=srcnat_allowed
/ip firewall nat add action=masquerade chain=srcnat comment="to PPPoE stuff" dst-address=192.168.100.1 src-address-list=pppoe_admin
/ip firewall nat add action=accept chain=srcnat comment="no NAT VLAN3 to LAN" out-interface-list=LAN src-address=10.16.62.0/26
/ip firewall nat add action=accept chain=srcnat comment="B1: no NAT client VLANs to LAN" out-interface-list=LAN src-address-list=client_vlans_v4
/ip firewall nat add action=masquerade chain=srcnat comment="hairpin NAT" dst-address-list=srcnat_allowed out-interface-list=LAN src-address-list=srcnat_allowed
/ip firewall nat add action=masquerade chain=srcnat comment="to 10GSW" dst-address=10.16.47.118 src-address-list=pppoe_admin
/ip firewall nat add action=dst-nat chain=dstnat comment="NB17 P2P" dst-address-list=wan_ipv4 dst-port=18080,3334,2567,1880-1885 protocol=tcp to-addresses=10.16.78.132
/ip firewall nat add action=dst-nat chain=dstnat dst-address-list=wan_ipv4 dst-port=18080,3334,2567,1880-1885 protocol=udp to-addresses=10.16.78.132
/ip firewall nat add action=dst-nat chain=dstnat comment="NB17 TS relay" dst-address-list=wan_ipv4 dst-port=4096 protocol=tcp to-addresses=10.16.78.132
/ip firewall nat add action=dst-nat chain=dstnat dst-address-list=wan_ipv4 dst-port=4096 protocol=udp to-addresses=10.16.78.132
/ip firewall nat add action=dst-nat chain=dstnat comment="Web services" dst-address-list=wan_ipv4 dst-port=80,443 protocol=tcp to-addresses=10.16.62.4
/ip firewall nat add action=dst-nat chain=dstnat comment="NB17 SEEDBOX" dst-address-list=wan_ipv4 dst-port=8080 protocol=tcp to-addresses=10.16.78.132
/ip firewall nat add action=dst-nat chain=dstnat comment="Atlas SSH" dst-address-list=wan_ipv4 dst-port=22 protocol=tcp to-addresses=10.16.78.63
/ip firewall nat add action=dst-nat chain=dstnat comment="buildsrv SSH" dst-address-list=wan_ipv4 dst-port=32768 protocol=tcp to-addresses=10.16.62.4 to-ports=22
/ip firewall nat add action=dst-nat chain=dstnat comment="ryan SSH" dst-address-list=wan_ipv4 dst-port=2223 protocol=tcp to-addresses=10.16.62.5 to-ports=22
/ip firewall nat add action=dst-nat chain=dstnat comment="Walnut BT" dst-address-list=wan_ipv4 dst-port=27015 protocol=tcp to-addresses=10.16.78.74
/ip firewall nat add action=dst-nat chain=dstnat dst-address-list=wan_ipv4 dst-port=27015 protocol=udp to-addresses=10.16.78.74
/ip firewall nat add action=dst-nat chain=dstnat dst-address-list=wan_ipv4 dst-port=7777 protocol=tcp to-addresses=10.16.78.74 to-ports=22
/ip firewall nat add action=dst-nat chain=dstnat dst-address-list=wan_ipv4 dst-port=8787 protocol=tcp to-addresses=10.16.78.74
/ip firewall nat add action=dst-nat chain=dstnat comment="Kairpi SSH" dst-address-list=wan_ipv4 dst-port=60000 protocol=tcp to-addresses=10.16.78.8
/ip firewall nat add action=dst-nat chain=dstnat comment="Kairpi relaylink WireGuard" dst-address-list=wan_ipv4 dst-port=40802 protocol=udp to-addresses=10.16.78.8
/ip firewall nat add action=dst-nat chain=dstnat comment="Atlas tinc TCP minibox (devhub dev-stack) 20261203" dst-address-list=wan_ipv4 dst-port=13274 protocol=tcp to-addresses=10.16.78.63
/ip firewall nat add action=dst-nat chain=dstnat dst-address-list=wan_ipv4 dst-port=18081 protocol=tcp to-addresses=10.16.78.8
/ip firewall nat add action=dst-nat chain=dstnat dst-address-list=wan_ipv4 dst-port=18081 protocol=udp to-addresses=10.16.78.8
/ip firewall nat add action=masquerade chain=srcnat comment="hairpin NAT VLAN3" dst-address=10.16.62.0/26 out-interface=VLAN3-Hosting src-address=10.16.62.0/26
/ipv6 firewall filter add action=drop chain=forward comment="MAPLE 20261118: friend -> internet only" in-interface-list=FRIEND out-interface-list=!WAN
/ipv6 firewall filter add action=drop chain=forward comment="MAPLE 20261118: no new conns into friend" connection-state=new out-interface-list=FRIEND
/ipv6 firewall filter add action=accept chain=forward comment="PMTUD20261011: accept packet-too-big" icmp-options=2:0 protocol=icmpv6
/ipv6 firewall mangle add action=change-mss chain=forward comment="MSS20261011: SYN to PPPoE, clamp to egress MTU" new-mss=clamp-to-pmtu out-interface-list=WAN protocol=tcp tcp-flags=syn
/ipv6 firewall mangle add action=change-mss chain=forward comment="MSS20261011: SYN from PPPoE" in-interface-list=WAN new-mss=1432 protocol=tcp tcp-flags=syn tcp-mss=1433-65535
/ipv6 firewall mangle add action=change-mss chain=output comment="MSS20261011: router own SYN to PPPoE" new-mss=clamp-to-pmtu out-interface-list=WAN protocol=tcp tcp-flags=syn
/ipv6 firewall nat add action=masquerade chain=srcnat comment="IPv6 NAT for laptop" out-interface-list=WAN src-address=fd6a:d057:5814:32fd:0:2:130:1/128
/ipv6 firewall nat add action=masquerade chain=srcnat comment="IPv6 NAT for hosting" out-interface-list=WAN src-address=fd6a:d057:164d:21f0::/60
/ipv6 firewall nat add action=dst-nat chain=dstnat comment=Web dst-address-list=HINET_PD dst-address-type=local dst-port=80,443 protocol=tcp to-address=fd6a:d057:164d:21f0:1c26:f7ff:fe4c:e23e/128
/ipv6 firewall nat add action=dst-nat chain=dstnat comment="buildsrv SSH" dst-address-list=HINET_PD dst-address-type=local dst-port=32768 protocol=tcp to-address=fd6a:d057:164d:21f0:5646:576:5ade:82f8/128 to-ports=22
/ipv6 firewall nat add action=dst-nat chain=dstnat comment="ryan SSH" dst-address-list=HINET_PD dst-address-type=local dst-port=2223 protocol=tcp to-address=fd6a:d057:164d:21f0:e0b1:c4ff:fe39:4088/128 to-ports=22
/ipv6 firewall nat add action=masquerade chain=srcnat comment="IPv6 hairpin NAT VLAN3" dst-address=fd6a:d057:164d:21f0::/64 out-interface=VLAN3-Hosting src-address=fd6a:d057:164d:21f0::/64
/ipv6 firewall nat add action=masquerade chain=srcnat comment="B1: IPv6 NAT for Home" out-interface-list=WAN src-address=fd6a:d057:164d:21dc::/64
/ipv6 firewall nat add action=masquerade chain=srcnat comment="ULA 20261015: NAT66 fallback for Kaihome ULA sources (GUA is preferred)" out-interface-list=WAN src-address=fd6a:d057:164d:20dc::/64
/ipv6 firewall nat add action=masquerade chain=srcnat comment="MAPLE 20261118: NAT66" out-interface-list=WAN src-address=fd6a:d057:5814:32fd:0:2:136:1/128
/ipv6 firewall nat add action=masquerade chain=srcnat comment="MAPLE 20261118: NAT66 phone" out-interface-list=WAN src-address=fd6a:d057:5814:32fd:0:2:138:1/128
/routing bgp instance add as=4204020742 name=bgp-instance-1 vrf=main
/routing bgp template set default afi=ip,ipv6 as=4204020742 disabled=no routing-table=main
/routing bgp connection add afi=ip,ipv6 as=4204020742 disabled=no instance=bgp-instance-1 local.address=fd6a:d057:5814:32fd::110:1 .role=ibgp name=ibgp-borealis nexthop-choice=force-self output.filter-chain=NN-BGP-ORIGIN-EXPORT remote.address=fd6a:d057:5814:32fd::255:4/128 routing-table=main templates=default vrf=main
/routing bgp connection add afi=ip,ipv6 as=4204020742 disabled=no instance=bgp-instance-1 local.address=fd6a:d057:5814:32fd::110:1 .role=ibgp-rr name=ibgp-atlas nexthop-choice=force-self output.filter-chain=NN-BGP-ORIGIN-EXPORT remote.address=fd6a:d057:5814:32fd::2:22/128 routing-table=main templates=default vrf=main
/routing bgp connection add afi=ip,ipv6 disabled=no instance=bgp-instance-1 local.address=fd6a:d057:5814:32fd::110:1 .role=ebgp-rs-client multihop=yes name=dn42-route-collector output.filter-chain=NN-BGP-ORIGIN-EXPORT remote.address=fd15:1ad:c44:db47::1/128 .as=4234166806 routing-table=main templates=default
/routing bgp connection add afi=ip,ipv6 as=4204020742 disabled=no instance=bgp-instance-1 local.address=fd6a:d057:5814:32fd::110:1 .role=ibgp name=ibgp-usvps nexthop-choice=force-self output.filter-chain=NN-BGP-ORIGIN-EXPORT remote.address=fd6a:d057:5814:32fd::2:2/128 routing-table=main templates=default vrf=main
/routing bgp connection add afi=ip disabled=no instance=bgp-instance-1 local.role=ebgp name=ebgp-orion output.filter-chain=NN-BGP-ORIGIN-EXPORT remote.address=10.16.47.133/32 .as=17835 routing-table=main templates=default
/routing bgp connection add afi=ip,ipv6 as=4204020742 disabled=no instance=bgp-instance-1 local.address=fd6a:d057:5814:32fd::110:1 .role=ibgp-rr name=ibgp-nb17-nas nexthop-choice=force-self output.filter-chain=NN-BGP-ORIGIN-EXPORT remote.address=fd6a:d057:5814:32fd::110:132/128 .as=4204020742 routing-table=main templates=default vrf=main
/routing ospf instance add disabled=no in-filter-chain=kailab-in name=ospf-v4 router-id=nn-main version=2 vrf=main
/routing ospf instance add disabled=no in-filter-chain=kailab-in name=ospf-v6 router-id=nn-main version=3 vrf=main
/routing ospf area add area-id=0.0.0.0 disabled=no instance=ospf-v4 name=ospf-area-v4 type=default
/routing ospf area add area-id=0.0.0.0 disabled=no instance=ospf-v6 name=ospf-area-v6 type=default
/routing ospf interface-template add area=ospf-area-v4 comment="BFD-removal 20261012 v4: no BFD on WAN tunnels" cost=5000 interfaces=wg-borealis,wg-usvps type=ptp use-bfd=no
/routing ospf interface-template add area=ospf-area-v4 cost=5000 disabled=no interfaces=tunnel type=ptp use-bfd=yes
/routing ospf interface-template add area=ospf-area-v6 comment="BFD-removal 20261012 v6: no BFD on WAN tunnels" cost=5000 interfaces=wg-borealis,wg-usvps prefix-list=NN-OSPF6-ORIGIN type=ptp use-bfd=no
/routing ospf interface-template add area=ospf-area-v6 cost=5000 disabled=no interfaces=tunnel prefix-list=NN-OSPF6-ORIGIN type=ptp use-bfd=yes
/routing ospf interface-template add area=ospf-area-v4 cost=10 disabled=no interfaces=LAN use-bfd=yes
/routing ospf interface-template add area=ospf-area-v6 cost=10 disabled=no interfaces=LAN prefix-list=NN-OSPF6-ORIGIN use-bfd=yes
/routing ospf interface-template add area=ospf-area-v4 disabled=no interfaces=lo passive
/routing ospf interface-template add area=ospf-area-v6 disabled=no interfaces=lo passive prefix-list=NN-OSPF6-ORIGIN
/routing ospf interface-template add area=ospf-area-v4 cost=5000 disabled=no interfaces=passive-tunnel passive
/routing ospf interface-template add area=ospf-area-v6 cost=5000 disabled=no interfaces=passive-tunnel passive prefix-list=NN-OSPF6-ORIGIN
/routing ospf interface-template add area=ospf-area-v4 comment="VLAN3 Hosting, moved from CRS309 20261011" cost=200 interfaces=VLAN3-Hosting passive
/routing ospf interface-template add area=ospf-area-v6 comment="VLAN3 Hosting, moved from CRS309 20261011" cost=200 interfaces=VLAN3-Hosting passive prefix-list=NN-OSPF6-ORIGIN
/routing ospf interface-template add area=ospf-area-v4 comment="B1 20261011 client VLANs" cost=200 interfaces=VLAN10-Home,VLAN11-IoT,VLAN12-Guest passive
/routing ospf interface-template add area=ospf-area-v6 comment="B1 20261011 Home" cost=200 interfaces=VLAN10-Home passive prefix-list=NN-OSPF6-ORIGIN
/snmp community set [ find default=yes ] addresses=::/0,0.0.0.0/0 authentication-protocol=SHA1 disabled=yes encryption-protocol=AES
/snmp community add addresses=0.0.0.0/0,::/0 authentication-protocol=SHA1 disabled=yes encryption-protocol=AES name=kai security=private
/snmp community add addresses=10.16.44.206/32 authentication-protocol=SHA256 encryption-protocol=AES name=librenms security=private
/snmp set contact=Kai_lin enabled=yes location=Kaihome trap-community=librenms trap-generators=temp-exception,interfaces trap-interfaces=all trap-version=3
/system clock set time-zone-name=Asia/Taipei
/system identity set name=Kairouter
/system note set show-at-login=no
/system ntp client set enabled=yes
/system ntp server set enabled=yes
/system ntp client servers add address=time.apple.com
/system ntp client servers add address=tick.stdtime.gov.tw
/system ntp client servers add address=time.asia.apple.com
/system ntp client servers add address=time4.facebook.com
/system ntp client servers add address=time2.facebook.com
/system ntp client servers add address=0.tw.pool.ntp.org
/system ntp client servers add address=1.tw.pool.ntp.org
/system ntp client servers add address=watch.asia.apple.com
/system ntp client servers add address=watch.stdtime.gov.tw
/system resource irq rps set VLAN1-Kaihome disabled=yes
/system scheduler add !days interval=1m name=hinet-prefix-retry on-event="/system script run hinet-prefix-reconcile" policy=read,write,test start-time=startup
/system scheduler add comment=VRRP-READY !days name=vrrp-gate on-event="/system script run vrrp-gate" policy=ftp,reboot,read,write,policy,test,password,sniff,sensitive,romon start-time=startup
/system script add dont-require-permissions=no name=cf-prefix-config owner=kai_lin policy=read,write,test source=":global cfDnsToken [/file get [find name=\"cf-dns-token.txt\"] contents]\
    \n:global cfZoneId \"65d18adede93f3424dcf538e5e456a7a\"\
    \n# Populate the three existing AAAA record IDs after Cloudflare zone inventory.\
    \n# Credentials must live in a separate protected configuration.\
    \n:global cfDnsRecords {\
    \n    {\"name\"=\"kairouter.kailab.cc\"; \"id\"=\"440aff6930e9ef04d45a2137d17d5cc2\"; \"source\"=\"router\"; \"proxied\"=false};\
    \n    {\"name\"=\"atlas.kailab.cc\"; \"id\"=\"a0b1403f8b943978ac0d6dde81fa9026\"; \"source\"=\"neighbor\"; \"interface\"=\"VLAN1-Kaihome\"; \"mac\"=\"6C:B3:11:86:5F:AA\"; \"proxied\"=false};\
    \n    {\"name\"=\"nb17.kailab.cc\"; \"id\"=\"47e9aeb12abf86d490ac912af5325992\"; \"source\"=\"neighbor\"; \"interface\"=\"VLAN1-Kaihome\"; \"mac\"=\"B8:59:9F:F2:E9:76\"; \"proxied\"=false}\
    \n}\
    \n"
/system script add comment="{\"440aff6930e9ef04d45a2137d17d5cc2\":\"2001:9a40:2d5f:a14c::1\",\"a0b1403f8b943978ac0d6dde81fa9026\":\"2001:9a40:2d5f:a14c:6eb3:11ff:fe86:5faa\",\"47e9aeb12abf86d490ac912af5325992\":\"2001:9a40:2d5f:a14c:ba59:9fff:fef2:e976\"}" dont-require-permissions=no name=cf-prefix-sync owner=kai_lin policy=read,write,test source="# Credential-free source; runtime configuration is kept separately.\
    \n# Load cloudflare-records.example.rsc with real record IDs as configuration.\
    \n# dryRun computes desired addresses without API access or credentials.\
    \n{\
    \n    :local dryRun false\
    \n    :global cfDnsToken\
    \n    :global cfZoneId\
    \n    :global cfDnsRecords\
    \n    # A nonsecret persisted cache avoids the different global-variable scopes\
    \n    # of SSH, DHCP and scheduler contexts. Write only after confirmed changes.\
    \n    :local cacheScript [/system script find where name=\"cf-prefix-sync\"]\
    \n    :if ([:len \$cacheScript] != 1) do={ :error \"Expected the installed cf-prefix-sync script\" }\
    \n    :local savedCache [/system script get \$cacheScript comment]\
    \n    :local cfLastIPv6ByRecord [:toarray \"\"]\
    \n    :if ([:len \$savedCache] > 0) do={\
    \n        :onerror cacheError in={\
    \n            :set cfLastIPv6ByRecord [:deserialize from=json value=\$savedCache]\
    \n            :if ([:typeof \$cfLastIPv6ByRecord] != \"array\") do={ :error \"Invalid cache\" }\
    \n        } do={\
    \n            :set cfLastIPv6ByRecord [:toarray \"\"]\
    \n            :log warning \"Cloudflare DNS cache unreadable; verifying records again\"\
    \n        }\
    \n    }\
    \n    # Native job lock works across DHCP and scheduler execution contexts and\
    \n    # cannot remain stuck after a terminated execution or reboot.\
    \n    :if ([:len [/system script job find where script=\"cf-prefix-sync\"]] > 1) do={ :error \"Cloudflare update already running\" }\
    \n    :if ([:len \$cfDnsRecords] = 0) do={ :error \"DNS record mappings are not configured\" }\
    \n    :if (!\$dryRun) do={\
    \n        :if (([:len \$cfDnsToken] = 0) || ([:len \$cfZoneId] = 0)) do={ :error \"Cloudflare token and zone ID are not configured\" }\
    \n        :local ids [:toarray \"\"]\
    \n        :foreach mapping in=\$cfDnsRecords do={\
    \n            :local id (\$mapping->\"id\")\
    \n            :if ([:len \$id] != 32) do={ :error \"Every configured record needs its Cloudflare record ID\" }\
    \n            :if ((\$ids->\$id) = true) do={ :error \"Duplicate Cloudflare record ID\" }\
    \n            :set (\$ids->\$id) true\
    \n        }\
    \n    }\
    \n    :local client [/ipv6 dhcp-client find where interface=\"hinet-pppoe0\"]\
    \n    :if ([:len \$client] != 1) do={ :error \"Expected one HiNet DHCPv6 client\" }\
    \n    :if ([/ipv6 dhcp-client get \$client status] != \"bound\") do={ :error \"No bound PD; leaving DNS unchanged until connectivity returns\" }\
    \n    :local pd [:tostr [/ipv6 dhcp-client get \$client prefix]]\
    \n    :local comma [:find \$pd \",\"]\
    \n    :if ([:typeof \$comma] != \"nil\") do={ :set pd [:pick \$pd 0 \$comma] }\
    \n    :local slash [:find \$pd \"/\"]\
    \n    :if ([:typeof \$slash] = \"nil\") do={ :error \"PD has no prefix length\" }\
    \n    :if ([:pick \$pd (\$slash + 1) [:len \$pd]] != \"64\") do={ :error \"Host discovery requires the current LAN /64\" }\
    \n    :local prefixBase [:toip6 [:pick \$pd 0 \$slash]]\
    \n    :local headers (\"Authorization: Bearer \" . \$cfDnsToken . \",Content-Type: application/json\")\
    \n    :local failures 0\
    \n    :onerror outerError in={\
    \n        :foreach mapping in=\$cfDnsRecords do={\
    \n            :local name (\$mapping->\"name\")\
    \n            :local id (\$mapping->\"id\")\
    \n            :onerror recordError in={\
    \n                :local suffix \".kailab.cc\"\
    \n                :if (([:len \$name] <= [:len \$suffix]) || ([:pick \$name ([:len \$name] - [:len \$suffix]) [:len \$name]] != \$suffix)) do={ :error \"Mapping is outside the kailab.cc zone\" }\
    \n                :local candidates [:toarray \"\"]\
    \n                :if ((\$mapping->\"source\") = \"router\") do={\
    \n                    :foreach address in=[/ipv6 address find where from-pool=\"hinet_ipv6\" interface=\"VLAN1-Kaihome\" disabled=no] do={\
    \n                        :local full [:tostr [/ipv6 address get \$address address]]\
    \n                        :local addr [:toip6 [:pick \$full 0 [:find \$full \"/\"]]]\
    \n                        :if ((\$addr & ffff:ffff:ffff:ffff::) = \$prefixBase) do={ :set candidates (\$candidates, \$addr) }\
    \n                    }\
    \n                } else={\
    \n                    :if ((\$mapping->\"source\") != \"neighbor\") do={ :error \"Unknown address source\" }\
    \n                    :local mac (\$mapping->\"mac\")\
    \n                    :local iface (\$mapping->\"interface\")\
    \n                    :if (([:len \$mac] = 0) || ([:len \$iface] = 0)) do={ :error \"Neighbor mapping lacks MAC or interface\" }\
    \n                    :foreach neighbor in=[/ipv6 neighbor find where interface=\$iface mac-address=\$mac] do={\
    \n                        :local state [/ipv6 neighbor get \$neighbor status]\
    \n                        :local addr [/ipv6 neighbor get \$neighbor address]\
    \n                        :if ((\$state != \"failed\") && (\$state != \"incomplete\") && ((\$addr & ffff:ffff:ffff:ffff::) = \$prefixBase)) do={ :set candidates (\$candidates, \$addr) }\
    \n                    }\
    \n                }\
    \n                :if ([:len \$candidates] != 1) do={ :error \"No unique current-prefix address; retaining DNS and retrying later\" }\
    \n                :local addr [:tostr (\$candidates->0)]\
    \n                :if (\$dryRun) do={\
    \n                    :put (\"would synchronize AAAA \" . \$name . \" = \" . \$addr)\
    \n                } else={\
    \n                    :if ((\$cfLastIPv6ByRecord->\$id) != \$addr) do={\
    \n                        :local url (\"https://api.cloudflare.com/client/v4/zones/\" . \$cfZoneId . \"/dns_records/\" . \$id)\
    \n                        :local response [/tool fetch url=\$url http-method=get http-header-field=\$headers check-certificate=yes output=user as-value duration=20s]\
    \n                        :local doc [:deserialize from=json value=(\$response->\"data\")]\
    \n                        :if ((\$doc->\"success\") != true) do={ :error \"Cloudflare GET rejected\" }\
    \n                        :local record (\$doc->\"result\")\
    \n                        :if (((\$record->\"type\") != \"AAAA\") || ((\$record->\"name\") != \$name) || ((\$record->\"proxied\") != (\$mapping->\"proxied\"))) do={ :error \"Record identity or proxy state does not match configuration\" }\
    \n                        :if ([:toip6 (\$record->\"content\")] != [:toip6 \$addr]) do={\
    \n                            :local payload [:serialize to=json value={\"content\"=\$addr} options=json.no-string-conversion]\
    \n                            :set response [/tool fetch url=\$url http-method=patch http-header-field=\$headers http-data=\$payload check-certificate=yes output=user as-value duration=20s]\
    \n                            :set doc [:deserialize from=json value=(\$response->\"data\")]\
    \n                            :if (((\$doc->\"success\") != true) || ([:toip6 ((\$doc->\"result\")->\"content\")] != [:toip6 \$addr])) do={ :error \"Cloudflare PATCH did not confirm the requested address\" }\
    \n                        }\
    \n                        :set (\$cfLastIPv6ByRecord->\$id) \$addr\
    \n                        :log info (\"Cloudflare AAAA synchronized: \" . \$name . \" = \" . \$addr)\
    \n                    }\
    \n                }\
    \n            } do={\
    \n                :set failures (\$failures + 1)\
    \n                :if (\$dryRun) do={ :put (\"would skip \" . \$name . \": \" . \$recordError) } else={\
    \n                    # Never log the raw exception, request headers or token.\
    \n                    :log warning (\"Cloudflare AAAA update deferred: \" . \$name . \"; periodic reconciliation will retry\")\
    \n                }\
    \n            }\
    \n        }\
    \n    } do={\
    \n        :error \"Cloudflare reconciliation failed; periodic execution will retry\"\
    \n    }\
    \n    :if (!\$dryRun) do={\
    \n        :local updatedCache [:serialize to=json value=\$cfLastIPv6ByRecord options=json.no-string-conversion]\
    \n        :if (\$updatedCache != \$savedCache) do={ /system script set \$cacheScript comment=\$updatedCache }\
    \n    }\
    \n    :if ((\$failures > 0) && (!\$dryRun)) do={ :error (\"Cloudflare record updates deferred: \" . \$failures) }\
    \n}\
    \n"
/system script add dont-require-permissions=no name=hinet-exposed-hosts owner=kai_lin policy=read,write,test source="# Synchronize the three verified host mappings; no other entries are changed.\
    \n# Invoke this same body from the DHCPv6 event and a 1-minute scheduler.\
    \n# A periodic run is needed because hosts learn their address after PD is bound.\
    \n{\
    \n    :local dryRun false\
    \n    :local client [/ipv6 dhcp-client find where interface=\"hinet-pppoe0\"]\
    \n    :if ([:len \$client] != 1) do={ :error \"Expected one HiNet DHCPv6 client\" }\
    \n    :local bound ([/ipv6 dhcp-client get \$client status] = \"bound\")\
    \n    :local prefixBase ::\
    \n    :if (\$bound) do={\
    \n        :local pd [:tostr [/ipv6 dhcp-client get \$client prefix]]\
    \n        # RouterOS 7.24.5 appends \", <lease lifetime>\" to this property.\
    \n        :local comma [:find \$pd \",\"]\
    \n        :if ([:typeof \$comma] != \"nil\") do={ :set pd [:pick \$pd 0 \$comma] }\
    \n        :local slash [:find \$pd \"/\"]\
    \n        :if ([:typeof \$slash] = \"nil\") do={ :error \"PD has no prefix length\" }\
    \n        :if ([:pick \$pd (\$slash + 1) [:len \$pd]] != \"64\") do={\
    \n            :error \"Host discovery requires the current LAN /64\"\
    \n        }\
    \n        :set prefixBase [:toip6 [:pick \$pd 0 \$slash]]\
    \n    }\
    \n    :local hosts {\"Atlas\"=\"6C:B3:11:86:5F:AA\"; \"Kairpi\"=\"D8:3A:DD:9E:36:75\"; \"NB17\"=\"B8:59:9F:F2:E9:76\"}\
    \n    :foreach name,mac in=\$hosts do={\
    \n        :local entries [/ipv6 firewall address-list find where list=\"expose_ipv6_wan\" comment=\$name]\
    \n        :if ([:len \$entries] != 1) do={\
    \n            :error (\"Expected exactly one existing exposure entry for \" . \$name)\
    \n        }\
    \n    }\
    \n    :foreach name,mac in=\$hosts do={\
    \n        :local entry [/ipv6 firewall address-list find where list=\"expose_ipv6_wan\" comment=\$name]\
    \n        :local candidates [:toarray \"\"]\
    \n        :if (\$bound) do={\
    \n            :foreach neighbor in=[/ipv6 neighbor find where interface=\"VLAN1-Kaihome\" mac-address=\$mac] do={\
    \n                :local state [/ipv6 neighbor get \$neighbor status]\
    \n                :local addr [/ipv6 neighbor get \$neighbor address]\
    \n                :if ((\$state != \"failed\") && (\$state != \"incomplete\")) do={\
    \n                    :if ((\$addr & ffff:ffff:ffff:ffff::) = \$prefixBase) do={\
    \n                        :set candidates (\$candidates, \$addr)\
    \n                    }\
    \n                }\
    \n            }\
    \n        }\
    \n        :if ([:len \$candidates] = 1) do={\
    \n            :local addr (\$candidates->0)\
    \n            :if (\$dryRun) do={\
    \n                :put (\"would enable \" . \$name . \" = \" . \$addr . \"/128\")\
    \n            } else={\
    \n                :if (([/ipv6 firewall address-list get \$entry address] != (\$addr . \"/128\")) || [/ipv6 firewall address-list get \$entry disabled]) do={\
    \n                    /ipv6 firewall address-list set \$entry address=(\$addr . \"/128\") disabled=no\
    \n                    :log info (\"PD exposure updated: \" . \$name . \" = \" . \$addr)\
    \n                }\
    \n            }\
    \n        } else={\
    \n            :if (\$dryRun) do={\
    \n                :put (\"would disable \" . \$name . \": \" . [:len \$candidates] . \" candidate(s)\")\
    \n            } else={\
    \n                :if (![/ipv6 firewall address-list get \$entry disabled]) do={\
    \n                    /ipv6 firewall address-list set \$entry disabled=yes\
    \n                    :log warning (\"PD exposure disabled: \" . \$name . \"; no unique current neighbor\")\
    \n                }\
    \n            }\
    \n        }\
    \n    }\
    \n}\
    \n"
/system script add dont-require-permissions=no name=hinet-prefix-reconcile owner=kai_lin policy=read,write,test source="{\
    \n    :if ([:len [/system script job find where script=\"hinet-prefix-reconcile\"]] > 1) do={ :error \"Prefix reconciliation already running\" }\
    \n    :onerror hostError in={\
    \n        /system script run hinet-exposed-hosts\
    \n    } do={\
    \n        :log warning \"HiNet host exposure reconciliation failed; periodic execution will retry\"\
    \n    }\
    \n    :onerror dnatError in={\
    \n        /system script run hinet-dnat-targets\
    \n    } do={\
    \n        :log warning \"HiNet DNAT target reconciliation failed; periodic execution will retry\"\
    \n    }\
    \n    :onerror dnsError in={\
    \n        /system script run cf-prefix-config\
    \n        /system script run cf-prefix-sync\
    \n    } do={\
    \n        :log warning \"HiNet DNS reconciliation incomplete; periodic execution will retry\"\
    \n        :error \"HiNet DNS reconciliation incomplete\"\
    \n    }\
    \n}\
    \n"
/system script add dont-require-permissions=no name=hinet-dnat-targets owner=kai_lin policy=read,write,test source="# Rewrite IPv6 DNAT targets on VLAN1 hosts with fixed interface IDs to the current HiNet /64.\
    \n# Only rules named in \$targets are touched; without a bound /64 PD nothing is changed.\
    \n{\
    \n    :local client [/ipv6 dhcp-client find where interface=\"hinet-pppoe0\"]\
    \n    :if ([:len \$client] != 1) do={ :error \"Expected one HiNet DHCPv6 client\" }\
    \n    :if ([/ipv6 dhcp-client get \$client status] != \"bound\") do={ :return \"\" }\
    \n    :local pd [:tostr [/ipv6 dhcp-client get \$client prefix]]\
    \n    # RouterOS 7.24.5 appends \", <lease lifetime>\" to this property.\
    \n    :local comma [:find \$pd \",\"]\
    \n    :if ([:typeof \$comma] != \"nil\") do={ :set pd [:pick \$pd 0 \$comma] }\
    \n    :local slash [:find \$pd \"/\"]\
    \n    :if ([:typeof \$slash] = \"nil\") do={ :error \"PD has no prefix length\" }\
    \n    :if ([:pick \$pd (\$slash + 1) [:len \$pd]] != \"64\") do={ :error \"DNAT target rewrite requires the current LAN /64\" }\
    \n    :local prefixBase [:toip6 [:pick \$pd 0 \$slash]]\
    \n    :local targets [:toarray \"\"]\
    \n    :foreach name,iid in=\$targets do={\
    \n        :local rules [/ipv6 firewall nat find where chain=\"dstnat\" comment=\$name]\
    \n        :if ([:len \$rules] != 1) do={ :error (\"Expected exactly one dstnat rule \" . \$name) }\
    \n        :local want ((\$prefixBase | [:toip6 \$iid]) . \"/128\")\
    \n        :if ([/ipv6 firewall nat get (\$rules->0) to-address] != \$want) do={\
    \n            /ipv6 firewall nat set (\$rules->0) to-address=\$want\
    \n            :log info (\"PD DNAT target updated: \" . \$name . \" = \" . \$want)\
    \n        }\
    \n    }\
    \n}\
    \n"
/system script add comment=VRRP-READY dont-require-permissions=no name=vrrp-gate owner=kai_lin policy=read,write,test source="\r\
    \n:local cnt 0\r\
    \n/ip address disable [find where comment~\"^VRRP-READY\"]\r\
    \n:log info \"vrrp-gate: ready address disabled, waiting for hinet-pppoe0\"\r\
    \n:while (\$cnt < 12) do={\r\
    \n  :delay 5s\r\
    \n  :if ([/interface get [find where name=\"hinet-pppoe0\"] running]) do={ :set cnt (\$cnt + 1) } else={ :set cnt 0 }\r\
    \n}\r\
    \n/ip address enable [find where comment~\"^VRRP-READY\"]\r\
    \n:log info \"vrrp-gate: hinet-pppoe0 up 60s, ready address enabled\"\r\
    \n"
/system logging action add name=syslogkx310 remote=10.16.44.206 remote-log-format=syslog src-address=10.16.44.193 syslog-facility=local1 syslog-time-format=iso8601 target=remote
/system logging action add name=syslognb17 remote=10.16.44.202 remote-log-format=syslog src-address=10.16.44.193 syslog-facility=local1 syslog-time-format=iso8601 target=remote
/system logging add disabled=yes topics=ospf,debug
/system logging add action=syslogkx310 topics=info
/system logging add action=syslogkx310 topics=warning
/system logging add action=syslogkx310 topics=error
/system logging add action=syslogkx310 topics=critical
/system logging add action=syslognb17 topics=info
/system logging add action=syslognb17 topics=warning
/system logging add action=syslognb17 topics=error
/system logging add action=syslognb17 topics=critical
/tool bandwidth-server set enabled=no
/tool mac-server set allowed-interface-list=MAC-RESCUE
/tool mac-server mac-winbox set allowed-interface-list=MAC-RESCUE
/user ssh-keys add info=kai_lin@Workbench key="ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIEFCr1POKAbRFqw+Qz18BTqT9O+nnBfznrqH5b9UGfQh" user=kai_lin
/interface list add comment="QOS-DOWN 20261012 PPPoE-underlay interfaces" include=WAN,tunnel,passive-tunnel,FRIEND name=QOS-WAN
/interface pppoe-client add add-default-route=yes disabled=no interface=VLAN20-Modem name=hinet-pppoe0 user=99945505@ip.hinet.net
/interface pppoe-client add comment="MULTI-PD: IPv6 PD for Home" disabled=no interface=VLAN20-Modem name=hinet-pppoe1 user=99945505@hinet.net
/interface vrrp add comment="VRRP VLAN3-Hosting, CRS prio 100" interface=VLAN3-Hosting name=vrrp3 priority=50 vrid=3
/interface vrrp add comment="VRRP VLAN10-Home, CRS prio 100" interface=VLAN10-Home name=vrrp10 priority=50 vrid=10
/interface vrrp add comment="VRRP VLAN11-IoT, CRS prio 100" interface=VLAN11-IoT name=vrrp11 priority=50 vrid=11
/interface vrrp add comment="VRRP Guest, CRS prio 100" interface=VLAN12-Guest name=vrrp12 priority=50 vrid=12
/interface list member add interface=hinet-pppoe0 list=WAN
/interface list member add comment=MULTI-PD interface=hinet-pppoe1 list=WAN
/interface list member add comment="VRRP: traffic to the VIP has in-interface=vrrp12" interface=vrrp12 list=GUEST
/interface list member add comment="VRRP: VIP traffic has in-interface=vrrp11" interface=vrrp11 list=IOT
/interface list member add comment="VRRP: VIP traffic has in-interface=vrrp10" interface=vrrp10 list=HOME
/interface list member add comment="VRRP: VIP traffic has in-interface=vrrp3" interface=vrrp3 list=HOSTING
/ip address add address=10.16.44.225 comment="VRRP-C12 VIP Guest" interface=vrrp12 network=10.16.44.225
/ip address add address=10.16.44.129 comment="VRRP-C11 VIP" interface=vrrp11 network=10.16.44.129
/ip address add address=10.16.44.1 comment="VRRP-C10 VIP" interface=vrrp10 network=10.16.44.1
/ip address add address=10.16.62.1 comment="VRRP-C3 VIP" interface=vrrp3 network=10.16.62.1
/ip firewall raw add action=drop chain=prerouting comment="IPOPT 20261120: drop IPv4 options from WAN/tunnels/FRIEND" in-interface-list=QOS-WAN ipv4-options=any
/ip firewall raw add action=drop chain=prerouting comment="IPOPT 20261120: drop IPv4 options, other interfaces (LAN/VLANs/mgmt, IGMP included)" ipv4-options=any
/ip firewall raw add action=jump chain=prerouting comment="HARDEN 20261121: WAN anti-spoof" in-interface-list=WAN jump-target=wan4-spoof
/ip firewall raw add action=drop chain=prerouting comment="MAPLE 20261118: FRIEND anti-spoof" in-interface-list=FRIEND src-address-list=!friend_src
/ip firewall raw add action=drop chain=wan4-spoof comment="HARDEN 20261121: WAN src = own address" src-address-type=local
/ip firewall raw add action=drop chain=wan4-spoof comment="HARDEN 20261121: WAN src bogon" src-address-list=bogon_v4
/ip firewall raw add action=drop chain=wan4-spoof comment="HARDEN 20261121: WAN src private/CGNAT (ICMP exempt for PMTUD/traceroute)" protocol=!icmp src-address-list=private_v4
/ip firewall raw add action=drop chain=wan4-spoof comment="HARDEN 20261121: WAN dst not ours (pre-dstnat)" dst-address-type=!local
/ip nat-pmp interfaces add interface=hinet-pppoe0 type=external
/ip upnp interfaces add interface=hinet-pppoe0 type=external
/ipv6 firewall raw add action=drop chain=ipopt6 comment="IPOPT 20261120 v6: Hop-by-Hop from WAN/tunnels/FRIEND (LAN keeps it: MLD)" headers=hop:contains in-interface-list=QOS-WAN
/ipv6 firewall raw add action=drop chain=ipopt6 comment="IPOPT 20261120 v6: Routing header (any type), all interfaces" headers=route:contains
/ipv6 firewall raw add action=drop chain=ipopt6 comment="IPOPT 20261120 v6: Destination Options, all interfaces (no ip6tnl/ip6gre in use)" headers=dst:contains
/ipv6 firewall raw add action=drop chain=ipopt6 comment="IPOPT 20261120 v6: Mobility header (MIPv6 not used)" protocol=135
/ipv6 firewall raw add action=drop chain=ipopt6 comment="IPOPT 20261120 v6: HIP (not used)" protocol=139
/ipv6 firewall raw add action=drop chain=ipopt6 comment="IPOPT 20261120 v6: Shim6 (not used)" protocol=140
/ipv6 firewall raw add action=drop chain=ipopt6 comment="IPOPT 20261120 v6: experimental 253" protocol=253
/ipv6 firewall raw add action=drop chain=ipopt6 comment="IPOPT 20261120 v6: experimental 254" protocol=254
/ipv6 firewall raw add action=drop chain=wan6-spoof comment="HARDEN 20261121: WAN src bad_ipv6" src-address-list=bad_ipv6
/ipv6 firewall raw add action=drop chain=wan6-spoof comment="HARDEN 20261121: WAN src ULA/multicast/doc" src-address-list=wan6_bad_src
/ipv6 firewall raw add action=drop chain=wan6-spoof comment="HARDEN 20261121: WAN src = own PD" src-address-list=HINET_PD
/ipv6 firewall raw add action=drop chain=wan6-spoof comment="HARDEN 20261121: WAN src = own PD1" src-address-list=HINET_PD1
/ipv6 firewall raw add action=return chain=wan6-spoof comment="HARDEN 20261121: WAN dst in PD" dst-address-list=HINET_PD
/ipv6 firewall raw add action=return chain=wan6-spoof comment="HARDEN 20261121: WAN dst in PD1" dst-address-list=HINET_PD1
/ipv6 firewall raw add action=return chain=wan6-spoof comment="HARDEN 20261121: WAN dst link-local" dst-address=fe80::/10
/ipv6 firewall raw add action=return chain=wan6-spoof comment="HARDEN 20261121: WAN dst link-scope multicast" dst-address=ff02::/16
/ipv6 firewall raw add action=drop chain=wan6-spoof comment="HARDEN 20261121: WAN dst not ours"
/ip firewall filter add action=fasttrack-connection chain=forward comment="fasttrack established/related" connection-state=established,related in-interface-list=!QOS-WAN out-interface-list=!QOS-WAN
/ip firewall filter add action=accept chain=forward comment="defconf: accept established,related, untracked" connection-state=established,related,untracked
/ip firewall filter add action=accept chain=input comment="defconf: accept established,related,untracked" connection-state=established,related,untracked
/ip firewall filter add action=drop chain=input comment="defconf: drop invalid" connection-state=invalid
/ip firewall filter add action=drop chain=input dst-port=53 in-interface-list=WAN protocol=udp
/ip firewall filter add action=drop chain=input comment="No SNMP access from WAN" dst-port=161,162 in-interface-list=WAN protocol=udp
/ip firewall filter add action=accept chain=forward comment="HARDEN 20261121: allow VLAN1 hairpin invalid (VRRP VIP, asymmetric via Atlas/NB17)" connection-state=invalid in-interface-list=LAN-IN out-interface=VLAN1-Kaihome
/ip firewall filter add action=drop chain=forward comment="HARDEN 20261121: drop invalid" connection-state=invalid
/ip firewall filter add action=accept chain=forward comment="VLAN3 policy: allow Atlas (20261215: in-interface-list HOSTING, was VLAN3-Hosting only)" dst-address=10.16.78.63 in-interface-list=HOSTING
/ip firewall filter add action=accept chain=forward comment="VLAN3 policy: allow NB17 (20261215: in-interface-list HOSTING, was VLAN3-Hosting only)" dst-address=10.16.78.132 in-interface-list=HOSTING
/ip firewall filter add action=accept chain=forward comment="HOSTLOG 20261121: VLAN3 hosts -> KX310 rsyslog" dst-address=10.16.78.86 dst-port=514 in-interface-list=HOSTING protocol=tcp src-address-list=syslog_vlan3
/ip firewall filter add action=drop chain=forward comment="VLAN3 policy: drop other Kailab internal (20261215: in-interface-list HOSTING, was VLAN3-Hosting only)" dst-address-list=kai_internal_v4 in-interface-list=HOSTING out-interface=!VLAN3-Hosting
/ip firewall filter add action=drop chain=forward comment="B1: Home -> IoT/Guest drop" in-interface-list=HOME out-interface-list=RESTRICTED
/ip firewall filter add action=accept chain=forward comment="B2: IoT -> NB17 MQTT" dst-address=10.16.78.132 dst-port=1883 in-interface-list=IOT protocol=tcp
/ip firewall filter add action=drop chain=forward comment="B1: IoT/Guest -> Kailab internal drop" dst-address-list=kai_internal_v4 in-interface-list=RESTRICTED
/ip firewall filter add action=drop chain=forward comment="B1: new connections into Guest drop" connection-state=new out-interface-list=GUEST
/ip firewall filter add action=drop chain=forward comment="B5: Mgmt -> Kailab internal drop" dst-address=10.16.0.0/16 in-interface-list=MGMT
/ip firewall filter add action=accept chain=forward comment="B5: Atlas -> Mgmt" in-interface-list=LAN-IN out-interface-list=MGMT src-address=10.16.78.63
/ip firewall filter add action=accept chain=forward comment="B5: wg-laptop-vpn -> Mgmt" in-interface=wg-laptop-vpn out-interface-list=MGMT
/ip firewall filter add action=drop chain=forward comment="B5: other -> Mgmt drop" connection-state=new out-interface-list=MGMT
/ip firewall filter add action=drop chain=forward comment="defconf: drop all from WAN not DSTNATed" connection-nat-state=!dstnat connection-state=new in-interface-list=WAN
/ip firewall filter add action=accept chain=input comment="HARDEN 20261120: SNMP from KX310 mgmt0 (LibreNMS)" dst-port=161 in-interface-list=MGMT protocol=udp src-address=10.16.44.206
/ip firewall filter add action=accept chain=input comment="B1: client VLANs -> RB DNS/DHCP/NTP" dst-port=53,67,123 in-interface-list=CLIENT-VLANS protocol=udp
/ip firewall filter add action=accept chain=input comment="B1: client VLANs -> RB DNS (tcp)" dst-port=53 in-interface-list=CLIENT-VLANS protocol=tcp
/ip firewall filter add action=accept chain=input comment="B1: client VLANs -> RB ICMP" in-interface-list=CLIENT-VLANS protocol=icmp
/ip firewall filter add action=accept chain=input comment="B3: Home -> wg-laptop-vpn (Kaiportable)" dst-port=13232 in-interface-list=HOME protocol=udp
/ip firewall filter add action=accept chain=input comment="VRRP: CRS adverts on client VLANs" dst-address=224.0.0.18 in-interface-list=CLIENT-VLANS protocol=vrrp src-address-list=vrrp_peers
/ip firewall filter add action=accept chain=input comment="INPUT 20261121: Home -> UPnP SSDP / NAT-PMP+PCP" dst-port=1900,5351 in-interface-list=HOME protocol=udp
/ip firewall filter add action=accept chain=input comment="INPUT 20261121: Home -> UPnP control" dst-port=2828 in-interface-list=HOME protocol=tcp
/ip firewall filter add action=drop chain=input comment="B1: client VLANs -> RB drop rest" in-interface-list=CLIENT-VLANS
/ip firewall filter add action=accept chain=input comment="B5: Mgmt -> RB SSH/DNS/WinBox" dst-port=22,53,8291 in-interface-list=MGMT protocol=tcp
/ip firewall filter add action=accept chain=input comment="B5: Mgmt -> RB DNS/NTP" dst-port=53,123 in-interface-list=MGMT protocol=udp
/ip firewall filter add action=accept chain=input comment="B5: Mgmt -> RB ICMP" in-interface-list=MGMT protocol=icmp
/ip firewall filter add action=drop chain=input comment="B5: Mgmt -> RB drop rest" in-interface-list=MGMT
/ip firewall filter add action=drop chain=input comment="MAPLE 20261118: friend -> router ICMP only" in-interface-list=FRIEND protocol=!icmp
/ip firewall filter add action=accept chain=input comment="defconf: accept ICMP" protocol=icmp
/ip firewall filter add action=accept chain=forward comment="defconf: accept in ipsec policy" ipsec-policy=in,ipsec
/ip firewall filter add action=accept chain=forward comment="defconf: accept out ipsec policy" ipsec-policy=out,ipsec
/ip firewall filter add action=accept chain=forward comment="B3: Home pppoe_admin -> GPON stick" dst-address=192.168.100.1 in-interface-list=HOME out-interface-list=modem-if src-address-list=pppoe_admin
/ip firewall filter add action=accept chain=forward comment="allow only LAN to access GPON stick" dst-address=192.168.100.1 in-interface-list=LAN-IN out-interface-list=modem-if src-address-list=pppoe_admin
/ip firewall filter add action=drop chain=forward dst-address=192.168.100.1 out-interface-list=modem-if
/ip firewall filter add action=accept chain=input comment="B5: Atlas (Core) -> RB SSH" dst-port=22 in-interface-list=LAN-IN protocol=tcp src-address=10.16.78.63
/ip firewall filter add action=drop chain=input comment="drop router SSH not from Mgmt/laptop VPN/ZT (Atlas accepted above)" dst-port=22 in-interface-list=!SSH-SOURCES protocol=tcp
/ip firewall filter add action=accept chain=input comment="WAN-INPUT: WireGuard port range 13232-13247" dst-port=13232-13247 in-interface-list=WAN protocol=udp
/ip firewall filter add action=accept chain=input comment="WAN-INPUT: GRE tunnels" in-interface-list=WAN protocol=gre
/ip firewall filter add action=drop chain=input comment="WAN-INPUT: drop everything else from WAN" in-interface-list=WAN
/ip firewall filter add action=accept chain=in-internal comment="INPUT 20261121: DNS/NTP" dst-port=53,123 protocol=udp
/ip firewall filter add action=accept chain=in-internal comment="INPUT 20261121: DNS tcp" dst-port=53 protocol=tcp
/ip firewall filter add action=accept chain=in-internal comment="INPUT 20261121: traceroute" dst-port=33434-33534 protocol=udp
/ip firewall filter add action=accept chain=input comment="INPUT 20261121: router to itself" in-interface=lo
/ip firewall filter add action=accept chain=input comment="INPUT 20261121: BGP from peers" dst-port=179 protocol=tcp src-address-list=bgp_peers
/ip firewall filter add action=jump chain=input comment="INPUT 20261121: LAN-IN services" in-interface-list=LAN-IN jump-target=in-internal
/ip firewall filter add action=jump chain=input comment="INPUT 20261121: HOSTING services" in-interface-list=HOSTING jump-target=in-internal
/ip firewall filter add action=jump chain=input comment="INPUT 20261121: tunnel services" in-interface-list=tunnel jump-target=in-internal
/ip firewall filter add action=jump chain=input comment="INPUT 20261121: passive-tunnel services" in-interface-list=passive-tunnel jump-target=in-internal
/ip firewall filter add action=accept chain=input comment="INPUT 20261121: OSPF LAN" in-interface-list=LAN-IN protocol=ospf
/ip firewall filter add action=accept chain=input comment="INPUT 20261121: OSPF tunnels" in-interface-list=tunnel protocol=ospf
/ip firewall filter add action=accept chain=input comment="INPUT 20261121: BFD LAN" dst-port=3784,4784 in-interface-list=LAN-IN protocol=udp
/ip firewall filter add action=accept chain=input comment="INPUT 20261121: BFD tunnels" dst-port=3784,4784 in-interface-list=tunnel protocol=udp
/ip firewall filter add action=accept chain=input comment="INPUT 20261121: VRRP CRS on VLAN1" in-interface-list=LAN-IN protocol=vrrp src-address-list=vrrp_peers
/ip firewall filter add action=accept chain=input comment="INPUT 20261121: VRRP CRS on VLAN3" in-interface-list=HOSTING protocol=vrrp src-address-list=vrrp_peers
/ip firewall filter add action=accept chain=input comment="INPUT 20261121: SSH from SSH-SOURCES (laptop VPN)" dst-port=22 in-interface-list=SSH-SOURCES protocol=tcp
/ip firewall filter add action=accept chain=input comment="INPUT 20261121: WinBox LAN (service available-from limits)" dst-port=8291 in-interface-list=LAN-IN protocol=tcp
/ip firewall filter add action=accept chain=input comment="INPUT 20261121: WinBox laptop VPN" dst-port=8291 in-interface-list=passive-tunnel protocol=tcp
/ip firewall filter add action=accept chain=input comment="INPUT 20261121: UPnP SSDP / NAT-PMP+PCP LAN" dst-port=1900,5351 in-interface-list=LAN-IN protocol=udp
/ip firewall filter add action=accept chain=input comment="INPUT 20261121: UPnP control LAN" dst-port=2828 in-interface-list=LAN-IN protocol=tcp
/ip firewall filter add action=accept chain=input comment="INPUT 20261121: MNDP LAN" dst-port=5678 in-interface-list=LAN-IN protocol=udp
/ip firewall filter add action=drop chain=input comment="INPUT 20261121: MNDP noise from other zones (quiet)" dst-port=5678 protocol=udp
/ip firewall filter add action=log chain=input comment="INPUT 20261121: log catch-all (rate limited)" limit=10/1m,5:packet log-prefix=IN4-DROP
/ip firewall filter add action=reject chain=input comment="INPUT 20261121: input catch-all drop" protocol=tcp reject-with=tcp-reset
/ip firewall filter add action=reject chain=input comment="INPUT 20261121: input catch-all drop" reject-with=icmp-admin-prohibited
/ip firewall mangle add action=mark-packet chain=forward comment="QOS-DOWN 20261012" in-interface-list=QOS-WAN new-packet-mark=wan-down passthrough=no
/ip firewall mangle add action=mark-packet chain=postrouting comment="MULTI-PD QoS up" new-packet-mark=wan-up out-interface-list=WAN
/ipv6 dhcp-client add add-default-route=yes dhcp-options="" interface=hinet-pppoe0 pool-name=hinet_ipv6 pool-prefix-length=64 prefix-address-lists=HINET_PD prefix-hint=2001:9a40:2d5f:a14c::/64 request=prefix script=":onerror e in={ /system script run hinet-prefix-reconcile } do={ :log warning \"HiNet DHCP event reconciliation deferred; scheduler will retry\" }" use-peer-dns=no
/ipv6 dhcp-client add add-default-route=yes comment=MULTI-PD custom-duid=0003000102002765ddf4 default-route-tables=wan6-1 dhcp-options="" interface=hinet-pppoe1 pool-name=hinet1_ipv6 pool-prefix-length=64 prefix-address-lists=HINET_PD1,INTERNAL6 prefix-hint=2001:9a40:2d5f:aa31::/64 request=prefix use-peer-dns=no
/ipv6 firewall filter add action=fasttrack-connection chain=forward connection-state=established,related in-interface-list=!QOS-WAN out-interface-list=!QOS-WAN
/ipv6 firewall filter add action=accept chain=forward comment="defconf: accept established,related,untracked" connection-state=established,related,untracked
/ipv6 firewall filter add action=drop chain=forward comment="B1: IoT/Guest no IPv6 forwarding" in-interface-list=RESTRICTED
/ipv6 firewall filter add action=drop chain=forward comment="B1: new IPv6 into IoT/Guest drop" connection-state=new out-interface-list=RESTRICTED
/ipv6 firewall filter add action=drop chain=forward comment="B1: Home -> IoT/Guest drop" in-interface-list=HOME out-interface-list=RESTRICTED
/ipv6 firewall filter add action=drop chain=forward comment="B1: WAN -> Home drop" connection-state=new in-interface-list=WAN out-interface-list=HOME
/ipv6 firewall filter add action=drop chain=forward comment="B5: Mgmt no IPv6 forwarding" in-interface-list=MGMT
/ipv6 firewall filter add action=drop chain=forward comment="B5: no IPv6 into Mgmt" out-interface-list=MGMT
/ipv6 firewall filter add action=accept chain=forward comment="allow untracked IPv6 NTP requests to LAN server" connection-state=untracked dst-address-list=expose_ipv6_wan dst-port=123 in-interface-list=WAN protocol=udp
/ipv6 firewall filter add action=accept chain=forward comment="allow untracked IPv6 NTP replies from LAN server" connection-state=untracked in-interface-list=LAN protocol=udp src-address-list=expose_ipv6_wan src-port=123
/ipv6 firewall filter add action=accept chain=forward comment="accept WAN facing machines" dst-address-list=expose_ipv6_wan
/ipv6 firewall filter add action=accept chain=forward comment="VLAN3 policy: allow exposed LAN hosts" dst-address-list=expose_ipv6_wan in-interface=VLAN3-Hosting out-interface-list=LAN
/ipv6 firewall filter add action=drop chain=forward comment="VLAN3 policy: drop to LAN" in-interface=VLAN3-Hosting out-interface-list=LAN
/ipv6 firewall filter add action=drop chain=forward comment="VLAN3 policy: drop other Kailab ULA" dst-address=fd6a:d057::/32 in-interface=VLAN3-Hosting out-interface=!VLAN3-Hosting
/ipv6 firewall filter add action=accept chain=forward comment="HARDEN 20261121: allow VLAN1 hairpin invalid (hosts not accepting redirects)" connection-state=invalid in-interface-list=LAN-IN out-interface=VLAN1-Kaihome
/ipv6 firewall filter add action=drop chain=forward comment="defconf: drop invalid" connection-state=invalid
/ipv6 firewall filter add action=drop chain=forward comment="defconf: drop packets with bad src ipv6" src-address-list=bad_ipv6
/ipv6 firewall filter add action=drop chain=forward comment="defconf: drop packets with bad dst ipv6" dst-address-list=bad_ipv6
/ipv6 firewall filter add action=drop chain=forward comment="defconf: rfc4890 drop hop-limit=1" hop-limit=equal:1 protocol=icmpv6
/ipv6 firewall filter add action=accept chain=forward comment="defconf: accept ICMPv6" protocol=icmpv6
/ipv6 firewall filter add action=accept chain=forward comment="defconf: accept HIP" disabled=yes protocol=139
/ipv6 firewall filter add action=accept chain=forward comment="defconf: accept IKE" disabled=yes dst-port=500,4500 protocol=udp
/ipv6 firewall filter add action=accept chain=forward comment="defconf: accept ipsec AH" disabled=yes protocol=ipsec-ah
/ipv6 firewall filter add action=accept chain=forward comment="defconf: accept ipsec ESP" disabled=yes protocol=ipsec-esp
/ipv6 firewall filter add action=accept chain=forward comment="defconf: accept all that matches ipsec policy" disabled=yes ipsec-policy=in,ipsec
/ipv6 firewall filter add action=accept chain=forward comment="Allow IPv6 Web DNAT to buildsrv" connection-nat-state=dstnat connection-state=new dst-address=fd6a:d057:164d:21f0:1c26:f7ff:fe4c:e23e/128 dst-port=80,443 in-interface-list=WAN protocol=tcp
/ipv6 firewall filter add action=drop chain=forward comment="drop from WAN to Hosting" in-interface-list=WAN out-interface-list=HOSTING
/ipv6 firewall filter add action=accept chain=forward comment="accept WAN DSTNATed to LAN" connection-nat-state=dstnat connection-state=new in-interface-list=WAN out-interface-list=LAN
/ipv6 firewall filter add action=drop chain=forward comment="drop from WAN to LAN" in-interface-list=WAN out-interface-list=LAN
/ipv6 firewall filter add action=accept chain=input comment="defconf: accept established,related,untracked" connection-state=established,related,untracked
/ipv6 firewall filter add action=drop chain=input comment="defconf: drop invalid" connection-state=invalid
/ipv6 firewall filter add action=accept chain=input comment="defconf: accept ICMPv6" protocol=icmpv6
/ipv6 firewall filter add action=accept chain=input comment="B1: client VLANs -> RB DNS/NTP" dst-port=53,123 in-interface-list=CLIENT-VLANS protocol=udp
/ipv6 firewall filter add action=accept chain=input comment="B1: client VLANs -> RB DNS (tcp)" dst-port=53 in-interface-list=CLIENT-VLANS protocol=tcp
/ipv6 firewall filter add action=drop chain=input comment="B1: client VLANs -> RB drop rest" in-interface-list=CLIENT-VLANS
/ipv6 firewall filter add action=drop chain=input comment="B5: Mgmt IPv6 input drop (ICMPv6 above)" in-interface-list=MGMT
/ipv6 firewall filter add action=drop chain=input comment="MAPLE 20261118: friend -> router ICMPv6 only" in-interface-list=FRIEND protocol=!icmpv6
/ipv6 firewall filter add action=accept chain=input comment="defconf: accept UDP traceroute" dst-port=33434-33534 protocol=udp
/ipv6 firewall filter add action=accept chain=input comment="defconf: accept DHCPv6-Client prefix delegation." dst-port=546 protocol=udp src-address=fe80::/10
/ipv6 firewall filter add action=accept chain=input comment="defconf: accept IKE" disabled=yes dst-port=500,4500 protocol=udp
/ipv6 firewall filter add action=accept chain=input comment="defconf: accept ipsec AH" disabled=yes protocol=ipsec-ah
/ipv6 firewall filter add action=accept chain=input comment="defconf: accept ipsec ESP" disabled=yes protocol=ipsec-esp
/ipv6 firewall filter add action=accept chain=input comment="defconf: accept all that matches ipsec policy" disabled=yes ipsec-policy=in,ipsec
/ipv6 firewall filter add action=drop chain=input comment="drop SNMP from WAN" dst-port=161,162 in-interface-list=WAN protocol=udp
/ipv6 firewall filter add action=drop chain=input comment="drop SOCKS5 from WAN" dst-port=1080 in-interface-list=WAN protocol=tcp
/ipv6 firewall filter add action=drop chain=input comment="drop router SSH not from Mgmt/laptop VPN/ZT" dst-port=22 in-interface-list=!SSH-SOURCES protocol=tcp
/ipv6 firewall filter add action=accept chain=input comment="WAN-INPUT: WireGuard port range 13232-13247" dst-port=13232-13247 in-interface-list=WAN protocol=udp
/ipv6 firewall filter add action=drop chain=input comment="WAN-INPUT: drop everything else from WAN" in-interface-list=WAN
/ipv6 firewall filter add action=drop chain=forward comment="HARDEN 20261120: drop other new from WAN (v6 catch-all)" connection-state=new in-interface-list=WAN
/ipv6 firewall filter add action=accept chain=in6-internal comment="INPUT 20261121: DNS/NTP" dst-port=53,123 protocol=udp
/ipv6 firewall filter add action=accept chain=in6-internal comment="INPUT 20261121: DNS tcp" dst-port=53 protocol=tcp
/ipv6 firewall filter add action=accept chain=input comment="INPUT 20261121: router to itself" in-interface=lo
/ipv6 firewall filter add action=accept chain=input comment="INPUT 20261121: BGP from peers" dst-port=179 protocol=tcp src-address-list=bgp_peers6
/ipv6 firewall filter add action=jump chain=input comment="INPUT 20261121: LAN-IN services" in-interface-list=LAN-IN jump-target=in6-internal
/ipv6 firewall filter add action=jump chain=input comment="INPUT 20261121: HOSTING services" in-interface-list=HOSTING jump-target=in6-internal
/ipv6 firewall filter add action=jump chain=input comment="INPUT 20261121: tunnel services" in-interface-list=tunnel jump-target=in6-internal
/ipv6 firewall filter add action=jump chain=input comment="INPUT 20261121: passive-tunnel services" in-interface-list=passive-tunnel jump-target=in6-internal
/ipv6 firewall filter add action=accept chain=input comment="INPUT 20261121: OSPFv3 LAN" in-interface-list=LAN-IN protocol=ospf
/ipv6 firewall filter add action=accept chain=input comment="INPUT 20261121: OSPFv3 tunnels" in-interface-list=tunnel protocol=ospf
/ipv6 firewall filter add action=accept chain=input comment="INPUT 20261121: BFD LAN" dst-port=3784,4784 in-interface-list=LAN-IN protocol=udp
/ipv6 firewall filter add action=accept chain=input comment="INPUT 20261121: BFD tunnels" dst-port=3784,4784 in-interface-list=tunnel protocol=udp
/ipv6 firewall filter add action=accept chain=input comment="INPUT 20261121: SSH from SSH-SOURCES (laptop VPN)" dst-port=22 in-interface-list=SSH-SOURCES protocol=tcp
/ipv6 firewall filter add action=accept chain=input comment="INPUT 20261121: MNDP LAN" dst-port=5678 in-interface-list=LAN-IN protocol=udp
/ipv6 firewall filter add action=drop chain=input comment="INPUT 20261121: MNDP noise from other zones (quiet)" dst-port=5678 protocol=udp
/ipv6 firewall filter add action=log chain=input comment="INPUT 20261121: log catch-all (rate limited)" limit=10/1m,5:packet log-prefix=IN6-DROP
/ipv6 firewall filter add action=reject chain=input comment="INPUT 20261121: input catch-all drop" protocol=tcp reject-with=tcp-reset
/ipv6 firewall filter add action=reject chain=input comment="INPUT 20261121: input catch-all drop" reject-with=icmp-admin-prohibited
/ipv6 firewall mangle add action=mark-packet chain=forward comment="QOS-DOWN 20261012" in-interface-list=QOS-WAN new-packet-mark=wan-down passthrough=no
/ipv6 firewall mangle add action=mark-packet chain=postrouting comment="MULTI-PD QoS up" new-packet-mark=wan-up out-interface-list=WAN
/ipv6 firewall mangle add action=accept chain=prerouting comment="MULTI-PD step3: Home GUA -> Kaihome GUA stays on main" dst-address-list=HINET_PD src-address-list=HINET_PD1
/ipv6 firewall mangle add action=mark-connection chain=prerouting comment="MULTI-PD step3: classify Home GUA -> internet" connection-state=new dst-address-list=!INTERNAL6 new-connection-mark=via-pppoe1 src-address-list=HINET_PD1
/ipv6 firewall mangle add action=mark-routing chain=prerouting comment="MULTI-PD step3: route via hinet-pppoe1" connection-mark=via-pppoe1 in-interface-list=!WAN new-routing-mark=wan6-1
