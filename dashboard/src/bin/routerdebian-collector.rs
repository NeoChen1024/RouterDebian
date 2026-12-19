//! routerdebian-collector: reads the router state that needs privileges, and sends it to routerdebian-dashboard.
//!
//! It listens on a Unix socket, which systemd can pass (socket activation). It serves one connection at a time and
//! samples only while a connection is open. It reads nothing from the connection.

use clap::Parser;
use routerdebian_dashboard::collector::line;
use routerdebian_dashboard::netlink::{self, GROUP_LINK};
use routerdebian_dashboard::nft::{self, Rule};
use routerdebian_dashboard::wireguard::{self, Device, WireGuard};
use routerdebian_dashboard::{frr, glob, system};
use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use std::io::{self, Write};
use std::net::Shutdown;
use std::os::fd::FromRawFd;
use std::os::unix::fs::{FileTypeExt, PermissionsExt};
use std::os::unix::net::{UnixListener, UnixStream};
use std::path::PathBuf;
use std::process::ExitCode;
use std::thread;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

const WRITE_TIMEOUT: Duration = Duration::from_secs(5);
/// First descriptor that systemd passes (sd_listen_fds(3)).
const SD_LISTEN_FDS_START: i32 = 3;

const DEFAULT_CONFIG: &str = "/etc/routerdebian/collector.toml";

#[derive(Parser, Default)]
#[command(version, about = "Privileged collector for routerdebian-dashboard")]
struct Args {
    /// Configuration file in TOML. Without this option, the program reads /etc/routerdebian/collector.toml if it
    /// exists. An option replaces the key of the file with the same name.
    #[arg(long)]
    config: Option<PathBuf>,
    /// Unix socket to listen on. Not necessary if systemd passes the socket.
    #[arg(long)]
    listen: Option<PathBuf>,
    /// Time between two samples, in milliseconds (200 to 60000, default 1000).
    #[arg(long)]
    interval_ms: Option<u64>,
    /// Directory of the FRR vty sockets (default /run/frr).
    #[arg(long)]
    frr_dir: Option<PathBuf>,
    /// Read FRR at every Nth sample (1 to 3600, default 5). Neighbor states change seldom.
    #[arg(long)]
    frr_every: Option<u32>,
    /// Leave out the counter rules that match "FAMILY TABLE" or "FAMILY TABLE CHAIN"; "*" matches any value. Give
    /// the option again for more patterns.
    #[arg(long)]
    nft_exclude: Vec<String>,
    /// Section that the collector does not read: wireguard, frr or nft. Give the option again, or separate names with
    /// commas.
    #[arg(long, value_delimiter = ',')]
    disable: Vec<String>,
    /// WireGuard device name pattern ("*" and "?") that the collector does not read.
    #[arg(long, value_delimiter = ',')]
    exclude_wireguard: Vec<String>,
    /// Take two samples, print the lines of the second one to stdout, and stop. FRR is in both samples.
    #[arg(long)]
    once: bool,
}

#[derive(Deserialize, Default)]
#[serde(deny_unknown_fields, rename_all = "kebab-case")]
struct File {
    interval_ms: Option<u64>,
    frr_dir: Option<PathBuf>,
    frr_every: Option<u32>,
    nft_exclude: Option<Vec<String>>,
    disable: Option<Vec<String>>,
    exclude_wireguard: Option<Vec<String>>,
}

struct Settings {
    interval: Duration,
    frr_dir: PathBuf,
    frr_every: u32,
    nft_exclude: Vec<String>,
    disable: Vec<String>,
    exclude_wireguard: Vec<String>,
}

/// The sections of the collector. The names are part of the contract.
const SECTIONS: [&str; 3] = ["wireguard", "frr", "nft"];

