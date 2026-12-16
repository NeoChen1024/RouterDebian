# 2026-12-16 14:41:11 by RouterOS 7.25.3
# system id = REMOVED
#
/certificate settings
set builtin-trust-store=default crl-download=no crl-store=ram crl-use=no
/console settings
set log-script-errors=yes sanitize-names=no tab-width=4
/interface list
set [ find name=all ] comment="contains all interfaces" exclude="" include="" \
    name=all
set [ find name=none ] comment="contains no interfaces" exclude="" include="" \
    name=none
set [ find name=dynamic ] comment="contains dynamic interfaces" exclude="" \
    include="" name=dynamic
set [ find name=static ] comment="contains static interfaces" exclude="" \
    include="" name=static
add comment=rdtest exclude="" include="" name=LAN
/interface bridge settings
set allow-fast-path=yes use-ip-firewall=no use-ip-firewall-for-pppoe=no \
    use-ip-firewall-for-vlan=no
/ip firewall connection tracking
set enabled=auto generic-timeout=10m icmp-timeout=10s liberal-tcp-tracking=no \
    loose-tcp-tracking=yes tcp-close-timeout=10s tcp-close-wait-timeout=10s \
    tcp-established-timeout=1d tcp-fin-wait-timeout=10s tcp-last-ack-timeout=\
    10s tcp-max-retrans-timeout=5m tcp-syn-received-timeout=5s \
    tcp-syn-sent-timeout=5s tcp-time-wait-timeout=10s tcp-unacked-timeout=5m \
    udp-stream-timeout=3m udp-timeout=30s
/ip neighbor discovery-settings
set add-dns-entries=no add-dns-entries-suffix=lan discover-interface-list=\
    static discover-interval=30s dying-gasp=no lldp-mac-phy-config=no \
    lldp-max-frame-size=no lldp-med=yes lldp-med-net-policy-vlan=disabled \
    lldp-vlan-info=no mode=tx-and-rx protocol=cdp,lldp,mndp
/ip settings
set accept-redirects=no accept-source-route=no allow-fast-path=yes \
    arp-timeout=30s icmp-errors-use-inbound-interface-address=no \
    icmp-rate-limit=10 icmp-rate-mask=0x1818 ip-forward=yes \
    ipv4-fragment-time=3 ipv4-high-fragment-thresh=16.0MiB \
    ipv4-multipath-hash-policy=l3 max-neighbor-entries=16384 rp-filter=no \
    secure-redirects=yes send-redirects=yes tcp-syncookies=no tcp-timestamps=\
    random-offset
/ipv6 settings
set accept-redirects=yes-if-forwarding-disabled accept-router-advertisements=\
    yes-if-forwarding-disabled accept-router-advertisements-on=all \
    allow-fast-path=yes disable-ipv6=no disable-link-local-address=no \
    forward=yes max-neighbor-entries=16384 min-neighbor-entries=4096 \
    multipath-hash-policy=l3 soft-max-neighbor-entries=8192 \
    stale-neighbor-detect-interval=30 stale-neighbor-timeout=60
/interface detect-internet
set detect-interface-list=none internet-interface-list=none \
    lan-interface-list=none request-interval=2m wan-interface-list=none
/interface lte apn
set [ find default=yes ] add-default-route=yes apn=internet authentication=\
    none default-route-distance=2 ip-type=auto name=default use-network-apn=\
    yes use-peer-dns=yes
/interface lte settings
set esim-channel=auto firmware-path=firmware link-recovery-timer=120 mode=\
    auto
/interface macsec profile
set [ find default-name=default ] ciphers=aes-gcm-128 name=default \
    server-priority=10
