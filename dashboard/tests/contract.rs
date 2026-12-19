//! The output of the programs against the JSON Schemas of contract/. The schemas are the specification: they are
//! written by hand, not made from the code.

use jsonschema::Validator;
use routerdebian_dashboard::frr::{BfdPeer, BgpPeer, Frr, Ospf6Neighbor, OspfNeighbor};
use routerdebian_dashboard::http::contract;
use routerdebian_dashboard::nft::{NftSection, Rule, RuleOut};
use routerdebian_dashboard::sample::{Sampler, Selection};
use routerdebian_dashboard::snapshot::{self, Section};
use routerdebian_dashboard::wireguard::{Device, Peer, WireGuardSection};
use serde_json::{Value, json};

fn schema(name: &str) -> Validator {
    let text = match name {
        "envelope" => include_str!("../contract/envelope.schema.json"),
        "contract" => include_str!("../contract/contract.schema.json"),
        "wan" => include_str!("../contract/sections/wan.schema.json"),
        "routes" => include_str!("../contract/sections/routes.schema.json"),
        "vrrp" => include_str!("../contract/sections/vrrp.schema.json"),
        "interfaces" => include_str!("../contract/sections/interfaces.schema.json"),
        "system" => include_str!("../contract/sections/system.schema.json"),
        "disks" => include_str!("../contract/sections/disks.schema.json"),
        "wireguard" => include_str!("../contract/sections/wireguard.schema.json"),
        "frr" => include_str!("../contract/sections/frr.schema.json"),
        "nft" => include_str!("../contract/sections/nft.schema.json"),
        _ => panic!("no schema {name}"),
    };
    jsonschema::validator_for(&serde_json::from_str(text).unwrap()).unwrap()
}

/// Errors of a whole snapshot: the envelope, each section, and the contract document.
fn snapshot_errors(text: &str) -> Vec<String> {
    let v: Value = serde_json::from_str(text).unwrap();
    let mut errors: Vec<String> = schema("envelope").iter_errors(&v).map(|e| format!("envelope: {e}")).collect();
    for (name, section) in v["sections"].as_object().unwrap() {
        let s = schema(name);
        errors.extend(
            s.iter_errors(&section["data"])
                .map(|e| format!("{name}: {e} at {}", e.instance_path())),
        );
    }
    let c: Value = serde_json::from_str(&contract(text.as_bytes()).unwrap()).unwrap();
    errors.extend(schema("contract").iter_errors(&c).map(|e| format!("contract: {e}")));
    errors
}

#[test]
fn a_live_sample_of_this_host_follows_the_contract() {
    let mut sampler = Sampler::new(vec!["lo".into(), "no-such-wan".into()], Selection::default()).unwrap();
    sampler.sample().unwrap();
    std::thread::sleep(std::time::Duration::from_millis(200));
    let local = sampler.sample().unwrap();
    let sections: Vec<(&str, &Section)> = local.sections.iter().map(|(n, s)| (*n, s)).collect();
    assert_eq!(sections.len(), 6);
    let text = snapshot::render(local.host.as_deref(), local.time_ms, None, &sections);
    assert_eq!(snapshot_errors(&text), Vec::<String>::new());
}

