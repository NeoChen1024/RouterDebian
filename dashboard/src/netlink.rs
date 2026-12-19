//! rtnetlink dumps of links, addresses and default routes, without a child process.
//!
//! The constants and the layouts come from the Linux uapi headers (linux/netlink.h, linux/rtnetlink.h,
//! linux/if_link.h, linux/if_addr.h). The module does not use libc for them, because some of them are not in the musl
//! part of the libc crate.

use std::io;
use std::net::{IpAddr, Ipv4Addr, Ipv6Addr};
use std::os::fd::{AsRawFd, FromRawFd, OwnedFd};

const NLMSG_HDRLEN: usize = 16;
const NLMSG_ERROR: u16 = 2;
const NLMSG_DONE: u16 = 3;
pub(crate) const NLM_F_REQUEST: u16 = 0x01;
pub(crate) const NLM_F_ACK: u16 = 0x04;
pub(crate) const NLM_F_DUMP: u16 = 0x300;

const RTM_GETLINK: u16 = 18;
const RTM_NEWLINK: u16 = 16;
const RTM_GETADDR: u16 = 22;
const RTM_NEWADDR: u16 = 20;
const RTM_GETROUTE: u16 = 26;
const RTM_NEWROUTE: u16 = 24;

const IFLA_ADDRESS: u16 = 1;
const IFLA_IFNAME: u16 = 3;
const IFLA_MTU: u16 = 4;
const IFLA_LINK: u16 = 5;
const IFLA_OPERSTATE: u16 = 16;
const IFLA_LINKINFO: u16 = 18;
const IFLA_STATS64: u16 = 23;
const IFLA_LINK_NETNSID: u16 = 37;
const IFLA_INFO_KIND: u16 = 1;

const IFA_ADDRESS: u16 = 1;
const IFA_LOCAL: u16 = 2;
const IFA_FLAGS: u16 = 8;
const IFA_F_DADFAILED: u32 = 0x08;
const IFA_F_DEPRECATED: u32 = 0x20;
const IFA_F_TENTATIVE: u32 = 0x40;

const RTA_OIF: u16 = 4;
const RTA_GATEWAY: u16 = 5;
const RTA_PRIORITY: u16 = 6;
const RTA_MULTIPATH: u16 = 9;
const RTA_TABLE: u16 = 15;
const RTA_VIA: u16 = 18;
const RTA_NH_ID: u16 = 30;

/// Multicast group that announces a new, changed or removed link.
pub const GROUP_LINK: u32 = 0x1;

/// Multicast groups that announce a change of an IPv4 or IPv6 address.
pub const GROUPS_ADDR: u32 = 0x10 | 0x100;
/// Multicast groups that announce a change of an IPv4 or IPv6 route.
pub const GROUPS_ROUTE: u32 = 0x40 | 0x400;

const IFF_UP: u32 = 0x1;
const IFF_LOWER_UP: u32 = 0x10000;

const AF_INET: u8 = 2;
const AF_INET6: u8 = 10;

/// First size of the receive buffer. If a datagram is larger, the dump fails once and the buffer grows to its size.
const RECV_BUF: usize = 64 * 1024;

#[derive(Clone, Debug, Default, PartialEq)]
pub struct Counters {
    pub rx_bytes: u64,
    pub tx_bytes: u64,
    pub rx_packets: u64,
    pub tx_packets: u64,
    pub rx_errors: u64,
    pub tx_errors: u64,
    pub rx_dropped: u64,
    pub tx_dropped: u64,
}

#[derive(Clone, Debug, PartialEq)]
pub struct Link {
    pub index: u32,
    pub name: String,
    pub kind: Option<String>,
    /// Link-layer address. Interfaces without one (PPP, WireGuard) have none.
    pub mac: Option<Vec<u8>>,
    /// Index of the lower interface. If `parent_netnsid` is set, the index is in another network namespace.
    pub parent: Option<u32>,
    pub parent_netnsid: Option<i32>,
    pub mtu: Option<u32>,
    pub up: bool,
    pub lower_up: bool,
    pub oper: &'static str,
    pub counters: Option<Counters>,
}

