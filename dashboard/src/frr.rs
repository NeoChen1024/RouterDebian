//! FRR neighbor state through the vty sockets of the FRR daemons. The socket needs the group frrvty.
//!
//! Protocol (lab, FRR 10.3): the client sends a command and a NUL byte. The daemon sends the output, then three NUL
//! bytes and one status byte: 0 for success, 2 for an unknown command. The collector sends only "enable" and the fixed
//! "show" commands of this module.
//!
//! JSON fields: from FRR 10.7.1 (production router, read with vtysh) and FRR 10.3 (lab). The parsers read each field
//! as optional, so a field that another version does not have gives null and no error.

use serde::Serialize;
use serde_json::Value;
use std::io::{self, Read, Write};
use std::os::unix::net::UnixStream;
use std::path::Path;
use std::time::Duration;

const TIMEOUT: Duration = Duration::from_secs(2);
/// Largest reply that the collector reads. A BGP summary of a few hundred peers is far below it.
const MAX_REPLY: usize = 8 * 1024 * 1024;

/// Version of the data of the "frr" section (contract/sections/frr.schema.json).
pub const SCHEMA: u32 = 1;

/// Data of the "frr" section.
#[derive(Serialize, Debug, Default, PartialEq)]
pub struct Frr {
    pub bgp: Vec<BgpPeer>,
    pub ospf: Vec<OspfNeighbor>,
    pub ospf6: Vec<Ospf6Neighbor>,
    pub bfd: Vec<BfdPeer>,
    /// Daemons whose socket exists but did not answer, with the reason.
    pub errors: Vec<String>,
}

#[derive(Serialize, Debug, PartialEq)]
pub struct BgpPeer {
    /// Address family key of FRR, for example "ipv4Unicast".
    pub family: String,
    pub peer: String,
    pub description: Option<String>,
    pub hostname: Option<String>,
    pub remote_as: Option<u64>,
    pub state: Option<String>,
    pub uptime_ms: Option<u64>,
    pub prefixes_received: Option<u64>,
    pub prefixes_sent: Option<u64>,
}

#[derive(Serialize, Debug, PartialEq)]
pub struct OspfNeighbor {
    pub router_id: String,
    pub state: Option<String>,
    pub interface: Option<String>,
    pub address: Option<String>,
    pub uptime_ms: Option<u64>,
}

#[derive(Serialize, Debug, PartialEq)]
pub struct Ospf6Neighbor {
    pub router_id: Option<String>,
    pub state: Option<String>,
    pub interface: Option<String>,
    /// FRR gives the time in the state as text, for example "01:02:03".
    pub duration: Option<String>,
}

#[derive(Serialize, Debug, PartialEq)]
pub struct BfdPeer {
    pub peer: Option<String>,
    pub local: Option<String>,
    pub interface: Option<String>,
    pub vrf: Option<String>,
    pub status: Option<String>,
    /// Seconds (production router, FRR 10.7.1: 173727 in JSON was "2 day(s), 15 minute(s), 27 second(s)" in text).
    pub uptime_s: Option<u64>,
    pub diagnostic: Option<String>,
}

/// Send one command to the vty socket at `path` and return its output. A new vty is in the view node, and some
/// "show" commands exist only in the enable node (production router, FRR 10.7.1: bfdd refused "show bfd peers json"
/// as an unknown command until "enable"). So the client sends "enable" first.
pub fn ask(path: &Path, command: &str) -> io::Result<String> {
    let mut s = UnixStream::connect(path)?;
    s.set_read_timeout(Some(TIMEOUT))?;
    s.set_write_timeout(Some(TIMEOUT))?;
    exchange(&mut s, "enable")?;
    let out = exchange(&mut s, command)?;
    String::from_utf8(out).map_err(|e| io::Error::new(io::ErrorKind::InvalidData, e))
}

