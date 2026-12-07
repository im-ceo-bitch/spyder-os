//! Hardware lifecycle candidate; no partition, PMIC, charging, or firmware writes.
mod input;mod policy;mod power;
use input::Kind;use policy::{Action,Policy};
use std::{fs,io,process::{Command,Stdio},time::{Duration,Instant}};
const STATE:&str="/run/spyder-device/state";const SHELL:&str="spyder-shell.service";
fn text(p:&str)->String{fs::read_to_string(p).unwrap_or_default().trim().to_owned()}
fn snapshot(label:&str){let mut out=format!("event={label}\nkernel={}\nboot_id={}\nuptime={}\n",text("/proc/sys/kernel/osrelease"),text("/proc/sys/kernel/random/boot_id"),text("/proc/uptime"));for e in fs::read_dir("/sys/class/power_supply").into_iter().flatten().flatten().take(16){let p=e.path();for key in ["type","online","status","capacity","health","voltage_now","current_now","temp"]{let value=text(&p.join(key).to_string_lossy());if !value.is_empty(){out.push_str(&format!("{}.{key}={}\n",e.file_name().to_string_lossy(),value.chars().take(80).collect::<String>()));}}}let _=(||->io::Result<()>{use std::io::Write;let mut f=fs::File::create("/var/lib/spyder-device/last.new")?;f.write_all(out.as_bytes())?;f.sync_all()?;fs::rename("/var/lib/spyder-device/last.new","/var/lib/spyder-device/last.txt")?;fs::File::open("/var/lib/spyder-device")?.sync_all()})();}
fn status(s:&str){eprintln!("SPYDER_DEVICE: state={s}");snapshot(s);let tmp="/run/spyder-device/state.new";if fs::write(tmp,s).and_then(|_|fs::rename(tmp,STATE)).is_err(){eprintln!("device state unavailable");}}
fn systemctl(action:&str,unit:Option<&str>)->bool{let mut c=Command::new("/usr/bin/systemctl");c.arg(action);if let Some(u)=unit{c.arg(u);}c.stdin(Stdio::null()).status().map(|s|s.success()).unwrap_or(false)}
fn blank(value:&str)->io::Result<()>{fs::write("/sys/class/graphics/fb0/blank",value)}
fn wake(p:&mut Policy){let was_dark=text(STATE)=="screen-dark";let result=blank("0\n");if result.is_err()&&!was_dark{eprintln!("unblank request failed: {result:?}");}if !systemctl("start",Some(SHELL)){p.off=true;status("wake-failed");return;}p.off=false;if result.is_err()&&!was_dark{status("wake-display-unverified");}else{status("awake");}}
fn screen_off(p:&mut Policy){
 // Only attempt with an observed local power key; stop the shell to halt rendering and sampling.
 if !p.wake_seen||p.off{return;}
 let native=menu_visible();
 match blank("4\n"){
 Ok(())=>{if systemctl("stop",Some(SHELL))&&blank("4\n").is_ok(){p.off=true;status("blank-requested");}else{wake(p);if !p.off{status("display-stop-failed");}}},
 Err(e)=>{eprintln!("panel blank unavailable: {e}");if native{p.off=true;status("screen-dark");}else{status("panel-blank-unavailable");}}
 }
}
fn volume(up:bool){ // No arbitrary ALSA writes: one enumerated card, playback control only.
 let cards:Vec<_>=fs::read_dir("/sys/class/sound").into_iter().flatten().flatten().filter_map(|e|{let name=e.file_name().to_string_lossy().into_owned();name.strip_prefix("card")?.parse::<u32>().ok()}).collect();if cards.len()!=1{return;}
 let card=cards[0].to_string();for control in ["Master","Speaker","Headphone","PCM"]{let out=Command::new("/usr/bin/amixer").args(["-c",&card,"sget",control]).output();if out.map(|o|o.status.success()&&String::from_utf8_lossy(&o.stdout).lines().any(|l|l.contains("Capabilities:")&&l.contains("pvolume"))).unwrap_or(false){let _=Command::new("/usr/bin/amixer").args(["-q","-c",&card,"sset",control,if up{"5%+"}else{"5%-"}]).status();break;}}
}
fn fresh(path:&str)->bool{fs::metadata(path).and_then(|m|m.modified()).and_then(|t|t.elapsed().map_err(io::Error::other)).map(|a|a<Duration::from_secs(4)).unwrap_or(false)}
fn menu_visible()->bool{fresh("/run/spyder-shell/device-menu-ready")}
fn power_action_allowed(a:Action)->bool {
 let release=text("/proc/sys/kernel/osrelease");
 if release.is_empty(){return false;}
 let name=if a==Action::PowerOff{"poweroff-approved"}else{"reboot-approved"};
 text(&format!("/etc/spyder-device/{name}"))==format!("tested:{release}")
}
fn action(a:Action,p:&mut Policy){match a{Action::None=>{},Action::ScreenOff=>screen_off(p),Action::ScreenOn=>wake(p),Action::Menu=>{if menu_visible(){status("menu")}else{p.menu=None;status("menu-unavailable");}},Action::SelectOff=>status("menu-off"),Action::SelectRestart=>status("menu-restart"),Action::Cancel=>status("awake"),Action::PowerOff|Action::Restart=>{if menu_visible()&&fresh("/run/spyder-shell/device-menu-visible")&&text("/run/spyder-shell/device-menu-visible")==(if a==Action::PowerOff{"menu-off"}else{"menu-restart"}){if !power_action_allowed(a){status("power-action-unverified");eprintln!("SPYDER_DEVICE: power action blocked pending kernel acceptance: {a:?}");return;}status(if a==Action::PowerOff{"poweroff-requested"}else{"reboot-requested"});if !systemctl(if a==Action::PowerOff{"poweroff"}else{"reboot"},None){status("power-action-failed");eprintln!("SPYDER_DEVICE: orderly power action failed");}}else{status("menu-unavailable");}},Action::Diagnostics=>{status("diagnostics");},Action::VolumeUp=>volume(true),Action::VolumeDown=>volume(false)}}
fn deep_allowed()->bool{
 // Explicit opt-in only after a physical suspend/resume test for this kernel. BOOT 022 is not approved.
 let approval=text("/etc/spyder-device/suspend-approved");let release=text("/proc/sys/kernel/osrelease");if release.is_empty()||release.contains("spyder-minimal-022")||approval!=format!("tested:{release}"){return false;}
 if !text("/sys/power/state").split_whitespace().any(|v|v=="mem")||!text("/sys/power/mem_sleep").split_whitespace().any(|v|v=="[deep]"){return false;}
 let battery=fs::read_dir("/sys/class/power_supply").into_iter().flatten().flatten().filter(|e|text(&e.path().join("type").to_string_lossy())=="Battery").any(|e|{let p=e.path();power::battery_allows_suspend(text(&p.join("capacity").to_string_lossy()).parse().ok(),text(&p.join("temp").to_string_lossy()).parse().ok(),&text(&p.join("health").to_string_lossy()))});
 let wake=fs::read_dir("/sys/class/input").into_iter().flatten().flatten().any(|e|{let d=e.path().join("device");matches!(text(&d.join("name").to_string_lossy()).as_str(),"gpio-keys"|"gpio_keys")&&d.canonicalize().ok().map(|p|p.ancestors().any(|a|text(&a.join("power/wakeup").to_string_lossy())=="enabled")).unwrap_or(false)});battery&&wake
}
fn power_signature()->String{let mut values:Vec<_>=fs::read_dir("/sys/class/power_supply").into_iter().flatten().flatten().take(16).map(|e|format!("{}:{}:{}",e.file_name().to_string_lossy(),text(&e.path().join("online").to_string_lossy()),text(&e.path().join("status").to_string_lossy()))).collect();values.sort();values.join(";")}
fn main()->io::Result<()>{if std::env::args().nth(1).as_deref()==Some("--probe"){for d in input::discover(){println!("{:?} {}",d.kind,d.name);}println!("deep_suspend_approved={}",deep_allowed());return Ok(());}let started=Instant::now();let mut p=Policy::default();let mut ds=input::discover();let mut next_scan=Instant::now()+Duration::from_secs(10);let mut off_since=None;let mut attempted=false;let mut resume_event=text("/run/spyder-device/resume-event");let mut power=power_signature();let mut power_scan=Instant::now();let idle=text("/etc/spyder-device/idle-seconds").parse::<u64>().unwrap_or(60).min(3600);let old=text("/var/lib/spyder-device/last.txt");let boot=text("/proc/sys/kernel/random/boot_id");if !old.is_empty()&&!boot.is_empty()&&!old.lines().any(|l|l==format!("boot_id={boot}")){let _=fs::copy("/var/lib/spyder-device/last.txt","/var/lib/spyder-device/previous-boot.txt");}let _=blank("0\n");status("awake");let _=Command::new("/usr/bin/systemctl").args(["--no-block","start",SHELL]).status();eprintln!("SPYDER_DEVICE: started; deep_allowed={}",deep_allowed());
 loop{let resume=text("/run/spyder-device/resume-event");if !resume.is_empty()&&resume!=resume_event{resume_event=resume;if p.off&&attempted{status("resume-hook-observed");wake(&mut p);p.reset_input();}}let now=started.elapsed().as_millis().min(u64::MAX as u128) as u64;let a=p.expire(now);action(a,&mut p);
 if ds.iter().any(|d|d.kind==Kind::Keys)&&p.idle(now,idle){screen_off(&mut p);p.last_activity=now;}
 if p.off{let since=off_since.get_or_insert(Instant::now());if !attempted&&text(STATE)=="blank-requested"&&since.elapsed()>=Duration::from_secs(30)&&deep_allowed(){attempted=true;status("suspend-requested");if !systemctl("suspend",None){status("blank-requested");eprintln!("SPYDER_DEVICE: suspend request failed");}}}else{off_since=None;attempted=false;}
 if ds.is_empty()&&Instant::now()>=next_scan{ds=input::discover();next_scan=Instant::now()+Duration::from_secs(10);}
 if power_scan.elapsed()>=Duration::from_secs(5){let v=power_signature();if v!=power{snapshot("power-source-changed");eprintln!("SPYDER_DEVICE: power source changed");power=v;}power_scan=Instant::now();}
 let ready=match input::wait(&ds,if p.off && p.menu.is_none() { 3000 } else { 1000 }){Ok(v)=>v,Err(e)if e.kind()==io::ErrorKind::Interrupted=>continue,Err(e)=>return Err(e)};
 let mut lost=false;for idx in ready{let kind=ds[idx].kind;match input::drain(&mut ds[idx].file){Ok(events)=>for e in events{let t=started.elapsed().as_millis().min(u64::MAX as u128) as u64;if e.kind==0&&e.code==3{p.reset_input();if p.off{wake(&mut p);}status("input-resync");lost=true;break;}if kind==Kind::Keys&&e.kind==1{let a=p.key(e.code,e.value,t);action(a,&mut p);}else if kind==Kind::Touch&&matches!(e.kind,1|3)&&!p.off{p.last_activity=t;}},Err(e)=>{eprintln!("input disconnected: {e}");lost=true;}}}
 if lost{if p.off{wake(&mut p);}p.reset_input();ds=input::discover();next_scan=Instant::now()+Duration::from_secs(10);}
 // A device node may appear later, even with other input nodes already present.
 if Instant::now()>=next_scan&&!p.off&&p.menu.is_none(){let found=input::discover();if found.iter().map(|d|&d.name).collect::<Vec<_>>()!=ds.iter().map(|d|&d.name).collect::<Vec<_>>(){p.reset_input();ds=found;}next_scan=Instant::now()+Duration::from_secs(10);}
 }
}
