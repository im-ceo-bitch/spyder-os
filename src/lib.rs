//! Shared Spyder/Spector foundation: read-only Linux HAL and pure power policy.
use std::fs;
use std::path::{Path, PathBuf};

#[derive(Debug, Default, PartialEq)]
pub struct Snapshot {
    pub memory_total_kib: Option<u64>,
    pub memory_used_kib: Option<u64>,
    pub battery_percent: Option<u64>,
    pub battery_status: Option<String>,
    pub max_thermal_c: Option<f64>,
    pub thermal_zones: usize,
    pub cpu_policies: usize,
    pub cpu_idle_driver: Option<String>,
    pub sleep_modes: Option<String>,
    pub sleep_active: Option<String>,
    pub uptime_seconds: Option<f64>,
}

#[derive(Debug)]
pub struct LinuxHal {
    root: PathBuf,
}

impl LinuxHal {
    pub fn new(root: impl Into<PathBuf>) -> Self {
        Self { root: root.into() }
    }

    fn read(&self, path: &str) -> Option<String> {
        read_text(self.root.join(path))
    }

    fn entries(&self, path: &str, prefix: &str) -> Vec<PathBuf> {
        let mut entries: Vec<_> = fs::read_dir(self.root.join(path))
            .into_iter()
            .flatten()
            .filter_map(Result::ok)
            .filter(|e| e.file_name().to_string_lossy().starts_with(prefix))
            .map(|e| e.path())
            .collect();
        entries.sort();
        entries
    }

    pub fn snapshot(&self) -> Snapshot {
        let mem = self.read("proc/meminfo").unwrap_or_default();
        let (total, used) = memory(&mem);
        let mut battery_percent = None;
        let mut battery_status = None;
        for path in self.entries("sys/class/power_supply", "") {
            if read_text(path.join("type")).as_deref() != Some("Battery") {
                continue;
            }
            if read_text(path.join("present")).as_deref() == Some("0") {
                continue;
            }
            battery_percent = read_text(path.join("capacity"))
                .and_then(|s| s.parse::<u64>().ok())
                .filter(|v| *v <= 100);
            battery_status = read_text(path.join("status"));
            break;
        }
        let zones = self.entries("sys/class/thermal", "thermal_zone");
        let max_thermal_c = zones
            .iter()
            .filter_map(|p| read_text(p.join("temp")))
            .filter_map(|s| s.parse::<i64>().ok())
            .filter(|v| (-40_000..=150_000).contains(v))
            .map(|v| v as f64 / 1000.0)
            .reduce(f64::max);
        let sleep_modes = self.read("sys/power/mem_sleep");
        let sleep_active = sleep_modes.as_deref().and_then(active_sleep);
        Snapshot {
            memory_total_kib: total,
            memory_used_kib: used,
            battery_percent,
            battery_status,
            max_thermal_c,
            thermal_zones: zones.len(),
            cpu_policies: self
                .entries("sys/devices/system/cpu/cpufreq", "policy")
                .len(),
            cpu_idle_driver: self.read("sys/devices/system/cpu/cpuidle/current_driver"),
            sleep_modes,
            sleep_active,
            uptime_seconds: self
                .read("proc/uptime")
                .and_then(|s| s.split_whitespace().next()?.parse::<f64>().ok())
                .filter(|v| v.is_finite() && *v >= 0.0),
        }
    }
}

fn read_text(path: impl AsRef<Path>) -> Option<String> {
    let s = fs::read_to_string(path).ok()?;
    let s = s.trim();
    (!s.is_empty()).then(|| s.to_owned())
}

pub fn memory(text: &str) -> (Option<u64>, Option<u64>) {
    fn field(text: &str, key: &str) -> Option<u64> {
        text.lines().find_map(|line| {
            let (k, val) = line.split_once(':')?;
            if k != key {
                return None;
            }
            let mut parts = val.split_whitespace();
            let n = parts.next()?.parse().ok()?;
            (parts.next() == Some("kB")).then_some(n)
        })
    }
    let total = field(text, "MemTotal");
    let available = field(text, "MemAvailable");
    let used = total.zip(available).and_then(|(t, a)| t.checked_sub(a));
    (total, used)
}

pub fn active_sleep(text: &str) -> Option<String> {
    text.split_whitespace().find_map(|v| {
        let mode = v.strip_prefix('[')?.strip_suffix(']')?;
        (!mode.is_empty()).then(|| mode.to_owned())
    })
}

