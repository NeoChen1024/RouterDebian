//! One sample of the router state, and the rates between two samples.

use crate::netlink::{self, Addr, Counters, DefaultRoute, Link};
use crate::snapshot::Section;
use crate::system::{self, CpuTimes, DiskCounters, Memory, Sensors, StatCounters, Temperature};
use serde::Serialize;
use std::collections::HashMap;
use std::io;
use std::time::{Instant, SystemTime, UNIX_EPOCH};

/// Find the temperature files again after this number of samples.
const SENSOR_RESCAN: u32 = 300;

/// One sample of the values that the dashboard reads itself.
pub struct Local {
    /// Host name of the router. The page shows it, because the address in the browser can be a tunnel or a proxy.
    pub host: Option<String>,
    pub time_ms: u64,
    pub sections: Vec<(&'static str, Section)>,
}

struct Parts {
    time_ms: u64,
    /// Time since the previous sample, or null for the first sample after a start or after an idle period.
    interval_ms: Option<f64>,
    wan: Wan,
    disks: Vec<DiskOut>,
    routes: Vec<RouteOut>,
    interfaces: Vec<InterfaceOut>,
    system: SystemOut,
}

impl Parts {
    fn into_local(self, host: Option<String>) -> Local {
        let (t, i) = (self.time_ms, self.interval_ms);
        Local {
            host,
            time_ms: t,
            sections: vec![
                ("wan", Section::new("dashboard", t, i, &self.wan)),
                ("disks", Section::new("dashboard", t, i, &self.disks)),
                ("routes", Section::new("dashboard", t, i, &self.routes)),
                ("interfaces", Section::new("dashboard", t, i, &self.interfaces)),
                ("system", Section::new("dashboard", t, i, &self.system)),
            ],
        }
    }
}

#[derive(Serialize, Default, Debug, PartialEq)]
pub struct Wan {
    pub interfaces: Vec<String>,
    /// Configured WAN interfaces that do not exist now.
    pub missing: Vec<String>,
    /// Configured WAN interfaces that exist but have no rate in this sample (new interface or counter reset).
    pub no_rate: Vec<String>,
    pub rx_bps: f64,
    pub tx_bps: f64,
    pub rx_bytes: u64,
    pub tx_bytes: u64,
}

#[derive(Serialize)]
pub struct RouteOut {
    pub family: u8,
    pub table: u32,
    #[serde(rename = "type")]
    pub route_type: u8,
    pub protocol: u8,
    pub metric: Option<u32>,
    pub nh_id: Option<u32>,
    pub hops: Vec<HopOut>,
}

#[derive(Serialize)]
pub struct HopOut {
    pub dev: Option<String>,
    pub gateway: Option<String>,
}

#[derive(Serialize)]
pub struct AddrOut {
    pub addr: String,
    pub prefix: u8,
    pub peer: Option<String>,
    pub scope: u8,
    pub deprecated: bool,
    pub tentative: bool,
    pub dad_failed: bool,
}

#[derive(Serialize)]
pub struct InterfaceOut {
    pub index: u32,
    pub name: String,
    pub kind: Option<String>,
    /// Name of the lower interface, if it is in the same network namespace.
    pub parent: Option<String>,
    /// Network namespace id of the lower interface, if it is in another namespace.
    pub parent_netnsid: Option<i32>,
    pub mtu: Option<u32>,
    pub up: bool,
    pub lower_up: bool,
    pub oper: &'static str,
    pub rx_bytes: Option<u64>,
    pub tx_bytes: Option<u64>,
    pub rx_packets: Option<u64>,
    pub tx_packets: Option<u64>,
    pub rx_errors: Option<u64>,
    pub tx_errors: Option<u64>,
    pub rx_dropped: Option<u64>,
    pub tx_dropped: Option<u64>,
    pub rx_bps: Option<f64>,
    pub tx_bps: Option<f64>,
    pub rx_pps: Option<f64>,
    pub tx_pps: Option<f64>,
    pub addrs: Vec<AddrOut>,
}

#[derive(Serialize)]
pub struct SystemOut {
    pub cpu_percent: Option<f64>,
    pub cpus_percent: Vec<Option<f64>>,
    pub load: Option<[f64; 3]>,
    pub memory: Memory,
    pub uptime_s: Option<f64>,
    pub conntrack_count: Option<u64>,
    pub conntrack_max: Option<u64>,
    pub temperatures: Vec<Temperature>,
    pub interrupts_per_s: Option<f64>,
    pub softirqs_per_s: Option<f64>,
    pub context_switches_per_s: Option<f64>,
}

#[derive(Serialize)]
pub struct DiskOut {
    pub name: String,
    pub read_bytes_per_s: Option<f64>,
    pub write_bytes_per_s: Option<f64>,
    pub reads_per_s: Option<f64>,
    pub writes_per_s: Option<f64>,
    pub busy_percent: Option<f64>,
}

#[derive(Clone, Debug, PartialEq)]
pub struct Rate {
    pub rx_bps: f64,
    pub tx_bps: f64,
    pub rx_pps: f64,
    pub tx_pps: f64,
}

/// Rate between two counter readings of one interface. A counter that went down means that the interface was
/// created again or that its counters were reset: there is no rate for this sample.
pub fn rate(prev: &Counters, now: &Counters, seconds: f64) -> Option<Rate> {
    if seconds <= 0.0 {
        return None;
    }
    let d = |a: u64, b: u64| b.checked_sub(a).map(|x| x as f64 / seconds);
    Some(Rate {
        rx_bps: d(prev.rx_bytes, now.rx_bytes)? * 8.0,
        tx_bps: d(prev.tx_bytes, now.tx_bytes)? * 8.0,
        rx_pps: d(prev.rx_packets, now.rx_packets)?,
        tx_pps: d(prev.tx_packets, now.tx_packets)?,
    })
}

/// Sum of the configured WAN interfaces. `links` gives each interface with its counters and its rate.
pub fn wan(config: &[String], links: &[(&Link, Option<&Rate>)]) -> Wan {
    let mut w = Wan {
        interfaces: config.to_vec(),
        ..Wan::default()
    };
    for name in config {
        let Some((link, rate)) = links.iter().find(|(l, _)| &l.name == name) else {
            w.missing.push(name.clone());
            continue;
        };
        if let Some(c) = &link.counters {
            w.rx_bytes += c.rx_bytes;
            w.tx_bytes += c.tx_bytes;
        }
        match rate {
            Some(r) => {
                w.rx_bps += r.rx_bps;
                w.tx_bps += r.tx_bps;
            }
            None => w.no_rate.push(name.clone()),
        }
    }
    w
}

pub struct Sampler {
    wan: Vec<String>,
    /// Read at start and after an idle period, not at each sample: the host name almost never changes.
    host: Option<String>,
    dump: netlink::Socket,
    events: netlink::Socket,
    sensors: Sensors,
    samples: u32,
    prev_time: Option<Instant>,
    /// Counters of the previous sample, by interface index.
    prev_links: HashMap<u32, Counters>,
    prev_cpu: Vec<CpuTimes>,
    prev_stat: Option<StatCounters>,
    prev_disks: HashMap<String, DiskCounters>,
    /// Block devices to read. The list changes only when a device is added, so the sampler reads it again only after an
    /// idle period and with the sensors.
    disks: Vec<String>,
    addrs: Vec<Addr>,
    routes: Vec<DefaultRoute>,
    /// True if the addresses and the routes must be read again.
    stale: bool,
}

impl Sampler {
    pub fn new(wan: Vec<String>) -> io::Result<Self> {
        Ok(Sampler {
            wan,
            host: hostname(),
            dump: netlink::Socket::open(0)?,
            events: netlink::Socket::open(netlink::GROUPS_ADDR_ROUTE)?,
            sensors: Sensors::find(),
            samples: 0,
            prev_time: None,
            prev_links: HashMap::new(),
            prev_cpu: Vec::new(),
            prev_stat: None,
            prev_disks: HashMap::new(),
            disks: system::block_devices(),
            addrs: Vec::new(),
            routes: Vec::new(),
            stale: true,
        })
    }