/ip cloud
# Cloud services not supported on CHR free licence
set ddns-enabled=auto ddns-update-interval=none update-time=no
/ip cloud advanced
# Cloud services not supported on CHR free licence
set use-local-address=no
/ip dhcp-client option
set clientid_duid code=61 name=clientid_duid value="0xff\$(CLIENT_DUID)"
set clientid code=61 name=clientid value="0x01\$(CLIENT_MAC)"
set hostname code=12 name=hostname value="\$(HOSTNAME)"
/ip dhcp-server config
set accounting=yes interim-update=0s radius-password=empty store-leases-disk=\
    5m
/ip firewall address-list
add address=198.51.100.0/24 comment=rdtest disabled=no dynamic=no list=\
    blocked
add address=203.0.113.7 disabled=no dynamic=no list=blocked
add address=203.0.113.10 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\\ \
    \\\\yyyyyyyyyyyyyyyyyyyy  end" disabled=no dynamic=no list=edge00
add address=203.0.113.11 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\
    \\  \\\\yyyyyyyyyyyyyyyyyyyy  end" disabled=no dynamic=no list=edge01
add address=203.0.113.12 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\
    xx\\   \\\\yyyyyyyyyyyyyyyyyyyy  end" disabled=no dynamic=no list=edge02
add address=203.0.113.13 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\
    xxxxx\\    \\\\yyyyyyyyyyyyyyyyyyyy  end" disabled=no dynamic=no list=\
    edge03
add address=203.0.113.14 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\
    xxxxxxxx\\     \\\\yyyyyyyyyyyyyyyyyyyy  end" disabled=no dynamic=no \
    list=edge04
add address=203.0.113.15 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\
    xxxxxxxxxxx\\      \\\\yyyyyyyyyyyyyyyyyyyy  end" disabled=no dynamic=no \
    list=edge05
add address=203.0.113.16 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\
    xxxxxxxxxxxxxx\\       \\\\yyyyyyyyyyyyyyyyyyyy  end" disabled=no \
    dynamic=no list=edge06
add address=203.0.113.17 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\
    xxxxxxxxxxxxxxxxx\\        \\\\yyyyyyyyyyyyyyyyyyyy  end" disabled=no \
    dynamic=no list=edge07
add address=203.0.113.18 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\
    xxxxxxxxxxxxxxxxxxxx\\         \\\\yyyyyyyyyyyyyyyyyyyy  end" disabled=no \
    dynamic=no list=edge08
add address=203.0.113.19 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\
    xxxxxxxxxxxxxxxxxxxxxxx\\          \\\\yyyyyyyyyyyyyyyyyyyy  end" \
    disabled=no dynamic=no list=edge09
add address=203.0.113.20 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\
    xxxxxxxxxxxxxxxxxxxxxxxxxx\\           \\\\yyyyyyyyyyyyyyyyyyyy  end" \
    disabled=no dynamic=no list=edge10
add address=203.0.113.21 comment="xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx\
    xxxxxxxxxxxxxxxxxxxxxxxxxxxxx\\            \\\\yyyyyyyyyyyyyyyyyyyy  end" \
    disabled=no dynamic=no list=edge11
add address=203.0.113.99 comment="a                                           \
    \_                                              b" disabled=no dynamic=no \
    list=sp
add address=203.0.113.98 comment="trailing backslash at end \\trailing backsla\
    sh at end \\trailing backslash at end \\trailing backslash at end \\" \
    disabled=no dynamic=no list=sp
add address=203.0.113.97 comment=\
    "semi;colon {brace} [bracket] =equals 'single'" disabled=no dynamic=no \
    list=sp
add address=203.0.113.96 comment="ctl\01\7Fbyte \C3\A9" disabled=no dynamic=\
    no list=sp
add address=203.0.113.95 comment="bel\07bs\08vt\0Bff\0Cnul-free" disabled=no \
    dynamic=no list=ctl