fn settings(args: &Args) -> Result<Settings, String> {
    let (path, required) = match &args.config {
        Some(p) => (p.as_path(), true),
        None => (std::path::Path::new(DEFAULT_CONFIG), false),
    };
    let file: File = match std::fs::read_to_string(path) {
        Ok(t) => toml::from_str(&t).map_err(|e| format!("{}: {e}", path.display()))?,
        Err(e) if !required && e.kind() == io::ErrorKind::NotFound => File::default(),
        Err(e) => return Err(format!("{}: {e}", path.display())),
    };
    let interval_ms = args.interval_ms.or(file.interval_ms).unwrap_or(1000);
    if !(200..=60000).contains(&interval_ms) {
        return Err(format!("interval-ms {interval_ms} is not in 200..=60000"));
    }
    let frr_every = args.frr_every.or(file.frr_every).unwrap_or(5);
    if !(1..=3600).contains(&frr_every) {
        return Err(format!("frr-every {frr_every} is not in 1..=3600"));
    }
    // A list on the command line replaces the list of the file.
    let list = |cli: &Vec<String>, file: Option<Vec<String>>| {
        if cli.is_empty() {
            file.unwrap_or_default()
        } else {
            cli.clone()
        }
    };
    let nft_exclude = list(&args.nft_exclude, file.nft_exclude);
    let disable = list(&args.disable, file.disable);
    if let Some(bad) = disable.iter().find(|d| !SECTIONS.contains(&d.as_str())) {
        return Err(format!(
            "disable: {bad:?} is not a section of the collector ({})",
            SECTIONS.join(", ")
        ));
    }
    if let Some(bad) = nft_exclude.iter().find(|p| !(2..=3).contains(&p.split_whitespace().count())) {
        return Err(format!(
            "nft-exclude {bad:?} is not \"FAMILY TABLE\" or \"FAMILY TABLE CHAIN\""
        ));
    }
    Ok(Settings {
        interval: Duration::from_millis(interval_ms),
        frr_dir: args
            .frr_dir
            .clone()
            .or(file.frr_dir)
            .unwrap_or_else(|| PathBuf::from("/run/frr")),
        frr_every,
        nft_exclude,
        disable,
        exclude_wireguard: list(&args.exclude_wireguard, file.exclude_wireguard),
    })
}

/// Family, table, chain, name (the comment, or "#" and the handle) and the position among the rules with that name.
type RuleKey = (String, String, String, String, usize);

#[derive(Serialize)]
struct RuleOut {
    #[serde(flatten)]
    rule: Rule,
    pps: Option<f64>,
    bps: Option<f64>,
}

#[derive(Serialize)]
struct NftSection {
    rules: Vec<RuleOut>,
    /// Number of counter rules that the nft-exclude patterns left out.
    excluded: usize,
    error: Option<String>,
}

#[derive(Serialize)]
struct WireGuardSection {
    devices: Vec<Device>,
    /// Why the section is empty or partial, for example a missing capability.
    error: Option<String>,
}

struct Collector {
    links: netlink::Socket,
    events: netlink::Socket,
    wg: Option<WireGuard>,
    wg_names: Vec<String>,
    /// True if the list of WireGuard devices must be read again.
    stale: bool,
    prev_time: Option<Instant>,
    prev: HashMap<(String, String), (u64, u64)>,
    frr_dir: PathBuf,
    frr_every: u32,
    /// Samples since the start of the connection.
    samples: u32,
    frr_time: Option<Instant>,
    nft: Option<netlink::Socket>,
    nft_exclude: Vec<String>,
    disable: Vec<String>,
    exclude_wireguard: Vec<String>,
    /// Counter values of the previous sample, by family, table, chain, name and position among rules of that name.
    nft_prev: HashMap<RuleKey, (u64, u64)>,
}

impl Collector {
    fn new(s: &Settings) -> io::Result<Self> {
        Ok(Collector {
            links: netlink::Socket::open(0)?,
            events: netlink::Socket::open(GROUP_LINK)?,
            wg: None,
            wg_names: Vec::new(),
            stale: true,
            prev_time: None,
            prev: HashMap::new(),
            frr_dir: s.frr_dir.clone(),
            frr_every: s.frr_every,
            samples: 0,
            frr_time: None,
            nft: None,
            nft_exclude: s.nft_exclude.clone(),
            disable: s.disable.clone(),
            exclude_wireguard: s.exclude_wireguard.clone(),
            nft_prev: HashMap::new(),
        })
    }

    /// Forget the previous sample, at the start of a connection.
    fn reset(&mut self) {
        self.prev_time = None;
        self.prev.clear();
        self.events.drain();
        self.stale = true;
        self.samples = 0;
        self.frr_time = None;
        self.nft_prev.clear();
    }

