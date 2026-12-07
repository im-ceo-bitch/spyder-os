//! OpenGL ES 2 review backend. FFI is isolated here; no raw device access.
use std::{ffi::{c_char,c_void,CStr,CString},ptr};
use crate::scene::{Draw,Frame,Rect,Color,W,H};
use super::font;
const TEX:u32=0x0DE1;const FB:u32=0x8D40;const RGBA:u32=0x1908;const UBYTE:u32=0x1401;const FLOAT:u32=0x1406;
#[link(name="GLESv2")]
extern "C" {
 fn glCreateShader(kind:u32)->u32;fn glShaderSource(s:u32,n:i32,src:*const *const c_char,len:*const i32);fn glCompileShader(s:u32);fn glGetShaderiv(s:u32,p:u32,v:*mut i32);fn glGetShaderInfoLog(s:u32,max:i32,len:*mut i32,buf:*mut c_char);fn glDeleteShader(s:u32);
 fn glCreateProgram()->u32;fn glAttachShader(p:u32,s:u32);fn glBindAttribLocation(p:u32,i:u32,name:*const c_char);fn glLinkProgram(p:u32);fn glGetProgramiv(p:u32,n:u32,v:*mut i32);fn glGetProgramInfoLog(p:u32,max:i32,len:*mut i32,buf:*mut c_char);fn glDeleteProgram(p:u32);fn glUseProgram(p:u32);fn glGetUniformLocation(p:u32,name:*const c_char)->i32;
 fn glUniform1i(l:i32,v:i32);fn glUniform1f(l:i32,v:f32);fn glUniform2f(l:i32,x:f32,y:f32);fn glUniform4f(l:i32,x:f32,y:f32,z:f32,w:f32);
 fn glEnableVertexAttribArray(i:u32);fn glDisableVertexAttribArray(i:u32);fn glVertexAttribPointer(i:u32,n:i32,t:u32,normalized:u8,stride:i32,p:*const c_void);fn glDrawArrays(mode:u32,first:i32,count:i32);
 fn glGenTextures(n:i32,t:*mut u32);fn glDeleteTextures(n:i32,t:*const u32);fn glBindTexture(t:u32,id:u32);fn glTexParameteri(t:u32,p:u32,v:i32);fn glTexImage2D(t:u32,l:i32,internal:i32,w:i32,h:i32,b:i32,f:u32,ty:u32,p:*const c_void);fn glActiveTexture(t:u32);
 fn glGenFramebuffers(n:i32,f:*mut u32);fn glDeleteFramebuffers(n:i32,f:*const u32);fn glBindFramebuffer(t:u32,f:u32);fn glFramebufferTexture2D(t:u32,a:u32,tt:u32,tex:u32,l:i32);fn glCheckFramebufferStatus(t:u32)->u32;
 fn glViewport(x:i32,y:i32,w:i32,h:i32);fn glClearColor(r:f32,g:f32,b:f32,a:f32);fn glClear(mask:u32);fn glEnable(v:u32);fn glDisable(v:u32);fn glBlendFunc(s:u32,d:u32);fn glGetError()->u32;fn glGetString(v:u32)->*const u8;fn glReadPixels(x:i32,y:i32,w:i32,h:i32,f:u32,t:u32,p:*mut c_void);
}
fn string(p:*const u8)->String{if p.is_null(){"unavailable".into()}else{unsafe{CStr::from_ptr(p.cast()).to_string_lossy().into_owned()}}}
pub fn renderer()->String{unsafe{string(glGetString(0x1F01))}}
fn check()->Result<(),String>{let code=unsafe{glGetError()};if code==0{Ok(())}else{Err(format!("OpenGL error 0x{code:x}"))}}
struct Program(u32);
impl Drop for Program{fn drop(&mut self){unsafe{glDeleteProgram(self.0)}}}
struct Shader(u32);
impl Drop for Shader{fn drop(&mut self){unsafe{glDeleteShader(self.0)}}}
fn shader(kind:u32,source:&str)->Result<Shader,String>{unsafe{let src=CString::new(format!("#version 100\n{source}")).map_err(|e|e.to_string())?;let s=Shader(glCreateShader(kind));let p=src.as_ptr();glShaderSource(s.0,1,&p,ptr::null());glCompileShader(s.0);let mut ok=0;glGetShaderiv(s.0,0x8B81,&mut ok);if ok==0{let mut b=[0u8;2048];let mut n=0;glGetShaderInfoLog(s.0,b.len() as i32,&mut n,b.as_mut_ptr().cast());return Err(String::from_utf8_lossy(&b[..(n.max(0) as usize).min(b.len())]).into_owned());}Ok(s)}}
impl Program{
 fn new(v:&str,f:&str)->Result<Self,String>{unsafe{let v=shader(0x8B31,v)?;let f=shader(0x8B30,f)?;let p=Self(glCreateProgram());glAttachShader(p.0,v.0);glAttachShader(p.0,f.0);glBindAttribLocation(p.0,0,b"a_pos\0".as_ptr().cast());glBindAttribLocation(p.0,1,b"a_uv\0".as_ptr().cast());glLinkProgram(p.0);let mut ok=0;glGetProgramiv(p.0,0x8B82,&mut ok);if ok==0{let mut b=[0u8;2048];let mut n=0;glGetProgramInfoLog(p.0,b.len() as i32,&mut n,b.as_mut_ptr().cast());return Err(String::from_utf8_lossy(&b[..(n.max(0) as usize).min(b.len())]).into_owned());}Ok(p)}}
 fn loc(&self,name:&[u8])->i32{unsafe{glGetUniformLocation(self.0,name.as_ptr().cast())}}
 fn use_it(&self){unsafe{glUseProgram(self.0)}}
 fn i(&self,n:&[u8],v:i32){unsafe{glUniform1i(self.loc(n),v)}}
 fn f(&self,n:&[u8],v:f32){unsafe{glUniform1f(self.loc(n),v)}}
 fn v2(&self,n:&[u8],x:f32,y:f32){unsafe{glUniform2f(self.loc(n),x,y)}}
 fn v4(&self,n:&[u8],v:[f32;4]){unsafe{glUniform4f(self.loc(n),v[0],v[1],v[2],v[3])}}
}
struct Target{tex:u32,fb:u32,w:i32,h:i32}
impl Drop for Target{fn drop(&mut self){unsafe{glDeleteFramebuffers(1,&self.fb);glDeleteTextures(1,&self.tex);}}}
impl Target{fn new(w:i32,h:i32)->Result<Self,String>{unsafe{let mut t=Self{tex:0,fb:0,w,h};glGenTextures(1,&mut t.tex);glBindTexture(TEX,t.tex);for(k,v)in[(0x2801,0x2601),(0x2800,0x2601),(0x2802,0x812F),(0x2803,0x812F)]{glTexParameteri(TEX,k,v);}glTexImage2D(TEX,0,RGBA as i32,w,h,0,RGBA,UBYTE,ptr::null());glGenFramebuffers(1,&mut t.fb);glBindFramebuffer(FB,t.fb);glFramebufferTexture2D(FB,0x8CE0,TEX,t.tex,0);let ok=glCheckFramebufferStatus(FB);glBindFramebuffer(FB,0);glBindTexture(TEX,0);if ok!=0x8CD5{return Err(format!("incomplete framebuffer: {ok:x}"));}check()?;Ok(t)}}}
struct FontTexture(u32);
impl Drop for FontTexture{fn drop(&mut self){unsafe{glDeleteTextures(1,&self.0)}}}
impl FontTexture{fn new()->Result<Self,String>{unsafe{let mut t=Self(0);glGenTextures(1,&mut t.0);glBindTexture(TEX,t.0);for(k,v)in[(0x2801,0x2601),(0x2800,0x2601),(0x2802,0x812F),(0x2803,0x812F)]{glTexParameteri(TEX,k,v);}glTexImage2D(TEX,0,0x1906,font::WIDTH,font::HEIGHT,0,0x1906,UBYTE,font::ALPHA.as_ptr().cast());glBindTexture(TEX,0);check()?;Ok(t)}}}
const FULL:Rect=Rect::new(0.0,0.0,W,H);
const QUAD:[f32;8]=[0.0,0.0,1.0,0.0,0.0,1.0,1.0,1.0];
pub struct Graphics{quad:Program,text:Program,base:Target,horizontal:Target,vertical:Target,vertices:Vec<f32>,atlas:FontTexture}
impl Graphics{
 pub fn new()->Result<Self,String>{Ok(Self{quad:Program::new(include_str!("../shaders/quad.vert"),include_str!("../shaders/quad.frag"))?,text:Program::new(include_str!("../shaders/text.vert"),include_str!("../shaders/text.frag"))?,base:Target::new(W as i32*2,H as i32*2)?,horizontal:Target::new(W as i32/4,H as i32/4)?,vertical:Target::new(W as i32/4,H as i32/4)?,vertices:Vec::with_capacity(16384),atlas:FontTexture::new()?})}
 fn bind(fb:u32,w:i32,h:i32,blend:bool){unsafe{glBindFramebuffer(FB,fb);glViewport(0,0,w,h);glClearColor(0.0,0.0,0.0,1.0);glClear(0x4000);if blend{glEnable(0x0BE2);glBlendFunc(0x0302,0x0303);}else{glDisable(0x0BE2);}}}
 fn quad(&self,rect:Rect,radius:f32,color:Color,mode:i32,tex:u32,step:[f32;2],tilt:[f32;2],wall:i32){let p=&self.quad;p.use_it();p.v2(b"u_view\0",W,H);p.v4(b"u_rect\0",[rect.x,rect.y,rect.w,rect.h]);p.v2(b"u_size\0",rect.w,rect.h);p.f(b"u_radius\0",radius);p.v4(b"u_color\0",color);p.i(b"u_mode\0",mode);p.i(b"u_tex\0",0);p.v2(b"u_step\0",step[0],step[1]);p.v2(b"u_tilt\0",tilt[0],tilt[1]);p.i(b"u_wall\0",wall);unsafe{glActiveTexture(0x84C0);glBindTexture(TEX,tex);glEnableVertexAttribArray(0);glVertexAttribPointer(0,2,FLOAT,0,0,QUAD.as_ptr().cast());glDrawArrays(0x0005,0,4);glDisableVertexAttribArray(0);glBindTexture(TEX,0);}}
 fn draw(&mut self,d:&Draw){match d{
 Draw::Panel{rect,radius,color,blur}=>self.quad(*rect,*radius,*color,if *blur{1}else{0},if *blur{self.vertical.tex}else{0},[0.0;2],[0.0;2],0),
 Draw::Wallpaper{rect,kind,tilt,radius}=>self.quad(*rect,*radius,[1.0;4],2,0,[0.0;2],[tilt.x,tilt.y],kind.index() as i32),
 Draw::Text{x,y,size,text,color}=>{font::vertices(text,*x,*y,*size,&mut self.vertices);if self.vertices.is_empty(){return;}self.text.use_it();self.text.v2(b"u_view\0",W,H);self.text.v4(b"u_color\0",*color);self.text.i(b"u_tex\0",0);unsafe{glActiveTexture(0x84C0);glBindTexture(TEX,self.atlas.0);glEnableVertexAttribArray(0);glEnableVertexAttribArray(1);glVertexAttribPointer(0,2,FLOAT,0,16,self.vertices.as_ptr().cast());glVertexAttribPointer(1,2,FLOAT,0,16,self.vertices.as_ptr().add(2).cast());glDrawArrays(0x0004,0,(self.vertices.len()/4) as i32);glDisableVertexAttribArray(1);glDisableVertexAttribArray(0);glBindTexture(TEX,0);}}
 }}
 pub fn render(&mut self,frame:&Frame,w:i32,h:i32)->Result<(),String>{if w<=0||h<=0||w>4096||h>4096{return Err("invalid drawable".into());}Self::bind(self.base.fb,self.base.w,self.base.h,true);for d in &frame.base{self.draw(d);}
 if frame.needs_blur(){Self::bind(self.horizontal.fb,self.horizontal.w,self.horizontal.h,false);self.quad(FULL,0.0,[1.0;4],4,self.base.tex,[1.0/self.horizontal.w as f32,0.0],[0.0;2],0);Self::bind(self.vertical.fb,self.vertical.w,self.vertical.h,false);self.quad(FULL,0.0,[1.0;4],4,self.horizontal.tex,[0.0,1.0/self.horizontal.h as f32],[0.0;2],0);}
 Self::bind(0,w,h,false);self.quad(FULL,0.0,[1.0;4],3,self.base.tex,[0.0;2],[0.0;2],0);unsafe{glEnable(0x0BE2);glBlendFunc(0x0302,0x0303);}for d in &frame.overlay{self.draw(d);}check()}
 pub fn readback(w:i32,h:i32)->Result<Vec<u8>,String>{if w<=0||h<=0||w>4096||h>4096{return Err("invalid readback dimensions".into());}let mut p=vec![0u8;(w as usize)*(h as usize)*4];unsafe{glReadPixels(0,0,w,h,RGBA,UBYTE,p.as_mut_ptr().cast());}check()?;Ok(p)}
}