/// Recommendation only; the kernel remains responsible for thermal protection.
/// Conservative preliminary thresholds, not calibrated to any specific sensor.
#[derive(Debug, PartialEq, Eq)]
pub enum Advisory {
    Unknown,
    Balanced,
    Conserve,
    ThermalLimit,
}
impl Advisory {
    pub fn label(&self) -> &'static str {
        match self {
            Self::Unknown => "unknown",
            Self::Balanced => "balanced",
            Self::Conserve => "conserve",
            Self::ThermalLimit => "thermal-limit",
        }
    }
}
pub fn advisory(s: &Snapshot) -> Advisory {
    if s.max_thermal_c.is_some_and(|v| v.is_finite() && v >= 75.0) {
        return Advisory::ThermalLimit;
    }
    if s.max_thermal_c.is_some_and(|v| v.is_finite() && v >= 60.0)
        || s.battery_percent.is_some_and(|v| v <= 15)
    {
        return Advisory::Conserve;
    }
    if s.max_thermal_c.is_none() || s.battery_percent.is_none() {
        Advisory::Unknown
    } else {
        Advisory::Balanced
    }
}

fn quote(s: &str) -> String {
    let mut out = String::from("\"");
    for c in s.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            c if c <= '\u{001f}' => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out.push('"');
    out
}
fn optional<T: std::fmt::Display>(v: Option<T>) -> String {
    v.map(|v| v.to_string())
        .unwrap_or_else(|| "null".to_owned())
}
fn optional_string(v: Option<&str>) -> String {
    v.map(quote).unwrap_or_else(|| "null".to_owned())
}
impl Snapshot {
    pub fn json(&self) -> String {
        let fields = [
            ("schema", "1".to_owned()),
            ("memory_total_kib", optional(self.memory_total_kib)),
            ("memory_used_kib", optional(self.memory_used_kib)),
            ("battery_percent", optional(self.battery_percent)),
            (
                "battery_status",
                optional_string(self.battery_status.as_deref()),
            ),
            (
                "max_thermal_c",
                optional(self.max_thermal_c.filter(|v| v.is_finite())),
            ),
            ("thermal_zones", self.thermal_zones.to_string()),
            ("cpu_policies", self.cpu_policies.to_string()),
            (
                "cpu_idle_driver",
                optional_string(self.cpu_idle_driver.as_deref()),
            ),
            ("sleep_modes", optional_string(self.sleep_modes.as_deref())),
            (
                "sleep_active",
                optional_string(self.sleep_active.as_deref()),
            ),
            (
                "uptime_seconds",
                optional(self.uptime_seconds.filter(|v| v.is_finite())),
            ),
            ("advisory", quote(advisory(self).label())),
        ];
        let body = fields
            .iter()
            .map(|(k, v)| format!("{}:{}", quote(k), v))
            .collect::<Vec<_>>()
            .join(",");
        format!("{{{body}}}")
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn memory_uses_available() {
        assert_eq!(
            memory("MemTotal: 4096 kB\nMemAvailable: 1024 kB\n"),
            (Some(4096), Some(3072))
        );
        assert_eq!(
            memory("MemTotal: 1 kB\nMemAvailable: 2 kB"),
            (Some(1), None)
        );
        assert_eq!(memory("MemTotal: 4 kB\nMemFree: 2 kB"), (Some(4), None));
    }
    #[test]
    fn sleep_selection() {
        assert_eq!(active_sleep("s2idle [deep]"), Some("deep".into()));
        assert_eq!(active_sleep("s2idle deep"), None);
    }
    #[test]
    fn conservative_policy() {
        let mut s = Snapshot::default();
        assert_eq!(advisory(&s), Advisory::Unknown);
        s.max_thermal_c = Some(40.0);
        s.battery_percent = Some(50);
        assert_eq!(advisory(&s), Advisory::Balanced);
        s.battery_percent = Some(10);
        assert_eq!(advisory(&s), Advisory::Conserve);
        s.max_thermal_c = Some(80.0);
        assert_eq!(advisory(&s), Advisory::ThermalLimit);
    }
    #[test]
    fn json_null_and_escaping() {
        assert!(Snapshot::default()
            .json()
            .contains("\"memory_used_kib\":null"));
        assert_eq!(quote("a\n\"\\"), "\"a\\u000a\\\"\\\\\"");
    }
}
