//! routerdebian-dashboard: a read-only web page with the live state of a Debian router.

mod http;
mod hub;
mod netlink;
mod sample;
mod system;

use clap::Parser;
use hub::Hub;
use sample::Sampler;
use std::net::{SocketAddr, TcpListener};
use std::process::ExitCode;
use std::sync::Arc;
use std::thread;
use std::time::{Duration, Instant};

#[derive(Parser)]
#[command(version, about = "Read-only web dashboard for a Debian router")]
struct Args {
    /// Address and port to listen on. Give the option again for more addresses.
    #[arg(long, default_value = "127.0.0.1:8180")]
    listen: Vec<SocketAddr>,
    /// WAN interface whose counters go into the WAN total. Give the option again, or separate names with commas.
    #[arg(long, value_delimiter = ',')]
    wan: Vec<String>,
    /// Time between two samples, in milliseconds.
    #[arg(long, default_value_t = 1000, value_parser = clap::value_parser!(u64).range(200..=60000))]
    interval_ms: u64,
    /// Maximum number of open HTTP connections for each address.
    #[arg(long, default_value_t = 32)]
    max_connections: usize,
    /// Take two samples, print the second one as JSON to stdout, and stop.
    #[arg(long)]
    once: bool,
}

fn main() -> ExitCode {
    let args = Args::parse();
    let interval = Duration::from_millis(args.interval_ms);
    let mut sampler = match Sampler::new(args.wan.clone()) {
        Ok(s) => s,
        Err(e) => {
            eprintln!("cannot open a netlink socket: {e}");
            return ExitCode::FAILURE;
        }
    };

    if args.once {
        let result = sampler.sample().and_then(|_| {
            thread::sleep(interval);
            sampler.sample()
        });
        return match result {
            Ok(s) => {
                println!("{}", serde_json::to_string(&s).expect("a snapshot always serializes"));
                ExitCode::SUCCESS
            }
            Err(e) => {
                eprintln!("sample failed: {e}");
                ExitCode::FAILURE
            }
        };
    }

    let hub = Arc::new(Hub::default());
    for addr in &args.listen {
        let listener = match TcpListener::bind(addr) {
            Ok(l) => l,
            Err(e) => {
                eprintln!("cannot listen on {addr}: {e}");
                return ExitCode::FAILURE;
            }
        };
        eprintln!("listening on http://{addr}/");
        let (hub, max) = (hub.clone(), args.max_connections);
        thread::Builder::new()
            .name("accept".into())
            .spawn(move || http::serve(listener, hub, max))
            .expect("cannot start a thread");
    }
    if args.wan.is_empty() {
        eprintln!("no --wan interface: the WAN total stays zero");
    }

    let mut next = Instant::now();
    loop {
        if hub.wait_for_clients() {
            sampler.reset();
            next = Instant::now();
        }
        match sampler.sample() {
            Ok(s) => hub.publish(serde_json::to_string(&s).expect("a snapshot always serializes")),
            Err(e) => eprintln!("sample failed: {e}"),
        }
        // Keep a fixed schedule. If a sample was late by more than one interval, start the schedule again.
        next += interval;
        let now = Instant::now();
        if next <= now {
            next = now + interval;
        }
        thread::sleep(next - now);
    }
}
