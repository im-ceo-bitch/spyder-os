//! Local read-only metrics from the existing Rust foundation. Never on the render thread.
use std::{sync::mpsc::{self,Receiver,TryRecvError},thread,time::Duration};
use spyder_foundation::LinuxHal;
use spyder_native_hal::{parse_cpu,utilization};
#[derive(Clone,Debug,Default)]
pub struct Metrics { pub ram:Option<f64>, pub cpu:Option<f64>, pub battery:Option<u64>, pub temp:Option<f64>, pub sampled:bool }
fn ticks()->Option<(u64,u64)> { parse_cpu(&std::fs::read_to_string("/proc/stat").ok()?) }
pub fn start()->Receiver<Metrics> {
    let (tx,rx)=mpsc::sync_channel(1);
    thread::spawn(move||{let hal=LinuxHal::new("/");let mut last=ticks();loop {
        thread::sleep(Duration::from_millis(1000));let now=ticks();let s=hal.snapshot();
        let ram=match (s.memory_used_kib,s.memory_total_kib){(Some(u),Some(t)) if t>0&&u<=t=>Some(u as f64*100.0/t as f64),_=>None};
        let cpu=last.zip(now).and_then(|(a,b)|utilization(a,b));last=now;
        match tx.try_send(Metrics{ram,cpu,battery:s.battery_percent,temp:s.max_thermal_c,sampled:true}){Ok(())|Err(mpsc::TrySendError::Full(_))=>{},Err(mpsc::TrySendError::Disconnected(_))=>break}
    }});rx
}
pub fn poll(rx:&Receiver<Metrics>,current:&mut Metrics)->bool { match rx.try_recv(){Ok(m)=>{*current=m;true},Err(TryRecvError::Empty|TryRecvError::Disconnected)=>false} }
