//! WireGuard devices and peers through generic netlink. The request needs CAP_NET_ADMIN.
//!
//! The constants come from the Linux uapi headers linux/genetlink.h and linux/wireguard.h. The parser does not keep
//! the private key or a preshared key: the output types have no field for them.

use crate::netlink::{NLM_F_ACK, NLM_F_DUMP, NLM_F_REQUEST, Socket, attrs, str_of, u32_of};
use serde::Serialize;
use std::collections::HashMap;
use std::io;
use std::net::{Ipv4Addr, Ipv6Addr, SocketAddr, SocketAddrV4, SocketAddrV6};

const GENL_ID_CTRL: u16 = 16;
const CTRL_CMD_GETFAMILY: u8 = 3;
const CTRL_ATTR_FAMILY_ID: u16 = 1;
const CTRL_ATTR_FAMILY_NAME: u16 = 2;

const WG_CMD_GET_DEVICE: u8 = 0;
const WG_GENL_VERSION: u8 = 1;
const WGDEVICE_A_IFINDEX: u16 = 1;
const WGDEVICE_A_IFNAME: u16 = 2;
const WGDEVICE_A_PUBLIC_KEY: u16 = 4;
const WGDEVICE_A_LISTEN_PORT: u16 = 6;
const WGDEVICE_A_FWMARK: u16 = 7;
const WGDEVICE_A_PEERS: u16 = 8;
const WGPEER_A_PUBLIC_KEY: u16 = 1;
const WGPEER_A_ENDPOINT: u16 = 4;
const WGPEER_A_PERSISTENT_KEEPALIVE_INTERVAL: u16 = 5;
const WGPEER_A_LAST_HANDSHAKE_TIME: u16 = 6;
const WGPEER_A_RX_BYTES: u16 = 7;
const WGPEER_A_TX_BYTES: u16 = 8;
const WGPEER_A_ALLOWEDIPS: u16 = 9;
const WGALLOWEDIP_A_FAMILY: u16 = 1;
const WGALLOWEDIP_A_IPADDR: u16 = 2;
const WGALLOWEDIP_A_CIDR_MASK: u16 = 3;

const AF_INET: u16 = 2;
const AF_INET6: u16 = 10;

/// Version of the data of the "wireguard" section (contract/sections/wireguard.schema.json).
pub const SCHEMA: u32 = 1;

/// Data of the "wireguard" section.
#[derive(Serialize, Debug)]
pub struct WireGuardSection {
    pub devices: Vec<Device>,
    /// Why the section is empty or partial, for example a missing capability.
    pub error: Option<String>,
}

#[derive(Serialize, Debug, Default, PartialEq, Clone)]
pub struct Device {
    pub name: String,
    pub ifindex: u32,
    pub public_key: Option<String>,
    pub listen_port: Option<u16>,
    pub fwmark: Option<u32>,
    pub peers: Vec<Peer>,
}

#[derive(Serialize, Debug, Default, PartialEq, Clone)]
pub struct Peer {
    pub public_key: String,
    pub endpoint: Option<String>,
    pub allowed_ips: Vec<String>,
    /// Time of the last handshake, in seconds since the epoch, or null if there was none.
    pub latest_handshake_s: Option<i64>,
    pub persistent_keepalive_s: Option<u16>,
    pub rx_bytes: u64,
    pub tx_bytes: u64,
    pub rx_bps: Option<f64>,
    pub tx_bps: Option<f64>,
}

pub struct WireGuard {
    sock: Socket,
    family: u16,
}

impl WireGuard {
    /// Open a generic netlink socket and find the id of the "wireguard" family. This fails if the module is not
    /// loaded.
    pub fn open() -> io::Result<Self> {
        let mut sock = Socket::open_protocol(libc::NETLINK_GENERIC, 0)?;
        let mut payload = genl_header(CTRL_CMD_GETFAMILY, 1);
        put_attr(&mut payload, CTRL_ATTR_FAMILY_NAME, b"wireguard\0");
        let mut family = None;
        sock.exchange(GENL_ID_CTRL, NLM_F_REQUEST | NLM_F_ACK, &payload, |_, p| {
            if let Some(a) = p.get(4..) {
                family = family.or(attrs(a).find(|(t, _)| *t == CTRL_ATTR_FAMILY_ID).and_then(|(_, v)| u16_of(v)));
            }
        })?;
        let family = family.ok_or_else(|| io::Error::new(io::ErrorKind::NotFound, "no wireguard netlink family"))?;
        Ok(WireGuard { sock, family })
    }

    pub fn device(&mut self, name: &str) -> io::Result<Device> {
        let mut payload = genl_header(WG_CMD_GET_DEVICE, WG_GENL_VERSION);
        let mut ifname = name.as_bytes().to_vec();
        ifname.push(0);
        put_attr(&mut payload, WGDEVICE_A_IFNAME, &ifname);
        let mut device = Device {
            name: name.to_owned(),
            ..Device::default()
        };
        let mut index: HashMap<String, usize> = HashMap::new();
        self.sock
            .exchange(self.family, NLM_F_REQUEST | NLM_F_DUMP, &payload, |_, p| {
                if let Some(a) = p.get(4..) {
                    parse_device(a, &mut device, &mut index);
                }
            })?;
        Ok(device)
    }
}

