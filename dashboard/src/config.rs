//! Settings from the configuration file and the command line. A command-line option replaces the value of the file.

use crate::sample::{SECTIONS, Selection};
use clap::Parser;
use serde::Deserialize;
use std::net::SocketAddr;
use std::path::{Path, PathBuf};

pub const DEFAULT_CONFIG: &str = "/etc/routerdebian/dashboard.toml";
const DEFAULT_LISTEN: &str = "127.0.0.1:8180";
const DEFAULT_INTERVAL_MS: u64 = 1000;
const DEFAULT_MAX_CONNECTIONS: usize = 32;
const INTERVAL_RANGE: std::ops::RangeInclusive<u64> = 200..=60000;

#[derive(Parser, Debug, Default)]
#[command(version, about = "Read-only web dashboard for a Debian router")]
pub struct Args {
    /// Configuration file in TOML. Without this option, the program reads /etc/routerdebian/dashboard.toml if it
    /// exists.
    #[arg(long)]
    pub config: Option<PathBuf>,
    /// Address and port to listen on. Give the option again for more addresses. Replaces "listen" of the file.
    #[arg(long)]
    pub listen: Vec<SocketAddr>,
    /// WAN interface for the WAN total. Give the option again, or separate names with commas. Replaces "wan" of the
    /// file.
    #[arg(long, value_delimiter = ',')]
    pub wan: Vec<String>,
    /// Time between two samples, in milliseconds (200 to 60000, default 1000).
    #[arg(long)]
    pub interval_ms: Option<u64>,
    /// Maximum number of open HTTP connections for each address (default 32).
    #[arg(long)]
    pub max_connections: Option<usize>,
    /// Unix socket of routerdebian-collector. Replaces "collector" of the file. Without a socket, the page has no
    /// collector sections.
    #[arg(long)]
    pub collector: Option<PathBuf>,
    /// Directory of the page files. Without it, the program gives its built-in page. Replaces "web-dir" of the file.
    #[arg(long)]
    pub web_dir: Option<PathBuf>,
    /// Section that the program does not read: wan, routes, vrrp, interfaces, system or disks. Give the option again,
    /// or separate names with commas.
    #[arg(long, value_delimiter = ',')]
    pub disable: Vec<String>,
    /// Interface name pattern ("*" and "?") that the interfaces section leaves out. The WAN total still counts it.
    #[arg(long, value_delimiter = ',')]
    pub exclude_interfaces: Vec<String>,
    /// Block device name pattern that the disks section does not read.
    #[arg(long, value_delimiter = ',')]
    pub exclude_disks: Vec<String>,
    /// Temperature sensor name pattern that the system section does not read.
    #[arg(long, value_delimiter = ',')]
    pub exclude_sensors: Vec<String>,
    /// Take two samples, print the second one as JSON to stdout, and stop.
    #[arg(long)]
    pub once: bool,
}

/// The keys of the file are the names of the long options.
#[derive(Deserialize, Debug, Default, PartialEq)]
#[serde(deny_unknown_fields, rename_all = "kebab-case")]
pub struct File {
    pub listen: Option<Vec<SocketAddr>>,
    pub wan: Option<Vec<String>>,
    pub interval_ms: Option<u64>,
    pub max_connections: Option<usize>,
    pub collector: Option<PathBuf>,
    pub web_dir: Option<PathBuf>,
    pub disable: Option<Vec<String>>,
    pub exclude_interfaces: Option<Vec<String>>,
    pub exclude_disks: Option<Vec<String>>,
    pub exclude_sensors: Option<Vec<String>>,
}

#[derive(Debug, PartialEq)]
pub struct Settings {
    pub listen: Vec<SocketAddr>,
    pub wan: Vec<String>,
    pub interval_ms: u64,
    pub max_connections: usize,
    pub collector: Option<PathBuf>,
    pub web_dir: Option<PathBuf>,
    pub selection: Selection,
}

/// Read the file of `--config`, or the default file if it exists. A file that `--config` names must exist.
pub fn read_file(args: &Args) -> Result<File, String> {
    let (path, required) = match &args.config {
        Some(p) => (p.as_path(), true),
        None => (Path::new(DEFAULT_CONFIG), false),
    };
    let text = match std::fs::read_to_string(path) {
        Ok(t) => t,
        Err(e) if !required && e.kind() == std::io::ErrorKind::NotFound => return Ok(File::default()),
        Err(e) => return Err(format!("{}: {e}", path.display())),
    };
    toml::from_str(&text).map_err(|e| format!("{}: {e}", path.display()))
}

