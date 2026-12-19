//! The newest sample, shared by all connections. The sampler runs only while a connection waits for samples.

use std::sync::{Arc, Condvar, Mutex};
use std::time::{Duration, Instant};

#[derive(Default)]
struct State {
    clients: usize,
    seq: u64,
    json: Arc<String>,
}

#[derive(Default)]
pub struct Hub {
    state: Mutex<State>,
    changed: Condvar,
}

/// A registered reader. The registration ends when the value is dropped.
pub struct Client<'a>(&'a Hub);

impl Drop for Client<'_> {
    fn drop(&mut self) {
        self.0.state.lock().unwrap().clients -= 1;
    }
}

impl Hub {
    /// Register a reader. Return the number of the newest sample, and true if the sampler was idle: then the next
    /// sample has no rates.
    pub fn join(&self) -> (Client<'_>, u64, bool) {
        let mut s = self.state.lock().unwrap();
        let idle = s.clients == 0;
        s.clients += 1;
        let seq = s.seq;
        drop(s);
        self.changed.notify_all();
        (Client(self), seq, idle)
    }

    /// Block until at least one reader is registered. Return true if the sampler had to wait.
    pub fn wait_for_clients(&self) -> bool {
        let mut s = self.state.lock().unwrap();
        let mut waited = false;
        while s.clients == 0 {
            waited = true;
            s = self.changed.wait(s).unwrap();
        }
        waited
    }

    pub fn publish(&self, json: String) {
        let mut s = self.state.lock().unwrap();
        s.seq += 1;
        s.json = Arc::new(json);
        drop(s);
        self.changed.notify_all();
    }

    /// Wait for a sample newer than `seen`. Return None if none came within `timeout`.
    pub fn wait_next(&self, seen: u64, timeout: Duration) -> Option<(u64, Arc<String>)> {
        let deadline = Instant::now() + timeout;
        let mut s = self.state.lock().unwrap();
        while s.seq <= seen {
            let left = deadline.checked_duration_since(Instant::now())?;
            s = self.changed.wait_timeout(s, left).unwrap().0;
        }
        Some((s.seq, s.json.clone()))
    }
}