fn genl_header(cmd: u8, version: u8) -> Vec<u8> {
    vec![cmd, version, 0, 0]
}

fn put_attr(buf: &mut Vec<u8>, t: u16, v: &[u8]) {
    buf.extend_from_slice(&((4 + v.len()) as u16).to_ne_bytes());
    buf.extend_from_slice(&t.to_ne_bytes());
    buf.extend_from_slice(v);
    while !buf.len().is_multiple_of(4) {
        buf.push(0);
    }
}

fn u16_of(v: &[u8]) -> Option<u16> {
    Some(u16::from_ne_bytes(v.get(..2)?.try_into().ok()?))
}

fn u64_of(v: &[u8]) -> Option<u64> {
    Some(u64::from_ne_bytes(v.get(..8)?.try_into().ok()?))
}

/// One reply message of WG_CMD_GET_DEVICE. A device with many peers comes in several messages, and a peer with many
/// allowed IPs can continue in the next message. `index` maps a public key to its position in `device.peers`, so
/// that the parts of one peer are joined.
fn parse_device(a: &[u8], device: &mut Device, index: &mut HashMap<String, usize>) {
    for (t, v) in attrs(a) {
        match t {
            WGDEVICE_A_IFINDEX => device.ifindex = u32_of(v).unwrap_or(0),
            WGDEVICE_A_IFNAME => device.name = str_of(v),
            WGDEVICE_A_PUBLIC_KEY if v.len() == 32 => device.public_key = Some(base64(v)),
            WGDEVICE_A_LISTEN_PORT => device.listen_port = u16_of(v).filter(|&p| p != 0),
            WGDEVICE_A_FWMARK => device.fwmark = u32_of(v).filter(|&m| m != 0),
            WGDEVICE_A_PEERS => {
                // A list of nested attributes; the type of each one is its position and has no meaning.
                for (_, pv) in attrs(v) {
                    let Some(peer) = parse_peer(pv) else { continue };
                    match index.get(&peer.public_key) {
                        Some(&i) => device.peers[i].allowed_ips.extend(peer.allowed_ips),
                        None => {
                            index.insert(peer.public_key.clone(), device.peers.len());
                            device.peers.push(peer);
                        }
                    }
                }
            }
            _ => {}
        }
    }
}

fn parse_peer(v: &[u8]) -> Option<Peer> {
    let mut peer = Peer::default();
    for (t, a) in attrs(v) {
        match t {
            WGPEER_A_PUBLIC_KEY if a.len() == 32 => peer.public_key = base64(a),
            WGPEER_A_ENDPOINT => peer.endpoint = sockaddr(a).map(|s| s.to_string()),
            WGPEER_A_PERSISTENT_KEEPALIVE_INTERVAL => peer.persistent_keepalive_s = u16_of(a).filter(|&s| s != 0),
            // struct __kernel_timespec: tv_sec i64, tv_nsec i64. Zero means no handshake.
            WGPEER_A_LAST_HANDSHAKE_TIME => {
                peer.latest_handshake_s = a
                    .get(..8)
                    .map(|b| i64::from_ne_bytes(b.try_into().unwrap()))
                    .filter(|&s| s != 0)
            }
            WGPEER_A_RX_BYTES => peer.rx_bytes = u64_of(a).unwrap_or(0),
            WGPEER_A_TX_BYTES => peer.tx_bytes = u64_of(a).unwrap_or(0),
            WGPEER_A_ALLOWEDIPS => peer.allowed_ips = attrs(a).filter_map(|(_, x)| allowed_ip(x)).collect(),
            _ => {}
        }
    }
    if peer.public_key.is_empty() { None } else { Some(peer) }
}

fn allowed_ip(v: &[u8]) -> Option<String> {
    let (mut family, mut addr, mut mask) = (None, None, None);
    for (t, a) in attrs(v) {
        match t {
            WGALLOWEDIP_A_FAMILY => family = u16_of(a),
            WGALLOWEDIP_A_IPADDR => addr = Some(a),
            WGALLOWEDIP_A_CIDR_MASK => mask = a.first().copied(),
            _ => {}
        }
    }
    let ip = match (family?, addr?) {
        (AF_INET, a) if a.len() == 4 => Ipv4Addr::from(<[u8; 4]>::try_from(a).ok()?).to_string(),
        (AF_INET6, a) if a.len() == 16 => Ipv6Addr::from(<[u8; 16]>::try_from(a).ok()?).to_string(),
        _ => return None,
    };
    Some(format!("{ip}/{}", mask?))
}

