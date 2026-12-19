//! nftables rules with a counter, through an nf_tables netlink dump. The dump needs CAP_NET_ADMIN.
//!
//! Constants: linux/netfilter/nfnetlink.h, linux/netfilter/nf_tables.h and linux/netfilter.h. The rule comment is in
//! the rule user data, as type-length-value entries with one byte for the type and one for the length; type 0 is
//! NFTNL_UDATA_RULE_COMMENT (libnftnl 1.3.2, udata.h). Integers in nf_tables attributes are in network byte order.

use crate::netlink::{Socket, attrs, str_of};
use serde::Serialize;
use std::io;

const NFNL_SUBSYS_NFTABLES: u16 = 10;
const NFT_MSG_GETRULE: u16 = 7;
const NFT_MSG_NEWRULE: u16 = 6;
const NFTA_RULE_TABLE: u16 = 1;
const NFTA_RULE_CHAIN: u16 = 2;
const NFTA_RULE_HANDLE: u16 = 3;
const NFTA_RULE_EXPRESSIONS: u16 = 4;
const NFTA_RULE_USERDATA: u16 = 7;
const NFTA_EXPR_NAME: u16 = 1;
const NFTA_EXPR_DATA: u16 = 2;
const NFTA_COUNTER_BYTES: u16 = 1;
const NFTA_COUNTER_PACKETS: u16 = 2;
const NFTNL_UDATA_RULE_COMMENT: u8 = 0;

/// Version of the data of the "nft" section (contract/sections/nft.schema.json).
pub const SCHEMA: u32 = 1;

#[derive(Serialize, Debug)]
pub struct RuleOut {
    #[serde(flatten)]
    pub rule: Rule,
    pub pps: Option<f64>,
    pub bps: Option<f64>,
}

/// Data of the "nft" section.
#[derive(Serialize, Debug)]
pub struct NftSection {
    pub rules: Vec<RuleOut>,
    /// Number of counter rules that the nft-exclude patterns left out.
    pub excluded: usize,
    pub error: Option<String>,
}

#[derive(Serialize, Debug, Clone, PartialEq)]
pub struct Rule {
    pub family: &'static str,
    pub table: String,
    pub chain: String,
    pub handle: u64,
    pub comment: Option<String>,
    pub packets: u64,
    pub bytes: u64,
}

/// Family names as nft writes them.
fn family_name(f: u8) -> &'static str {
    match f {
        1 => "inet",
        2 => "ip",
        3 => "arp",
        5 => "netdev",
        7 => "bridge",
        10 => "ip6",
        _ => "unknown",
    }
}

/// All rules with a counter expression, of all tables of all families.
pub fn counter_rules(sock: &mut Socket) -> io::Result<Vec<Rule>> {
    // struct nfgenmsg: family (NFPROTO_UNSPEC: all families), version (NFNETLINK_V0), resource id (big endian).
    let header = [0u8, 0, 0, 0];
    let msg_type = (NFNL_SUBSYS_NFTABLES << 8) | NFT_MSG_GETRULE;
    let mut rules = Vec::new();
    sock.dump_raw(msg_type, &header, |t, p| {
        if t == (NFNL_SUBSYS_NFTABLES << 8) | NFT_MSG_NEWRULE
            && let Some(r) = parse_rule(p)
        {
            rules.push(r);
        }
    })?;
    Ok(rules)
}

fn be_u64(v: &[u8]) -> Option<u64> {
    Some(u64::from_be_bytes(v.get(..8)?.try_into().ok()?))
}

pub(crate) fn parse_rule(p: &[u8]) -> Option<Rule> {
    let family = family_name(*p.first()?);
    let (mut table, mut chain, mut handle, mut comment, mut counter) = (None, None, None, None, None);
    for (t, v) in attrs(p.get(4..)?) {
        match t {
            NFTA_RULE_TABLE => table = Some(str_of(v)),
            NFTA_RULE_CHAIN => chain = Some(str_of(v)),
            NFTA_RULE_HANDLE => handle = be_u64(v),
            NFTA_RULE_USERDATA => comment = udata_comment(v),
            // A list of expressions; the first counter expression of the rule gives its values.
            NFTA_RULE_EXPRESSIONS if counter.is_none() => counter = attrs(v).find_map(|(_, e)| counter_of(e)),
            _ => {}
        }
    }
    let (packets, bytes) = counter?;
    Some(Rule {
        family,
        table: table?,
        chain: chain?,
        handle: handle?,
        comment,
        packets,
        bytes,
    })
}

