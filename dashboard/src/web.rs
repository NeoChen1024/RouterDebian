//! The page files: the built-in reference page, or the files of a directory (web-dir).
//!
//! With a directory, any static front end can use the contract (contract/README.md). The server gives only regular
//! files below the directory: no "..", no hidden names, no symlink that leads out of it.

use std::path::{Path, PathBuf};

const INDEX_HTML: &[u8] = include_bytes!("../web/index.html");
const APP_JS: &[u8] = include_bytes!("../web/app.js");
const STYLE_CSS: &[u8] = include_bytes!("../web/style.css");
const THEME_JS: &[u8] = include_bytes!("../web/theme.js");
/// Largest file that the server gives from a web directory.
const MAX_FILE: u64 = 16 * 1024 * 1024;

pub enum Web {
    Builtin,
    /// A directory, canonical.
    Dir(PathBuf),
}

pub enum File {
    Found { content_type: &'static str, body: Vec<u8> },
    NotFound,
}

impl Web {
    /// The directory of `web-dir`, or the built-in page. The directory must exist.
    pub fn new(dir: Option<&Path>) -> Result<Self, String> {
        let Some(dir) = dir else { return Ok(Web::Builtin) };
        let canonical = dir.canonicalize().map_err(|e| format!("web-dir {}: {e}", dir.display()))?;
        if !canonical.is_dir() {
            return Err(format!("web-dir {} is not a directory", dir.display()));
        }
        Ok(Web::Dir(canonical))
    }

    /// The file for the URL path `path`. It reads from the disk, so call it on the blocking pool.
    pub fn file(&self, path: &str) -> File {
        match self {
            Web::Builtin => match path {
                "/" | "/index.html" => found("index.html", INDEX_HTML.to_vec()),
                "/app.js" => found("app.js", APP_JS.to_vec()),
                "/style.css" => found("style.css", STYLE_CSS.to_vec()),
                "/theme.js" => found("theme.js", THEME_JS.to_vec()),
                _ => File::NotFound,
            },
            Web::Dir(root) => match file_path(root, path) {
                Some(p) => match std::fs::read(&p) {
                    Ok(body) => found(&p.to_string_lossy(), body),
                    Err(_) => File::NotFound,
                },
                None => File::NotFound,
            },
        }
    }
}

fn found(name: &str, body: Vec<u8>) -> File {
    File::Found {
        content_type: content_type(name),
        body,
    }
}

/// The file below `root` for a URL path, or None if the path is not allowed or is not a regular file.
pub fn file_path(root: &Path, url_path: &str) -> Option<PathBuf> {
    let decoded = percent_decode(url_path)?;
    let mut p = root.to_path_buf();
    for segment in decoded.split('/').filter(|s| !s.is_empty()) {
        if segment.starts_with('.') || segment.contains('\\') {
            return None;
        }
        p.push(segment);
    }
    if decoded.ends_with('/') || p == root {
        p.push("index.html");
    }
    // The canonical path resolves symlinks: it must still be below the root.
    let canonical = p.canonicalize().ok()?;
    let meta = canonical.metadata().ok()?;
    if !canonical.starts_with(root) || !meta.is_file() || meta.len() > MAX_FILE {
        return None;
    }
    Some(canonical)
}

/// Decode %XX. Refuse a NUL byte, a bad escape and a result that is not UTF-8.
fn percent_decode(s: &str) -> Option<String> {
    let b = s.as_bytes();
    let mut out = Vec::with_capacity(b.len());
    let mut i = 0;
    while i < b.len() {
        if b[i] == b'%' {
            let hex = std::str::from_utf8(b.get(i + 1..i + 3)?).ok()?;
            out.push(u8::from_str_radix(hex, 16).ok()?);
            i += 3;
        } else {
            out.push(b[i]);
            i += 1;
        }
    }
    if out.contains(&0) {
        return None;
    }
    String::from_utf8(out).ok()
}

fn content_type(name: &str) -> &'static str {
    let ext = name.rsplit_once('.').map(|(_, e)| e.to_ascii_lowercase()).unwrap_or_default();
    match ext.as_str() {
        "html" | "htm" => "text/html; charset=utf-8",
        "js" | "mjs" => "text/javascript; charset=utf-8",
        "css" => "text/css; charset=utf-8",
        "json" | "map" => "application/json",
        "svg" => "image/svg+xml",
        "png" => "image/png",
        "jpg" | "jpeg" => "image/jpeg",
        "gif" => "image/gif",
        "webp" => "image/webp",
        "ico" => "image/x-icon",
        "woff" => "font/woff",
        "woff2" => "font/woff2",
        "txt" => "text/plain; charset=utf-8",
        _ => "application/octet-stream",
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn paths_stay_below_the_root() {
        let base = std::env::temp_dir().join(format!("rd-web-test-{}", std::process::id()));
        let root = base.join("root");
        std::fs::create_dir_all(root.join("sub")).unwrap();
        std::fs::write(root.join("index.html"), "i").unwrap();
        std::fs::write(root.join("sub/a b.js"), "a").unwrap();
        std::fs::write(root.join(".secret"), "s").unwrap();
        std::fs::write(base.join("outside.txt"), "o").unwrap();
        std::os::unix::fs::symlink(base.join("outside.txt"), root.join("link.txt")).unwrap();
        let root = root.canonicalize().unwrap();
        assert_eq!(file_path(&root, "/").unwrap(), root.join("index.html"));
        assert_eq!(file_path(&root, "/sub/a%20b.js").unwrap(), root.join("sub/a b.js"));
        for bad in [
            "/../outside.txt",
            "/sub/../../outside.txt",
            "/%2e%2e/outside.txt",
            "/.secret",
            "/link.txt",
            "/sub",
            "/x%00",
            "/%zz",
        ] {
            assert!(file_path(&root, bad).is_none(), "{bad}");
        }
        std::fs::remove_dir_all(&base).unwrap();
    }
}
