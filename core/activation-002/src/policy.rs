//! Pure button/idle policy. All destructive actions require a separate confirmation.
#[derive(Debug,Clone,Copy,PartialEq,Eq)]pub enum Action{None,ScreenOff,ScreenOn,Menu,SelectOff,SelectRestart,Cancel,PowerOff,Restart,Diagnostics,VolumeUp,VolumeDown}
#[derive(Default)]pub struct Policy{pub off:bool,pub wake_seen:bool,pub menu:Option<(u64,Option<bool>)>,pressed:Option<u64>,pub last_activity:u64}
impl Policy{
 pub fn expire(&mut self,now:u64)->Action{if self.menu.map(|(t,_)|now>=t).unwrap_or(false){self.menu=None;self.pressed=None;return Action::Cancel;}Action::None}
 pub fn key(&mut self,code:u16,value:i32,now:u64)->Action{
 if !matches!(value,0|1){return Action::None;}if self.expire(now)==Action::Cancel{self.pressed=None;return Action::Cancel;}self.last_activity=now;
 if code==116&&value==1{self.pressed=Some(now);self.wake_seen=true;return Action::None;}
 if code==116&&value==0{let Some(start)=self.pressed.take()else{return Action::None};if self.off{return Action::ScreenOn;}if let Some((_,choice))=self.menu.take(){return match choice{Some(true)=>Action::PowerOff,Some(false)=>Action::Restart,None=>Action::Cancel};}if now.saturating_sub(start)>=1500{self.menu=Some((now.saturating_add(15000),None));return Action::Menu;}return Action::ScreenOff;}
 if value!=1||self.off{return Action::None;}
 if let Some((deadline,_))=self.menu{match code{115=>{self.menu=Some((deadline,Some(false)));return Action::SelectRestart;},114=>{self.menu=Some((deadline,Some(true)));return Action::SelectOff;},212|582|703=>{self.menu=None;return Action::Cancel;},_=>return Action::None,}}
 match code{115=>Action::VolumeUp,114=>Action::VolumeDown,212|582|703=>Action::Diagnostics,_=>Action::None}
 }
 pub fn idle(&self,now:u64,seconds:u64)->bool{seconds>0&&self.wake_seen&&!self.off&&self.menu.is_none()&&self.pressed.is_none()&&now.saturating_sub(self.last_activity)>=seconds.saturating_mul(1000)}
 pub fn reset_input(&mut self){self.pressed=None;self.menu=None;self.wake_seen=false;}
}
#[cfg(test)]mod tests{use super::*;#[test]fn short_press(){let mut p=Policy::default();assert_eq!(p.key(116,0,20),Action::None);p.key(116,1,100);assert_eq!(p.key(116,0,200),Action::ScreenOff);p.off=true;p.key(116,1,300);assert_eq!(p.key(116,0,400),Action::ScreenOn);}#[test]fn confirm(){let mut p=Policy::default();p.key(116,1,0);assert_eq!(p.key(116,0,1600),Action::Menu);assert_eq!(p.key(115,1,1700),Action::SelectRestart);p.key(116,1,1800);assert_eq!(p.key(116,0,1850),Action::Restart);}#[test]fn expiry_and_repeat(){let mut p=Policy::default();p.key(116,1,0);p.key(116,0,1600);assert_eq!(p.key(114,2,1700),Action::None);assert_eq!(p.expire(16600),Action::Cancel);assert_eq!(p.key(212,1,17000),Action::Diagnostics);}#[test]fn idle_gate(){let mut p=Policy::default();assert!(!p.idle(100000,60));p.key(116,1,100);p.key(116,0,200);assert!(!p.idle(60199,60));assert!(p.idle(60200,60));p.reset_input();assert!(!p.idle(100000,60));}}

#[cfg(test)] mod hardware003_tests { use super::*; #[test] fn observed_bixby(){ let mut p=Policy::default(); assert_eq!(p.key(703,1,10),Action::Diagnostics); p.key(116,1,100); assert_eq!(p.key(116,0,1700),Action::Menu); assert_eq!(p.key(703,1,1800),Action::Cancel); } }

#[cfg(test)] mod stability_tests {use super::*;#[test]fn expired_confirmation_is_not_poweroff(){let mut p=Policy::default();p.key(116,1,0);p.key(116,0,1600);p.key(114,1,1700);p.key(116,1,16500);assert_eq!(p.expire(16600),Action::Cancel);assert_eq!(p.key(116,0,16601),Action::None);}#[test]fn invalid_event_ignored(){let mut p=Policy::default();assert_eq!(p.key(116,-1,10),Action::None);assert!(!p.wake_seen);}}
