#![forbid(unsafe_code)]
mod ota009;
use spyder_update_review::{read_bounded, Bundle, LocalPolicy, Model, MAX_BUNDLE, MAX_HEADER, Result};
use std::{fs::{self, File, OpenOptions}, io::{self, Write}, os::unix::fs::{DirBuilderExt, OpenOptionsExt}, path::Path, process::{Command, Stdio, ExitCode}};
fn regular(path: &Path, max: usize) -> Result<Vec<u8>> {
    if !fs::symlink_metadata(path).map_err(err)?.file_type().is_file() {return Err("regular file required".into());}
    read_bounded(File::open(path).map_err(err)?,max).map_err(err)
}
fn err(e: impl std::fmt::Display) -> String {e.to_string()}
fn parse_num(s: &str) -> Result<u64> {let n=s.parse::<u64>().map_err(err)?;if n==0 {Err("nonzero number required".into())}else{Ok(n)}}
fn fetch(url: &str) -> Result<Vec<u8>> {
    // Explicit HTTPS URL; no redirects, no inherited curl config, proxy environment or credentials.
    if !url.starts_with("https://") || url.len()>2048 || !url.ends_with(".spu") || !url.bytes().all(|b| b.is_ascii_alphanumeric() || b":/.-_".contains(&b)) {return Err("expected explicit HTTPS .spu URL".into());}
    let mut child=Command::new("/usr/bin/curl").args(["-q","--fail","--silent","--show-error","--proto","=https","--tlsv1.2","--connect-timeout","15","--max-time","300","--max-filesize",&MAX_BUNDLE.to_string(),"--noproxy","*","--",url]).env_clear().stdin(Stdio::null()).stdout(Stdio::piped()).stderr(Stdio::inherit()).spawn().map_err(err)?;
    let bytes=read_bounded(child.stdout.take().ok_or("missing download stream")?,MAX_BUNDLE);
    if bytes.is_err(){let _=child.kill();}
    let status=child.wait().map_err(err)?;
    if !status.success(){return Err("download failed".into());}bytes.map_err(err)
}
fn write_new(dir: &Path,name: &str, bytes: &[u8]) -> io::Result<()> {
    let mut f=OpenOptions::new().write(true).create_new(true).mode(0o600).open(dir.join(name))?;
    f.write_all(bytes)?; f.sync_all()
}
fn run() -> Result<()> {
    let a:Vec<String>=std::env::args().skip(1).collect();
    if matches!(a.first().map(String::as_str), Some("ota-check" | "ota-stage")) { return ota009::run(&a); }
    let [op,source,policy,now,floor,rest @ ..]=a.as_slice() else {return Err("usage: spyder-update-review verify|simulate|stage|fetch-stage SOURCE POLICY REVIEW_UNIX_TIME INSTALLED_VERSION [NEW_REVIEW_DIR]".into());};
    if !matches!(op.as_str(),"verify"|"simulate"|"stage"|"fetch-stage") || (matches!(op.as_str(),"stage"|"fetch-stage") && rest.len()!=1) || (matches!(op.as_str(),"verify"|"simulate") && !rest.is_empty()) {return Err("invalid operation or arguments".into());}
    let local:LocalPolicy=serde_json::from_slice(&regular(Path::new(policy),MAX_HEADER)?).map_err(err)?;
    let time=parse_num(now)?;let floor=parse_num(floor)?;
    let bytes=if op=="fetch-stage" {fetch(source)?} else {regular(Path::new(source),MAX_BUNDLE)?};
    let bundle=Bundle::read(bytes.as_slice())?;
    let approved=bundle.verify(&local,Some(time),floor)?;
    let mut status=serde_json::json!({"schema":1,"status":"signature_verified_review_only","version":approved.version(),"epoch":approved.epoch(),"manifest_sha256":approved.digest_hex(),"chain_verified":false,"flash_allowed":false,"install_allowed":false,"physical_verified":false,"time_source":"operator_supplied_review_only","rollback_floor_source":"operator_supplied_review_only"});
    if op=="simulate" {
        let mut model=Model::new(local.epoch,floor)?;model.prepare(&approved)?;model.trial()?;model.failed_boot()?;model.failed_boot()?;
        if model.floor()!=floor{return Err("rollback model error".into());}
        status["simulated_rollback"]=serde_json::to_value(&model).map_err(err)?;
        model.prepare(&approved)?;model.trial()?;model.healthy_boot()?;
        status["simulated_commit"]=serde_json::to_value(&model).map_err(err)?;
    }
    if op=="stage"||op=="fetch-stage" {
        // New private directory only; no active state pointer. READY marker written last.
        let dir=Path::new(&rest[0]);
        fs::DirBuilder::new().mode(0o700).create(dir).map_err(err)?;
        write_new(dir,"candidate.spu",&bytes).map_err(err)?;
        status["status"]=serde_json::json!("staged_review_only");
        write_new(dir,"review.json",&serde_json::to_vec_pretty(&status).map_err(err)?).map_err(err)?;
        write_new(dir,"READY_REVIEW_ONLY",b"No installation authority. Reverify before use.\n").map_err(err)?;
        File::open(dir).and_then(|f|f.sync_all()).map_err(err)?;
        let parent=dir.parent().filter(|p|!p.as_os_str().is_empty()).unwrap_or(Path::new("."));
        File::open(parent).and_then(|f|f.sync_all()).map_err(err)?;
    }
    println!("{}",serde_json::to_string_pretty(&status).map_err(err)?);Ok(())
}
fn main()->ExitCode {match run(){Ok(())=>ExitCode::SUCCESS,Err(e)=>{eprintln!("Review rejected: {e}");ExitCode::FAILURE}}}