#[derive(Clone, Debug, PartialEq)]
pub struct Addr {
    pub index: u32,
    pub addr: IpAddr,
    pub prefix: u8,
    pub peer: Option<IpAddr>,
    pub scope: u8,
    pub deprecated: bool,
    pub tentative: bool,
    pub dad_failed: bool,
}

#[derive(Clone, Debug, PartialEq)]
pub struct NextHop {
    pub oif: Option<u32>,
    pub gateway: Option<IpAddr>,
}

#[derive(Clone, Debug, PartialEq)]
pub struct DefaultRoute {
    pub family: u8,
    pub table: u32,
    pub route_type: u8,
    pub protocol: u8,
    pub metric: Option<u32>,
    pub nh_id: Option<u32>,
    pub hops: Vec<NextHop>,
}

pub struct Socket {
    fd: OwnedFd,
    protocol: i32,
    seq: u32,
    buf: Vec<u8>,
}

impl Socket {
    /// Open a NETLINK_ROUTE socket. If `groups` is not zero, the socket joins these multicast groups and does not block.
    pub fn open(groups: u32) -> io::Result<Self> {
        Self::open_protocol(libc::NETLINK_ROUTE, groups)
    }

    /// Open a netlink socket of `protocol`, for example NETLINK_GENERIC.
    pub fn open_protocol(protocol: i32, groups: u32) -> io::Result<Self> {
        let mut flags = libc::SOCK_RAW | libc::SOCK_CLOEXEC;
        if groups != 0 {
            flags |= libc::SOCK_NONBLOCK;
        }
        // SAFETY: plain system call; the result is checked.
        let raw = unsafe { libc::socket(libc::AF_NETLINK, flags, protocol) };
        if raw < 0 {
            return Err(io::Error::last_os_error());
        }
        // SAFETY: `raw` is a new descriptor that nothing else owns.
        let fd = unsafe { OwnedFd::from_raw_fd(raw) };
        // SAFETY: sockaddr_nl is plain data; all-zero is a valid value.
        let mut sa: libc::sockaddr_nl = unsafe { std::mem::zeroed() };
        sa.nl_family = libc::AF_NETLINK as libc::sa_family_t;
        sa.nl_groups = groups;
        // SAFETY: `sa` lives for the call and the length is its size.
        let r = unsafe {
            libc::bind(
                fd.as_raw_fd(),
                &sa as *const libc::sockaddr_nl as *const libc::sockaddr,
                std::mem::size_of::<libc::sockaddr_nl>() as libc::socklen_t,
            )
        };
        if r < 0 {
            return Err(io::Error::last_os_error());
        }
        Ok(Socket {
            fd,
            protocol,
            seq: 0,
            buf: vec![0; RECV_BUF],
        })
    }

    /// Read all queued notifications. Return true if there was at least one, or if the queue overflowed.
    pub fn drain(&mut self) -> bool {
        let mut seen = false;
        loop {
            // SAFETY: the buffer is valid for its length.
            let n = unsafe {
                libc::recv(
                    self.fd.as_raw_fd(),
                    self.buf.as_mut_ptr().cast(),
                    self.buf.len(),
                    libc::MSG_DONTWAIT,
                )
            };
            if n > 0 {
                seen = true;
                continue;
            }
            if n == 0 {
                return seen;
            }
            match io::Error::last_os_error().raw_os_error() {
                Some(libc::EINTR) => continue,
                // ENOBUFS: notifications were lost, so the state is unknown.
                Some(libc::ENOBUFS) => seen = true,
                _ => return seen,
            }
        }
    }

    /// A dump request of any netlink protocol: `payload` is the family header and the attributes.
    pub(crate) fn dump_raw<F: FnMut(u16, &[u8])>(&mut self, msg_type: u16, payload: &[u8], each: F) -> io::Result<()> {
        self.dump(msg_type, payload, each)
    }

    fn dump<F: FnMut(u16, &[u8])>(&mut self, msg_type: u16, family_header: &[u8], each: F) -> io::Result<()> {
        self.exchange(msg_type, NLM_F_REQUEST | NLM_F_DUMP, family_header, each)
    }

