//! Shared gzip compression of the event stream.
//!
//! The program compresses each message once. All connections that accept gzip receive the same compressed bytes. A
//! message is a separate part of one deflate stream (RFC 1951): a new compressor makes it, so it refers to no earlier
//! message, and a sync flush ends it on a byte boundary without the final-block bit. A connection sends `HEADER`
//! (RFC 1952) first, then the parts. It can start at any part. The stream has no gzip trailer, because it ends only
//! when the connection closes.

use bytes::Bytes;
use flate2::Compression;
use flate2::write::DeflateEncoder;
use std::io::Write;

/// gzip header: deflate, no flags, no modification time, operating system "unknown".
pub const HEADER: &[u8] = &[0x1f, 0x8b, 0x08, 0, 0, 0, 0, 0, 0, 0xff];

/// The deflate part of one message.
pub fn part(message: &[u8]) -> Bytes {
    let mut e = DeflateEncoder::new(Vec::with_capacity(message.len() / 4 + 64), Compression::default());
    // Writes to a Vec do not fail. flush() makes a sync flush; finish() would set the final-block bit.
    e.write_all(message).and_then(|_| e.flush()).expect("deflate into memory");
    Bytes::from(std::mem::take(e.get_mut()))
}

/// True if an Accept-Encoding value accepts gzip (RFC 9110, section 12.5.3). The function ignores "*".
pub fn accepted(accept_encoding: &str) -> bool {
    accept_encoding.split(',').any(|item| {
        let mut params = item.split(';');
        let coding = params.next().unwrap_or("").trim();
        if !coding.eq_ignore_ascii_case("gzip") && !coding.eq_ignore_ascii_case("x-gzip") {
            return false;
        }
        params.all(|p| {
            let p = p.trim();
            match p.split_once('=') {
                Some((name, value)) if name.trim().eq_ignore_ascii_case("q") => value.trim().parse::<f32>().is_ok_and(|q| q > 0.0),
                _ => true,
            }
        })
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use flate2::read::GzDecoder;
    use std::io::Read;

    fn messages() -> Vec<Vec<u8>> {
        // Similar messages, so that a compressor that kept its history would refer to an earlier message.
        (0..5)
            .map(|i| {
                format!(
                    "data: {{\"seq\":{i},\"name\":\"enp1s0 enp2s0 enp3s0 enp4s0\",\"pad\":\"{}\"}}\n\n",
                    "x".repeat(200)
                )
            })
            .map(String::into_bytes)
            .collect()
    }

    fn decode(stream: &[u8]) -> Vec<u8> {
        let mut out = Vec::new();
        // The stream has no trailer, so the decoder ends with an error after the data. The data is what counts.
        let _ = GzDecoder::new(stream).read_to_end(&mut out);
        out
    }

    #[test]
    fn a_connection_can_start_at_any_message() {
        let msgs = messages();
        let parts: Vec<Bytes> = msgs.iter().map(|m| part(m)).collect();
        for start in 0..msgs.len() {
            let mut stream = HEADER.to_vec();
            parts[start..].iter().for_each(|p| stream.extend_from_slice(p));
            assert_eq!(decode(&stream), msgs[start..].concat(), "start at message {start}");
        }
    }

    #[test]
    fn each_part_is_complete_without_the_next() {
        let msgs = messages();
        let mut stream = HEADER.to_vec();
        stream.extend_from_slice(&part(&msgs[0]));
        assert_eq!(decode(&stream), msgs[0]);
    }

    #[test]
    fn accept_encoding_values() {
        for yes in [
            "gzip",
            "gzip, deflate, br, zstd",
            "deflate, GZIP;q=0.5",
            "x-gzip",
            "br;q=1, gzip ; q=1.0",
        ] {
            assert!(accepted(yes), "{yes}");
        }
        for no in [
            "",
            "identity",
            "deflate, br",
            "gzip;q=0",
            "gzip; q=0.000",
            "*",
            "gzipx",
            "gzip;q=abc",
        ] {
            assert!(!accepted(no), "{no}");
        }
    }
}
