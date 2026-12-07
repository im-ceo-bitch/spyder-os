//! Linux evdev ABI: 64-bit little-endian Linux only. Never grabs input exclusively.
use std::{fs::{self,File,OpenOptions},io::{self,Read},os::unix::{fs::{FileTypeExt,OpenOptionsExt},io::AsRawFd},path::Path};
#[derive(Clone,Copy,Debug,PartialEq,Eq)]pub struct Event{pub kind:u16,pub code:u16,pub value:i32}
pub fn decode(b:&[u8;24])->Event{Event{kind:u16::from_ne_bytes([b[16],b[17]]),code:u16::from_ne_bytes([b[18],b[19]]),value:i32::from_ne_bytes(b[20..24].try_into().unwrap())}}
pub fn bit(text:&str,n:usize)->bool{text.split_whitespace().rev().nth(n/64).and_then(|w|u64::from_str_radix(w,16).ok()).map(|v|v&(1<<(n%64))!=0).unwrap_or(false)}
fn read(p:impl AsRef<Path>)->String{fs::read_to_string(p).unwrap_or_default()}
#[derive(Clone,Copy,PartialEq,Eq,Debug)]pub enum Kind{Keys,Touch}
pub struct Device{pub file:File,pub kind:Kind,pub name:String}
pub fn discover()->Vec<Device>{
 let mut result=Vec::new();let Ok(entries)=fs::read_dir("/sys/class/input")else{return result};
 for e in entries.flatten().take(128){let name=e.file_name().to_string_lossy().into_owned();if !name.strip_prefix("event").map(|s|!s.is_empty()&&s.bytes().all(|c|c.is_ascii_digit())).unwrap_or(false){continue;}
 let p=e.path().join("device");let keys=read(p.join("capabilities/key"));let abs=read(p.join("capabilities/abs"));
 let kind=if matches!(read(p.join("name")).trim(),"gpio-keys"|"gpio_keys")&&bit(&keys,116){Kind::Keys}else if bit(&read(p.join("properties")),1)&&((bit(&abs,53)&&bit(&abs,54))||(bit(&abs,0)&&bit(&abs,1)))&&p.canonicalize().ok().map(|q|q.ancestors().any(|a|read(a.join("of_node/compatible")).split('\0').any(|v|v=="samsung,s6sy761") || (read(p.join("name")).trim()=="sec_touchscreen" && a.file_name().and_then(|n|n.to_str()).map(|n|n.ends_with("-0048")).unwrap_or(false) && q.to_string_lossy().contains("104b0000")))).unwrap_or(false){Kind::Touch}else{continue};
 let path=Path::new("/dev/input").join(&name);if !fs::symlink_metadata(&path).map(|m|m.file_type().is_char_device()).unwrap_or(false){continue;}
 if let Ok(file)=OpenOptions::new().read(true).custom_flags(0x800|0x20000).open(path){result.push(Device{file,kind,name});}}
 result.sort_by(|a,b|a.name.cmp(&b.name));result
}
#[repr(C)]struct PollFd{fd:i32,events:i16,revents:i16}
extern "C"{fn poll(fds:*mut PollFd,nfds:usize,timeout:i32)->i32;fn ioctl(fd:i32,request:usize,...)->i32;}
pub fn wait(devices:&[Device],ms:i32)->io::Result<Vec<usize>>{let mut p:Vec<_>=devices.iter().map(|d|PollFd{fd:d.file.as_raw_fd(),events:1,revents:0}).collect();let rc=unsafe{poll(p.as_mut_ptr(),p.len(),ms)};if rc<0{return Err(io::Error::last_os_error());}Ok(p.iter().enumerate().filter_map(|(i,f)|(f.revents!=0).then_some(i)).collect())}
pub fn wait_one(device:&Device,ms:i32){let _=wait(std::slice::from_ref(device),ms);}
pub fn drain(file:&mut File)->io::Result<Vec<Event>>{let mut out=Vec::new();for _ in 0..256{let mut b=[0u8;24];match file.read(&mut b){Ok(24)=>out.push(decode(&b)),Ok(0)=>return Err(io::Error::new(io::ErrorKind::UnexpectedEof,"evdev closed")),Ok(_)=>return Err(io::Error::new(io::ErrorKind::InvalidData,"short evdev event")),Err(e)if e.kind()==io::ErrorKind::WouldBlock=>break,Err(e)if e.kind()==io::ErrorKind::Interrupted=>continue,Err(e)=>return Err(e)}}Ok(out)}
#[derive(Clone,Copy,Debug)]pub struct Axis{pub min:i32,pub max:i32}
impl Axis{pub fn normalized(self,n:i32)->f32{((n as f64-self.min as f64)/(self.max as f64-self.min as f64)).clamp(0.,1.) as f32}}
pub fn axis(file:&File,code:u8)->Option<Axis>{let mut a=[0i32;6];let rc=unsafe{ioctl(file.as_raw_fd(),0x80184500usize|usize::from(0x40+code),a.as_mut_ptr())};(rc>=0&&a[2]>a[1]).then_some(Axis{min:a[1],max:a[2]})}
#[cfg(test)]mod tests{use super::*;#[test]fn abi(){let mut b=[0u8;24];b[16..18].copy_from_slice(&1u16.to_ne_bytes());b[18..20].copy_from_slice(&116u16.to_ne_bytes());b[20..].copy_from_slice(&1i32.to_ne_bytes());assert_eq!(decode(&b),Event{kind:1,code:116,value:1});}#[test]fn bitmap(){assert!(bit("10000000000000 0",116));assert!(!bit("10000000000000 0",115));}#[test]fn range(){let a=Axis{min:100,max:4095};assert_eq!(a.normalized(100),0.);assert_eq!(a.normalized(4095),1.);assert_eq!(a.normalized(-1),0.);}}
