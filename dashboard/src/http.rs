//! A minimal HTTP/1.1 server: GET only, one thread per connection, no keep-alive.

use crate::hub::Hub;
use std::io::{self, Read, Write};
use std::net::{TcpListener, TcpStream};
use std::sync::Arc;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::thread;
use std::time::Duration;

const INDEX_HTML: &str = include_str!("web/index.html");
const APP_JS: &str = include_str!("web/app.js");
const STYLE_CSS: &str = include_str!("web/style.css");

const MAX_HEAD: usize = 8192;
const IO_TIMEOUT: Duration = Duration::from_secs(5);
/// Time without a new sample after which an event stream sends a comment line. A comment shows a proxy that the
/// stream is not idle.
const KEEPALIVE: Duration = Duration::from_secs(15);

const SECURITY_HEADERS: &str = "X-Content-Type-Options: nosniff\r\n\
     Referrer-Policy: no-referrer\r\n\
     Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; \
     img-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'\r\n";

pub fn serve(listener: TcpListener, hub: Arc<Hub>, max_connections: usize) {
    let active = Arc::new(AtomicUsize::new(0));
    for stream in listener.incoming() {
        let Ok(stream) = stream else { continue };
        if active.fetch_add(1, Ordering::SeqCst) >= max_connections {
            active.fetch_sub(1, Ordering::SeqCst);
            let _ = reply(&stream, "503 Service Unavailable", "text/plain", b"too many connections\n");
            continue;
        }
        let (hub, done) = (hub.clone(), active.clone());
        let spawned = thread::Builder::new().name("http".into()).spawn(move || {
            let _ = handle(stream, &hub);
            done.fetch_sub(1, Ordering::SeqCst);
        });
        if spawned.is_err() {
            active.fetch_sub(1, Ordering::SeqCst);
        }
    }
}

fn handle(mut stream: TcpStream, hub: &Hub) -> io::Result<()> {
    stream.set_read_timeout(Some(IO_TIMEOUT))?;
    stream.set_write_timeout(Some(IO_TIMEOUT))?;
    let head = read_head(&mut stream)?;
    let line = head.lines().next().unwrap_or("");
    let mut parts = line.split(' ');
    let (method, target) = (parts.next().unwrap_or(""), parts.next().unwrap_or(""));
    if method != "GET" {
        return reply(&stream, "405 Method Not Allowed", "text/plain", b"GET only\n");
    }
    let path = target.split('?').next().unwrap_or("");
    match path {
        "/" | "/index.html" => reply(&stream, "200 OK", "text/html; charset=utf-8", INDEX_HTML.as_bytes()),
        "/app.js" => reply(&stream, "200 OK", "text/javascript; charset=utf-8", APP_JS.as_bytes()),
        "/style.css" => reply(&stream, "200 OK", "text/css; charset=utf-8", STYLE_CSS.as_bytes()),
        "/snapshot.json" => {
            let (_client, mut seen, idle) = hub.join();
            if idle {
                // The first sample after an idle period has no rates.
                seen = hub.wait_next(seen, Duration::from_secs(5)).map_or(seen, |(seq, _)| seq);
            }
            match hub.wait_next(seen, Duration::from_secs(5)) {
                Some((_, json)) => reply(&stream, "200 OK", "application/json", json.as_bytes()),
                None => reply(&stream, "503 Service Unavailable", "text/plain", b"no sample\n"),
            }
        }
        "/events" => events(stream, hub),
        _ => reply(&stream, "404 Not Found", "text/plain", b"not found\n"),
    }
}

fn read_head(stream: &mut TcpStream) -> io::Result<String> {
    let mut buf = Vec::with_capacity(1024);
    let mut chunk = [0u8; 1024];
    while !buf.windows(4).any(|w| w == b"\r\n\r\n") {
        if buf.len() > MAX_HEAD {
            return Err(io::Error::new(io::ErrorKind::InvalidData, "request head too long"));
        }
        let n = stream.read(&mut chunk)?;
        if n == 0 {
            return Err(io::ErrorKind::UnexpectedEof.into());
        }
        buf.extend_from_slice(&chunk[..n]);
    }
    Ok(String::from_utf8_lossy(&buf).into_owned())
}

fn reply(mut stream: &TcpStream, status: &str, content_type: &str, body: &[u8]) -> io::Result<()> {
    let head = format!(
        "HTTP/1.1 {status}\r\nContent-Type: {content_type}\r\nContent-Length: {}\r\nCache-Control: no-store\r\n\
         {SECURITY_HEADERS}Connection: close\r\n\r\n",
        body.len()
    );
    stream.write_all(head.as_bytes())?;
    stream.write_all(body)?;
    stream.flush()
}

fn events(mut stream: TcpStream, hub: &Hub) -> io::Result<()> {
    let (_client, mut seen, _) = hub.join();
    let head = format!(
        "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nCache-Control: no-store\r\nX-Accel-Buffering: no\r\n\
         {SECURITY_HEADERS}Connection: close\r\n\r\n"
    );
    stream.write_all(head.as_bytes())?;
    loop {
        match hub.wait_next(seen, KEEPALIVE) {
            Some((seq, json)) => {
                seen = seq;
                stream.write_all(b"data: ")?;
                stream.write_all(json.as_bytes())?;
                stream.write_all(b"\n\n")?;
            }
            None => stream.write_all(b": keepalive\n\n")?,
        }
        // A client that does not read makes write_all fail after IO_TIMEOUT, and the thread ends.
        stream.flush()?;
    }
}
