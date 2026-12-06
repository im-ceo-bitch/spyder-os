use std::{fs,path::{Path,PathBuf},sync::atomic::{AtomicU64,Ordering},os::unix::net::UnixListener,thread};
use spyder_native_hal::Hal;
use spyder_native_runtime::{execute,request,serve,Op};
static NEXT:AtomicU64=AtomicU64::new(0);
struct Fixture(PathBuf);
impl Fixture {
    fn new()->Self {
        let p=std::env::temp_dir().join(format!("spyder-native-{}-{}-{}",std::process::id(),std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos(),NEXT.fetch_add(1,Ordering::Relaxed)));
        fs::create_dir(&p).unwrap(); Self(p)
    }
    fn put(&self,p:&str,value:&str) { let path=self.0.join(p);fs::create_dir_all(path.parent().unwrap()).unwrap();fs::write(path,value).unwrap(); }
    fn root(&self)->&Path { &self.0 }
}
impl Drop for Fixture { fn drop(&mut self){let _=fs::remove_dir_all(&self.0);} }
#[test] fn fixture_hardware_and_missing() {
    let f=Fixture::new();f.put("sys/class/drm/card0-DSI-1/status","connected");f.put("sys/class/drm/card0-DSI-1/modes","1440x2960");
    let s=execute(&Hal::new(f.root()),Op::Hardware);assert!(s.contains("1440x2960"));assert!(s.contains("\"gpu_acceleration_verified\":false"));assert!(s.contains("\"camera\":null"));
}
#[test] fn performance_and_processes() {
    let f=Fixture::new();f.put("proc/stat","cpu 1 2 3 4 5 6 7 8\n");f.put("proc/2/status","Name: example\nVmRSS: 123 kB\n");f.put("proc/meminfo","MemTotal: 1000 kB\nMemAvailable: 250 kB\n");
    let s=execute(&Hal::new(f.root()),Op::Performance);assert!(s.contains("\"cpu_total_ticks\":36"));assert!(s.contains("\"rss_kib\":123"));assert!(s.contains("\"memory_used_kib\":750"));
}
#[test] fn actual_unix_socket_roundtrip() {
    let f=Fixture::new();let path=f.0.join("ipc.sock");let listener=UnixListener::bind(&path).unwrap();let root=f.0.clone();
    let worker=thread::spawn(move||{let (conn,_)=listener.accept().unwrap();conn.set_read_timeout(Some(std::time::Duration::from_secs(3))).unwrap();serve(&Hal::new(root),&conn,&conn).unwrap();});
    let s=request(&path,Op::Capabilities).unwrap();assert!(s.contains("\"runtime\":\"rust-candidate\""));worker.join().unwrap();
}
#[test] fn no_fake_hardware_state() {
    let f=Fixture::new();let s=execute(&Hal::new(f.root()),Op::Connectivity);assert!(s.contains("\"wifi\":null"));assert!(s.contains("\"control\":\"not-migrated\""));
}
