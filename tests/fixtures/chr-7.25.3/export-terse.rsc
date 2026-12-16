# 2026-12-16 14:41:10 by RouterOS 7.25.3
# system id = REMOVED
#
/interface list add comment=rdtest name=LAN
/ip firewall address-list add address=198.51.100.0/24 comment=rdtest list=blocked
/ip firewall address-list add address=203.0.113.7 list=blocked
/ip firewall address-list add address=203.0.113.10 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\\ \\\\yyyyyyyyyyyyyyyyyyyy  end" list=edge00
/ip firewall address-list add address=203.0.113.11 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\\  \\\\yyyyyyyyyyyyyyyyyyyy  end" list=edge01
/ip firewall address-list add address=203.0.113.12 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\\   \\\\yyyyyyyyyyyyyyyyyyyy  end" list=edge02
/ip firewall address-list add address=203.0.113.13 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\\    \\\\yyyyyyyyyyyyyyyyyyyy  end" list=edge03
/ip firewall address-list add address=203.0.113.14 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\\     \\\\yyyyyyyyyyyyyyyyyyyy  end" list=edge04
/ip firewall address-list add address=203.0.113.15 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\\      \\\\yyyyyyyyyyyyyyyyyyyy  end" list=edge05
/ip firewall address-list add address=203.0.113.16 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\\       \\\\yyyyyyyyyyyyyyyyyyyy  end" list=edge06
/ip firewall address-list add address=203.0.113.17 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\\        \\\\yyyyyyyyyyyyyyyyyyyy  end" list=edge07
/ip firewall address-list add address=203.0.113.18 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\\         \\\\yyyyyyyyyyyyyyyyyyyy  end" list=edge08
/ip firewall address-list add address=203.0.113.19 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\\          \\\\yyyyyyyyyyyyyyyyyyyy  end" list=edge09
/ip firewall address-list add address=203.0.113.20 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\\           \\\\yyyyyyyyyyyyyyyyyyyy  end" list=edge10
/ip firewall address-list add address=203.0.113.21 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\\            \\\\yyyyyyyyyyyyyyyyyyyy  end" list=edge11
/ip firewall address-list add address=203.0.113.99 comment="a                                                                                          b" list=sp
/ip firewall address-list add address=203.0.113.98 comment="trailing backslash at end \\trailing backslash at end \\trailing backslash at end \\trailing backslash at end \\" list=sp
/ip firewall address-list add address=203.0.113.97 comment="semi;colon {brace} [bracket] =equals 'single'" list=sp
/ip firewall address-list add address=203.0.113.96 comment="ctl\01\7Fbyte \C3\A9" list=sp
/ip firewall address-list add address=203.0.113.95 comment="bel\07bs\08vt\0Bff\0Cnul-free" list=ctl
/ipv6 firewall address-list add address=2001:db8::1/128 comment="v6 = equals, comma!" list=ctl
/interface bridge add comment="quote \" dollar \$ back \\ q \? tab\tend \E4\B8\AD\E6\96\87" name=br-test
/interface ethernet set [ find default-name=ether1 ] disable-running-check=no
/interface ethernet set [ find default-name=ether2 ] comment="lan side" disable-running-check=no
/interface ethernet set [ find default-name=ether3 ] disable-running-check=no
/interface vlan add comment=rdtest interface=ether2 name=vlan10 vlan-id=10
/interface list member add comment=rdtest interface=vlan10 list=LAN
/ip address add address=192.168.253.11/24 interface=ether1 network=192.168.253.0
/ip address add address=192.0.2.1/24 comment=rdtest interface=vlan10 network=192.0.2.0
/routing table add comment=rdtest fib name=via-wan
/ip dhcp-client add interface=ether1 name=client1
/ip firewall filter add action=accept chain=forward comment="rdtest a long rule that should wrap past the line length limit of the export output" connection-state=established,related,untracked dst-address-list=!blocked dst-port=22,80,443,8000-8080 in-interface-list=LAN log=yes out-interface=!ether3 protocol=tcp src-address=!192.0.2.128/25
/ip firewall filter add action=drop chain=input comment=rdtest disabled=yes
/ip firewall filter add action=accept chain=input comment=rdtest icmp-options=8:0 protocol=icmp
/ip firewall mangle add action=mark-routing chain=prerouting comment=rdtest new-routing-mark=via-wan passthrough=no src-address=192.0.2.0/25
/ip firewall nat add action=masquerade chain=srcnat comment=rdtest out-interface=ether3
/ip route add comment=rdtest dst-address=198.51.100.0/24 gateway=192.0.2.254 routing-table=via-wan
/ipv6 firewall filter add action=drop chain=forward comment=rdtest src-address=2001:db8::/32
/routing bgp instance add as=64500 name=rdtest
/routing bgp connection add comment=rdtest instance=rdtest local.address=192.0.2.1 .role=ibgp name=rdtest output.filter-chain=rdtest-out remote.address=192.0.2.2 .as=64500
/system identity set name=rd-chr
/system script add dont-require-permissions=no name=rdtest owner=admin policy=ftp,reboot,read,write,policy,test,password,sniff,sensitive,romon source=":local a \"x\"\r\
    \n:put \$a\r\
    \n:if (\$a = \"x\") do={ :put \"yes \\\\ done\" }"
/user ssh-keys add info=rd-lab key="ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIHitJA/OqeuYtYSj4wNook3vValpNjCCcYf/rSTsX7yY" user=admin