pub fn merge(args: &Args, file: File) -> Result<Settings, String> {
    let listen = if !args.listen.is_empty() {
        args.listen.clone()
    } else {
        file.listen
            .unwrap_or_else(|| vec![DEFAULT_LISTEN.parse().expect("the default address is valid")])
    };
    let wan = if !args.wan.is_empty() {
        args.wan.clone()
    } else {
        file.wan.unwrap_or_default()
    };
    let interval_ms = args.interval_ms.or(file.interval_ms).unwrap_or(DEFAULT_INTERVAL_MS);
    if !INTERVAL_RANGE.contains(&interval_ms) {
        return Err(format!("interval-ms {interval_ms} is not in {INTERVAL_RANGE:?}"));
    }
    let max_connections = args
        .max_connections
        .or(file.max_connections)
        .unwrap_or(DEFAULT_MAX_CONNECTIONS);
    if max_connections == 0 {
        return Err("max-connections must be at least 1".into());
    }
    if listen.is_empty() {
        return Err("listen has no address".into());
    }
    let collector = args.collector.clone().or(file.collector);
    let web_dir = args.web_dir.clone().or(file.web_dir);
    // A list on the command line replaces the list of the file.
    let list = |cli: &Vec<String>, file: Option<Vec<String>>| {
        if cli.is_empty() {
            file.unwrap_or_default()
        } else {
            cli.clone()
        }
    };
    let selection = Selection {
        disable: list(&args.disable, file.disable),
        exclude_interfaces: list(&args.exclude_interfaces, file.exclude_interfaces),
        exclude_disks: list(&args.exclude_disks, file.exclude_disks),
        exclude_sensors: list(&args.exclude_sensors, file.exclude_sensors),
    };
    if let Some(bad) = selection.disable.iter().find(|d| !SECTIONS.contains(&d.as_str())) {
        return Err(format!(
            "disable: {bad:?} is not a section of the dashboard ({})",
            SECTIONS.join(", ")
        ));
    }
    Ok(Settings {
        listen,
        wan,
        interval_ms,
        max_connections,
        collector,
        web_dir,
        selection,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    fn file(text: &str) -> File {
        toml::from_str(text).unwrap()
    }

    #[test]
    fn file_values_replace_the_defaults() {
        let f = file("listen = [\"192.0.2.1:9000\"]\nwan = [\"ppp0\", \"ppp1\"]\ninterval-ms = 500\n");
        let s = merge(&Args::default(), f).unwrap();
        assert_eq!(s.listen, vec!["192.0.2.1:9000".parse().unwrap()]);
        assert_eq!(s.wan, vec!["ppp0", "ppp1"]);
        assert_eq!((s.interval_ms, s.max_connections), (500, 32));
    }

    #[test]
    fn command_line_replaces_the_file() {
        let f = file("listen = [\"192.0.2.1:9000\"]\nwan = [\"ppp0\", \"ppp1\"]\ninterval-ms = 500\n");
        let args = Args::try_parse_from(["x", "--wan", "ppp2", "--listen", "127.0.0.1:1", "--interval-ms", "2000"]).unwrap();
        let s = merge(&args, f).unwrap();
        assert_eq!(s.wan, vec!["ppp2"]);
        assert_eq!(s.listen, vec!["127.0.0.1:1".parse().unwrap()]);
        assert_eq!(s.interval_ms, 2000);
    }

    #[test]
    fn no_file_gives_the_defaults() {
        let s = merge(&Args::default(), File::default()).unwrap();
        assert_eq!(s.listen, vec!["127.0.0.1:8180".parse().unwrap()]);
        assert!(s.wan.is_empty());
        assert_eq!((s.interval_ms, s.max_connections), (1000, 32));
    }

    #[test]
    fn unknown_key_and_bad_values_are_errors() {
        assert!(toml::from_str::<File>("wan-interfaces = [\"ppp0\"]\n").is_err());
        assert!(merge(&Args::default(), file("interval-ms = 100\n")).is_err());
        assert!(merge(&Args::default(), file("listen = []\n")).is_err());
    }

    #[test]
    fn disable_and_exclude_lists() {
        let f = file("disable = [\"disks\"]\nexclude-interfaces = [\"veth*\"]\n");
        let s = merge(&Args::default(), f).unwrap();
        assert_eq!(s.selection.disable, vec!["disks"]);
        assert_eq!(s.selection.exclude_interfaces, vec!["veth*"]);
        let args = Args::try_parse_from(["x", "--disable", "vrrp,routes"]).unwrap();
        let s = merge(&args, file("disable = [\"disks\"]\n")).unwrap();
        assert_eq!(s.selection.disable, vec!["vrrp", "routes"]);
        assert!(merge(&Args::default(), file("disable = [\"wireguard\"]\n")).is_err());
    }

    #[test]
    fn missing_named_file_is_an_error() {
        let args = Args {
            config: Some("/nonexistent/dashboard.toml".into()),
            ..Args::default()
        };
        assert!(read_file(&args).is_err());
    }
}