/ip firewall service-port
set ftp disabled=no ports=21
set tftp disabled=no ports=69
set irc disabled=yes ports=6667
set h323 disabled=no
set sip disabled=no ports=5060,5061 sip-direct-media=yes sip-timeout=1h
set pptp disabled=no
set rtsp disabled=yes ports=554
set udplite disabled=no
set dccp disabled=no
set sctp disabled=no
/ip hotspot service-port
set ftp disabled=no ports=21
/ip ipsec proposal
set [ find default=yes ] auth-algorithms=sha1 disabled=no enc-algorithms=\
    aes-256-cbc,aes-192-cbc,aes-128-cbc lifetime=30m name=default pfs-group=\
    modp1024
/ip ipsec settings
set accounting=yes ddos-cookie-threshold=20 interim-update=0s \
    xauth-use-radius=no
/ip ipsec mode-config
set [ find default=yes ] name=request-only responder=no use-responder-dns=\
    exclusively
/ip proxy
set always-from-cache=no anonymous=no cache-administrator=webmaster \
    cache-hit-dscp=4 cache-on-disk=no cache-path=web-proxy enabled=no \
    max-cache-object-size=2048KiB max-cache-size=unlimited \
    max-client-connections=600 max-fresh-time=3d max-server-connections=600 \
    parent-proxy=:: parent-proxy-port=0 port=8080 serialize-connections=no \
    src-address=::
/ip smb users
set [ find default=yes ] disabled=no name=guest read-only=yes
/ip smb shares
set [ find default=yes ] directory=/pub disabled=yes invalid-users="" name=\
    pub read-only=no require-encryption=no valid-users=""
/ip ssh
set ciphers=auto forwarding-enabled=no host-key-size=2048 host-key-type=\
    ed25519 known-hosts-trusted-subnets="" known-hosts-validation=yes \
    password-authentication=yes-if-no-key publickey-authentication-options=\
    none strong-crypto=no
/ip service
set ftp available-from="" disabled=no max-sessions=20 port=21 vrf=main
set ssh available-from="" disabled=no max-sessions=20 port=22 vrf=main
set telnet available-from="" disabled=no max-sessions=20 port=23 vrf=main
set www available-from="" disabled=no max-sessions=20 port=80 vrf=main
set www-ssl available-from="" certificate=none disabled=yes max-sessions=20 \
    port=443 tls-version=any vrf=main
set reverse-proxy available-from="" certificate=none disabled=no \
    max-sessions=20 port=443 tls-version=any vrf=main
set winbox available-from="" disabled=no max-sessions=20 port=8291 vrf=main
set api available-from="" disabled=no max-sessions=20 port=8728 vrf=main
set api-ssl available-from="" certificate=none disabled=no max-sessions=20 \
    port=8729 tls-version=any vrf=main
/ip socks
set auth-method=none connection-idle-timeout=2m enabled=no max-connections=\
    200 port=1080 version=4 vrf=main
/ip tftp settings
set max-block-size=4096 vrf=main
/ipv6 dhcp-client option
set fqdn code=39 name=fqdn value="0x00\$(HOSTNAME_LEN)\$(HOSTNAME)"
/ipv6 dhcp-relay option
set client_mac code=79 name=client_mac only-if-mac-available=yes value=\
    "0x0001\$(CLIENT_MAC)"
/ipv6 firewall address-list
add address=2001:db8::1/128 comment="v6 = equals, comma!" disabled=no \
    dynamic=no list=ctl
/ipv6 nd prefix default
set autonomous=yes dhcp6-pd-preferred=no preferred-lifetime=1w \
    valid-lifetime=4w2d
/ipv6 nd settings
set router-advertisement-ignored-options="" \
    router-advertisement-route-distance=1
/mpls settings
set allow-fast-path=yes dynamic-label-range=16-1048575 propagate-ttl=yes
/port
set 0 baud-rate=9600 data-bits=8 flow-control=none name=serial0 parity=none \
    stop-bits=1
/ppp aaa
set accounting=yes enable-ipv6-accounting=no interim-update=0s \
    use-circuit-id-in-nas-port-id=no use-radius=no
