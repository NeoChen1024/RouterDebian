//! The connection between the collector and the dashboard.
//!
//! The collector has privileges; the dashboard faces the network. So the collector only sends: it reads nothing from
//! the connection. Each message is one line of JSON (`Line`). The dashboard reads the envelope and keeps `data`
//! unchanged, so a new section changes only the collector and the page.

use crate::hub::Hub;
use crate::snapshot::Section;
use serde::{Deserialize, Serialize};
use serde_json::value::RawValue;
use std::collections::BTreeMap;
use std::path::PathBuf;
use std::sync::{Arc, Mutex};
use std::time::Duration;
use tokio::io::{AsyncBufReadExt, BufReader};
use tokio::net::UnixStream;
use tokio::time::{sleep, timeout};

/// Version of the line envelope.
pub const LINE_VERSION: u32 = 1;
/// Time to wait after a failed connection before the next try.
const RETRY: Duration = Duration::from_secs(5);
/// The reader checks this often whether the dashboard still has clients.
const IDLE_CHECK: Duration = Duration::from_secs(1);

#[derive(Serialize)]
pub struct LineOut<'a> {
    pub v: u32,
    pub section: &'a str,
    pub schema: u32,
    pub time_ms: u64,
    pub interval_ms: Option<f64>,
    pub data: &'a RawValue,
}

#[derive(Deserialize)]
struct LineIn {
    v: u32,
    section: String,
    /// Absent in lines of an older collector: version 1.
    #[serde(default = "first_schema")]
    schema: u32,
    time_ms: u64,
    interval_ms: Option<f64>,
    data: Box<RawValue>,
}

/// Make one line, with its newline. serde_json escapes a newline in a string, so the line has no other newline.
fn first_schema() -> u32 {
    1
}

pub fn line<T: Serialize>(section: &str, schema: u32, time_ms: u64, interval_ms: Option<f64>, data: &T) -> String {
    let data = serde_json::value::to_raw_value(data).expect("a section always serializes");
    let mut s = serde_json::to_string(&LineOut {
        v: LINE_VERSION,
        section,
        schema,
        time_ms,
        interval_ms,
        data: &data,
    })
    .expect("a line always serializes");
    s.push('\n');
    s
}

/// A section name has 1 to 32 characters of a-z, 0-9, "-" and "_".
fn valid_name(name: &str) -> bool {
    (1..=32).contains(&name.len())
        && name
            .bytes()
            .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'-' || b == b'_')
}

#[derive(Serialize, Clone, Debug, Default)]
pub struct Status {
    pub connected: bool,
    pub error: Option<String>,
}

#[derive(Default)]
pub struct Collected {
    pub status: Status,
    pub sections: BTreeMap<String, Section>,
}

impl Collected {
    fn accept(&mut self, text: &str) -> Result<(), String> {
        let l: LineIn = serde_json::from_str(text).map_err(|e| format!("bad line from the collector: {e}"))?;
        if l.v != LINE_VERSION {
            return Err(format!("collector line version {} is not {LINE_VERSION}", l.v));
        }
        if !valid_name(&l.section) {
            return Err(format!("bad section name from the collector: {:?}", l.section));
        }
        let section = Section {
            schema: l.schema,
            source: "collector",
            time_ms: l.time_ms,
            interval_ms: l.interval_ms,
            data: l.data,
        };
        self.sections.insert(l.section, section);
        Ok(())
    }
}

/// Keep a connection to the collector while the dashboard has clients. Without clients, close it: the collector
/// then stops its samples.
pub async fn run(path: PathBuf, hub: Arc<Hub>, shared: Arc<Mutex<Collected>>) {
    loop {
        hub.wait_for_clients().await;
        let error = match UnixStream::connect(&path).await {
            Err(e) => Some(format!("cannot connect to {}: {e}", path.display())),
            Ok(stream) => {
                shared.lock().unwrap().status = Status {
                    connected: true,
                    error: None,
                };
                read(stream, &hub, &shared).await
            }
        };
        let failed = error.is_some();
        {
            let mut c = shared.lock().unwrap();
            c.sections.clear();
            c.status = Status { connected: false, error };
        }
        if failed {
            sleep(RETRY).await;
        }
    }
}

/// Read lines until the dashboard has no clients (None) or the connection fails (the error).
async fn read(stream: UnixStream, hub: &Hub, shared: &Mutex<Collected>) -> Option<String> {
    let mut lines = BufReader::new(stream).lines();
    loop {
        if hub.idle() {
            return None;
        }
        match timeout(IDLE_CHECK, lines.next_line()).await {
            Err(_) => continue,
            Ok(Ok(Some(text))) => {
                if let Err(e) = shared.lock().unwrap().accept(&text) {
                    return Some(e);
                }
            }
            Ok(Ok(None)) => return Some("the collector closed the connection".into()),
            Ok(Err(e)) => return Some(format!("read from the collector failed: {e}")),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_line_round_trips_with_its_data_unchanged() {
        #[derive(Serialize)]
        struct D {
            text: &'static str,
        }
        let text = line("wireguard", 1, 5, Some(1000.0), &D { text: "a\nb" });
        assert_eq!(text.matches('\n').count(), 1, "only the final newline");
        let mut c = Collected::default();
        c.accept(text.trim_end()).unwrap();
        assert_eq!(c.sections["wireguard"].data.get(), r#"{"text":"a\nb"}"#);
        assert_eq!(c.sections["wireguard"].source, "collector");
    }

    #[test]
    fn bad_lines_are_refused() {
        let mut c = Collected::default();
        assert!(
            c.accept(r#"{"v":2,"section":"x","time_ms":0,"interval_ms":null,"data":{}}"#)
                .is_err()
        );
        assert!(
            c.accept(r#"{"v":1,"section":"Bad Name","time_ms":0,"interval_ms":null,"data":{}}"#)
                .is_err()
        );
        assert!(c.accept("not json").is_err());
        assert!(c.sections.is_empty());
    }
}
