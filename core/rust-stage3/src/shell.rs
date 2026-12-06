use crate::{motion::{Motion,unit},sensors::{Parallax,Tilt},diagnostics::Metrics};
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum App { Settings,System,Files,Security }
impl App { pub const ALL:[Self;4]=[Self::Settings,Self::System,Self::Files,Self::Security]; pub fn title(self)->&'static str {match self{Self::Settings=>"Settings",Self::System=>"System",Self::Files=>"Files",Self::Security=>"Security"}} }
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum Screen { Lock,Home,App(App),Switcher,LockStudio,Control }
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum Theme { Dark,Light }
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum Wallpaper { Obsidian,Pearl,Crimson }
impl Wallpaper { pub fn index(self)->usize {match self{Self::Obsidian=>0,Self::Pearl=>1,Self::Crimson=>2}} pub fn next(self,d:i32)->Self {Self::ALL[(self.index() as i32+d).rem_euclid(3) as usize]} pub const ALL:[Self;3]=[Self::Obsidian,Self::Pearl,Self::Crimson]; pub fn name(self)->&'static str {match self{Self::Obsidian=>"Obsidian",Self::Pearl=>"Pearl",Self::Crimson=>"Crimson"}} }
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum SettingsPage { Main,Update }
#[derive(Clone,Copy,Debug)]
struct Pointer {x:f32,y:f32,t:f32,last_x:f32,last_y:f32,bottom:bool}
#[derive(Debug)]
pub struct Shell {
    pub screen:Screen,pub theme:Theme,pub wallpaper:Wallpaper,pub preview_wallpaper:Wallpaper,
    pub reduced_motion:bool,pub parallax:Parallax,pub tilt:Tilt,pub metrics:Metrics,pub page:SettingsPage,
    pub motion:Motion,pub recent:Vec<App>,pub selected:usize,pub control_return:Screen,pub profiles:Vec<Wallpaper>,
    pub selected_profile:usize,active_profile:usize,pub visible:bool,pointer:Option<Pointer>,pending:Option<Screen>,last_tick:f32,
}
impl Default for Shell {fn default()->Self {Self{screen:Screen::Lock,theme:Theme::Dark,wallpaper:Wallpaper::Crimson,preview_wallpaper:Wallpaper::Crimson,reduced_motion:false,parallax:Parallax::default(),tilt:Tilt::default(),metrics:Metrics::default(),page:SettingsPage::Main,motion:Motion::default(),recent:vec![App::Settings,App::System],selected:0,control_return:Screen::Home,profiles:vec![Wallpaper::Crimson],selected_profile:0,active_profile:0,visible:true,pointer:None,pending:None,last_tick:0.0}}}
impl Shell {
    pub fn set_visible(&mut self,v:bool){if !v {self.cancel(self.last_tick);} self.visible=v;self.parallax.visible=v;}
    pub fn open(&mut self,app:App,t:f32){self.recent.retain(|&a|a!=app);self.recent.insert(0,app);self.selected=0;self.screen=Screen::App(app);self.pending=None;self.motion.reset(1.0);self.motion.animate(0.0,0.0,t,self.reduced_motion);}
    pub fn lock(&mut self){self.screen=Screen::Lock;self.motion.reset(0.0);self.pending=None;self.pointer=None;}
    pub fn home(&mut self){self.screen=Screen::Home;self.motion.reset(0.0);self.pending=None;self.pointer=None;}
    pub fn studio(&mut self){self.selected_profile=self.active_profile;self.preview_wallpaper=self.wallpaper;self.screen=Screen::LockStudio;self.pointer=None;self.pending=None;}
    pub fn next_profile(&mut self,d:i32){if self.profiles.is_empty(){return;}self.selected_profile=(self.selected_profile as i32+d).rem_euclid(self.profiles.len() as i32) as usize;self.preview_wallpaper=self.profiles[self.selected_profile];}
    pub fn add_profile(&mut self){if self.profiles.len()<8 {self.profiles.push(self.preview_wallpaper.next(1));self.selected_profile=self.profiles.len()-1;self.preview_wallpaper=self.profiles[self.selected_profile];}}
    pub fn save_profile(&mut self){if let Some(p)=self.profiles.get_mut(self.selected_profile){*p=self.preview_wallpaper;}self.wallpaper=self.preview_wallpaper;self.active_profile=self.selected_profile;self.lock();}
    pub fn down(&mut self,x:f32,y:f32,t:f32){if self.pointer.is_some()||![x,y,t].iter().all(|v|v.is_finite()){return;}let bottom=y>=668.0;self.pointer=Some(Pointer{x,y,t,last_x:x,last_y:y,bottom});if bottom&&matches!(self.screen,Screen::App(_)){self.motion.begin(t);self.pending=None;}}
    pub fn drag(&mut self,x:f32,y:f32,t:f32){if ![x,y,t].iter().all(|v|v.is_finite()){return;}if let Some(p)=self.pointer.as_mut(){let moved=(p.last_x-x).abs()+(p.last_y-y).abs()>0.001;p.last_x=x;p.last_y=y;if moved&&p.bottom&&matches!(self.screen,Screen::App(_)){self.motion.drag(p.y-y,400.0,t);}}}
    pub fn cancel(&mut self,t:f32){if let Some(p)=self.pointer.take(){if p.bottom&&matches!(self.screen,Screen::App(_)){self.motion.animate(0.0,0.0,t,self.reduced_motion);self.pending=None;}}}
    pub fn up(&mut self,x:f32,y:f32,t:f32){if ![x,y,t].iter().all(|v|v.is_finite()){self.cancel(self.last_tick);return;}self.drag(x,y,t);let Some(p)=self.pointer.take()else{return;};let dx=x-p.x;let dy=y-p.y;let elapsed=(t-p.t).max(0.0);
        if p.bottom&&matches!(self.screen,Screen::App(_)){
            if dx.abs()>65.0&&dx.abs()>dy.abs()*1.3 {if self.recent.len()>1 {let next=self.recent[1];self.open(next,t);}else{self.motion.animate(0.0,0.0,t,self.reduced_motion);}return;}
            if self.motion.release(t,self.reduced_motion){self.pending=Some(if elapsed>=0.42&&dy.abs()<330.0 {Screen::Switcher}else{Screen::Home});}return;
        }
        if p.y<66.0&&dy>65.0&&matches!(self.screen,Screen::Home|Screen::App(_)){self.control_return=self.screen;self.screen=Screen::Control;return;}
        if self.screen==Screen::Lock&&dy< -45.0 {self.home();return;}
        if self.screen==Screen::Home&&p.bottom&&dy< -45.0 {self.screen=Screen::Switcher;self.selected=0;return;}
        if self.screen==Screen::Control&&dy< -45.0 {self.screen=self.control_return;return;}
        if dx.abs()>55.0&&dx.abs()>dy.abs()*1.2 {match self.screen{Screen::Switcher=>{if !self.recent.is_empty(){self.selected=(self.selected as i32+if dx<0.0{1}else{-1}).rem_euclid(self.recent.len() as i32) as usize;}},Screen::LockStudio=>self.next_profile(if dx<0.0{1}else{-1}),_=>{}}return;}
        if dx.abs()<16.0&&dy.abs()<16.0 {self.tap(x,y,t);}
    }
    pub fn tick(&mut self,t:f32)->bool {let t=if t.is_finite(){t.max(self.last_tick)}else{self.last_tick};let dt=t-self.last_tick;self.last_tick=t;let before=self.motion.value();self.motion.tick(t);let mut changed=before!=self.motion.value();if !self.motion.active(){if let Some(s)=self.pending.take(){self.screen=s;self.motion.reset(0.0);changed=true;}}
        if let Some(p)=self.pointer{if self.screen==Screen::Lock&&t-p.t>=0.55&&(p.last_x-p.x).abs()<10.0&&(p.last_y-p.y).abs()<10.0{self.studio();changed=true;}}
        self.parallax.reduced=self.reduced_motion;self.parallax.visible=self.visible&&matches!(self.screen,Screen::Lock|Screen::Home|Screen::LockStudio|Screen::Switcher|Screen::Control);self.parallax.low_power=self.metrics.battery.is_some_and(|n|n<=15)||self.metrics.temp.is_some_and(|n|n>=70.0);
        let tilt=self.parallax.tick(dt);changed|=tilt!=self.tilt;self.tilt=tilt;changed
    }
    pub fn needs_frames(&self)->bool {self.motion.active()||self.parallax.moving()||self.pointer.is_some()}
    pub fn app_progress(&self)->f32 {unit(self.motion.value())}
    fn tap(&mut self,x:f32,y:f32,t:f32){match self.screen {
        Screen::Lock=>{if y>618.0{self.home();}},
        Screen::Home=>{if (108.0..=192.0).contains(&y)||(610.0..=679.0).contains(&y){let i=((x-20.0)/80.0).floor() as i32;if (0..4).contains(&i)&&x>=20.0&&x<340.0{self.open(App::ALL[i as usize],t);}}},
        Screen::App(App::Settings)=>{if self.page==SettingsPage::Update{if y<105.0{self.page=SettingsPage::Main;}return;} match y{130.0..=183.0=>self.theme=if self.theme==Theme::Dark{Theme::Light}else{Theme::Dark},192.0..=245.0=>self.reduced_motion=!self.reduced_motion,254.0..=307.0=>self.parallax.enabled=!self.parallax.enabled,316.0..=369.0=>self.studio(),378.0..=431.0=>self.page=SettingsPage::Update,440.0..=493.0=>self.lock(),_=>{}}},
        Screen::App(_)=>{},
        Screen::Switcher=>{if y>660.0{self.home();}else if y>110.0&&y<600.0{if x<64.0&&!self.recent.is_empty(){self.selected=(self.selected+self.recent.len()-1)%self.recent.len();}else if x>296.0&&!self.recent.is_empty(){self.selected=(self.selected+1)%self.recent.len();}else if let Some(&a)=self.recent.get(self.selected){self.open(a,t);}}},
        Screen::LockStudio=>{if y>594.0&&y<650.0 {if x>270.0{self.add_profile();}else if x<90.0{self.lock();}else{self.save_profile();}}else if (530.0..=580.0).contains(&y){let i=((x-24.0)/108.0).floor() as i32;if x>=24.0&&(0..3).contains(&i){self.preview_wallpaper=Wallpaper::ALL[i as usize];}}else if y>105.0&&y<520.0 {if x<60.0{self.next_profile(-1);}else if x>300.0{self.next_profile(1);}}},
        Screen::Control=>{if y>590.0{self.screen=self.control_return;}else if (160.0..=260.0).contains(&y){if x<180.0{self.theme=if self.theme==Theme::Dark{Theme::Light}else{Theme::Dark};}else{self.reduced_motion=!self.reduced_motion;}}else if (275.0..=375.0).contains(&y)&&x<180.0{self.parallax.enabled=!self.parallax.enabled;}}
    }}
}