    /// Forget the previous sample. Call it after an idle period: the notifications of that period were not read, and
    /// a rate over the idle period has no use.
    pub fn reset(&mut self) {
        self.prev_time = None;
        self.prev_links.clear();
        self.prev_cpu.clear();
        self.prev_stat = None;
        self.prev_disks.clear();
        self.disks = system::block_devices();
        self.events.drain();
        self.stale = true;
        self.host = hostname();
    }

    pub fn sample(&mut self) -> io::Result<Local> {
        let now = Instant::now();
        let seconds = self.prev_time.map(|t| now.duration_since(t).as_secs_f64());
        // Read the notifications before the dump: a change after this point is in the next sample.
        if self.events.drain() {
            self.stale = true;
        }
        let links = self.dump.links()?;
        if self.stale {
            self.addrs = self.dump.addrs()?;
            self.routes = self.dump.default_routes()?;
            self.stale = false;
        }

        let rates: Vec<Option<Rate>> = links
            .iter()
            .map(|l| {
                let (prev, now, s) = (self.prev_links.get(&l.index)?, l.counters.as_ref()?, seconds?);
                rate(prev, now, s)
            })
            .collect();
        let pairs: Vec<(&Link, Option<&Rate>)> = links.iter().zip(rates.iter().map(Option::as_ref)).collect();
        let wan = wan(&self.wan, &pairs);

        let names: HashMap<u32, &str> = links.iter().map(|l| (l.index, l.name.as_str())).collect();
        let name_of = |i: u32| names.get(&i).map(|s| s.to_string());
        let interfaces = pairs
            .iter()
            .map(|(l, r)| {
                let c = l.counters.as_ref();
                InterfaceOut {
                    index: l.index,
                    name: l.name.clone(),
                    kind: l.kind.clone(),
                    parent: if l.parent_netnsid.is_some() {
                        None
                    } else {
                        l.parent.and_then(name_of)
                    },
                    parent_netnsid: l.parent_netnsid,
                    mtu: l.mtu,
                    up: l.up,
                    lower_up: l.lower_up,
                    oper: l.oper,
                    rx_bytes: c.map(|c| c.rx_bytes),
                    tx_bytes: c.map(|c| c.tx_bytes),
                    rx_packets: c.map(|c| c.rx_packets),
                    tx_packets: c.map(|c| c.tx_packets),
                    rx_errors: c.map(|c| c.rx_errors),
                    tx_errors: c.map(|c| c.tx_errors),
                    rx_dropped: c.map(|c| c.rx_dropped),
                    tx_dropped: c.map(|c| c.tx_dropped),
                    rx_bps: r.map(|r| r.rx_bps),
                    tx_bps: r.map(|r| r.tx_bps),
                    rx_pps: r.map(|r| r.rx_pps),
                    tx_pps: r.map(|r| r.tx_pps),
                    addrs: self
                        .addrs
                        .iter()
                        .filter(|a| a.index == l.index)
                        .map(|a| AddrOut {
                            addr: a.addr.to_string(),
                            prefix: a.prefix,
                            peer: a.peer.map(|p| p.to_string()),
                            scope: a.scope,
                            deprecated: a.deprecated,
                            tentative: a.tentative,
                            dad_failed: a.dad_failed,
                        })
                        .collect(),
                }
            })
            .collect();
        let routes = self
            .routes
            .iter()
            .map(|r| RouteOut {
                family: r.family,
                table: r.table,
                route_type: r.route_type,
                protocol: r.protocol,
                metric: r.metric,
                nh_id: r.nh_id,
                hops: r
                    .hops
                    .iter()
                    .map(|h| HopOut {
                        dev: h.oif.and_then(name_of),
                        gateway: h.gateway.map(|g| g.to_string()),
                    })
                    .collect(),
            })
            .collect();

        let stat = system::read_trim("/proc/stat").unwrap_or_default();
        let cpu = system::cpu_times(&stat);
        let counters = system::stat_counters(&stat);
        let rate = |p: Option<u64>, n: Option<u64>| system::per_second(p?, n?, seconds?);
        let prev = self.prev_stat.take().unwrap_or_default();
        let interrupts_per_s = rate(prev.interrupts, counters.interrupts);
        let softirqs_per_s = rate(prev.softirqs, counters.softirqs);
        let context_switches_per_s = rate(prev.context_switches, counters.context_switches);
        self.prev_stat = Some(counters);

        let disk_counters = system::read_trim("/proc/diskstats")
            .map(|t| system::diskstats(&t, &self.disks))
            .unwrap_or_default();
        let disks = disk_counters
            .iter()
            .map(|(name, c)| {
                let p = self.prev_disks.get(name);
                let r = |f: fn(&DiskCounters) -> u64| system::per_second(f(p?), f(c), seconds?);
                DiskOut {
                    name: name.clone(),
                    read_bytes_per_s: r(|d| d.sectors_read).map(|x| x * 512.0),
                    write_bytes_per_s: r(|d| d.sectors_written).map(|x| x * 512.0),
                    reads_per_s: r(|d| d.reads),
                    writes_per_s: r(|d| d.writes),
                    // io_ms per second of time, in percent. Timer edges can put it a little above 100.
                    busy_percent: r(|d| d.io_ms).map(|ms| (ms / 10.0).min(100.0)),
                }
            })
            .collect();
        self.prev_disks = disk_counters.into_iter().collect();
        let busy: Vec<Option<f64>> = cpu
            .iter()
            .enumerate()
            .map(|(i, t)| self.prev_cpu.get(i).and_then(|p| system::busy_percent(p, t)))
            .collect();
        self.samples = self.samples.wrapping_add(1);
        if self.samples.is_multiple_of(SENSOR_RESCAN) {
            self.sensors = Sensors::find();
            self.disks = system::block_devices();
        }
        let system = SystemOut {
            cpu_percent: busy.first().copied().flatten(),
            cpus_percent: busy.get(1..).map(|s| s.to_vec()).unwrap_or_default(),
            load: system::read_trim("/proc/loadavg").and_then(|s| system::load(&s)),
            memory: system::read_trim("/proc/meminfo")
                .map(|s| system::memory(&s))
                .unwrap_or_default(),
            uptime_s: system::read_trim("/proc/uptime")
                .and_then(|s| s.split_ascii_whitespace().next().and_then(|x| x.parse().ok())),
            conntrack_count: system::read_u64("/proc/sys/net/netfilter/nf_conntrack_count"),
            conntrack_max: system::read_u64("/proc/sys/net/netfilter/nf_conntrack_max"),
            temperatures: self.sensors.read(),
            interrupts_per_s,
            softirqs_per_s,
            context_switches_per_s,
        };

        self.prev_time = Some(now);
        self.prev_links = links.iter().filter_map(|l| Some((l.index, l.counters.clone()?))).collect();
        self.prev_cpu = cpu;

        Ok(Parts {
            time_ms: SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .map(|d| d.as_millis() as u64)
                .unwrap_or(0),
            interval_ms: seconds.map(|s| s * 1000.0),
            disks,
            wan,
            routes,
            interfaces,
            system,
        }
        .into_local(self.host.clone()))
    }
}

fn hostname() -> Option<String> {
    system::read_trim("/proc/sys/kernel/hostname")
}

#[cfg(test)]
mod tests {
    use super::*;