    /// Send one request and pass each reply message to `each`. The exchange ends with NLMSG_DONE (a dump) or with an
    /// acknowledgement (a request with NLM_F_ACK).
    pub(crate) fn exchange<F: FnMut(u16, &[u8])>(
        &mut self,
        msg_type: u16,
        flags: u16,
        payload: &[u8],
        mut each: F,
    ) -> io::Result<()> {
        let family_header = payload;
        self.seq = self.seq.wrapping_add(1);
        let len = NLMSG_HDRLEN + family_header.len();
        let mut req = Vec::with_capacity(len);
        req.extend_from_slice(&(len as u32).to_ne_bytes());
        req.extend_from_slice(&msg_type.to_ne_bytes());
        req.extend_from_slice(&flags.to_ne_bytes());
        req.extend_from_slice(&self.seq.to_ne_bytes());
        req.extend_from_slice(&0u32.to_ne_bytes());
        req.extend_from_slice(family_header);
        // SAFETY: the request buffer is valid for its length. Port 0 with no address means the kernel.
        let n = unsafe { libc::send(self.fd.as_raw_fd(), req.as_ptr().cast(), req.len(), 0) };
        if n < 0 {
            return Err(io::Error::last_os_error());
        }
        loop {
            // SAFETY: the buffer is valid for its length. With MSG_TRUNC the result is the full datagram length.
            let n = unsafe {
                libc::recv(
                    self.fd.as_raw_fd(),
                    self.buf.as_mut_ptr().cast(),
                    self.buf.len(),
                    libc::MSG_TRUNC,
                )
            };
            if n < 0 {
                let e = io::Error::last_os_error();
                if e.raw_os_error() == Some(libc::EINTR) {
                    continue;
                }
                return Err(e);
            }
            if n as usize > self.buf.len() {
                // The rest of the dump is still queued. Drop the socket state by opening a new socket, so the next
                // dump does not read old messages.
                self.buf.resize(n as usize, 0);
                *self = Socket::open_protocol(self.protocol, 0).map(|s| Socket {
                    buf: std::mem::take(&mut self.buf),
                    ..s
                })?;
                return Err(io::Error::new(
                    io::ErrorKind::InvalidData,
                    "netlink datagram larger than the buffer",
                ));
            }
            let data = &self.buf[..n as usize];
            for (t, seq, payload) in messages(data)? {
                if seq != self.seq {
                    continue;
                }
                match t {
                    NLMSG_DONE => return Ok(()),
                    NLMSG_ERROR => {
                        let code = payload
                            .get(..4)
                            .map(|b| i32::from_ne_bytes(b.try_into().unwrap()))
                            .unwrap_or(-libc::EIO);
                        if code == 0 {
                            return Ok(());
                        }
                        return Err(io::Error::from_raw_os_error(-code));
                    }
                    _ => each(t, payload),
                }
            }
        }
    }

    pub fn links(&mut self) -> io::Result<Vec<Link>> {
        let mut out = Vec::new();
        self.dump(RTM_GETLINK, &[0u8; 16], |t, p| {
            if t == RTM_NEWLINK
                && let Some(l) = parse_link(p)
            {
                out.push(l);
            }
        })?;
        Ok(out)
    }

    pub fn addrs(&mut self) -> io::Result<Vec<Addr>> {
        let mut out = Vec::new();
        self.dump(RTM_GETADDR, &[0u8; 8], |t, p| {
            if t == RTM_NEWADDR
                && let Some(a) = parse_addr(p)
            {
                out.push(a);
            }
        })?;
        Ok(out)
    }

    /// Dump the routes of all tables and keep the IPv4 and IPv6 default routes. The dump contains all routes, so
    /// its cost grows with the size of the routing tables.
    pub fn default_routes(&mut self) -> io::Result<Vec<DefaultRoute>> {
        let mut out = Vec::new();
        self.dump(RTM_GETROUTE, &[0u8; 12], |t, p| {
            if t == RTM_NEWROUTE
                && let Some(r) = parse_default_route(p)
            {
                out.push(r);
            }
        })?;
        Ok(out)
    }
}