    fn sample(&mut self) -> Vec<String> {
        let now = Instant::now();
        let seconds = self.prev_time.map(|t| now.duration_since(t).as_secs_f64());
        let time_ms = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map(|d| d.as_millis() as u64)
            .unwrap_or(0);
        let interval_ms = seconds.map(|s| s * 1000.0);
        let mut lines = Vec::new();
        if self.on("wireguard") {
            let section = self.wireguard(seconds);
            lines.push(line("wireguard", time_ms, interval_ms, &section));
        }
        if self.on("nft") {
            let section = self.nft(seconds);
            lines.push(line("nft", time_ms, interval_ms, &section));
        }
        self.prev_time = Some(now);
        // The first sample of a connection reads FRR too, so that the page has it at once.
        if self.on("frr") && self.samples.is_multiple_of(self.frr_every) {
            let interval_ms = self.frr_time.map(|t| now.duration_since(t).as_secs_f64() * 1000.0);
            lines.push(line("frr", time_ms, interval_ms, &frr::read(&self.frr_dir)));
            self.frr_time = Some(now);
        }
        self.samples = self.samples.wrapping_add(1);
        lines
    }

    fn on(&self, section: &str) -> bool {
        !self.disable.iter().any(|d| d == section)
    }

    fn nft(&mut self, seconds: Option<f64>) -> NftSection {
        if self.nft.is_none() {
            match netlink::Socket::open_protocol(libc::NETLINK_NETFILTER, 0) {
                Ok(s) => self.nft = Some(s),
                Err(e) => {
                    return NftSection {
                        rules: Vec::new(),
                        excluded: 0,
                        error: Some(format!("netfilter netlink: {e}")),
                    };
                }
            }
        }
        let rules = match nft::counter_rules(self.nft.as_mut().expect("opened above")) {
            Ok(r) => r,
            Err(e) => {
                return NftSection {
                    rules: Vec::new(),
                    excluded: 0,
                    error: Some(format!("rule dump failed: {e}")),
                };
            }
        };
        let total = rules.len();
        let rules: Vec<Rule> = rules.into_iter().filter(|r| !nft::excluded(r, &self.nft_exclude)).collect();
        let excluded = total - rules.len();
        // The handle changes when a table is loaded again; the comment does not. Two rules with one name in a chain
        // are told apart by their order.
        let mut seen: HashMap<(String, String, String, String), usize> = HashMap::new();
        let mut prev = HashMap::new();
        let out = rules
            .into_iter()
            .map(|r| {
                let name = r.comment.clone().unwrap_or_else(|| format!("#{}", r.handle));
                let base = (r.family.to_string(), r.table.clone(), r.chain.clone(), name);
                let n = seen.entry(base.clone()).or_insert(0);
                let key = (base.0, base.1, base.2, base.3, *n);
                *n += 1;
                let rate = |p: Option<u64>, now: u64| system::per_second(p?, now, seconds?);
                let old = self.nft_prev.get(&key);
                let pps = rate(old.map(|o| o.0), r.packets);
                let bps = rate(old.map(|o| o.1), r.bytes).map(|b| b * 8.0);
                prev.insert(key, (r.packets, r.bytes));
                RuleOut { rule: r, pps, bps }
            })
            .collect();
        self.nft_prev = prev;
        NftSection {
            rules: out,
            excluded,
            error: None,
        }
    }

    fn wireguard(&mut self, seconds: Option<f64>) -> WireGuardSection {
        if self.events.drain() {
            self.stale = true;
        }
        if self.stale {
            match self.links.links() {
                Ok(l) => {
                    self.wg_names = l
                        .into_iter()
                        .filter(|l| l.kind.as_deref() == Some("wireguard") && !glob::any(&self.exclude_wireguard, &l.name))
                        .map(|l| l.name)
                        .collect();
                    self.stale = false;
                }
                Err(e) => {
                    return WireGuardSection {
                        devices: Vec::new(),
                        error: Some(format!("link dump failed: {e}")),
                    };
                }
            }
        }
        if self.wg_names.is_empty() {
            return WireGuardSection {
                devices: Vec::new(),
                error: None,
            };
        }
        if self.wg.is_none() {
            match WireGuard::open() {
                Ok(w) => self.wg = Some(w),
                Err(e) => {
                    return WireGuardSection {
                        devices: Vec::new(),
                        error: Some(format!("wireguard netlink: {e}")),
                    };
                }
            }
        }
        let wg = self.wg.as_mut().expect("opened above");
        let mut devices = Vec::new();
        let mut errors = Vec::new();
        for name in &self.wg_names {
            match wg.device(name) {
                Ok(d) => devices.push(d),
                Err(e) => {
                    // A device that was removed: read the list again at the next sample.
                    self.stale = true;
                    errors.push(format!("{name}: {e}"));
                }
            }
        }
        wireguard::add_rates(&mut devices, &self.prev, seconds);
        self.prev = wireguard::counters(&devices);
        let error = if errors.is_empty() { None } else { Some(errors.join("; ")) };
        WireGuardSection { devices, error }
    }
}

