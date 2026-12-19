//! System values from /proc and /sys. Each read is one open and one read of a small text file.

use serde::Serialize;
use std::fs;
use std::path::PathBuf;

#[derive(Clone, Debug, Default, PartialEq)]
pub struct CpuTimes {
    pub busy: u64,
    pub total: u64,
    /// user, nice, system, idle, iowait, irq, softirq, steal (fewer on old kernels).
    pub modes: Vec<u64>,
}

/// Share of the CPU time in each mode between two readings, in percent. idle is not listed.
#[derive(Clone, Debug, Default, PartialEq, Serialize)]
pub struct CpuModes {
    pub user: f64,
    pub nice: f64,
    pub system: f64,
    pub iowait: f64,
    pub irq: f64,
    pub softirq: f64,
    pub steal: f64,
}

pub fn modes_percent(prev: &CpuTimes, now: &CpuTimes) -> Option<CpuModes> {
    let total = now.total.checked_sub(prev.total).filter(|&t| t > 0)? as f64;
    let share = |i: usize| -> Option<f64> {
        let (a, b) = (
            prev.modes.get(i).copied().unwrap_or(0),
            now.modes.get(i).copied().unwrap_or(0),
        );
        Some(100.0 * b.checked_sub(a)? as f64 / total)
    };
    Some(CpuModes {
        user: share(0)?,
        nice: share(1)?,
        system: share(2)?,
        iowait: share(4)?,
        irq: share(5)?,
        softirq: share(6)?,
        steal: share(7)?,
    })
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
            modes: v,
        });
    }
    out
}

/// System-wide event counters of /proc/stat.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct StatCounters {
    pub interrupts: Option<u64>,
    pub softirqs: Option<u64>,
    pub context_switches: Option<u64>,
}

/// The first number of the "intr", "softirq" and "ctxt" lines: the totals over all interrupts or softirqs
/// (proc_stat(5), man-pages 6.20).
pub fn stat_counters(stat: &str) -> StatCounters {
    let first = |rest: &str| rest.split_ascii_whitespace().next().and_then(|x| x.parse().ok());
    let mut c = StatCounters::default();
    for line in stat.lines() {
        if let Some(rest) = line.strip_prefix("intr ") {
            c.interrupts = first(rest);
        } else if let Some(rest) = line.strip_prefix("softirq ") {
            c.softirqs = first(rest);
        } else if let Some(rest) = line.strip_prefix("ctxt ") {
            c.context_switches = first(rest);
        }
    }
    c
}

/// Counters of one block device in /proc/diskstats. A sector in this file is 512 bytes for every device.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct DiskCounters {
    pub reads: u64,
    pub sectors_read: u64,
    pub writes: u64,
    pub sectors_written: u64,
    /// Time with at least one request in progress, in ms.
    pub io_ms: u64,
}

/// Counters of the devices in `names`, in the order of the file. After the major number, the minor number and the
/// name, the fields are: reads, reads merged, sectors read, ms reading, writes, writes merged, sectors written,
/// ms writing, requests in progress, ms doing I/O, and more.
pub fn diskstats(text: &str, names: &[String]) -> Vec<(String, DiskCounters)> {
    let mut out = Vec::new();
    for line in text.lines() {
        let mut f = line.split_ascii_whitespace().skip(2);
        let Some(name) = f.next() else { continue };
        if !names.iter().any(|n| n == name) {
            continue;
        }
        let v: Vec<u64> = f.take(10).map(|x| x.parse().unwrap_or(0)).collect();
        if v.len() < 10 {
            continue;
        }
        out.push((
            name.to_owned(),
            DiskCounters {
                reads: v[0],
                sectors_read: v[2],
                writes: v[4],
                sectors_written: v[6],
                io_ms: v[9],
            },
        ));
    }
    out
}

/// Whole block devices: the entries of /sys/block, without loop and RAM devices and without the names that match a
/// pattern of `exclude`. Partitions are not in /sys/block.
pub fn block_devices(exclude: &[String]) -> Vec<String> {
    read_dir_sorted("/sys/block")
        .iter()
        .map(|p| file_name(p))
        .filter(|n| !n.starts_with("loop") && !n.starts_with("ram") && !crate::glob::any(exclude, n))
        .collect()
}