/// Split a netlink datagram into (type, sequence number, payload).
fn messages(mut data: &[u8]) -> io::Result<Vec<(u16, u32, &[u8])>> {
    let mut out = Vec::new();
    while data.len() >= NLMSG_HDRLEN {
        let len = u32::from_ne_bytes(data[0..4].try_into().unwrap()) as usize;
        if len < NLMSG_HDRLEN || len > data.len() {
            return Err(io::Error::new(io::ErrorKind::InvalidData, "bad netlink message length"));
        }
        let t = u16::from_ne_bytes(data[4..6].try_into().unwrap());
        let seq = u32::from_ne_bytes(data[8..12].try_into().unwrap());
        out.push((t, seq, &data[NLMSG_HDRLEN..len]));
        data = &data[align4(len).min(data.len())..];
    }
    Ok(out)
}

pub(crate) fn align4(n: usize) -> usize {
    (n + 3) & !3
}

/// Iterate over the attributes (type, value) of `data`. The type has its flag bits removed.
pub(crate) fn attrs(mut data: &[u8]) -> impl Iterator<Item = (u16, &[u8])> {
    std::iter::from_fn(move || {
        if data.len() < 4 {
            return None;
        }
        let len = u16::from_ne_bytes(data[0..2].try_into().unwrap()) as usize;
        let t = u16::from_ne_bytes(data[2..4].try_into().unwrap()) & 0x3fff;
        if len < 4 || len > data.len() {
            return None;
        }
        let value = &data[4..len];
        data = &data[align4(len).min(data.len())..];
        Some((t, value))
    })
}

pub(crate) fn u32_of(v: &[u8]) -> Option<u32> {
    Some(u32::from_ne_bytes(v.get(..4)?.try_into().ok()?))
}

pub(crate) fn str_of(v: &[u8]) -> String {
    let end = v.iter().position(|&b| b == 0).unwrap_or(v.len());
    String::from_utf8_lossy(&v[..end]).into_owned()
}

fn ip_of(family: u8, v: &[u8]) -> Option<IpAddr> {
    match (family, v.len()) {
        (AF_INET, 4) => Some(IpAddr::V4(Ipv4Addr::from(<[u8; 4]>::try_from(v).ok()?))),
        (AF_INET6, 16) => Some(IpAddr::V6(Ipv6Addr::from(<[u8; 16]>::try_from(v).ok()?))),
        _ => None,
    }
}

/// RFC 2863 operational states, in the order of IF_OPER_* in linux/if.h.
fn oper_name(v: u8) -> &'static str {
    match v {
        1 => "notpresent",
        2 => "down",
        3 => "lowerlayerdown",
        4 => "testing",
        5 => "dormant",
        6 => "up",
        _ => "unknown",
    }
}

pub(crate) fn parse_link(p: &[u8]) -> Option<Link> {
    // struct ifinfomsg: family u8, pad u8, type u16, index i32, flags u32, change u32.
    let index = u32_of(p.get(4..8)?)?;
    let flags = u32_of(p.get(8..12)?)?;
    let mut link = Link {
        index,
        name: String::new(),
        kind: None,
        mac: None,
        parent: None,
        parent_netnsid: None,
        mtu: None,
        up: flags & IFF_UP != 0,
        lower_up: flags & IFF_LOWER_UP != 0,
        oper: "unknown",
        counters: None,
    };
    for (t, v) in attrs(p.get(16..)?) {
        match t {
            IFLA_IFNAME => link.name = str_of(v),
            IFLA_ADDRESS if !v.is_empty() => link.mac = Some(v.to_vec()),
            IFLA_MTU => link.mtu = u32_of(v),
            IFLA_LINK_NETNSID => link.parent_netnsid = u32_of(v).map(|n| n as i32),
            IFLA_LINK => link.parent = u32_of(v).filter(|&i| i != index && i != 0),
            IFLA_OPERSTATE => link.oper = oper_name(*v.first()?),
            IFLA_LINKINFO => {
                link.kind = attrs(v).find(|(t, _)| *t == IFLA_INFO_KIND).map(|(_, k)| str_of(k));
            }
            IFLA_STATS64 if v.len() >= 64 => {
                // struct rtnl_link_stats64 starts with rx_packets, tx_packets, rx_bytes, tx_bytes, rx_errors,
                // tx_errors, rx_dropped, tx_dropped (u64 each).
                let f = |i: usize| u64::from_ne_bytes(v[i * 8..i * 8 + 8].try_into().unwrap());
                link.counters = Some(Counters {
                    rx_packets: f(0),
                    tx_packets: f(1),
                    rx_bytes: f(2),
                    tx_bytes: f(3),
                    rx_errors: f(4),
                    tx_errors: f(5),
                    rx_dropped: f(6),
                    tx_dropped: f(7),
                });
            }
            _ => {}
        }
    }
    if link.name.is_empty() { None } else { Some(link) }
}