/// struct sockaddr_in or sockaddr_in6. The family is in host order, the port in network order.
fn sockaddr(v: &[u8]) -> Option<SocketAddr> {
    let family = u16_of(v)?;
    let port = u16::from_be_bytes(v.get(2..4)?.try_into().ok()?);
    match family {
        AF_INET => Some(SocketAddr::V4(SocketAddrV4::new(
            Ipv4Addr::from(<[u8; 4]>::try_from(v.get(4..8)?).ok()?),
            port,
        ))),
        AF_INET6 => {
            let ip = Ipv6Addr::from(<[u8; 16]>::try_from(v.get(8..24)?).ok()?);
            let scope = u32::from_ne_bytes(v.get(24..28)?.try_into().ok()?);
            Some(SocketAddr::V6(SocketAddrV6::new(ip, port, 0, scope)))
        }
        _ => None,
    }
}

/// Standard base64 with padding (RFC 4648, section 4), the format of WireGuard keys.
pub fn base64(data: &[u8]) -> String {
    const A: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    let mut out = String::with_capacity(data.len().div_ceil(3) * 4);
    for chunk in data.chunks(3) {
        let b = [chunk[0], *chunk.get(1).unwrap_or(&0), *chunk.get(2).unwrap_or(&0)];
        let n = (b[0] as u32) << 16 | (b[1] as u32) << 8 | b[2] as u32;
        for i in 0..4 {
            if i <= chunk.len() {
                out.push(A[(n >> (18 - 6 * i) & 63) as usize] as char);
            } else {
                out.push('=');
            }
        }
    }
    out
}

/// Rates of each peer since the previous sample. `prev` holds the counters by device name and public key.
pub fn add_rates(devices: &mut [Device], prev: &HashMap<(String, String), (u64, u64)>, seconds: Option<f64>) {
    for d in devices.iter_mut() {
        for p in d.peers.iter_mut() {
            let Some(&(rx, tx)) = prev.get(&(d.name.clone(), p.public_key.clone())) else {
                continue;
            };
            let Some(s) = seconds.filter(|&s| s > 0.0) else { continue };
            p.rx_bps = p.rx_bytes.checked_sub(rx).map(|d| d as f64 * 8.0 / s);
            p.tx_bps = p.tx_bytes.checked_sub(tx).map(|d| d as f64 * 8.0 / s);
        }
    }
}

pub fn counters(devices: &[Device]) -> HashMap<(String, String), (u64, u64)> {
    devices
        .iter()
        .flat_map(|d| {
            d.peers
                .iter()
                .map(move |p| ((d.name.clone(), p.public_key.clone()), (p.rx_bytes, p.tx_bytes)))
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn base64_matches_the_rfc_4648_test_vectors() {
        // RFC 4648, section 10.
        for (input, want) in [
            ("", ""),
            ("f", "Zg=="),
            ("fo", "Zm8="),
            ("foo", "Zm9v"),
            ("foob", "Zm9vYg=="),
            ("fooba", "Zm9vYmE="),
            ("foobar", "Zm9vYmFy"),
        ] {
            assert_eq!(base64(input.as_bytes()), want);
        }
    }

    fn nested(t: u16, inner: &[u8]) -> Vec<u8> {
        let mut v = Vec::new();
        put_attr(&mut v, t, inner);
        v
    }

    #[test]
    fn peer_split_over_two_messages_is_joined() {
        let key = [7u8; 32];
        let ip = |a: [u8; 4], m: u8| {
            let mut x = Vec::new();
            put_attr(&mut x, WGALLOWEDIP_A_FAMILY, &AF_INET.to_ne_bytes());
            put_attr(&mut x, WGALLOWEDIP_A_IPADDR, &a);
            put_attr(&mut x, WGALLOWEDIP_A_CIDR_MASK, &[m]);
            nested(0, &x)
        };
        let peer = |ips: Vec<u8>| {
            let mut x = Vec::new();
            put_attr(&mut x, WGPEER_A_PUBLIC_KEY, &key);
            put_attr(&mut x, WGPEER_A_ALLOWEDIPS, &ips);
            nested(0, &x)
        };
        let msg = |p: Vec<u8>| nested(WGDEVICE_A_PEERS, &p);
        let (mut device, mut index) = (Device::default(), HashMap::new());
        parse_device(&msg(peer(ip([192, 0, 2, 0], 24))), &mut device, &mut index);
        parse_device(&msg(peer(ip([198, 51, 100, 0], 24))), &mut device, &mut index);
        assert_eq!(device.peers.len(), 1);
        assert_eq!(device.peers[0].allowed_ips, vec!["192.0.2.0/24", "198.51.100.0/24"]);
    }

    #[test]
    fn endpoint_port_is_in_network_order() {
        let mut v = AF_INET.to_ne_bytes().to_vec();
        v.extend_from_slice(&51820u16.to_be_bytes());
        v.extend_from_slice(&[203, 0, 113, 5]);
        v.extend_from_slice(&[0; 8]);
        assert_eq!(sockaddr(&v).unwrap().to_string(), "203.0.113.5:51820");
    }
}
