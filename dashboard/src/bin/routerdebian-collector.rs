//! routerdebian-collector: reads the router state that needs privileges, and sends it to routerdebian-dashboard.
//!
//! It listens on a Unix socket, which systemd can pass (socket activation). It serves one connection at a time and
//! samples only while a connection is open. It reads nothing from the connection.

use clap::Parser;
use routerdebian_dashboard::collector::line;
use routerdebian_dashboard::frr;
use routerdebian_dashboard::netlink::{self, GROUP_LINK};
use routerdebian_dashboard::wireguard::{self, Device, WireGuard};
use serde::Serialize;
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

#[derive(Parser)]
#[command(version, about = "Privileged collector for routerdebian-dashboard")]
struct Args {
    /// Unix socket to listen on. Not necessary if systemd passes the socket.
    #[arg(long)]
    listen: Option<PathBuf>,
    /// Time between two samples, in milliseconds.
    #[arg(long, default_value_t = 1000, value_parser = clap::value_parser!(u64).range(200..=60000))]
    interval_ms: u64,
    /// Directory of the FRR vty sockets.
    #[arg(long, default_value = "/run/frr")]
    frr_dir: PathBuf,
    /// Read FRR at every Nth sample. Neighbor states change seldom, and a BGP summary is larger than the other reads.
    #[arg(long, default_value_t = 5, value_parser = clap::value_parser!(u32).range(1..=3600))]
    frr_every: u32,
    /// Take two samples, print the lines of the second one to stdout, and stop. FRR is in both samples.
    #[arg(long)]
    once: bool,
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
}

impl Collector {
    fn new(frr_dir: PathBuf, frr_every: u32) -> io::Result<Self> {
        Ok(Collector {
            links: netlink::Socket::open(0)?,
            events: netlink::Socket::open(GROUP_LINK)?,
            wg: None,
            wg_names: Vec::new(),
            stale: true,
            prev_time: None,
            prev: HashMap::new(),
            frr_dir,
            frr_every,
            samples: 0,
            frr_time: None,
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
    }

    fn sample(&mut self) -> Vec<String> {
        let now = Instant::now();
        let seconds = self.prev_time.map(|t| now.duration_since(t).as_secs_f64());
        let time_ms = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map(|d| d.as_millis() as u64)
            .unwrap_or(0);
        let section = self.wireguard(seconds);
        self.prev_time = Some(now);
        let mut lines = vec![line("wireguard", time_ms, seconds.map(|s| s * 1000.0), &section)];
        // The first sample of a connection reads FRR too, so that the page has it at once.
        if self.samples.is_multiple_of(self.frr_every) {
            let interval_ms = self.frr_time.map(|t| now.duration_since(t).as_secs_f64() * 1000.0);
            lines.push(line("frr", time_ms, interval_ms, &frr::read(&self.frr_dir)));
            self.frr_time = Some(now);
        }
        self.samples = self.samples.wrapping_add(1);
        lines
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
                        .filter(|l| l.kind.as_deref() == Some("wireguard"))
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
    let interval = Duration::from_millis(args.interval_ms);
    let mut collector = match Collector::new(args.frr_dir.clone(), args.frr_every) {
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
