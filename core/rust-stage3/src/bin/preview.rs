//! Linux desktop-only review harness. Not the privileged phone compositor.
#[path="preview/gl.rs"] mod gl;
#[path="preview/font.rs"] mod font;
use std::{ffi::{c_char,c_void,CStr},path::{Path,PathBuf},time::{Duration,Instant,SystemTime,UNIX_EPOCH},fs,io::{self,Write}};
use spyder_experience::{scene::{self,Rect,Draw,Frame},shell::{App,Screen,Shell},diagnostics};
#[repr(C,align(8))]struct Event([u8;56]);
impl Event {fn new()->Self{Self([0;56])}fn u32(&self,o:usize)->u32{u32::from_ne_bytes(self.0[o..o+4].try_into().unwrap())}fn i32(&self,o:usize)->i32{self.u32(o) as i32}fn i64(&self,o:usize)->i64{i64::from_ne_bytes(self.0[o..o+8].try_into().unwrap())}fn f32(&self,o:usize)->f32{f32::from_bits(self.u32(o))}}
#[link(name="SDL2")]
extern "C"{fn SDL_Init(flags:u32)->i32;fn SDL_Quit();fn SDL_GetError()->*const c_char;fn SDL_GL_SetAttribute(attr:i32,value:i32)->i32;fn SDL_CreateWindow(title:*const c_char,x:i32,y:i32,w:i32,h:i32,flags:u32)->*mut c_void;fn SDL_DestroyWindow(w:*mut c_void);fn SDL_GL_CreateContext(w:*mut c_void)->*mut c_void;fn SDL_GL_DeleteContext(c:*mut c_void);fn SDL_GL_SetSwapInterval(v:i32)->i32;fn SDL_GL_SwapWindow(w:*mut c_void);fn SDL_GL_GetDrawableSize(w:*mut c_void,x:*mut i32,y:*mut i32);fn SDL_GetWindowSize(w:*mut c_void,x:*mut i32,y:*mut i32);fn SDL_PollEvent(e:*mut Event)->i32;fn SDL_WaitEventTimeout(e:*mut Event,ms:i32)->i32;}
fn error()->String{unsafe{let p=SDL_GetError();if p.is_null(){"SDL error".into()}else{CStr::from_ptr(p).to_string_lossy().into_owned()}}}
struct Sdl{window:*mut c_void,context:*mut c_void}
impl Drop for Sdl{fn drop(&mut self){unsafe{if !self.context.is_null(){SDL_GL_DeleteContext(self.context);}if !self.window.is_null(){SDL_DestroyWindow(self.window);}SDL_Quit();}}}
impl Sdl{
 fn new(hidden:bool)->Result<Self,String>{unsafe{if SDL_Init(0x20)!=0{return Err(error());}let mut s=Self{window:std::ptr::null_mut(),context:std::ptr::null_mut()};for(a,v)in[(17,2),(18,1),(5,1),(6,0),(7,0)]{if SDL_GL_SetAttribute(a,v)!=0{return Err(error());}}s.window=SDL_CreateWindow(b"Spyder OS / Stage III REVIEW ONLY\0".as_ptr().cast(),0x2FFF0000,0x2FFF0000,360,720,2|if hidden{8}else{4});if s.window.is_null(){return Err(error());}s.context=SDL_GL_CreateContext(s.window);if s.context.is_null(){return Err(error());}let _=SDL_GL_SetSwapInterval(if hidden{0}else{1});Ok(s)}}
 fn drawable(&self)->(i32,i32){let(mut w,mut h)=(0,0);unsafe{SDL_GL_GetDrawableSize(self.window,&mut w,&mut h)};(w,h)}
 fn mouse(&self,e:&Event)->(f32,f32){let(mut w,mut h)=(0,0);unsafe{SDL_GetWindowSize(self.window,&mut w,&mut h)};(e.i32(20) as f32*scene::W/w.max(1) as f32,e.i32(24) as f32*scene::H/h.max(1) as f32)}
 fn swap(&self){unsafe{SDL_GL_SwapWindow(self.window)}}
}
fn clock()->String{let m=SystemTime::now().duration_since(UNIX_EPOCH).unwrap_or_default().as_secs()/60;format!("{:02}:{:02}",(m/60)%24,m%60)} // UTC preview clock, no timezone service.
fn ppm(path:&Path,w:i32,h:i32,p:&[u8])->io::Result<()>{let mut f=fs::File::create(path)?;write!(f,"P6\n{} {}\n255\n",w,h)?;for row in (0..h as usize).rev(){let start=row*w as usize*4;for px in p[start..start+w as usize*4].chunks_exact(4){f.write_all(&px[..3])?;}}Ok(())}
fn shot(g:&mut gl::Graphics,s:&Sdl,dir:&Path,name:&str,frame:Frame)->Result<Vec<u8>,String>{let(w,h)=s.drawable();g.render(&frame,w,h)?;let p=gl::Graphics::readback(w,h)?;ppm(&dir.join(format!("{name}.ppm")),w,h,&p).map_err(|e|e.to_string())?;Ok(p)}
fn smoke(g:&mut gl::Graphics,s:&Sdl,dir:PathBuf)->Result<(),String>{fs::create_dir_all(&dir).map_err(|e|e.to_string())?;let mut sh=Shell::default();let mut images=Vec::new();let mut save=|name:&str,sh:&Shell|->Result<(),String>{let p=shot(g,s,&dir,name,scene::build(sh,"09:41"))?;if p.chunks_exact(4).all(|x|x[..3]==p[..3]){return Err(format!("uniform screenshot: {name}"));}if images.iter().any(|old:&Vec<u8>|*old==p){return Err(format!("duplicate screenshot: {name}"));}images.push(p);Ok(())};
 save("01-lock",&sh)?;sh.down(180.0,300.0,0.0);sh.tick(0.60);assert_eq!(sh.screen,Screen::LockStudio);save("02-studio",&sh)?;sh.add_profile();sh.save_profile();sh.home();save("03-home",&sh)?;sh.open(App::Settings,1.0);sh.tick(1.5);save("04-settings",&sh)?;sh.down(180.0,700.0,2.0);sh.drag(180.0,500.0,2.2);save("05-interactive",&sh)?;sh.up(180.0,500.0,2.7);sh.tick(3.2);assert_eq!(sh.screen,Screen::Switcher);save("06-switcher",&sh)?;sh.open(App::System,4.0);sh.tick(4.5);save("07-system",&sh)?;sh.home();sh.down(180.0,20.0,5.0);sh.up(180.0,200.0,5.3);assert_eq!(sh.screen,Screen::Control);save("08-control",&sh)?;drop(save);
 // Independent pixel gate: a black/white edge must be softened inside the blur material.
 let mut f=Frame::default();f.base.push(Draw::Panel{rect:Rect::new(0.0,0.0,180.0,720.0),radius:0.0,color:[0.0,0.0,0.0,1.0],blur:false});f.base.push(Draw::Panel{rect:Rect::new(180.0,0.0,180.0,720.0),radius:0.0,color:[1.0,1.0,1.0,1.0],blur:false});f.overlay.push(Draw::Panel{rect:Rect::new(100.0,200.0,160.0,320.0),radius:20.0,color:[0.0;4],blur:true});let p=shot(g,s,&dir,"09-blur-pixel-gate",f)?;let(w,h)=s.drawable();let px=|x:f32,y:f32|p[((y/720.0*h as f32) as usize*w as usize+(x/360.0*w as f32) as usize)*4];let inside=px(176.0,360.0);let outside=px(176.0,100.0);if !(inside>10&&inside<245&&outside<5){return Err(format!("blur pixel gate failed: {inside}, {outside}"));}println!("Desktop smoke: 9 distinct scenes, blur pixel gate {inside}/{outside}; renderer={}",gl::renderer());Ok(())}