/// Send one command on an open vty and read its reply up to the end marker.
fn exchange(s: &mut UnixStream, command: &str) -> io::Result<Vec<u8>> {
    s.write_all(command.as_bytes())?;
    s.write_all(&[0])?;
    let mut buf = Vec::new();
    let mut chunk = vec![0u8; 64 * 1024];
    loop {
        let n = s.read(&mut chunk)?;
        if n == 0 {
            return Err(io::Error::new(
                io::ErrorKind::UnexpectedEof,
                "vty closed before the end marker",
            ));
        }
        buf.extend_from_slice(&chunk[..n]);
        if buf.len() >= 4 && buf[buf.len() - 4..buf.len() - 1] == [0, 0, 0] {
            break;
        }
        if buf.len() > MAX_REPLY {
            return Err(io::Error::new(io::ErrorKind::InvalidData, "vty reply too long"));
        }
    }
    let status = buf[buf.len() - 1];
    buf.truncate(buf.len() - 4);
    if status != 0 {
        let text = String::from_utf8_lossy(&buf);
        return Err(io::Error::other(format!("{command:?}: status {status}: {}", text.trim())));
    }
    Ok(buf)
}

/// Read the state of the daemons whose sockets are in `dir`. A daemon without a socket is not running: it gives no
/// error.
pub fn read(dir: &Path) -> Frr {
    let mut frr = Frr::default();
    let mut query = |daemon: &str, command: &str| -> Option<Value> {
        let path = dir.join(format!("{daemon}.vty"));
        if !path.exists() {
            return None;
        }
        let result = ask(&path, command).and_then(|t| serde_json::from_str(&t).map_err(io::Error::other));
        match result {
            Ok(v) => Some(v),
            Err(e) => {
                frr.errors.push(format!("{daemon}: {e}"));
                None
            }
        }
    };
    let bgp = query("bgpd", "show bgp summary json");
    let ospf = query("ospfd", "show ip ospf neighbor json");
    let ospf6 = query("ospf6d", "show ipv6 ospf6 neighbor json");
    let bfd = query("bfdd", "show bfd peers json");
    frr.bgp = bgp.as_ref().map(bgp_peers).unwrap_or_default();
    frr.ospf = ospf.as_ref().map(ospf_neighbors).unwrap_or_default();
    frr.ospf6 = ospf6.as_ref().map(ospf6_neighbors).unwrap_or_default();
    frr.bfd = bfd.as_ref().map(bfd_peers).unwrap_or_default();
    frr
}

fn s(v: &Value, key: &str) -> Option<String> {
    v.get(key).and_then(Value::as_str).map(str::to_owned)
}

fn u(v: &Value, key: &str) -> Option<u64> {
    v.get(key).and_then(Value::as_u64)
}

/// "show bgp summary json": one object for each address family, each with "peers" keyed by peer.
pub fn bgp_peers(v: &Value) -> Vec<BgpPeer> {
    let mut out = Vec::new();
    for (family, af) in v.as_object().into_iter().flatten() {
        for (peer, p) in af.get("peers").and_then(Value::as_object).into_iter().flatten() {
            out.push(BgpPeer {
                family: family.clone(),
                peer: peer.clone(),
                description: s(p, "desc"),
                hostname: s(p, "hostname"),
                remote_as: u(p, "remoteAs"),
                state: s(p, "state"),
                uptime_ms: u(p, "peerUptimeMsec"),
                prefixes_received: u(p, "pfxRcd"),
                prefixes_sent: u(p, "pfxSnt"),
            });
        }
    }
    out
}

/// "show ip ospf neighbor json": "neighbors" keyed by router ID, each a list with one entry for each interface.
pub fn ospf_neighbors(v: &Value) -> Vec<OspfNeighbor> {
    let mut out = Vec::new();
    for (id, list) in v.get("neighbors").and_then(Value::as_object).into_iter().flatten() {
        for n in list.as_array().into_iter().flatten() {
            out.push(OspfNeighbor {
                router_id: id.clone(),
                state: s(n, "nbrState"),
                interface: s(n, "ifaceName"),
                address: s(n, "ifaceAddress"),
                uptime_ms: u(n, "upTimeInMsec"),
            });
        }
    }
    out
}

