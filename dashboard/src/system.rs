//! System values from /proc and /sys. Each read is one open and one read of a small text file.

use serde::Serialize;
use std::fs;
use std::path::PathBuf;

#[derive(Clone, Debug, Default, PartialEq)]
pub struct CpuTimes {
    pub busy: u64,
    pub total: u64,
}

/// Times of the "cpu" line and of each "cpuN" line of /proc/stat, in clock ticks.
pub fn cpu_times(stat: &str) -> Vec<CpuTimes> {
    let mut out = Vec::new();
    for line in stat.lines() {
        let mut f = line.split_ascii_whitespace();
        if !f.next().is_some_and(|n| n.starts_with("cpu")) {
            break;
        }
        // user nice system idle iowait irq softirq steal. The sum leaves out guest and guest_nice, because the kernel
        // also counts them in user and nice (lab, Linux 6.18: a busy guest vCPU raised user by the same ticks).
        let v: Vec<u64> = f.take(8).map(|x| x.parse().unwrap_or(0)).collect();
        if v.len() < 5 {
            continue;
        }
        let total: u64 = v.iter().sum();
        let idle = v[3] + v[4];
        out.push(CpuTimes {
            busy: total - idle,
            total,
        });
    }
    out
}

/// Busy share in percent between two readings, or None if the counters did not advance.
pub fn busy_percent(prev: &CpuTimes, now: &CpuTimes) -> Option<f64> {
    let total = now.total.checked_sub(prev.total)?;
    let busy = now.busy.checked_sub(prev.busy)?;
    if total == 0 {
        return None;
    }
    Some(100.0 * busy as f64 / total as f64)
}

#[derive(Clone, Debug, Default, Serialize)]
pub struct Memory {
    pub total_kib: Option<u64>,
    pub available_kib: Option<u64>,
}

pub fn memory(meminfo: &str) -> Memory {
    let mut m = Memory::default();
    for line in meminfo.lines() {
        let mut f = line.split_ascii_whitespace();
        let (Some(key), Some(v)) = (f.next(), f.next().and_then(|v| v.parse().ok())) else {
            continue;
        };
        match key {
            "MemTotal:" => m.total_kib = Some(v),
            "MemAvailable:" => m.available_kib = Some(v),
            _ => {}
        }
    }
    m
}

#[derive(Clone, Debug, Serialize)]
pub struct Temperature {
    pub name: String,
    pub celsius: f64,
}

/// Temperature inputs of hwmon and thermal zones. The list changes only when a driver loads, so the sampler finds
/// the files at start and again after a long interval.
pub struct Sensors {
    files: Vec<(String, PathBuf)>,
}

impl Sensors {
    pub fn find() -> Self {
        let mut files = Vec::new();
        for dir in read_dir_sorted("/sys/class/hwmon") {
            let chip = read_trim(dir.join("name")).unwrap_or_else(|| file_name(&dir));
            for f in read_dir_sorted(&dir) {
                let n = file_name(&f);
                if let Some(id) = n.strip_prefix("temp").and_then(|s| s.strip_suffix("_input")) {
                    let label = read_trim(dir.join(format!("temp{id}_label"))).unwrap_or_else(|| format!("temp{id}"));
                    files.push((format!("{chip} {label}"), f));
                }
            }
        }
        for dir in read_dir_sorted("/sys/class/thermal") {
            if file_name(&dir).starts_with("thermal_zone") {
                let t = read_trim(dir.join("type")).unwrap_or_else(|| file_name(&dir));
                files.push((t, dir.join("temp")));
            }
        }
        Sensors { files }
    }

    pub fn read(&self) -> Vec<Temperature> {
        self.files
            .iter()
            .filter_map(|(name, path)| {
                let milli: i64 = read_trim(path)?.parse().ok()?;
                Some(Temperature {
                    name: name.clone(),
                    celsius: milli as f64 / 1000.0,
                })
            })
            .collect()
    }
}

fn read_dir_sorted(dir: impl AsRef<std::path::Path>) -> Vec<PathBuf> {
    let mut v: Vec<PathBuf> = fs::read_dir(dir).into_iter().flatten().flatten().map(|e| e.path()).collect();
    v.sort();
    v
}

fn file_name(p: &std::path::Path) -> String {
    p.file_name().map(|n| n.to_string_lossy().into_owned()).unwrap_or_default()
}

pub fn read_trim(path: impl AsRef<std::path::Path>) -> Option<String> {
    fs::read_to_string(path).ok().map(|s| s.trim().to_owned())
}

pub fn read_u64(path: &str) -> Option<u64> {
    read_trim(path)?.parse().ok()
}

/// The three load averages of /proc/loadavg.
pub fn load(loadavg: &str) -> Option<[f64; 3]> {
    let mut f = loadavg.split_ascii_whitespace().map(|x| x.parse().ok());
    Some([f.next()??, f.next()??, f.next()??])
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn cpu_times_count_iowait_as_idle() {
        // Fields: user nice system idle iowait irq softirq steal guest guest_nice.
        let stat = "cpu  10 0 5 80 5 0 0 0 3 0\ncpu0 10 0 5 80 5 0 0 0 3 0\nintr 1 2\n";
        let t = cpu_times(stat);
        assert_eq!(t.len(), 2);
        assert_eq!(t[0], CpuTimes { busy: 15, total: 100 });
    }

    #[test]
    fn busy_percent_is_none_without_progress() {
        let a = CpuTimes { busy: 15, total: 100 };
        assert_eq!(busy_percent(&a, &a), None);
        assert_eq!(busy_percent(&a, &CpuTimes { busy: 40, total: 200 }), Some(25.0));
    }
}