fn listener(args: &Args) -> io::Result<UnixListener> {
    let pid_matches = std::env::var("LISTEN_PID").ok().and_then(|p| p.parse::<u32>().ok()) == Some(std::process::id());
    let fds = std::env::var("LISTEN_FDS")
        .ok()
        .and_then(|n| n.parse::<i32>().ok())
        .unwrap_or(0);
    if pid_matches && fds >= 1 {
        // SAFETY: systemd passes the listening socket as descriptor 3 and nothing else owns it.
        return Ok(unsafe { UnixListener::from_raw_fd(SD_LISTEN_FDS_START) });
    }
    let Some(path) = &args.listen else {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "no socket from systemd and no --listen",
        ));
    };
    // Remove an old socket file, but nothing else.
    if let Ok(m) = std::fs::symlink_metadata(path)
        && m.file_type().is_socket()
    {
        std::fs::remove_file(path)?;
    }
    let l = UnixListener::bind(path)?;
    std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o660))?;
    Ok(l)
}

fn serve(mut stream: UnixStream, collector: &mut Collector, interval: Duration) -> io::Result<()> {
    stream.set_write_timeout(Some(WRITE_TIMEOUT))?;
    // The collector never reads from the dashboard.
    stream.shutdown(Shutdown::Read)?;
    collector.reset();
    let mut next = Instant::now();
    loop {
        for l in collector.sample() {
            stream.write_all(l.as_bytes())?;
        }
        next += interval;
        let now = Instant::now();
        if next <= now {
            next = now + interval;
        }
        thread::sleep(next - now);
    }
}

fn main() -> ExitCode {
    let args = Args::parse();
    let settings = match settings(&args) {
        Ok(s) => s,
        Err(e) => {
            eprintln!("configuration error: {e}");
            return ExitCode::from(2);
        }
    };
    let interval = settings.interval;
    let mut collector = match Collector::new(&settings) {
        Ok(c) => c,
        Err(e) => {
            eprintln!("cannot open a netlink socket: {e}");
            return ExitCode::FAILURE;
        }
    };
    if args.once {
        collector.frr_every = 1;
        collector.sample();
        thread::sleep(interval);
        for l in collector.sample() {
            print!("{l}");
        }
        return ExitCode::SUCCESS;
    }
    let listener = match listener(&args) {
        Ok(l) => l,
        Err(e) => {
            eprintln!("cannot listen: {e}");
            return ExitCode::FAILURE;
        }
    };
    for stream in listener.incoming() {
        match stream {
            Ok(s) => {
                // The dashboard closes the connection when it has no clients: a broken pipe is the normal end.
                if let Err(e) = serve(s, &mut collector, interval)
                    && e.kind() != io::ErrorKind::BrokenPipe
                {
                    eprintln!("connection ended: {e}");
                }
            }
            Err(e) => {
                eprintln!("accept failed: {e}");
                thread::sleep(Duration::from_millis(100));
            }
        }
    }
    ExitCode::SUCCESS
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn options_replace_the_file_and_patterns_are_checked() {
        let dir = std::env::temp_dir().join(format!("rd-collector-test-{}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        let path = dir.join("collector.toml");
        std::fs::write(&path, "frr-every = 10\nnft-exclude = [\"inet miniupnpd\"]\n").unwrap();
        let args = Args {
            config: Some(path.clone()),
            ..Args::default()
        };
        let s = settings(&args).unwrap();
        assert_eq!((s.frr_every, s.nft_exclude.clone()), (10, vec!["inet miniupnpd".to_string()]));
        let args = Args {
            config: Some(path.clone()),
            nft_exclude: vec!["ip filter input".into()],
            frr_every: Some(2),
            ..Args::default()
        };
        let s = settings(&args).unwrap();
        assert_eq!((s.frr_every, s.nft_exclude), (2, vec!["ip filter input".to_string()]));
        let args = Args {
            config: Some(path.clone()),
            nft_exclude: vec!["inet".into()],
            ..Args::default()
        };
        assert!(settings(&args).is_err());
        std::fs::write(&path, "unknown = 1\n").unwrap();
        assert!(
            settings(&Args {
                config: Some(path),
                ..Args::default()
            })
            .is_err()
        );
        std::fs::remove_dir_all(&dir).unwrap();
    }
}
