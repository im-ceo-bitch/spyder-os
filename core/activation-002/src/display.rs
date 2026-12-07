//! Display 013: report driver FIFO completion, never claim panel power readback.
use std::{fs,io,path::{Path,PathBuf}};
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum Panel { Missing, Unobserved, OnFifo, OffFifo, Failed }
impl Panel {
    pub fn parse(s:&str)->Self{match s.trim(){"unobserved"=>Self::Unobserved,"on-fifo-complete"=>Self::OnFifo,"off-fifo-complete"=>Self::OffFifo,"command-failed"=>Self::Failed,_=>Self::Missing}}
    pub fn token(self)->&'static str{match self{Self::Missing=>"missing",Self::Unobserved=>"unobserved",Self::OnFifo=>"on-fifo-complete",Self::OffFifo=>"off-fifo-complete",Self::Failed=>"command-failed"}}
}
pub fn review_profile()->bool{fs::read_to_string("/proc/sys/kernel/osrelease").map(|s|s.contains("-spyder-hardware-013-display-review")).unwrap_or(false)}
// Only the framebuffer used by the native shell. Never send commands to an arbitrary DRM card.
fn panel_attr(fb:&Path)->Option<PathBuf>{
    let device=fb.join("device").canonicalize().ok()?;
    device.ancestors().find_map(|p|{
        let driver=p.join("driver").canonicalize().ok()?;
        if driver.file_name()?.to_str()? != "s9p-decon" {return None;}
        let attr=p.join("spyder_panel_state");
        attr.is_file().then_some(attr)
    })
}
pub fn panel()->Panel{panel_attr(Path::new("/sys/class/graphics/fb0")).and_then(|p|fs::read_to_string(p).ok()).map(|s|Panel::parse(&s)).unwrap_or(Panel::Missing)}
pub fn blank(off:bool)->io::Result<()>{
    if panel()==Panel::Missing{return Err(io::Error::new(io::ErrorKind::Unsupported,"DECON evidence unavailable"));}
    fs::write("/sys/class/graphics/fb0/blank",if off{"4\n"}else{"0\n"})?;
    let expected=if off{Panel::OffFifo}else{Panel::OnFifo};
    if panel()!=expected{return Err(io::Error::other("DECON FIFO completion not observed"));}
    Ok(())
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn exact_state_tokens(){for (s,p) in [("off-fifo-complete\n",Panel::OffFifo),("on-fifo-complete",Panel::OnFifo),("command-failed",Panel::Failed),("unobserved",Panel::Unobserved),("off",Panel::Missing),("off-fifo-complete\non-fifo-complete",Panel::Missing)]{assert_eq!(Panel::parse(s),p);}}
 #[test]fn absent_is_not_success(){assert_eq!(Panel::parse(""),Panel::Missing);assert!(panel_attr(Path::new("/nonexistent-spyder-fb")).is_none());}
}