/queue type
set 0 kind=pfifo name=default pfifo-limit=50
set 1 kind=pfifo name=ethernet-default pfifo-limit=50
set 2 kind=sfq name=wireless-default sfq-allot=1514 sfq-perturb=5
set 3 kind=red name=synchronous-default red-avg-packet=1000 red-burst=20 \
    red-limit=60 red-max-threshold=50 red-min-threshold=10
set 4 kind=sfq name=hotspot-default sfq-allot=1514 sfq-perturb=5
set 5 kind=pcq name=pcq-upload-default pcq-burst-rate=0 pcq-burst-threshold=0 \
    pcq-burst-time=10s pcq-classifier=src-address pcq-dst-address-mask=32 \
    pcq-dst-address6-mask=128 pcq-limit=50KiB pcq-rate=0 \
    pcq-src-address-mask=32 pcq-src-address6-mask=128 pcq-total-limit=2000KiB
set 6 kind=pcq name=pcq-download-default pcq-burst-rate=0 \
    pcq-burst-threshold=0 pcq-burst-time=10s pcq-classifier=dst-address \
    pcq-dst-address-mask=32 pcq-dst-address6-mask=128 pcq-limit=50KiB \
    pcq-rate=0 pcq-src-address-mask=32 pcq-src-address6-mask=128 \
    pcq-total-limit=2000KiB
set 7 kind=none name=only-hardware-queue
set 8 kind=mq-pfifo mq-pfifo-limit=50 name=multi-queue-ethernet-default
set 9 kind=pfifo name=default-small pfifo-limit=10
/radius incoming
set accept=no port=3799 vrf=main
/routing igmp-proxy
set last-member-query-interval=1s query-interval=2m5s \
    query-response-interval=10s robustness=2
/routing settings
set check-gateway-ping-count=2 check-gateway-ping-interval=10s \
    check-gateway-ping-timeout=1s policy-rules=\
    mangle,vrf-lookup,vrf-unreach,local,user,main single-process=no
/routing table
add comment=rdtest fib name=via-wan
/routing bgp instance
add as=64500 name=rdtest
/routing bgp template
set default name=default
/snmp community
set [ find default=yes ] addresses=::/0 authentication-protocol=MD5 \
    denied-oids="" disabled=no encryption-protocol=DES name=public \
    read-access=yes security=none write-access=no
/system clock
set time-zone-autodetect=yes time-zone-name=manual
/system clock manual
set dst-delta=+00:00 dst-end="1970-01-01 00:00:00" dst-start=\
    "1970-01-01 00:00:00" time-zone=+00:00
/system console
set [ find port=serial0 ] channel=0 disabled=no port=serial0 term=vt102
set [ find vcno=1 ] channel=0 disabled=no term=linux
/system console screen
set blank-interval=10min line-count=25
/system health
set state-after-reboot=enabled
/system identity
set name=rd-chr
/ip ipsec profile
set [ find default=yes ] dh-group=modp2048,modp1024 dpd-interval=8s \
    dpd-maximum-failures=4 enc-algorithm=aes-128,3des hash-algorithm=sha1 \
    lifetime=1d name=default nat-traversal=yes ppk=no proposal-check=obey
/system leds settings
set all-leds-off=never
/system note
set note="" show-at-cli-login=no show-at-login=yes
/system ntp client
set enabled=no mode=unicast servers="" vrf=main
/system ntp server
set auth-key=none broadcast=no broadcast-addresses="" enabled=no \
    local-clock-stratum=5 manycast=no multicast=no use-local-clock=no vrf=\
    main
/system package local-update mirror
set check-interval=1d enabled=no primary-server=:: secondary-server=:: user=\
    ""