/// Rate per second of a counter between two readings, or None if the counter went down.
pub fn per_second(prev: u64, now: u64, seconds: f64) -> Option<f64> {
    if seconds <= 0.0 {
        return None;
    }
    Some(now.checked_sub(prev)? as f64 / seconds)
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
    pub swap_total_kib: Option<u64>,
    pub swap_free_kib: Option<u64>,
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
            "SwapTotal:" => m.swap_total_kib = Some(v),
            "SwapFree:" => m.swap_free_kib = Some(v),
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
    /// No sensor: for a disabled system section, so that nothing is read.
    pub fn none() -> Self {
        Sensors { files: Vec::new() }
    }

    /// The sensors whose names match no pattern of `exclude`.
    pub fn find(exclude: &[String]) -> Self {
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
        files.retain(|(name, _)| !crate::glob::any(exclude, name));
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
/// Runnable and all processes (threads included): the fourth field "R/T" of /proc/loadavg.
pub fn processes(loadavg: &str) -> Option<(u64, u64)> {
    let (r, t) = loadavg.split_ascii_whitespace().nth(3)?.split_once('/')?;
    Some((r.parse().ok()?, t.parse().ok()?))
}

/// Size and space for unprivileged users of the file system of `path`, in bytes (statvfs(3)).
pub fn filesystem(path: &str) -> Option<(u64, u64)> {
    let c = std::ffi::CString::new(path).ok()?;
    // SAFETY: statvfs is plain data; the call fills it, and the result is checked.
    let mut st: libc::statvfs = unsafe { std::mem::zeroed() };
    if unsafe { libc::statvfs(c.as_ptr(), &mut st) } != 0 {
        return None;
    }
    let frsize = st.f_frsize as u64;
    Some((st.f_blocks as u64 * frsize, st.f_bavail as u64 * frsize))
}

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
        assert_eq!((t[0].busy, t[0].total), (15, 100));
    }

    #[test]
    fn stat_counters_read_the_first_number_of_each_line() {
        let stat = "cpu  1 2 3 4 5 6 7 8 0 0\nintr 1000 5 0 7\nctxt 2000\nbtime 1\nsoftirq 300 1 2\n";
        let c = stat_counters(stat);
        assert_eq!(
            (c.interrupts, c.softirqs, c.context_switches),
            (Some(1000), Some(300), Some(2000))
        );
    }

    #[test]
    fn diskstats_keeps_the_named_devices_only() {
        // Line format of Linux 5.5 and later: 17 numbers after the name.
        let text = "   8       0 sda 10 1 200 3 20 2 400 5 0 60 70 0 0 0 0 0 0\n   8       1 sda1 9 0 180 3 19 0 380 5 0 55 60 0 0 0 0 0 0\n";
        let d = diskstats(text, &["sda".to_string()]);
        let want = DiskCounters {
            reads: 10,
            sectors_read: 200,
            writes: 20,
            sectors_written: 400,
            io_ms: 60,
        };
        assert_eq!(d, vec![("sda".to_string(), want)]);
    }

    #[test]
    fn busy_percent_is_none_without_progress() {
        let a = CpuTimes {
            busy: 15,
            total: 100,
            modes: vec![10, 0, 5, 80, 5, 0, 0, 0],
        };
        assert_eq!(busy_percent(&a, &a), None);
        // 100 more ticks: user 10, system 5, softirq 10, idle 75.
        let b = CpuTimes {
            busy: 40,
            total: 200,
            modes: vec![20, 0, 10, 155, 5, 0, 10, 0],
        };
        assert_eq!(busy_percent(&a, &b), Some(25.0));
        let m = modes_percent(&a, &b).unwrap();
        assert_eq!((m.user, m.system, m.softirq, m.iowait), (10.0, 5.0, 10.0, 0.0));
    }

    #[test]
    fn memory_swap_and_processes() {
        let m = memory("MemTotal: 100 kB\nMemAvailable: 40 kB\nSwapTotal: 50 kB\nSwapFree: 30 kB\n");
        assert_eq!((m.swap_total_kib, m.swap_free_kib), (Some(50), Some(30)));
        assert_eq!(processes("0.10 0.20 0.30 3/412 9876"), Some((3, 412)));
    }
}
