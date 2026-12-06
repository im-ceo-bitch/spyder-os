//! Read-only Linux diagnostics. Presence of a node is not proof of working hardware.
#![forbid(unsafe_code)]
use std::{fs::{self, File}, io::Read, path::{Path, PathBuf}};

const MAX_TEXT: u64 = 16384;
const MAX_ENTRIES: usize = 64;

pub fn quote(s: &str) -> String {
    let mut out = String::from("\"");
    for c in s.chars() {
        match c {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            c if c <= '\u{1f}' => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out.push('"');
    out
}
fn object(fields: &[(&str, String)]) -> String {
    format!("{{{}}}", fields.iter().map(|(k,v)| format!("{}:{}",quote(k),v)).collect::<Vec<_>>().join(","))
}
fn array(rows: Vec<String>) -> String { format!("[{}]", rows.join(",")) }
fn opt(s: Option<String>) -> String { s.as_deref().map(quote).unwrap_or_else(|| "null".into()) }
fn num(n: Option<u64>) -> String { n.map(|v|v.to_string()).unwrap_or_else(||"null".into()) }
fn read(path: &Path) -> Option<String> {
    let mut data = Vec::new();
    File::open(path).ok()?.take(MAX_TEXT+1).read_to_end(&mut data).ok()?;
    if data.len() as u64 > MAX_TEXT { return None; }
    let text = String::from_utf8_lossy(&data).trim_matches(|c: char| c.is_whitespace() || c=='\0').to_owned();
    if text.is_empty() { None } else { Some(text) }
}
fn entries(root: &Path, prefix: &str) -> Option<Vec<PathBuf>> {
    let mut paths = Vec::new();
    // Bound enumeration; an excessive directory is reported unavailable rather than silently truncated.
    for (index, entry) in fs::read_dir(root).ok()?.enumerate() {
        if index >= 4096 { return None; }
        let p = entry.ok()?.path();
        if p.file_name()?.to_string_lossy().starts_with(prefix) { paths.push(p); }
        if paths.len() > MAX_ENTRIES { return None; }
    }
    paths.sort();
    Some(paths)
}
fn id(p: &Path) -> String { p.file_name().map(|x| x.to_string_lossy().into_owned()).unwrap_or_default() }

pub struct Hal { root: PathBuf }
impl Hal {
    pub fn new(root: impl Into<PathBuf>) -> Self { Self { root: root.into() } }
    fn read(&self, rel: &str) -> Option<String> { read(&self.root.join(rel)) }
    fn rows(&self, rel: &str, prefix: &str, attrs: &[&str]) -> String {
        match entries(&self.root.join(rel), prefix) {
            None => "null".into(),
            Some(paths) => array(paths.iter().map(|p| {
                let mut row = vec![("id", quote(&id(p)))];
                for &a in attrs { row.push((a,opt(read(&p.join(a)).map(|s|s.chars().take(512).collect())))); }
                object(&row)
            }).collect()),
        }
    }
    pub fn snapshot(&self) -> String {
        spyder_foundation::LinuxHal::new(self.root.as_path()).snapshot().json()
    }
    pub fn hardware(&self) -> String {
        object(&[
            ("schema", "1".into()),
            ("model",opt(self.read("sys/firmware/devicetree/base/model"))),
            ("drm",self.rows("sys/class/drm","",&["status","modes","enabled"])),
            ("gpu_render_nodes",self.rows("dev/dri","renderD",&[])),
            ("gpu_devfreq",self.rows("sys/class/devfreq","",&["name","cur_freq"])),
            ("framebuffer",self.rows("sys/class/graphics","fb",&["mode","modes"])),
            ("input",self.rows("sys/class/input","event",&["device/name"])),
            ("sensors",self.rows("sys/bus/iio/devices","iio:device",&["name"])),
            ("backlight",self.rows("sys/class/backlight","",&["brightness","max_brightness","actual_brightness"])),
            ("camera",self.rows("sys/class/video4linux","video",&["name"])),
            ("audio",self.rows("sys/class/sound","card",&[])),
            ("thermal",self.rows("sys/class/thermal","thermal_zone",&["type","temp"])),
            ("power",self.rows("sys/class/power_supply","",&["type","status","capacity","health","voltage_now","temp"])),
            ("physical_verified","false".into()),
            ("gpu_acceleration_verified","false".into()),
        ])
    }
    pub fn connectivity(&self) -> String {
        object(&[
            ("schema","1".into()),
            ("wifi",self.rows("sys/class/ieee80211","",&[])),
            ("bluetooth",self.rows("sys/class/bluetooth","hci",&[])),
            ("network_interfaces",self.rows("sys/class/net","",&["operstate","carrier"])),
            ("rfkill",self.rows("sys/class/rfkill","rfkill",&["type","soft","hard"])),
            ("usb_roles",self.rows("sys/class/usb_role","",&["role"])),
            ("modem",self.rows("sys/class/wwan","",&[])),
            ("gnss",self.rows("sys/class/gnss","",&[])),
            ("control",quote("not-migrated")),
        ])
    }
    pub fn processes(&self) -> String {
        let mut rows: Vec<(u64,u32,String)> = Vec::new();
        let iter = match fs::read_dir(self.root.join("proc")) { Ok(v)=>v,Err(_)=>return "null".into() };
        for (i,entry) in iter.enumerate() {
            if i>=4096 { return "null".into(); }
            let p = match entry { Ok(e)=>e.path(),Err(_)=>continue };
            let pid = match id(&p).parse::<u32>() { Ok(v) if v>0=>v,_=>continue };
            let status = match read(&p.join("status")) { Some(v)=>v,None=>continue };
            if let Some((name,rss))=process_status(&status) { rows.push((rss,pid,name)); }
        }
        rows.sort_by(|a,b| b.0.cmp(&a.0).then(a.1.cmp(&b.1)));
        array(rows.into_iter().take(12).map(|(rss,pid,name)|object(&[("pid",pid.to_string()),("name",quote(&name)),("rss_kib",rss.to_string())])).collect())
    }
    pub fn performance(&self) -> String {
        let cpu = self.read("proc/stat").and_then(|text| parse_cpu(&text));
        let (total,idle) = cpu.map(|(a,b)|(Some(a),Some(b))).unwrap_or((None,None));
        object(&[
            ("schema","1".into()),
            ("cpu_total_ticks",num(total)),
            ("cpu_idle_ticks",num(idle)),
            ("cpu_policies",self.rows("sys/devices/system/cpu/cpufreq","policy",&["scaling_cur_freq","scaling_min_freq","scaling_max_freq","scaling_governor"])),
            ("load_average",opt(self.read("proc/loadavg"))),
            ("processes",self.processes()),
            ("memory_pressure",opt(self.read("proc/pressure/memory"))),
            ("cpu_pressure",opt(self.read("proc/pressure/cpu"))),
            ("io_pressure",opt(self.read("proc/pressure/io"))),
            ("sleep_modes",opt(self.read("sys/power/mem_sleep"))),
            ("suspend_success",num(self.read("sys/power/suspend_stats/success").and_then(|s|s.parse().ok()))),
            ("suspend_fail",num(self.read("sys/power/suspend_stats/fail").and_then(|s|s.parse().ok()))),
            ("snapshot",self.snapshot()),
        ])
    }
}
pub fn process_status(text: &str) -> Option<(String,u64)> {
    let name: String = text.lines().find_map(|l|l.strip_prefix("Name:"))?.trim().chars().take(80).collect();
    if name.is_empty() { return None; }
    let mut rss = text.lines().find_map(|l|l.strip_prefix("VmRSS:"))?.split_whitespace();
    let value = rss.next()?.parse().ok()?;
    if rss.next()!=Some("kB") { return None; }
    Some((name,value))
}
/// Linux /proc/stat guest fields are already included in user/nice; don't double count.
pub fn parse_cpu(text: &str) -> Option<(u64,u64)> {
    let mut fields = text.lines().next()?.split_whitespace();
    if fields.next()? != "cpu" { return None; }
    let values: Vec<u64> = fields.take(8).map(str::parse).collect::<Result<_,_>>().ok()?;
    if values.len() < 4 { return None; }
    let total = values.iter().try_fold(0u64, |a,b| a.checked_add(*b))?;
    let idle = values[3].checked_add(*values.get(4).unwrap_or(&0))?;
    Some((total,idle))
}
/// Only compare two samples from the same boot; resets/invalid deltas return None.
pub fn utilization(previous: (u64,u64), current: (u64,u64)) -> Option<f64> {
    let total = current.0.checked_sub(previous.0)?;
    let idle = current.1.checked_sub(previous.1)?;
    if total == 0 || idle > total { return None; }
    Some(100.0*(total-idle) as f64/total as f64)
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test] fn cpu_guest_not_counted() { assert_eq!(parse_cpu("cpu 1 2 3 4 5 6 7 8 100 100\n"),Some((36,9))); }
    #[test] fn cpu_invalid() { assert_eq!(parse_cpu("cpu 1 2 x 4"),None); assert_eq!(parse_cpu("cpu0 1 2 3 4"),None); }
    #[test] fn cpu_delta() { assert_eq!(utilization((100,50),(200,75)),Some(75.0)); assert_eq!(utilization((100,50),(99,50)),None); assert_eq!(utilization((100,50),(100,50)),None); assert_eq!(utilization((100,50),(110,70)),None); }
    #[test] fn process_parser() { assert_eq!(process_status("Name: test\nVmRSS: 123 kB\n"),Some(("test".into(),123))); assert_eq!(process_status("Name: test\nVmRSS: 123 MB"),None); }
    #[test] fn escaping() { assert_eq!(quote("a\n\"\\"),"\"a\\u000a\\\"\\\\\""); }
}
