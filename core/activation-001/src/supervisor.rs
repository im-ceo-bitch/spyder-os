#![forbid(unsafe_code)]
//! Unprivileged shell selector. Does not change boot partitions or install updates.
use std::{fs,io,os::unix::{fs::FileTypeExt,process::CommandExt},path::Path,process::{Child,Command},thread,time::{Duration,Instant,SystemTime}};
const MODE:&str="/etc/spyder-shell-mode";
const HEARTBEAT:&str="/run/spyder-shell/native-heartbeat";
const NATIVE:&str="/opt/spyder-major-review/bin/spyder-native-shell";
const LEGACY:&str="/usr/local/lib/spyder/launch-shell.sh";
fn candidate(mode:&str,drm:bool,input:bool)->bool{mode.trim()=="native-review"&&drm&&input}
fn has_node(dir:&str,prefix:&str)->bool{fs::read_dir(dir).into_iter().flatten().filter_map(Result::ok).any(|e|e.file_name().to_string_lossy().starts_with(prefix)&&e.metadata().map(|m|m.file_type().is_char_device()).unwrap_or(false))}
// A display card alone does not establish a GPU backend (bootfb also exposes card0).
fn panfrost_render_node()->bool{fs::read_dir("/sys/class/drm").into_iter().flatten().filter_map(Result::ok).any(|e|{
 let name=e.file_name();let name=name.to_string_lossy();
 name.starts_with("renderD")&&fs::metadata(Path::new("/dev/dri").join(name.as_ref())).map(|m|m.file_type().is_char_device()).unwrap_or(false)&&fs::canonicalize(e.path().join("device/driver")).ok().and_then(|p|p.file_name().map(|n|n=="panfrost")).unwrap_or(false)
})}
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
fn native(binary:&str,kms:bool)->bool{
    let heartbeat=Path::new(HEARTBEAT);
    let _=fs::remove_file("/run/spyder-shell/device-menu-ready");let _=fs::remove_file("/run/spyder-shell/device-menu-visible");
    match fs::remove_file(heartbeat){Ok(())=>{},Err(e)if e.kind()==io::ErrorKind::NotFound=>{},Err(e)=>{eprintln!("SPYDER_ACTIVATION: heartbeat cleanup: {e}");return false;}}
    let mut cmd=Command::new(binary);if kms{cmd.arg("--device-review").env("SDL_VIDEODRIVER","KMSDRM").env_remove("LIBGL_ALWAYS_SOFTWARE");}let mut child=match cmd.spawn(){Ok(c)=>c,Err(e)=>{eprintln!("SPYDER_ACTIVATION: spawn failed: {e}");return true;}};
    let reason=monitor(&mut child,heartbeat,Duration::from_secs(20),Duration::from_secs(10));
    // Always reap the native process before handing display resources to QML.
    let _=child.kill();if let Err(e)=child.wait(){eprintln!("SPYDER_ACTIVATION: cannot reap child: {e}");return false;}let _=fs::remove_file(heartbeat);
    let _=fs::remove_file("/run/spyder-shell/device-menu-ready");let _=fs::remove_file("/run/spyder-shell/device-menu-visible");
    eprintln!("SPYDER_ACTIVATION: fallback: {reason:?}");true
}
fn main()->std::process::ExitCode{
    let mode=fs::read_to_string(MODE).unwrap_or_default();
    if candidate(&mode,has_node("/dev/dri","card")&&panfrost_render_node(),has_node("/dev/input","event"))&&!native(NATIVE,true){return std::process::ExitCode::FAILURE;}
    if mode.trim()=="native-review"&&has_node("/dev","fb0"){for attempt in 0..2{if attempt>0{thread::sleep(Duration::from_secs(2));}if !native("/opt/spyder-major-review/bin/spyder-framebuffer-shell",false){return std::process::ExitCode::FAILURE;}}}
    eprintln!("SPYDER_ACTIVATION: legacy fallback");
    let e=Command::new(LEGACY).env("QT_QPA_FB_FORCE_FULLSCREEN","1").exec();eprintln!("legacy launch failed: {e}");std::process::ExitCode::FAILURE
}
#[cfg(test)]mod tests{use super::*;#[test]fn mode_gate(){assert!(candidate("native-review\n",true,true));for mode in ["legacy","", "native", "auto"]{assert!(!candidate(mode,true,true));}assert!(!candidate("native-review",false,true));assert!(!candidate("native-review",true,false));}#[test]fn timeout(){let mut c=Command::new("/bin/sleep").arg("5").spawn().unwrap();let p=std::env::temp_dir().join(format!("spyder-no-heartbeat-{}",std::process::id()));let _=fs::remove_file(&p);let r=monitor(&mut c,&p,Duration::from_millis(150),Duration::from_secs(1));let _=c.kill();let _=c.wait();assert_eq!(r.unwrap(),"first frame timeout");}#[test]fn exit_is_detected(){let mut c=Command::new("/bin/false").spawn().unwrap();let r=monitor(&mut c,Path::new("/nonexistent"),Duration::from_secs(2),Duration::from_secs(2));assert_eq!(r.unwrap(),"native process exited");}}

#[cfg(test)]mod reliability_tests{use super::*;#[test]fn stale_heartbeat_is_detected(){let p=std::env::temp_dir().join(format!("spyder-stale-heartbeat-{}",std::process::id()));fs::write(&p,b"frame").unwrap();let mut c=Command::new("/bin/sleep").arg("5").spawn().unwrap();let r=monitor(&mut c,&p,Duration::from_secs(2),Duration::from_millis(120));let _=c.kill();let _=c.wait();let _=fs::remove_file(&p);assert_eq!(r.unwrap(),"native heartbeat timeout");}}
