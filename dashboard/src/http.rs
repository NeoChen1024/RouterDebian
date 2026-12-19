//! HTTP server on hyper: GET only, HTTP/1.1, a limit of open connections for each listening address.

use crate::gzip;
use crate::hub::{self, Hub};
use crate::web::{File, Web};
use bytes::Bytes;
use futures_util::StreamExt;
use http_body_util::combinators::BoxBody;
use http_body_util::{BodyExt, Full, StreamBody};
use hyper::body::{Frame, Incoming};
use hyper::header::{self, HeaderValue};
use hyper::server::conn::http1;
use hyper::service::service_fn;
use hyper::{Method, Request, Response, StatusCode};
use hyper_util::rt::{TokioIo, TokioTimer};
use std::convert::Infallible;
use std::sync::{Arc, LazyLock};
use std::time::Duration;
use tokio::net::TcpListener;
use tokio::sync::Semaphore;
use tokio::time::timeout;

type Body = BoxBody<Bytes, Infallible>;

/// Time for a client to send the request head.
const HEAD_TIMEOUT: Duration = Duration::from_secs(5);
/// Read buffer limit of hyper; hyper does not accept a value below 8192 bytes.
const MAX_BUF: usize = 16 * 1024;
/// Time without a new sample after which an event stream sends a comment line. A comment shows a proxy that the
/// stream is not idle.
const KEEPALIVE: Duration = Duration::from_secs(15);
const KEEPALIVE_EVENT: &[u8] = b": keepalive\n\n";
const SNAPSHOT_WAIT: Duration = Duration::from_secs(5);

const CSP: &str = "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'; \
                   frame-ancestors 'none'; base-uri 'none'; form-action 'none'";

pub async fn serve(listener: TcpListener, hub: Arc<Hub>, web: Arc<Web>, max_connections: usize) {
    let slots = Arc::new(Semaphore::new(max_connections));
    loop {
        let stream = match listener.accept().await {
            Ok((s, _)) => s,
            Err(e) => {
                // For example EMFILE: wait, so that the loop does not spin.
                eprintln!("accept failed: {e}");
                tokio::time::sleep(Duration::from_millis(100)).await;
                continue;
            }
        };
        let permit = slots.clone().try_acquire_owned().ok();
        let (hub, web) = (hub.clone(), web.clone());
        tokio::spawn(async move {
            let full = permit.is_none();
            let service = service_fn(move |req| {
                let (hub, web) = (hub.clone(), web.clone());
                async move { Ok::<_, Infallible>(route(req, &hub, &web, full).await) }
            });
            let _ = http1::Builder::new()
                .timer(TokioTimer::new())
                .header_read_timeout(HEAD_TIMEOUT)
                .max_buf_size(MAX_BUF)
                .serve_connection(TokioIo::new(stream), service)
                .await;
            drop(permit);
        });
    }
}

fn full(status: StatusCode, content_type: &'static str, body: impl Into<Bytes>) -> Response<Body> {
    let mut r = Response::new(Full::new(body.into()).boxed());
    *r.status_mut() = status;
    r.headers_mut()
        .insert(header::CONTENT_TYPE, HeaderValue::from_static(content_type));
    r
}

fn secure(mut r: Response<Body>) -> Response<Body> {
    let h = r.headers_mut();
    h.insert(header::CACHE_CONTROL, HeaderValue::from_static("no-store"));
    h.insert(header::X_CONTENT_TYPE_OPTIONS, HeaderValue::from_static("nosniff"));
    h.insert(header::REFERRER_POLICY, HeaderValue::from_static("no-referrer"));
    h.insert(header::CONTENT_SECURITY_POLICY, HeaderValue::from_static(CSP));
    r
}

