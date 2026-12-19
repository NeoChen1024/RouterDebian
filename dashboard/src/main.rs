//! routerdebian-dashboard: a read-only web page with the live state of a Debian router.

mod config;
mod http;
mod hub;
mod netlink;
mod sample;
mod snapshot;
mod system;

use clap::Parser;
use config::Args;
use hub::Hub;
use sample::Sampler;
use std::process::ExitCode;
use std::sync::Arc;
use std::thread;
use std::time::{Duration, Instant};
use tokio::net::TcpListener;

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
                println!("{}", render(&s));
                ExitCode::SUCCESS
            }
            Err(e) => {
                eprintln!("sample failed: {e}");
                ExitCode::FAILURE
            }
        };
    }

    let runtime = match tokio::runtime::Builder::new_current_thread()
        .enable_io()
        .enable_time()
        .build()
    {
        Ok(r) => r,
        Err(e) => {
            eprintln!("cannot start the runtime: {e}");
            return ExitCode::FAILURE;
        }
    };
    runtime.block_on(run(settings, sampler, interval))
}

async fn run(settings: config::Settings, mut sampler: Sampler, interval: Duration) -> ExitCode {
    let hub = Arc::new(Hub::new());
    for addr in &settings.listen {
        let listener = match TcpListener::bind(addr).await {
            Ok(l) => l,
            Err(e) => {
                eprintln!("cannot listen on {addr}: {e}");
                return ExitCode::FAILURE;
            }
        };
        eprintln!("listening on http://{addr}/");
        tokio::spawn(http::serve(listener, hub.clone(), settings.max_connections));
    }
    if settings.wan.is_empty() {
        eprintln!("no WAN interface (wan, --wan): the WAN total stays zero");
    }

    let mut next = Instant::now();
    loop {
        if hub.wait_for_clients().await {
            next = Instant::now();
            sampler.reset();
        }
        // The netlink dumps and the file reads block. They run on the blocking pool, so that a large dump does not
        // stop the HTTP connections.
        let task = tokio::task::spawn_blocking(move || {
            let result = sampler.sample().map(|s| render(&s));
            (sampler, result)
        });
        let result;
        (sampler, result) = match task.await {
            Ok(r) => r,
            Err(e) => {
                eprintln!("sample task failed: {e}");
                return ExitCode::FAILURE;
            }
        };
        match result {
            Ok(json) => hub.publish(json),
            Err(e) => eprintln!("sample failed: {e}"),
        }
        // Keep a fixed schedule. If a sample was late by more than one interval, start the schedule again.
        next += interval;
        let now = Instant::now();
        if next <= now {
            next = now + interval;
        }
        tokio::time::sleep_until(next.into()).await;
    }
}

fn render(local: &sample::Local) -> String {
    let sections: Vec<(&str, &snapshot::Section)> = local.sections.iter().map(|(n, s)| (*n, s)).collect();
    snapshot::render(local.host.as_deref(), local.time_ms, &sections)
}