/// "show ipv6 ospf6 neighbor json": "neighbors" is a list.
pub fn ospf6_neighbors(v: &Value) -> Vec<Ospf6Neighbor> {
    let list = v.get("neighbors").and_then(Value::as_array);
    list.into_iter()
        .flatten()
        .map(|n| Ospf6Neighbor {
            router_id: s(n, "neighborId"),
            state: s(n, "state"),
            interface: s(n, "interfaceName"),
            duration: s(n, "duration"),
        })
        .collect()
}

/// "show bfd peers json": a list of sessions.
pub fn bfd_peers(v: &Value) -> Vec<BfdPeer> {
    v.as_array()
        .into_iter()
        .flatten()
        .map(|p| BfdPeer {
            peer: s(p, "peer"),
            local: s(p, "local"),
            interface: s(p, "interface"),
            vrf: s(p, "vrf"),
            status: s(p, "status"),
            uptime_s: u(p, "uptime"),
            diagnostic: s(p, "diagnostic"),
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;
    use std::os::unix::net::UnixListener;

    #[test]
    fn bgp_peers_of_all_families_are_read() {
        // Shape of FRR 10.7.1; values from the documentation ranges.
        let v = json!({
            "ipv4Unicast": {"routerId": "192.0.2.1", "peers": {"192.0.2.2": {
                "remoteAs": 64500, "state": "Established", "peerUptimeMsec": 5000, "pfxRcd": 3, "pfxSnt": 4, "desc": "a"}}},
            "ipv6Unicast": {"peers": {"2001:db8::2": {"remoteAs": 64501, "state": "Active", "hostname": "h"}}}
        });
        let p = bgp_peers(&v);
        assert_eq!(p.len(), 2);
        assert_eq!(
            (p[0].family.as_str(), p[0].peer.as_str(), p[0].state.as_deref()),
            ("ipv4Unicast", "192.0.2.2", Some("Established"))
        );
        assert_eq!((p[0].prefixes_received, p[0].description.as_deref()), (Some(3), Some("a")));
        assert_eq!(
            (p[1].remote_as, p[1].uptime_ms, p[1].hostname.as_deref()),
            (Some(64501), None, Some("h"))
        );
    }

    #[test]
    fn ospf_neighbor_on_two_interfaces_gives_two_entries() {
        let v = json!({"neighbors": {"192.0.2.9": [
            {"nbrState": "Full/DR", "ifaceName": "eth0:192.0.2.1", "ifaceAddress": "192.0.2.9", "upTimeInMsec": 10},
            {"nbrState": "2-Way/DROther", "ifaceName": "eth1:198.51.100.1"}
        ]}});
        let n = ospf_neighbors(&v);
        assert_eq!(n.len(), 2);
        assert_eq!(
            (n[1].router_id.as_str(), n[1].state.as_deref(), n[1].uptime_ms),
            ("192.0.2.9", Some("2-Way/DROther"), None)
        );
    }

    #[test]
    fn vty_reply_status_and_end_marker() {
        let dir = std::env::temp_dir().join(format!("rd-frr-test-{}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        let path = dir.join("bgpd.vty");
        let _ = std::fs::remove_file(&path);
        let listener = UnixListener::bind(&path).unwrap();
        let server = std::thread::spawn(move || {
            for (reply, status) in [(&b"{\"a\":1}"[..], 0u8), (&b"% Unknown command"[..], 2u8)] {
                let (mut c, _) = listener.accept().unwrap();
                let mut commands = Vec::new();
                for (r, st) in [(&b""[..], 0u8), (reply, status)] {
                    let mut cmd = Vec::new();
                    let mut byte = [0u8];
                    while c.read(&mut byte).unwrap() == 1 && byte[0] != 0 {
                        cmd.push(byte[0]);
                    }
                    commands.push(String::from_utf8(cmd).unwrap());
                    // Send the reply and the marker in two writes, to test a marker that comes in a later read.
                    c.write_all(r).unwrap();
                    c.write_all(&[0, 0, 0, st]).unwrap();
                }
                assert_eq!(commands[0], "enable");
            }
        });
        assert_eq!(ask(&path, "show x json").unwrap(), "{\"a\":1}");
        assert!(ask(&path, "show y").unwrap_err().to_string().contains("status 2"));
        server.join().unwrap();
        std::fs::remove_dir_all(&dir).unwrap();
    }
}