fn run()->Result<(),String>{let args:Vec<_>=std::env::args_os().skip(1).collect();let smoke_dir=match args.as_slice(){[]=>None,[a,b] if a=="--smoke"=>Some(PathBuf::from(b)),_=>return Err("usage: spyder-experience-preview [--smoke DIR]".into())};let s=Sdl::new(smoke_dir.is_some())?;let mut g=gl::Graphics::new()?;eprintln!("Review renderer: {}; not S9 evidence",gl::renderer());if let Some(dir)=smoke_dir{return smoke(&mut g,&s,dir);}
 let mut sh=Shell::default();let rx=diagnostics::start();let start=Instant::now();let mut dirty=true;let mut finger:Option<i64>=None;let mut mouse_down=false;let mut last_clock=String::new();let mut tilt=(0.0f32,0.0f32);
 'main:loop{let mut e=Event::new();let timeout=if dirty||sh.needs_frames(){8}else{100};let mut n=unsafe{SDL_WaitEventTimeout(&mut e,timeout)};while n>0{let t=start.elapsed().as_secs_f32();let k=e.u32(0);match k{
 0x100=>break 'main,0x200=>match e.0[12]{2|7=>{sh.set_visible(false);finger=None;mouse_down=false;},1|3|9|12=>{sh.set_visible(true);dirty=true;},13=>{sh.cancel(t);finger=None;mouse_down=false;dirty=true;},14=>break 'main,_=>{}},
 0x300=>{match e.i32(20){27=>break 'main,104=>sh.home(),108=>sh.lock(),115=>sh.studio(),109=>sh.screen=Screen::Switcher,49=>sh.open(App::Settings,t),50=>sh.open(App::System,t),51=>sh.open(App::Files,t),52=>sh.open(App::Security,t),1073741904=>tilt.0=(tilt.0-0.25).max(-1.0),1073741903=>tilt.0=(tilt.0+0.25).min(1.0),1073741906=>tilt.1=(tilt.1-0.25).max(-1.0),1073741905=>tilt.1=(tilt.1+0.25).min(1.0),114=>tilt=(0.0,0.0),_=>{}}sh.parallax.sample(tilt.0,tilt.1);dirty=true;},
 0x401 if e.u32(12)!=u32::MAX&&e.0[16]==1&&finger.is_none()=>{mouse_down=true;let(x,y)=s.mouse(&e);sh.down(x,y,t);dirty=true;},
 0x400 if mouse_down&&e.u32(12)!=u32::MAX=>{let(x,y)=s.mouse(&e);sh.drag(x,y,t);dirty=true;},
 0x402 if mouse_down&&e.u32(12)!=u32::MAX&&e.0[16]==1=>{mouse_down=false;let(x,y)=s.mouse(&e);sh.up(x,y,t);dirty=true;},
 0x700 if finger.is_none()&&!mouse_down=>{finger=Some(e.i64(16));sh.down(e.f32(24)*scene::W,e.f32(28)*scene::H,t);dirty=true;},
 0x702 if finger==Some(e.i64(16))=>{sh.drag(e.f32(24)*scene::W,e.f32(28)*scene::H,t);dirty=true;},
 0x701 if finger==Some(e.i64(16))=>{finger=None;sh.up(e.f32(24)*scene::W,e.f32(28)*scene::H,t);dirty=true;},_=>{}}
 n=unsafe{SDL_PollEvent(&mut e)};}
 dirty|=diagnostics::poll(&rx,&mut sh.metrics);dirty|=sh.tick(start.elapsed().as_secs_f32());let now=clock();if now!=last_clock{last_clock=now;dirty=true;}
 if dirty&&sh.visible{let(w,h)=s.drawable();if w>0&&h>0{g.render(&scene::build(&sh,&last_clock),w,h)?;s.swap();dirty=false;}}
 if !sh.visible{std::thread::sleep(Duration::from_millis(50));}
 }Ok(())}
fn main()->std::process::ExitCode{match run(){Ok(())=>std::process::ExitCode::SUCCESS,Err(e)=>{eprintln!("{e}");std::process::ExitCode::FAILURE}}}
