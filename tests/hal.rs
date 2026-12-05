use spyder_foundation::LinuxHal;
use std::{
    fs,
    path::PathBuf,
    time::{SystemTime, UNIX_EPOCH},
};
struct Fixture(PathBuf);
impl Fixture {
    fn new() -> Self {
        let stamp = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let path = std::env::temp_dir().join(format!("spyder-{}-{stamp}", std::process::id()));
        fs::create_dir(&path).unwrap();
        Self(path)
    }
    fn write(&self, name: &str, data: &str) {
        let p = self.0.join(name);
        fs::create_dir_all(p.parent().unwrap()).unwrap();
        fs::write(p, data).unwrap();
    }
}
impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}
#[test]
fn fake_device_snapshot() {
    let f = Fixture::new();
    f.write(
        "proc/meminfo",
        "MemTotal: 4096000 kB\nMemAvailable: 3686400 kB\n",
    );
    f.write("proc/uptime", "123.4 234.5");
    f.write("sys/class/power_supply/usb/type", "USB");
    f.write("sys/class/power_supply/battery/type", "Battery");
    f.write("sys/class/power_supply/battery/capacity", "77");
    f.write("sys/class/power_supply/battery/status", "Discharging");
    f.write("sys/class/thermal/thermal_zone0/temp", "32000");
    f.write("sys/class/thermal/thermal_zone1/temp", "45000");
    f.write("sys/class/thermal/thermal_zone2/temp", "-999999");
    f.write(
        "sys/devices/system/cpu/cpufreq/policy0/scaling_governor",
        "schedutil",
    );
    f.write("sys/power/mem_sleep", "s2idle [deep]");
    let s = LinuxHal::new(&f.0).snapshot();
    assert_eq!(s.memory_used_kib, Some(409600));
    assert_eq!(s.battery_percent, Some(77));
    assert_eq!(s.max_thermal_c, Some(45.0));
    assert_eq!(s.cpu_policies, 1);
    assert_eq!(s.sleep_active.as_deref(), Some("deep"));
    assert_eq!(s.uptime_seconds, Some(123.4));
}
#[test]
fn missing_data_not_zero() {
    let f = Fixture::new();
    let s = LinuxHal::new(&f.0).snapshot();
    assert_eq!(s.memory_used_kib, None);
    assert_eq!(s.battery_percent, None);
    assert_eq!(s.max_thermal_c, None);
    assert_eq!(s.sleep_active, None);
}
