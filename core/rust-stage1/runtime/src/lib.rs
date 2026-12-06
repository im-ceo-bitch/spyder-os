//! Bounded, read-only IPC. No shell invocation, arbitrary paths, or privileged operations.
#![forbid(unsafe_code)]
use std::io::{self, BufRead, BufReader, Read, Write};
use spyder_native_hal::{Hal, quote};

pub const MAX_REQUEST: usize = 128;
pub const MAX_RESPONSE: usize = 2 * 1024 * 1024;
pub const SOCKET: &str = "/run/spyder-native-runtime.sock";
const PREFIX: &str = "SPYDER/1 ";

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Op { Snapshot, Hardware, Connectivity, Performance, Capabilities }
impl Op {
    pub fn parse(s: &str) -> Option<Self> {
        match s { "snapshot"=>Some(Self::Snapshot),"hardware"=>Some(Self::Hardware),"connectivity"=>Some(Self::Connectivity),"performance"=>Some(Self::Performance),"capabilities"=>Some(Self::Capabilities),_=>None }
    }
    pub fn name(self) -> &'static str { match self { Self::Snapshot=>"snapshot",Self::Hardware=>"hardware",Self::Connectivity=>"connectivity",Self::Performance=>"performance",Self::Capabilities=>"capabilities" } }
}
fn read_frame(r: impl Read, max: usize) -> io::Result<Vec<u8>> {
    let mut buf = Vec::new();
    let mut reader = BufReader::new(r).take((max + 1) as u64);
    reader.read_until(b'\n', &mut buf)?;
    if buf.last() != Some(&b'\n') {
        return Err(io::Error::new(io::ErrorKind::InvalidData,"incomplete or oversized frame"));
    }
    buf.pop();
    Ok(buf)
}
fn error(code: &str) -> String { format!("{{\"schema\":1,\"ok\":false,\"error\":{}}}",quote(code)) }
pub fn execute(hal: &Hal, op: Op) -> String {
    let result = match op {
        Op::Snapshot=>hal.snapshot(), Op::Hardware=>hal.hardware(), Op::Connectivity=>hal.connectivity(), Op::Performance=>hal.performance(),
        Op::Capabilities=>r#"{"protocol":1,"runtime":"rust-candidate","operations":["snapshot","hardware","connectivity","performance","capabilities"],"hardware_writes":false,"physical_verified":false,"flash_allowed":false,"legacy_ui_migrated":false}"#.into(),
    };
    let out = format!("{{\"schema\":1,\"ok\":true,\"result\":{result}}}");
    if out.len()>MAX_RESPONSE { error("response-too-large") } else { out }
}
pub fn serve(hal: &Hal, input: impl Read, mut output: impl Write) -> io::Result<()> {
    let response = match read_frame(input,MAX_REQUEST) {
        Ok(bytes) => match std::str::from_utf8(&bytes).ok().and_then(|s|s.strip_prefix(PREFIX)).and_then(Op::parse) {
            Some(op)=>execute(hal,op), None=>error("invalid-operation"),
        },
        Err(_)=>error("invalid-frame"),
    };
    output.write_all(response.as_bytes())?;
    output.write_all(b"\n")?;
    output.flush()
}
#[cfg(unix)]
pub fn request(socket: &std::path::Path, op: Op) -> io::Result<String> {
    use std::{os::unix::net::UnixStream,time::Duration};
    let mut stream = UnixStream::connect(socket)?;
    stream.set_read_timeout(Some(Duration::from_secs(3)))?;
    stream.set_write_timeout(Some(Duration::from_secs(3)))?;
    writeln!(stream,"{PREFIX}{}",op.name())?;
    stream.shutdown(std::net::Shutdown::Write)?;
    String::from_utf8(read_frame(stream,MAX_RESPONSE)?).map_err(|_|io::Error::new(io::ErrorKind::InvalidData,"invalid response UTF-8"))
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test] fn valid_frame() { let mut out=Vec::new(); serve(&Hal::new("/nonexistent"),&b"SPYDER/1 capabilities\n"[..],&mut out).unwrap(); assert!(String::from_utf8(out).unwrap().contains("\"flash_allowed\":false")); }
    #[test] fn malformed_frames() { for frame in [b"SPYDER/2 hardware\n".as_slice(),b"SPYDER/1 ../etc/passwd\n",b"SPYDER/1 hardware",b"SPYDER/1 wifi.power\n",b"SPYDER/1 hardware\0\n",b"\xff\n"] { let mut out=Vec::new(); serve(&Hal::new("/"),frame,&mut out).unwrap(); assert!(String::from_utf8(out).unwrap().contains("\"ok\":false")); } }
    #[test] fn oversize() { let mut out=Vec::new(); serve(&Hal::new("/"),&vec![b'x';MAX_REQUEST+1][..],&mut out).unwrap(); assert!(String::from_utf8(out).unwrap().contains("invalid-frame")); }
}