pub(crate) fn parse_addr(p: &[u8]) -> Option<Addr> {
    // struct ifaddrmsg: family u8, prefixlen u8, flags u8, scope u8, index u32.
    let family = *p.first()?;
    let prefix = *p.get(1)?;
    let mut flags = *p.get(2)? as u32;
    let scope = *p.get(3)?;
    let index = u32_of(p.get(4..8)?)?;
    let (mut address, mut local) = (None, None);
    for (t, v) in attrs(p.get(8..)?) {
        match t {
            IFA_ADDRESS => address = ip_of(family, v),
            IFA_LOCAL => local = ip_of(family, v),
            IFA_FLAGS => flags = u32_of(v)?,
            _ => {}
        }
    }
    // On a point-to-point link IFA_LOCAL is the own address and IFA_ADDRESS is the peer. Otherwise they are equal,
    // or IFA_LOCAL is absent (IPv6).
    let (addr, peer) = match (local, address) {
        (Some(l), Some(a)) if l != a => (l, Some(a)),
        (Some(l), _) => (l, None),
        (None, Some(a)) => (a, None),
        (None, None) => return None,
    };
    Some(Addr {
        index,
        addr,
        prefix,
        peer,
        scope,
        deprecated: flags & IFA_F_DEPRECATED != 0,
        tentative: flags & IFA_F_TENTATIVE != 0,
        dad_failed: flags & IFA_F_DADFAILED != 0,
    })
}

pub(crate) fn parse_default_route(p: &[u8]) -> Option<DefaultRoute> {
    // struct rtmsg: family, dst_len, src_len, tos, table, protocol, scope, type (u8 each), flags u32.
    let family = *p.first()?;
    if (family != AF_INET && family != AF_INET6) || *p.get(1)? != 0 {
        return None;
    }
    let mut route = DefaultRoute {
        family: if family == AF_INET { 4 } else { 6 },
        table: *p.get(4)? as u32,
        protocol: *p.get(5)?,
        route_type: *p.get(7)?,
        metric: None,
        nh_id: None,
        hops: Vec::new(),
    };
    let mut single = NextHop {
        oif: None,
        gateway: None,
    };
    for (t, v) in attrs(p.get(12..)?) {
        match t {
            RTA_TABLE => route.table = u32_of(v)?,
            RTA_PRIORITY => route.metric = u32_of(v),
            RTA_NH_ID => route.nh_id = u32_of(v),
            RTA_OIF => single.oif = u32_of(v),
            RTA_GATEWAY => single.gateway = ip_of(family, v),
            RTA_VIA => single.gateway = via_of(v),
            RTA_MULTIPATH => route.hops = multipath(family, v),
            _ => {}
        }
    }
    if route.hops.is_empty() && (single.oif.is_some() || single.gateway.is_some()) {
        route.hops.push(single);
    }
    Some(route)
}

/// struct rtvia: family u16, then the address.
fn via_of(v: &[u8]) -> Option<IpAddr> {
    let family = u16::from_ne_bytes(v.get(..2)?.try_into().ok()?);
    ip_of(family as u8, v.get(2..)?)
}

