#![forbid(unsafe_code)]
use std::{io,path::Path,process::ExitCode};
use spyder_native_hal::Hal;
use spyder_native_runtime::{execute,serve,request,Op,SOCKET};
fn run() -> io::Result<()> {
    let args:Vec<_>=std::env::args_os().skip(1).collect();
    match args.as_slice() {
        [cmd] if cmd=="serve" => serve(&Hal::new("/"),io::stdin().lock(),io::stdout().lock()),
        [cmd,op] if cmd=="local" || cmd=="request" => {
            let op=op.to_str().and_then(Op::parse).ok_or_else(||io::Error::new(io::ErrorKind::InvalidInput,"unknown operation"))?;
            let out=if cmd=="local" { execute(&Hal::new("/"),op) } else { request(Path::new(SOCKET),op)? };
            println!("{out}"); Ok(())
        },
        [cmd,op,root] if cmd=="fixture" => {
            let op=op.to_str().and_then(Op::parse).ok_or_else(||io::Error::new(io::ErrorKind::InvalidInput,"unknown operation"))?;
            println!("{}",execute(&Hal::new(Path::new(root)),op)); Ok(())
        },
        _=>Err(io::Error::new(io::ErrorKind::InvalidInput,"usage: spyder-native-runtime serve | local OP | request OP | fixture OP ROOT")),
    }
}
fn main()->ExitCode { match run() { Ok(())=>ExitCode::SUCCESS,Err(e)=>{eprintln!("{e}");ExitCode::from(1)} } }
