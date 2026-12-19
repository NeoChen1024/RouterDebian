//! The newest sample, shared by all connections. The sampler runs only while a connection holds a receiver.

use bytes::Bytes;
use std::sync::Arc;
use tokio::sync::{Notify, watch};

#[derive(Default)]
pub struct Published {
    /// Number of the sample. 0 means that there is no sample yet.
    pub seq: u64,
    pub json: Bytes,
}

pub struct Hub {
    tx: watch::Sender<Arc<Published>>,
    joined: Notify,
}

impl Hub {
    pub fn new() -> Self {
        let (tx, _) = watch::channel(Arc::new(Published::default()));
        Hub {
            tx,
            joined: Notify::new(),
        }
    }

    /// Register a reader. Return its receiver, the number of the newest sample, and true if the sampler was idle:
    /// then the next sample has no rates. The registration ends when the receiver is dropped.
    pub fn join(&self) -> (watch::Receiver<Arc<Published>>, u64, bool) {
        let idle = self.tx.receiver_count() == 0;
        let mut rx = self.tx.subscribe();
        let seq = rx.borrow_and_update().seq;
        // If the sampler does not wait now, the permit stays, and its next wait ends at once. The loop in
        // wait_for_clients then checks the receiver count again.
        self.joined.notify_one();
        (rx, seq, idle)
    }

    /// Wait until at least one reader is registered. Return true if the sampler had to wait.
    pub async fn wait_for_clients(&self) -> bool {
        let mut waited = false;
        while self.tx.receiver_count() == 0 {
            waited = true;
            self.joined.notified().await;
        }
        waited
    }

    pub fn publish(&self, json: String) {
        let seq = self.tx.borrow().seq + 1;
        self.tx.send_replace(Arc::new(Published {
            seq,
            json: Bytes::from(json),
        }));
    }
}

/// Wait for a sample newer than `seen`. Return None if the hub is gone.
pub async fn next(rx: &mut watch::Receiver<Arc<Published>>, seen: u64) -> Option<Arc<Published>> {
    loop {
        {
            let p = rx.borrow_and_update();
            if p.seq > seen {
                return Some(p.clone());
            }
        }
        rx.changed().await.ok()?;
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::Duration;

    fn run<F: std::future::Future>(f: F) -> F::Output {
        tokio::runtime::Builder::new_current_thread()
            .enable_time()
            .build()
            .unwrap()
            .block_on(f)
    }

    #[test]
    fn sampler_waits_until_a_reader_joins_and_sees_it_leave() {
        run(async {
            let hub = Arc::new(Hub::new());
            let waiter = tokio::spawn({
                let hub = hub.clone();
                async move { hub.wait_for_clients().await }
            });
            tokio::time::sleep(Duration::from_millis(20)).await;
            assert!(!waiter.is_finished());
            let (rx, seq, idle) = hub.join();
            assert_eq!((seq, idle), (0, true));
            assert!(waiter.await.unwrap());
            // This join stores a permit, because no task waits now.
            let (rx2, _, _) = hub.join();
            drop((rx, rx2));
            // The stale permit must not end the wait while no reader is registered.
            assert!(
                tokio::time::timeout(Duration::from_millis(50), hub.wait_for_clients())
                    .await
                    .is_err()
            );
        });
    }

    #[test]
    fn next_returns_only_a_newer_sample() {
        run(async {
            let hub = Hub::new();
            hub.publish("a".into());
            let (mut rx, seen, idle) = hub.join();
            assert_eq!((seen, idle), (1, true));
            assert!(
                tokio::time::timeout(Duration::from_millis(20), next(&mut rx, seen))
                    .await
                    .is_err()
            );
            hub.publish("b".into());
            let p = next(&mut rx, seen).await.unwrap();
            assert_eq!((p.seq, &p.json[..]), (2, &b"b"[..]));
        });
    }
}