/system package update
set channel=stable check-certificate=yes ip-version=auto mode=https
/system resource hardware usb-settings
set authorization=no
/system resource irq
set 0 cpu=auto
set 1 cpu=auto
set 2 cpu=auto
set 3 cpu=auto
set 4 cpu=auto
set 5 cpu=auto
set 6 cpu=auto
set 7 cpu=auto
set 8 cpu=auto
set 9 cpu=auto
set 10 cpu=auto
set 11 cpu=auto
set 12 cpu=auto
set 13 cpu=auto
set 14 cpu=auto
set 15 cpu=auto
set 16 cpu=auto
set 17 cpu=auto
set 18 cpu=auto
set 19 cpu=auto
set 20 cpu=auto
set 21 cpu=auto
set 22 cpu=auto
set 23 cpu=auto
set 24 cpu=auto
/system script
add dont-require-permissions=no name=rdtest owner=admin policy=\
    ftp,reboot,read,write,policy,test,password,sniff,sensitive,romon source=":\
    local a \"x\"\r\
    \n:put \$a\r\
    \n:if (\$a = \"x\") do={ :put \"yes \\\\ done\" }"
/system logging action
set 0 memory-lines=1000 memory-stop-on-full=no name=memory target=memory
set 1 disk-file-count=2 disk-file-name=log disk-lines-per-file=1000 \
    disk-stop-on-full=no name=disk target=disk
set 2 name=echo remember=yes target=echo
set 3 name=remote remote=0.0.0.0 remote-log-format=default remote-port=514 \
    remote-protocol=udp src-address=0.0.0.0 target=remote vrf=main
/system logging
set 0 action=memory disabled=no prefix="" regex="" topics=info
set 1 action=memory disabled=no prefix="" regex="" topics=error
set 2 action=memory disabled=no prefix="" regex="" topics=warning
set 3 action=echo disabled=no prefix="" regex="" topics=critical
/tool bandwidth-server
set allocate-udp-ports-from=2000 allowed-addresses4="" allowed-addresses6="" \
    authenticate=yes enabled=yes max-sessions=100
/tool e-mail
set certificate-verification=no from=<> port=25 server=0.0.0.0 tls=no user="" \
    vrf=main
/tool graphing
set page-refresh=300 store-every=5min
/tool mac-server
set allowed-interface-list=all
/tool mac-server mac-winbox
set allowed-interface-list=all
/tool mac-server ping
set enabled=yes
/tool romon
set enabled=no id=00:00:00:00:00:00
/tool traffic-generator
set latency-distribution-max=100us measure-out-of-order=yes \
    stats-samples-to-keep=100 test-id=0
/user group
set read name=read policy="local,telnet,ssh,reboot,read,test,winbox,password,w\
    eb,sniff,sensitive,api,romon,rest-api,!ftp,!write,!policy" skin=default
set write name=write policy="local,telnet,ssh,reboot,read,write,test,winbox,pa\
    ssword,web,sniff,sensitive,api,romon,rest-api,!ftp,!policy" skin=default
set full name=full policy="local,telnet,ssh,ftp,reboot,read,write,policy,test,\
    winbox,password,web,sniff,sensitive,api,romon,rest-api" skin=default
/user aaa
set accounting=yes default-group=read exclude-groups="" interim-update=0s \
    use-radius=no
/user settings
set minimum-categories=0 minimum-password-length=0
/user ssh-keys
add info=rd-lab key="ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIHitJA/OqeuYtYSj4wNoo\
    k3vValpNjCCcYf/rSTsX7yY" user=admin
/disk settings
set auto-media-interface=none auto-media-sharing=no auto-smb-sharing=no \
    auto-smb-user=guest default-mount-point-template="[slot]"
/ip smb
set comment=MikrotikSMB domain=MSHOME enabled=auto interfaces=all
/interface ethernet
set [ find default-name=ether1 ] advertise="" arp=enabled arp-accept=no \
    arp-timeout=auto auto-negotiation=yes cable-settings=default \
    disable-running-check=no disabled=no loop-protect=default \
    loop-protect-disable-time=5m loop-protect-send-interval=5s mac-address=\
    52:54:00:4C:01:00 mtu=1500 name=ether1 orig-mac-address=52:54:00:4C:01:00
