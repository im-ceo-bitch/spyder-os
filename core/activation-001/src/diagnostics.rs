//! Read-only native IPC. Failed requests clear data, never fabricate measurements.
use std::{path::Path,sync::mpsc::{self,Receiver,TryRecvError},thread,time::Duration};
use spyder_experience::diagnostics::Metrics;
use spyder_native_runtime::{request,Op,SOCKET};
use spyder_native_hal::{parse_cpu,utilization};
// Snapshot is a fixed-schema, local IPC object. These numeric keys occur before free-text fields.
// No generic JSON parser, no use of this data for security decisions.
fn num(s:&str,key:&str)->Option<f64>{
    let prefix=format!("\"{key}\":");
    let tail=s.split_once(&prefix)?.1;
    let value=tail.split([',','}']).next()?.trim().parse::<f64>().ok()?;
    value.is_finite().then_some(value)
}
fn decode(s:&str)->Metrics{
    if !s.starts_with("{\"schema\":1,\"ok\":true,\"result\":{"){return Metrics::default();}
    let ram=match(num(s,"memory_used_kib"),num(s,"memory_total_kib")){(Some(u),Some(t))if u>=0.0&&t>0.0&&u<=t=>Some(100.0*u/t),_=>None};
    let battery=num(s,"battery_percent").filter(|v| (0.0..=100.0).contains(v)&&v.fract()==0.0).map(|v|v as u64);
    let temp=num(s,"max_thermal_c").filter(|v|(-40.0..=150.0).contains(v));
    Metrics{ram,cpu:None,battery,temp,sampled:true}
}
fn ticks()->Option<(u64,u64)>{parse_cpu(&std::fs::read_to_string("/proc/stat").ok()?)}
pub fn start()->Receiver<Metrics>{
    let(tx,rx)=mpsc::sync_channel(1);
    thread::spawn(move||{let mut previous=ticks();loop{
        if std::fs::read_to_string("/run/spyder-device/state").map(|s|matches!(s.trim(),"screen-dark"|"blank-requested"|"suspend-requested")).unwrap_or(false){thread::sleep(Duration::from_secs(3));previous=None;continue;}
        let mut m=request(Path::new(SOCKET),Op::Snapshot).map(|s|decode(&s)).unwrap_or_default();
        let now=ticks();m.cpu=previous.zip(now).and_then(|(a,b)|utilization(a,b));previous=now;
        match tx.try_send(m){Ok(())|Err(mpsc::TrySendError::Full(_))=>{},Err(mpsc::TrySendError::Disconnected(_))=>break}
        thread::sleep(Duration::from_secs(3));
    }});rx
}
pub fn poll(rx:&Receiver<Metrics>,current:&mut Metrics)->bool{match rx.try_recv(){Ok(m)=>{*current=m;true},Err(TryRecvError::Empty|TryRecvError::Disconnected)=>false}}
#[cfg(test)]mod tests{use super::*;#[test]fn snapshot(){let m=decode(r#"{"schema":1,"ok":true,"result":{"memory_total_kib":100,"memory_used_kib":40,"battery_percent":80,"max_thermal_c":35.5}}"#);assert_eq!(m.ram,Some(40.0));assert_eq!(m.battery,Some(80));assert_eq!(m.temp,Some(35.5));}#[test]fn missing(){assert!(!decode("{}").sampled);assert_eq!(decode(r#"{"schema":1,"ok":true,"result":{"battery_percent":101}}"#).battery,None);}}