    fn link(name: &str, rx: u64, tx: u64) -> Link {
        Link {
            index: 1,
            name: name.into(),
            kind: None,
            parent: None,
            parent_netnsid: None,
            mtu: None,
            up: true,
            lower_up: true,
            oper: "up",
            counters: Some(Counters {
                rx_bytes: rx,
                tx_bytes: tx,
                ..Counters::default()
            }),
        }
    }

    #[test]
    fn rate_is_bits_per_second_over_the_real_interval() {
        let a = Counters {
            rx_bytes: 1000,
            tx_bytes: 0,
            rx_packets: 10,
            ..Counters::default()
        };
        let b = Counters {
            rx_bytes: 3500,
            tx_bytes: 500,
            rx_packets: 15,
            ..Counters::default()
        };
        // 2500 bytes in 0.5 s = 5000 B/s = 40000 bit/s.
        let r = rate(&a, &b, 0.5).unwrap();
        assert_eq!(r.rx_bps, 40000.0);
        assert_eq!(r.tx_bps, 8000.0);
        assert_eq!(r.rx_pps, 10.0);
    }

    #[test]
    fn counter_reset_gives_no_rate() {
        let a = Counters {
            rx_bytes: 1000,
            ..Counters::default()
        };
        let b = Counters {
            rx_bytes: 10,
            ..Counters::default()
        };
        assert_eq!(rate(&a, &b, 1.0), None);
    }

    #[test]
    fn wan_reports_missing_interfaces_and_interfaces_without_a_rate() {
        let (a, b) = (link("ppp0", 100, 50), link("ppp1", 7, 3));
        let r = Rate {
            rx_bps: 800.0,
            tx_bps: 80.0,
            rx_pps: 1.0,
            tx_pps: 1.0,
        };
        let w = wan(&["ppp0".into(), "ppp1".into(), "ppp2".into()], &[(&a, Some(&r)), (&b, None)]);
        assert_eq!(w.missing, vec!["ppp2".to_string()]);
        assert_eq!(w.no_rate, vec!["ppp1".to_string()]);
        assert_eq!((w.rx_bps, w.tx_bps), (800.0, 80.0));
        assert_eq!((w.rx_bytes, w.tx_bytes), (107, 53));
    }
}