set [ find default-name=ether2 ] advertise="" arp=enabled arp-accept=no \
    arp-timeout=auto auto-negotiation=yes cable-settings=default comment=\
    "lan side" disable-running-check=no disabled=no loop-protect=default \
    loop-protect-disable-time=5m loop-protect-send-interval=5s mac-address=\
    52:54:00:4C:01:01 mtu=1500 name=ether2 orig-mac-address=52:54:00:4C:01:01
set [ find default-name=ether3 ] advertise="" arp=enabled arp-accept=no \
    arp-timeout=auto auto-negotiation=yes cable-settings=default \
    disable-running-check=no disabled=no loop-protect=default \
    loop-protect-disable-time=5m loop-protect-send-interval=5s mac-address=\
    52:54:00:4C:01:02 mtu=1500 name=ether3 orig-mac-address=52:54:00:4C:01:02
/queue interface
set ether1 queue=only-hardware-queue
set ether2 queue=only-hardware-queue
set ether3 queue=only-hardware-queue
/interface vlan
add arp=enabled arp-accept=no arp-timeout=auto comment=rdtest disabled=no \
    !forced-mac-address interface=ether2 loop-protect=default \
    loop-protect-disable-time=5m loop-protect-send-interval=5s mtu=1500 mvrp=\
    no name=vlan10 use-service-tag=no vlan-id=10
/interface list member
add comment=rdtest disabled=no interface=vlan10 list=LAN
/interface wifi cap
set enabled=no
/interface wifi capsman
set enabled=no
/ip address
add address=192.168.253.11/24 disabled=no interface=ether1 network=\
    192.168.253.0
add address=192.0.2.1/24 comment=rdtest disabled=no interface=vlan10 network=\
    192.0.2.0
/ip dhcp-client
add add-default-route=yes allow-reconfigure=no check-gateway=none \
    default-route-distance=1 default-route-tables=default dhcp-options=\
    hostname,clientid disabled=no interface=ether1 name=client1 \
    use-broadcast=both use-peer-dns=yes use-peer-ntp=yes
/ip dns
set address-list-extra-time=0s allow-remote-requests=no cache-max-ttl=1w \
    cache-size=2048KiB doh-max-concurrent-queries=50 \
    doh-max-server-connections=5 doh-timeout=5s max-concurrent-queries=100 \
    max-concurrent-tcp-sessions=20 max-udp-packet-size=4096 \
    mdns-repeat-ifaces="" query-server-timeout=2s query-total-timeout=10s \
    servers="" use-doh-server="" verify-doh-cert=no vrf=main
/ip firewall filter
add action=accept chain=forward comment="rdtest a long rule that should wrap p\
    ast the line length limit of the export output" connection-state=\
    established,related,untracked dst-address-list=!blocked dst-port=\
    22,80,443,8000-8080 in-interface-list=LAN log=yes log-prefix="" \
    out-interface=!ether3 protocol=tcp src-address=!192.0.2.128/25
add action=drop chain=input comment=rdtest disabled=yes
add action=accept chain=input comment=rdtest icmp-options=8:0 protocol=icmp
/ip firewall mangle
add action=mark-routing chain=prerouting comment=rdtest new-routing-mark=\
    via-wan passthrough=no src-address=192.0.2.0/25
/ip firewall nat
add action=masquerade chain=srcnat comment=rdtest out-interface=ether3 \
    !to-addresses !to-ports
/ip hotspot user
set [ find default=yes ] comment="counters and limits for trial users" \
    disabled=no name=default-trial server=all
/ip hotspot user profile
set [ find default=yes ] add-mac-cookie=yes address-list="" idle-timeout=none \
    !insert-queue-before keepalive-timeout=2m mac-cookie-timeout=3d name=\
    default !parent-queue !queue-type shared-users=1 status-autorefresh=1m \
    transparent-proxy=no