fn counter_of(expr: &[u8]) -> Option<(u64, u64)> {
    let mut name = None;
    let mut data = None;
    for (t, v) in attrs(expr) {
        match t {
            NFTA_EXPR_NAME => name = Some(str_of(v)),
            NFTA_EXPR_DATA => data = Some(v),
            _ => {}
        }
    }
    if name.as_deref() != Some("counter") {
        return None;
    }
    let (mut packets, mut bytes) = (0, 0);
    for (t, v) in attrs(data?) {
        match t {
            NFTA_COUNTER_PACKETS => packets = be_u64(v)?,
            NFTA_COUNTER_BYTES => bytes = be_u64(v)?,
            _ => {}
        }
    }
    Some((packets, bytes))
}

fn udata_comment(mut v: &[u8]) -> Option<String> {
    while v.len() >= 2 {
        let (t, len) = (v[0], v[1] as usize);
        let value = v.get(2..2 + len)?;
        if t == NFTNL_UDATA_RULE_COMMENT {
            return Some(str_of(value));
        }
        v = &v[2 + len..];
    }
    None
}

/// A rule is excluded if a pattern "FAMILY TABLE" or "FAMILY TABLE CHAIN" matches it. "*" matches any value.
pub fn excluded(rule: &Rule, patterns: &[String]) -> bool {
    patterns.iter().any(|p| {
        let f: Vec<&str> = p.split_whitespace().collect();
        let field = |i: usize, value: &str| f.get(i).is_none_or(|x| *x == "*" || *x == value);
        f.len() >= 2 && field(0, rule.family) && field(1, &rule.table) && field(2, &rule.chain)
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    fn attr(t: u16, v: &[u8]) -> Vec<u8> {
        let mut out = ((4 + v.len()) as u16).to_ne_bytes().to_vec();
        out.extend_from_slice(&t.to_ne_bytes());
        out.extend_from_slice(v);
        while !out.len().is_multiple_of(4) {
            out.push(0);
        }
        out
    }

    fn rule_message(with_comment: bool) -> Vec<u8> {
        let mut p = vec![1u8, 0, 0, 0];
        p.extend(attr(NFTA_RULE_TABLE, b"router\0"));
        p.extend(attr(NFTA_RULE_CHAIN, b"input\0"));
        p.extend(attr(NFTA_RULE_HANDLE, &42u64.to_be_bytes()));
        let mut counter = attr(NFTA_COUNTER_BYTES, &1500u64.to_be_bytes());
        counter.extend(attr(NFTA_COUNTER_PACKETS, &3u64.to_be_bytes()));
        let mut expr = attr(NFTA_EXPR_NAME, b"counter\0");
        expr.extend(attr(NFTA_EXPR_DATA | 0x8000, &counter));
        let mut other = attr(NFTA_EXPR_NAME, b"meta\0");
        other.extend(attr(NFTA_EXPR_DATA, &[0; 8]));
        let mut list = attr(1 | 0x8000, &other);
        list.extend(attr(1 | 0x8000, &expr));
        p.extend(attr(NFTA_RULE_EXPRESSIONS | 0x8000, &list));
        if with_comment {
            p.extend(attr(NFTA_RULE_USERDATA, &[0, 5, b'a', b'b', b'c', b'd', 0]));
        }
        p
    }

    #[test]
    fn rule_with_counter_and_comment() {
        let r = parse_rule(&rule_message(true)).unwrap();
        assert_eq!(
            (r.family, r.table.as_str(), r.chain.as_str(), r.handle),
            ("inet", "router", "input", 42)
        );
        assert_eq!((r.packets, r.bytes, r.comment.as_deref()), (3, 1500, Some("abcd")));
        assert_eq!(parse_rule(&rule_message(false)).unwrap().comment, None);
    }

    #[test]
    fn exclusion_patterns() {
        let r = parse_rule(&rule_message(true)).unwrap();
        let p = |s: &[&str]| s.iter().map(|x| x.to_string()).collect::<Vec<_>>();
        assert!(excluded(&r, &p(&["inet router"])));
        assert!(excluded(&r, &p(&["* router input"])));
        assert!(!excluded(&r, &p(&["inet router forward", "ip router", "inet"])));
    }
}
