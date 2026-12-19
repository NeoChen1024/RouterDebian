//! routerdebian-dashboard: a read-only web page with the live state of a Debian router.

mod config;
mod http;
mod hub;
mod netlink;
mod sample;
mod system;

use clap::Parser;
use config::Args;
use hub::Hub;
use sample::Sampler;
use std::net::TcpListener;
use std::process::ExitCode;
use std::sync::Arc;
use std::thread;
use std::time::{Duration, Instant};

fn main() -> ExitCode {
    let args = Args::parse();
    let settings = match config::read_file(&args).and_then(|f| config::merge(&args, f)) {
        Ok(s) => s,
        Err(e) => {
            eprintln!("configuration error: {e}");
            return ExitCode::from(2);
        }
    };
    let interval = Duration::from_millis(settings.interval_ms);
    let mut sampler = match Sampler::new(settings.wan.clone()) {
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
    for addr in &settings.listen {
        let listener = match TcpListener::bind(addr) {
            Ok(l) => l,
            Err(e) => {
                eprintln!("cannot listen on {addr}: {e}");
                return ExitCode::FAILURE;
            }
        };
        eprintln!("listening on http://{addr}/");
        let (hub, max) = (hub.clone(), settings.max_connections);
        thread::Builder::new()
            .name("accept".into())
            .spawn(move || http::serve(listener, hub, max))
            .expect("cannot start a thread");
    }
    if settings.wan.is_empty() {
        eprintln!("no WAN interface (wan, --wan): the WAN total stays zero");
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