/ip ipsec policy group
set [ find default=yes ] name=default
/ip media settings
set thumbnails=""
/ip nat-pmp
set enabled=no
/ip route
add comment=rdtest dst-address=198.51.100.0/24 gateway=192.0.2.254 \
    routing-table=via-wan
/ip traffic-flow ipfix
set bytes=yes dst-address=yes dst-address-mask=yes dst-mac-address=yes \
    dst-port=yes first-forwarded=yes gateway=yes icmp-code=yes icmp-type=yes \
    igmp-type=yes in-interface=yes ip-header-length=yes ip-total-length=yes \
    ipv6-flow-label=yes is-multicast=yes last-forwarded=yes nat-dst-address=\
    yes nat-dst-port=yes nat-events=no nat-src-address=yes nat-src-port=yes \
    out-interface=yes packets=yes protocol=yes src-address=yes \
    src-address-mask=yes src-mac-address=yes src-port=yes sys-init-time=yes \
    tcp-ack-num=yes tcp-flags=yes tcp-seq-num=yes tcp-window-size=yes tos=yes \
    ttl=yes udp-length=yes
/ip upnp
set allow-disable-external-interface=no enabled=no show-dummy-rule=yes
/ipv6 firewall filter
add action=drop chain=forward comment=rdtest src-address=2001:db8::/32
/ipv6 nd
set [ find default=yes ] advertise-dns=no advertise-mac-address=yes disabled=\
    no !dns hop-limit=unspecified interface=all \
    managed-address-configuration=no mtu=unspecified other-configuration=no \
    !pref64 ra-delay=3s ra-interval=3m20s-10m ra-lifetime=30m ra-preference=\
    medium reachable-time=unspecified retransmit-interval=unspecified
/ppp profile
set *0 address-list="" !bridge !bridge-horizon bridge-learning=default \
    !bridge-path-cost !bridge-port-priority !bridge-port-trusted \
    !bridge-port-vid change-tcp-mss=yes !dhcpv6-lease-time !dhcpv6-use-radius \
    !dns-server !idle-timeout !incoming-filter !insert-queue-before \
    !interface-list !local-address name=default on-down="" on-up="" only-one=\
    default !outgoing-filter !parent-queue !queue-type !rate-limit \
    !remote-address !remote-ipv6-prefix-reuse !session-timeout \
    use-compression=default use-encryption=default use-ipv6=yes use-mpls=\
    default use-upnp=default !wins-server
set *FFFFFFFE address-list="" !bridge !bridge-horizon bridge-learning=default \
    !bridge-path-cost !bridge-port-priority !bridge-port-trusted \
    !bridge-port-vid change-tcp-mss=yes !dhcpv6-lease-time !dhcpv6-use-radius \
    !dns-server !idle-timeout !incoming-filter !insert-queue-before \
    !interface-list !local-address name=default-encryption on-down="" on-up=\
    "" only-one=default !outgoing-filter !parent-queue !queue-type \
    !rate-limit !remote-address !remote-ipv6-prefix-reuse !session-timeout \
    use-compression=default use-encryption=yes use-ipv6=yes use-mpls=default \
    use-upnp=default !wins-server
/routing bgp connection
add comment=rdtest instance=rdtest local.address=192.0.2.1 .role=ibgp name=\
    rdtest output.filter-chain=rdtest-out remote.address=192.0.2.2 .as=64500
/snmp
set contact="" enabled=no engine-id-suffix="" location="" src-address=:: \
    trap-community=public trap-generators=temp-exception trap-target="" \
    trap-version=1 vrf=main
/system watchdog
set auto-send-supout=no automatic-supout=yes ping-start-after-boot=5m \
    ping-timeout=1m watch-address=none watchdog-timer=yes
/tool romon port
set [ find default=yes ] cost=100 disabled=no forbid=no interface=all
/tool sms
set allowed-number="" channel=0 polling=no port=none receive-enabled=no \
    remove-sent-sms-after-send=no sms-storage=sim
