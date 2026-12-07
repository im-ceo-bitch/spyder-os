#![forbid(unsafe_code)]
//! Unprivileged shell selector. Does not change boot partitions or install updates.
use std::{fs,io,os::unix::{fs::FileTypeExt,process::CommandExt},path::Path,process::{Child,Command},thread,time::{Duration,Instant,SystemTime}};
const MODE:&str="/etc/spyder-shell-mode";
const HEARTBEAT:&str="/run/spyder-shell/native-heartbeat";
const NATIVE:&str="/opt/spyder-major-review/bin/spyder-native-shell";
const LEGACY:&str="/usr/local/lib/spyder/launch-shell.sh";
fn candidate(mode:&str,drm:bool,input:bool)->bool{mode.trim()=="native-review"&&drm&&input}
fn has_node(dir:&str,prefix:&str)->bool{fs::read_dir(dir).into_iter().flatten().filter_map(Result::ok).any(|e|e.file_name().to_string_lossy().starts_with(prefix)&&e.metadata().map(|m|m.file_type().is_char_device()).unwrap_or(false))}
fn monitor(child:&mut Child,heartbeat:&Path,first:Duration,stale:Duration)->io::Result<&'static str>{
    let start=Instant::now();let mut last=Instant::now();let mut seen:Option<SystemTime>=None;
    loop{
        if child.try_wait()?.is_some(){return Ok("native process exited");}
        if let Ok(t)=fs::metadata(heartbeat).and_then(|m|m.modified()){
            if seen!=Some(t){seen=Some(t);last=Instant::now();}
        }
        if seen.is_none()&&start.elapsed()>first{return Ok("first frame timeout");}
        if seen.is_some()&&last.elapsed()>stale{return Ok("native heartbeat timeout");}
        thread::sleep(Duration::from_millis(100));
    }
}
fn native(binary:&str,kms:bool){
    let heartbeat=Path::new(HEARTBEAT);
    let _=fs::remove_file("/run/spyder-shell/device-menu-ready");let _=fs::remove_file("/run/spyder-shell/device-menu-visible");
    match fs::remove_file(heartbeat){Ok(())=>{},Err(e)if e.kind()==io::ErrorKind::NotFound=>{},Err(e)=>{eprintln!("SPYDER_ACTIVATION: heartbeat cleanup: {e}");return;}}
    let mut cmd=Command::new(binary);if kms{cmd.arg("--device-review").env("SDL_VIDEODRIVER","KMSDRM").env_remove("LIBGL_ALWAYS_SOFTWARE");}let mut child=match cmd.spawn(){Ok(c)=>c,Err(e)=>{eprintln!("SPYDER_ACTIVATION: spawn failed: {e}");return;}};
    let reason=monitor(&mut child,heartbeat,Duration::from_secs(20),Duration::from_secs(10));
    // Always reap the native process before handing display resources to QML.
    let _=child.kill();let _=child.wait();let _=fs::remove_file(heartbeat);
    let _=fs::remove_file("/run/spyder-shell/device-menu-ready");let _=fs::remove_file("/run/spyder-shell/device-menu-visible");
    eprintln!("SPYDER_ACTIVATION: fallback: {reason:?}");
}
fn main()->std::process::ExitCode{
    let mode=fs::read_to_string(MODE).unwrap_or_default();
    if candidate(&mode,has_node("/dev/dri","card"),has_node("/dev/input","event")){native(NATIVE,true);}
    if mode.trim()=="native-review"&&has_node("/dev","fb0"){native("/opt/spyder-major-review/bin/spyder-framebuffer-shell",false);}
    eprintln!("SPYDER_ACTIVATION: legacy fallback");
    let e=Command::new(LEGACY).env("QT_QPA_FB_FORCE_FULLSCREEN","1").exec();eprintln!("legacy launch failed: {e}");std::process::ExitCode::FAILURE
}
#[cfg(test)]mod tests{use super::*;#[test]fn mode_gate(){assert!(candidate("native-review\n",true,true));for mode in ["legacy","", "native", "auto"]{assert!(!candidate(mode,true,true));}assert!(!candidate("native-review",false,true));assert!(!candidate("native-review",true,false));}#[test]fn timeout(){let mut c=Command::new("/bin/sleep").arg("5").spawn().unwrap();let p=std::env::temp_dir().join(format!("spyder-no-heartbeat-{}",std::process::id()));let _=fs::remove_file(&p);let r=monitor(&mut c,&p,Duration::from_millis(150),Duration::from_secs(1));let _=c.kill();let _=c.wait();assert_eq!(r.unwrap(),"first frame timeout");}#[test]fn exit_is_detected(){let mut c=Command::new("/bin/false").spawn().unwrap();let r=monitor(&mut c,Path::new("/nonexistent"),Duration::from_secs(2),Duration::from_secs(2));assert_eq!(r.unwrap(),"native process exited");}}
