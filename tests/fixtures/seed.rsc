# Synthetic configuration for the parser fixtures. capture.sh records the export of a lab router after
# "/import file-name=seed.rsc". It uses documentation address ranges only.
/interface bridge add name=br-test comment="quote \" dollar \$ back \\ q \? tab\tend 中文"
/interface ethernet set [ find default-name=ether2 ] comment="lan side"
/interface vlan add interface=ether2 name=vlan10 vlan-id=10 comment=rdtest
/interface list add name=LAN comment=rdtest
/interface list member add list=LAN interface=vlan10 comment=rdtest
/ip address add address=192.0.2.1/24 interface=vlan10 comment=rdtest
/ip firewall address-list add list=blocked address=198.51.100.0/24 comment=rdtest
/ip firewall address-list add list=blocked address=203.0.113.7 comment=""
/routing table add name=via-wan fib comment=rdtest
/ip route add dst-address=198.51.100.0/24 gateway=192.0.2.254 routing-table=via-wan comment=rdtest
/ip firewall filter add chain=forward action=accept connection-state=established,related,untracked in-interface-list=LAN out-interface=!ether3 protocol=tcp dst-port=22,80,443,8000-8080 src-address=!192.0.2.128/25 dst-address-list=!blocked log=yes log-prefix="" comment="rdtest a long rule that should wrap past the line length limit of the export output"
/ip firewall filter add chain=input action=drop disabled=yes comment=rdtest
/ip firewall filter add chain=input action=accept protocol=icmp icmp-options=8:0 comment=rdtest
/ip firewall nat add chain=srcnat action=masquerade out-interface=ether3 comment=rdtest
/ip firewall mangle add chain=prerouting action=mark-routing new-routing-mark=via-wan passthrough=no src-address=192.0.2.0/25 comment=rdtest
/ipv6 firewall filter add chain=forward action=drop src-address=2001:db8::/32 comment=rdtest
/system script add name=rdtest source=":local a \"x\"\r\n:put \$a\r\n:if (\$a = \"x\") do={ :put \"yes \\\\ done\" }"
/system identity set name=rd-chr
/ip firewall address-list add list=edge00 address=203.0.113.10 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\\ \\\\yyyyyyyyyyyyyyyyyyyy  end"
/ip firewall address-list add list=edge01 address=203.0.113.11 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\\  \\\\yyyyyyyyyyyyyyyyyyyy  end"
/ip firewall address-list add list=edge02 address=203.0.113.12 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\\   \\\\yyyyyyyyyyyyyyyyyyyy  end"
/ip firewall address-list add list=edge03 address=203.0.113.13 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\\    \\\\yyyyyyyyyyyyyyyyyyyy  end"
/ip firewall address-list add list=edge04 address=203.0.113.14 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\\     \\\\yyyyyyyyyyyyyyyyyyyy  end"
/ip firewall address-list add list=edge05 address=203.0.113.15 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\\      \\\\yyyyyyyyyyyyyyyyyyyy  end"
/ip firewall address-list add list=edge06 address=203.0.113.16 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\\       \\\\yyyyyyyyyyyyyyyyyyyy  end"
/ip firewall address-list add list=edge07 address=203.0.113.17 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\\        \\\\yyyyyyyyyyyyyyyyyyyy  end"
/ip firewall address-list add list=edge08 address=203.0.113.18 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\\         \\\\yyyyyyyyyyyyyyyyyyyy  end"
/ip firewall address-list add list=edge09 address=203.0.113.19 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\\          \\\\yyyyyyyyyyyyyyyyyyyy  end"
/ip firewall address-list add list=edge10 address=203.0.113.20 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\\           \\\\yyyyyyyyyyyyyyyyyyyy  end"
/ip firewall address-list add list=edge11 address=203.0.113.21 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\\            \\\\yyyyyyyyyyyyyyyyyyyy  end"
/ip firewall address-list add list=sp address=203.0.113.99 comment="a                                                                                          b"
/ip firewall address-list add list=sp address=203.0.113.98 comment="trailing backslash at end \\trailing backslash at end \\trailing backslash at end \\trailing backslash at end \\"
/ip firewall address-list add list=sp address=203.0.113.97 comment="semi;colon {brace} [bracket] =equals 'single'"
/ip firewall address-list add list=sp address=203.0.113.96 comment="ctlbyte é"
/ip firewall address-list add list=ctl address=203.0.113.95 comment="bel\07bs\08vt\0Bff\0Cnul-free"
/ipv6 firewall address-list add list=ctl address=2001:db8::1/128 comment="v6 = equals, comma!"
/routing bgp instance add name=rdtest as=64500
/routing bgp connection add name=rdtest instance=rdtest local.address=192.0.2.1 local.role=ibgp remote.address=192.0.2.2 remote.as=64500 output.filter-chain=rdtest-out comment=rdtest