/// RTA_MULTIPATH holds struct rtnexthop entries (len u16, flags u8, hops u8, ifindex i32), each followed by its
/// attributes.
fn multipath(family: u8, mut v: &[u8]) -> Vec<NextHop> {
    let mut out = Vec::new();
    while v.len() >= 8 {
        let len = u16::from_ne_bytes(v[0..2].try_into().unwrap()) as usize;
        if len < 8 || len > v.len() {
            break;
        }
        let oif = u32_of(&v[4..8]).filter(|&i| i != 0);
        let mut gateway = None;
        for (t, a) in attrs(&v[8..len]) {
            match t {
                RTA_GATEWAY => gateway = ip_of(family, a),
                RTA_VIA => gateway = via_of(a),
                _ => {}
            }
        }
        out.push(NextHop { oif, gateway });
        v = &v[align4(len).min(v.len())..];
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    fn attr(t: u16, v: &[u8]) -> Vec<u8> {
        let mut out = Vec::new();
        out.extend_from_slice(&((4 + v.len()) as u16).to_ne_bytes());
        out.extend_from_slice(&t.to_ne_bytes());
        out.extend_from_slice(v);
        while out.len() % 4 != 0 {
            out.push(0);
        }
        out
    }

    #[test]
    fn point_to_point_address_has_a_peer() {
        // ifaddrmsg for IPv4 /32 on index 7, then IFA_ADDRESS (peer) and IFA_LOCAL (own address).
        let mut p = vec![AF_INET, 32, 0, 0];
        p.extend_from_slice(&7u32.to_ne_bytes());
        p.extend(attr(IFA_ADDRESS, &[198, 51, 100, 1]));
        p.extend(attr(IFA_LOCAL, &[198, 51, 100, 2]));
        let a = parse_addr(&p).unwrap();
        assert_eq!(a.addr, "198.51.100.2".parse::<IpAddr>().unwrap());
        assert_eq!(a.peer, Some("198.51.100.1".parse().unwrap()));
        assert_eq!(a.index, 7);
    }

    #[test]
    fn route_with_a_prefix_is_not_a_default_route() {
        let mut p = vec![AF_INET6, 64, 0, 0, 254, 3, 0, 1];
        p.extend_from_slice(&0u32.to_ne_bytes());
        assert!(parse_default_route(&p).is_none());
    }

    #[test]
    fn default_route_reads_the_table_attribute_and_the_nexthops() {
        let mut p = vec![AF_INET, 0, 0, 0, 252, 3, 0, 1];
        p.extend_from_slice(&0u32.to_ne_bytes());
        p.extend(attr(RTA_TABLE, &1000u32.to_ne_bytes()));
        let mut nh = Vec::new();
        nh.extend_from_slice(&16u16.to_ne_bytes());
        nh.extend_from_slice(&[0, 0]);
        nh.extend_from_slice(&5u32.to_ne_bytes());
        nh.extend(attr(RTA_GATEWAY, &[192, 0, 2, 1]));
        p.extend(attr(RTA_MULTIPATH, &nh));
        let r = parse_default_route(&p).unwrap();
        assert_eq!(r.table, 1000);
        assert_eq!(
            r.hops,
            vec![NextHop {
                oif: Some(5),
                gateway: Some("192.0.2.1".parse().unwrap())
            }]
        );
    }

    #[test]
    fn lower_interface_in_another_namespace_is_marked() {
        let mut p = vec![0u8; 16];
        p[4..8].copy_from_slice(&9u32.to_ne_bytes());
        p.extend(attr(IFLA_IFNAME, b"veth0\0"));
        p.extend(attr(IFLA_LINK, &2u32.to_ne_bytes()));
        p.extend(attr(IFLA_LINK_NETNSID, &0i32.to_ne_bytes()));
        let l = parse_link(&p).unwrap();
        assert_eq!((l.parent, l.parent_netnsid), (Some(2), Some(0)));
    }

    #[test]
    fn truncated_attribute_ends_the_parse() {
        let mut p = vec![0u8; 16];
        p[4..8].copy_from_slice(&3u32.to_ne_bytes());
        p.extend(attr(IFLA_IFNAME, b"eth0\0"));
        p.extend_from_slice(&[200, 0, 4, 0]);
        let l = parse_link(&p).unwrap();
        assert_eq!(l.name, "eth0");
        assert!(l.counters.is_none());
    }
}