fn collector_sections() -> Vec<(&'static str, Value)> {
    let peer = Peer {
        public_key: "B".repeat(43) + "=",
        endpoint: Some("192.0.2.1:51820".into()),
        allowed_ips: vec!["0.0.0.0/0".into()],
        latest_handshake_s: Some(1),
        persistent_keepalive_s: Some(25),
        rx_bytes: 1,
        tx_bytes: 2,
        rx_bps: Some(8.0),
        tx_bps: None,
    };
    let wg = WireGuardSection {
        devices: vec![Device {
            name: "wg0".into(),
            ifindex: 7,
            public_key: Some("A".repeat(43) + "="),
            listen_port: Some(51820),
            fwmark: None,
            peers: vec![
                peer,
                Peer {
                    public_key: "C".repeat(43) + "=",
                    ..Peer::default()
                },
            ],
        }],
        error: None,
    };
    let frr = Frr {
        bgp: vec![BgpPeer {
            family: "ipv4Unicast".into(),
            peer: "192.0.2.2".into(),
            description: None,
            hostname: None,
            remote_as: Some(64500),
            state: Some("Established".into()),
            uptime_ms: Some(1),
            prefixes_received: Some(1),
            prefixes_sent: None,
        }],
        ospf: vec![OspfNeighbor {
            router_id: "192.0.2.3".into(),
            state: Some("Full/DR".into()),
            interface: None,
            address: None,
            uptime_ms: None,
        }],
        ospf6: vec![Ospf6Neighbor {
            router_id: None,
            state: None,
            interface: None,
            duration: None,
        }],
        bfd: vec![BfdPeer {
            peer: None,
            local: None,
            interface: None,
            vrf: None,
            status: Some("up".into()),
            uptime_s: Some(3),
            diagnostic: None,
        }],
        errors: vec!["bfdd: x".into()],
    };
    let rule = Rule {
        family: "inet",
        table: "router".into(),
        chain: "input".into(),
        handle: 4,
        comment: None,
        packets: 1,
        bytes: 60,
    };
    let nft = NftSection {
        rules: vec![RuleOut {
            rule,
            pps: None,
            bps: Some(1.0),
        }],
        excluded: 2,
        error: None,
    };
    vec![
        ("wireguard", serde_json::to_value(&wg).unwrap()),
        ("frr", serde_json::to_value(&frr).unwrap()),
        ("nft", serde_json::to_value(&nft).unwrap()),
    ]
}

#[test]
fn collector_sections_follow_the_contract() {
    for (name, data) in collector_sections() {
        let errors: Vec<String> = schema(name).iter_errors(&data).map(|e| e.to_string()).collect();
        assert!(errors.is_empty(), "{name}: {errors:?}");
    }
}

/// Negative control: each planted error must make the validation fail.
#[test]
fn planted_errors_are_found() {
    let mut planted = 0;
    let mut check = |name: &str, data: Value| {
        planted += 1;
        assert!(!schema(name).is_valid(&data), "{name}: {data}");
    };
    let sections = collector_sections();
    let mut wg = sections[0].1.clone();
    wg["devices"][0]["peers"][0].as_object_mut().unwrap().remove("rx_bytes");
    check("wireguard", wg);
    let mut wg = sections[0].1.clone();
    wg["devices"][0]["listen_port"] = json!("51820");
    check("wireguard", wg);
    let mut nft = sections[2].1.clone();
    nft["rules"][0]["family"] = json!("ipx");
    check("nft", nft);
    let mut frr = sections[1].1.clone();
    frr["bgp"][0]["remote_as"] = json!(-1);
    check("frr", frr);
    check(
        "vrrp",
        json!([{"interface": "v", "parent": null, "family": 4, "vrid": 300, "master": true, "up": true, "addresses": []}]),
    );
    check(
        "wan",
        json!({"interfaces": [], "missing": [], "no_rate": [], "rx_bps": 0, "tx_bps": 0, "rx_pps": 0, "tx_pps": 0, "rx_bytes": 0}),
    );
    check(
        "envelope",
        json!({"v": 2, "host": null, "time_ms": 0, "collector": null, "sections": {}}),
    );
    check(
        "envelope",
        json!({"v": 1, "host": null, "time_ms": 0, "collector": null, "sections": {"Bad Name": {}}}),
    );
    assert_eq!(planted, 8);
}

/// Snapshots recorded on routers: RD_SNAPSHOTS holds their paths, separated by spaces.
#[test]
#[ignore]
fn recorded_snapshots_follow_the_contract() {
    let paths = std::env::var("RD_SNAPSHOTS").expect("set RD_SNAPSHOTS");
    for path in paths.split_whitespace() {
        let text = std::fs::read_to_string(path).unwrap();
        let errors = snapshot_errors(&text);
        assert!(errors.is_empty(), "{path}: {errors:?}");
        let n = serde_json::from_str::<Value>(&text).unwrap()["sections"]
            .as_object()
            .unwrap()
            .len();
        eprintln!("{path}: {n} sections, 0 errors");
    }
}
