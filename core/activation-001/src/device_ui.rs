//! Root-owned lifecycle state is read-only for the graphical shell.
use std::{fs,path::Path,time::{Duration,Instant,SystemTime}};
use spyder_experience::shell::{App,Shell,Screen};
use crate::scene::{self,Draw,Frame,Rect,rgba};
#[derive(Default)]pub struct DeviceUi{pub state:String,seen:Option<SystemTime>,ready:Option<Instant>}
impl DeviceUi{
 pub fn poll(&mut self,sh:&mut Shell,t:f32)->bool{let path=Path::new("/run/spyder-device/state");let stamp=fs::metadata(path).and_then(|m|m.modified()).ok();if stamp==self.seen{return false;}self.seen=stamp;let old=self.state.clone();self.state=fs::read_to_string(path).unwrap_or_default().trim().to_owned();if self.state=="diagnostics"{if sh.screen==Screen::App(App::System){sh.home();}else{sh.open(App::System,t);}}if self.state=="awake"&&matches!(old.as_str(),"screen-dark"|"blank-requested"|"suspend-requested"|"wake-failed"){sh.lock();}if self.dark()||self.menu(){sh.cancel(t);}true}
 pub fn dark(&self)->bool{matches!(self.state.as_str(),"screen-dark"|"blank-requested"|"suspend-requested"|"wake-failed")}
 pub fn menu(&self)->bool{matches!(self.state.as_str(),"menu"|"menu-off"|"menu-restart")}
 pub fn frame(&self,sh:&Shell,clock:&str)->Frame{if self.dark(){let mut f=Frame::default();f.base.push(Draw::Panel{rect:Rect::new(0.,0.,scene::W,scene::H),radius:0.,color:rgba(0,0,0,1.),blur:false});return f;}
 let mut f=scene::build(sh,clock);if self.state=="power-action-unverified"{f.overlay.push(Draw::Panel{rect:Rect::new(10.,630.,340.,60.),radius:12.,color:rgba(20,20,20,0.95),blur:false});f.overlay.push(Draw::Text{x:20.,y:645.,size:13.,text:"Power action not verified".into(),color:rgba(255,255,255,1.)});}if self.menu(){let white=rgba(255,255,255,1.);f.overlay.push(Draw::Panel{rect:Rect::new(0.,0.,scene::W,scene::H),radius:0.,color:rgba(0,0,0,0.92),blur:false});let mut add=|y,size,text:&str|f.overlay.push(Draw::Text{x:24.,y,size,text:text.into(),color:white});
 add(100.,30.,"Power options");add(185.,18.,if self.state=="menu-restart"{"[Selected] Restart"}else{"Volume +: Restart"});add(255.,18.,if self.state=="menu-off"{"[Selected] Power off"}else{"Volume -: Power off"});add(380.,16.,"Power: confirm selection");add(425.,16.,"Bixby: cancel");add(480.,13.,"Closes automatically in 15 sec");}f}
 pub fn presented(&mut self){if self.menu(){let _=fs::write("/run/spyder-shell/device-menu-visible",self.state.as_bytes());}else{let _=fs::remove_file("/run/spyder-shell/device-menu-visible");}}
 pub fn heartbeat(&mut self){if self.ready.map(|t|t.elapsed()<Duration::from_secs(1)).unwrap_or(false){return;}self.ready=Some(Instant::now());let _=fs::write("/run/spyder-shell/device-menu-ready",b"ready\n");}
}