async fn route(req: Request<Incoming>, hub: &Hub, web: &Arc<Web>, connections_full: bool) -> Response<Body> {
    if connections_full {
        let mut r = full(StatusCode::SERVICE_UNAVAILABLE, "text/plain", "too many connections\n");
        r.headers_mut().insert(header::CONNECTION, HeaderValue::from_static("close"));
        return secure(r);
    }
    if req.method() != Method::GET {
        let mut r = full(StatusCode::METHOD_NOT_ALLOWED, "text/plain", "GET only\n");
        r.headers_mut().insert(header::ALLOW, HeaderValue::from_static("GET"));
        return secure(r);
    }
    secure(match req.uri().path() {
        "/snapshot.json" => match next_sample(hub).await {
            Some(json) => full(StatusCode::OK, "application/json", json),
            None => full(StatusCode::SERVICE_UNAVAILABLE, "text/plain", "no sample\n"),
        },
        "/contract.json" => match next_sample(hub).await.as_deref().and_then(contract) {
            Some(json) => full(StatusCode::OK, "application/json", json),
            None => full(StatusCode::SERVICE_UNAVAILABLE, "text/plain", "no sample\n"),
        },
        "/events" => {
            let gzip = req
                .headers()
                .get_all(header::ACCEPT_ENCODING)
                .iter()
                .any(|v| v.to_str().is_ok_and(gzip::accepted));
            events(hub, gzip)
        }
        path => {
            let (web, path) = (web.clone(), path.to_owned());
            match tokio::task::spawn_blocking(move || web.file(&path)).await {
                Ok(File::Found { content_type, body }) => full(StatusCode::OK, content_type, body),
                _ => full(StatusCode::NOT_FOUND, "text/plain", "not found\n"),
            }
        }
    })
}

/// The JSON of the next sample. After an idle period it waits for the second sample, which has rates.
async fn next_sample(hub: &Hub) -> Option<Bytes> {
    let (mut rx, mut seen, idle) = hub.join();
    let wait = async {
        if idle {
            seen = hub::next(&mut rx, seen).await?.seq;
        }
        hub::next(&mut rx, seen).await
    };
    timeout(SNAPSHOT_WAIT, wait).await.ok().flatten().map(|p| p.json.clone())
}

/// The sections of a snapshot with their source and schema version (contract/README.md).
pub fn contract(snapshot: &[u8]) -> Option<String> {
    let s: serde_json::Value = serde_json::from_slice(snapshot).ok()?;
    let mut sections = serde_json::Map::new();
    for (name, section) in s.get("sections")?.as_object()? {
        sections.insert(
            name.clone(),
            serde_json::json!({"source": section.get("source"), "schema": section.get("schema")}),
        );
    }
    serde_json::to_string(&serde_json::json!({"v": s.get("v"), "sections": sections})).ok()
}

/// The event stream. If the client accepts gzip, the stream is gzip: a header, then the shared parts of the samples.
fn events(hub: &Hub, gzip: bool) -> Response<Body> {
    static KEEPALIVE_GZIP: LazyLock<Bytes> = LazyLock::new(|| gzip::part(KEEPALIVE_EVENT));
    let (rx, seen, _) = hub.join();
    // The stream holds the receiver. When the client goes, hyper drops the stream, and the registration ends.
    let stream = futures_util::stream::unfold((rx, seen), move |(mut rx, seen)| async move {
        let frame = match timeout(KEEPALIVE, hub::next(&mut rx, seen)).await {
            Err(_) if gzip => (KEEPALIVE_GZIP.clone(), seen),
            Err(_) => (Bytes::from_static(KEEPALIVE_EVENT), seen),
            Ok(None) => return None,
            Ok(Some(p)) if gzip => (p.event_gzip.clone(), p.seq),
            Ok(Some(p)) => (p.event.clone(), p.seq),
        };
        Some((Ok(Frame::data(frame.0)), (rx, frame.1)))
    });
    let head = futures_util::stream::iter(gzip.then(|| Ok(Frame::data(Bytes::from_static(gzip::HEADER)))));
    let mut r = Response::new(BodyExt::boxed(StreamBody::new(head.chain(stream))));
    let h = r.headers_mut();
    h.insert(header::CONTENT_TYPE, HeaderValue::from_static("text/event-stream"));
    h.insert(header::VARY, HeaderValue::from_static("accept-encoding"));
    if gzip {
        h.insert(header::CONTENT_ENCODING, HeaderValue::from_static("gzip"));
    }
    h.insert("x-accel-buffering", HeaderValue::from_static("no"));
    r
}