/tool sniffer
set file-limit=1000KiB file-name="" filter-cpu="" filter-direction=any \
    filter-dst-ip-address="" filter-dst-ipv6-address="" \
    filter-dst-mac-address="" filter-dst-port="" filter-interface="" \
    filter-ip-address="" filter-ip-protocol="" filter-ipv6-address="" \
    filter-mac-address="" filter-mac-protocol="" \
    filter-operator-between-entries=or filter-port="" filter-size="" \
    filter-src-ip-address="" filter-src-ipv6-address="" \
    filter-src-mac-address="" filter-src-port="" filter-stream=no \
    filter-vlan="" max-packet-size=2048 memory-limit=100KiB memory-scroll=yes \
    only-headers=no quick-rows=20 quick-show-frame=no streaming-enabled=no \
    streaming-server=0.0.0.0:37008
/queue interface
set vlan10 queue=no-queue
/interface l2tp-server server
set accept-proto-version=all accept-pseudowire-type=all allow-fast-path=no \
    authentication=pap,chap,mschap1,mschap2 caller-id-type=ip-address \
    default-profile=default-encryption enabled=no keepalive-timeout=30 \
    l2tpv3-circuit-id="" l2tpv3-cookie-length=0 l2tpv3-digest-hash=md5 \
    !l2tpv3-ether-interface-list max-mru=1450 max-mtu=1450 max-sessions=\
    unlimited mrru=disabled one-session-per-host=no use-ipsec=no
/interface pptp-server server
# PPTP connections are considered unsafe, it is suggested to use a more modern VPN protocol instead
set authentication=mschap1,mschap2 default-profile=default-encryption \
    enabled=no keepalive-timeout=30 max-mru=1450 max-mtu=1450 mrru=disabled
/interface sstp-server server
set authentication=pap,chap,mschap1,mschap2 certificate=none ciphers=\
    aes256-sha,aes256-gcm-sha384 default-profile=default enabled=no \
    keepalive-timeout=60 max-mru=1500 max-mtu=1500 mrru=disabled pfs=no port=\
    443 tls-version=any verify-client-certificate=no
/ip hotspot profile
set [ find default=yes ] dns-name="" hotspot-address=0.0.0.0 html-directory=\
    hotspot html-directory-override="" http-cookie-lifetime=3d http-proxy=\
    0.0.0.0:0 install-hotspot-queue=no login-by=cookie,http-chap name=default \
    smtp-server=0.0.0.0 split-user-domain=no use-radius=no
/ip ipsec policy
set 0 disabled=no dst-address=::/0 group=default proposal=default protocol=\
    all src-address=::/0 template=yes
/interface bridge
add ageing-time=5m arp=enabled arp-timeout=auto auto-mac=yes comment=\
    "quote \" dollar \$ back \\ q \? tab\tend \E4\B8\AD\E6\96\87" \
    !dhcp-agent-circuit-id !dhcp-agent-remote-id dhcp-snooping=no \
    !dhcpv6-agent-circuit-id !dhcpv6-agent-remote-id dhcpv6-snooping=no \
    disabled=no fast-forward=yes forward-delay=15s igmp-snooping=no \
    max-learned-entries=auto max-message-age=20s mlag-heartbeat=5s \
    mlag-init-delay=1m mlag-lacp-fallback=yes mlag-peer-port=none \
    mlag-priority=128 mtu=auto name=br-test port-cost-mode=long priority=\
    0x8000 protocol-mode=rstp ra-guard=no transmit-hold-count=6 \
    vlan-filtering=no
/queue interface
set br-test queue=no-queue
set lo queue=no-queue
/ip traffic-flow
set active-flow-timeout=30m cache-entries=256k enabled=no \
    inactive-flow-timeout=15s interfaces=all packet-sampling=no \
    sampling-interval=0 sampling-space=0
