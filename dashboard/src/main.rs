//! routerdebian-dashboard: a read-only web page with the live state of a Debian router.

use clap::Parser;
use routerdebian_dashboard::collector::{self, Collected};
use routerdebian_dashboard::config::{self, Args};
use routerdebian_dashboard::hub::Hub;
use routerdebian_dashboard::sample::{self, Sampler};
use routerdebian_dashboard::web::Web;
use routerdebian_dashboard::{http, snapshot};
use std::process::ExitCode;
use std::sync::Arc;
use std::sync::Mutex;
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
    let mut sampler = match Sampler::new(settings.wan.clone(), settings.selection.clone()) {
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
    let web = match Web::new(settings.web_dir.as_deref()) {
        Ok(w) => Arc::new(w),
        Err(e) => {
            eprintln!("configuration error: {e}");
            return ExitCode::from(2);
        }
    };
    let hub = Arc::new(Hub::new());
    let collected = settings.collector.as_ref().map(|path| {
        let shared = Arc::new(Mutex::new(Collected::default()));
        tokio::spawn(collector::run(path.clone(), hub.clone(), shared.clone()));
        shared
    });
    for addr in &settings.listen {
        let listener = match TcpListener::bind(addr).await {
            Ok(l) => l,
            Err(e) => {
                eprintln!("cannot listen on {addr}: {e}");
                return ExitCode::FAILURE;
            }
        };
        eprintln!("listening on http://{addr}/");
        tokio::spawn(http::serve(listener, hub.clone(), web.clone(), settings.max_connections));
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
            let result = sampler.sample();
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
            Ok(local) => hub.publish(render_with(&local, collected.as_deref())),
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
    render_with(local, None)
}

/// The sections of the dashboard, then the sections of the collector whose names the dashboard does not use.
fn render_with(local: &sample::Local, collected: Option<&Mutex<Collected>>) -> String {
    let mut sections: Vec<(&str, &snapshot::Section)> = local.sections.iter().map(|(n, s)| (*n, s)).collect();
    let guard = collected.map(|c| c.lock().unwrap());
    if let Some(c) = &guard {
        for (name, s) in &c.sections {
            if !sections.iter().any(|(n, _)| n == name) {
                sections.push((name.as_str(), s));
            }
        }
    }
    snapshot::render(
        local.host.as_deref(),
        local.time_ms,
        guard.as_ref().map(|c| &c.status),
        &sections,
    )
}
