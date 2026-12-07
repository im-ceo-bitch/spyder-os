//! Streaming, signed REVIEW-only update staging. No block-device access.
use serde::Deserialize;
use sha2::{Digest,Sha256};
use spyder_trust_candidate::crypto;
use std::{fs::{self,File,OpenOptions},io::{Read,Write},os::unix::fs::{DirBuilderExt,OpenOptionsExt},path::{Path,PathBuf},process::{Command,Stdio},time::{SystemTime,UNIX_EPOCH}};
use spyder_update_review::{Result,read_bounded};
const DOMAIN:&[u8]=b"SPYDER-OTA-REVIEW-009\0";
const MAX:u64=12*1024*1024*1024+1024*1024;
const META:usize=65536;
#[derive(Deserialize)]#[serde(deny_unknown_fields)]
struct Config { base_url:String, release_public_key:String, installed_build:u64, staging_dir:PathBuf }
#[derive(Deserialize)]#[serde(deny_unknown_fields)]
struct Catalog { schema:u32,product:String,model:String,codename:String,purpose:String,build:u64,valid_from:u64,valid_until:u64,package_bytes:u64,package_sha256:String }
fn err(e:impl std::fmt::Display)->String{e.to_string()}
fn regular(p:&Path)->Result<File>{if !fs::symlink_metadata(p).map_err(err)?.file_type().is_file(){return Err("regular file required".into())}File::open(p).map_err(err)}
fn small(p:&Path,max:usize)->Result<Vec<u8>>{read_bounded(regular(p)?,max).map_err(err)}
fn decode<const N:usize>(s:&str)->Result<[u8;N]>{let mut out=[0;N];hex::decode_to_slice(s,&mut out).map_err(err)?;Ok(out)}
fn url_ok(s:&str)->bool{let Some(t)=s.strip_prefix("https://")else{return false};let Some((host,path))=t.split_once('/')else{return false};!host.is_empty()&&host.contains('.')&&!path.is_empty()&&!s.ends_with('/')&&s.len()<1024&&host.bytes().all(|b|b.is_ascii_alphanumeric()||b".-".contains(&b))&&path.split('/').all(|part|!part.is_empty()&&part!="."&&part!=".."&&part.bytes().all(|b|b.is_ascii_alphanumeric()||b"._-".contains(&b)))}
fn validated(raw:&[u8],sig:&[u8],c:&Config,now:u64)->Result<Catalog>{
 let key=decode::<32>(&c.release_public_key)?;let signature:[u8;64]=sig.try_into().map_err(|_|"signature length")?;
 let mut msg=DOMAIN.to_vec();msg.extend_from_slice(raw);if !crypto::verify(&key,&msg,&signature){return Err("catalog signature invalid".into())}
 let m:Catalog=serde_json::from_slice(raw).map_err(err)?;
 if m.schema!=1||m.product!="Spyder OS"||m.model!="SM-G960F"||m.codename!="starlte"||m.purpose!="review-only"||c.installed_build==0||m.build<=c.installed_build||m.build>i32::MAX as u64||m.valid_until<=m.valid_from||m.valid_until-m.valid_from>30*86400||now<m.valid_from||now>=m.valid_until||m.package_bytes==0||m.package_bytes>MAX||decode::<32>(&m.package_sha256).is_err(){return Err("catalog policy rejected (target, build, clock, size or purpose)".into())}Ok(m)
}
fn stream(source:Option<&Path>,base:&str,name:&str,limit:u64,mut consume:impl FnMut(&mut dyn Read)->Result<()>)->Result<()> {
 if let Some(dir)=source{return consume(&mut regular(&dir.join(name))?)}
 if !url_ok(base){return Err("configured HTTPS origin invalid".into())}
 let url=format!("{base}/{name}");let max=limit.to_string();
 let mut child=Command::new("/usr/bin/curl").args(["-q","--fail","--silent","--show-error","--proto","=https","--tlsv1.2","--connect-timeout","15","--max-time","3600","--max-filesize",&max,"--noproxy","*","--",&url]).env_clear().stdin(Stdio::null()).stdout(Stdio::piped()).stderr(Stdio::inherit()).spawn().map_err(err)?;
 let result=match child.stdout.take(){Some(mut r)=>consume(&mut r),None=>Err("missing curl pipe".into())};if result.is_err(){let _=child.kill();}let status=child.wait().map_err(err)?;result?;if !status.success(){return Err("HTTPS transfer failed".into())}Ok(())
}
fn fetch_small(source:Option<&Path>,c:&Config,name:&str,max:usize)->Result<Vec<u8>>{let mut result=Vec::new();stream(source,&c.base_url,name,max as u64,|r|{result=read_bounded(r,max).map_err(err)?;Ok(())})?;Ok(result)}
fn copy_verified(r:&mut dyn Read,w:&mut dyn Write,m:&Catalog)->Result<()> {let mut h=Sha256::new();let mut n=0u64;let mut buf=vec![0;1024*1024];loop{let k=r.read(&mut buf).map_err(err)?;if k==0{break}n+=k as u64;if n>m.package_bytes{return Err("package larger than catalog".into())}h.update(&buf[..k]);w.write_all(&buf[..k]).map_err(err)?;}if n!=m.package_bytes||h.finalize()[..]!=decode::<32>(&m.package_sha256)?[..]{return Err("package size/hash mismatch".into())}Ok(())}
fn write_new(p:&Path,b:&[u8])->Result<()> {let mut f=OpenOptions::new().write(true).create_new(true).mode(0o600).open(p).map_err(err)?;f.write_all(b).and_then(|_|f.sync_all()).map_err(err)}
fn stage(source:Option<&Path>,c:&Config,m:&Catalog,raw:&[u8],sig:&[u8])->Result<()> {
 // Private, operator-provisioned staging directory. Never write an active partition.
 let root=&c.staging_dir;if !root.is_absolute()||!fs::symlink_metadata(root).map_err(err)?.file_type().is_dir()||root.canonicalize().map_err(err)?.as_path()!=root.as_path(){return Err("canonical staging directory required".into())}
 use std::os::unix::fs::MetadataExt;let md=fs::metadata(root).map_err(err)?;if md.mode()&0o077!=0||(source.is_none()&&md.uid()!=0){return Err("staging directory must be private (0700) and root-owned for network mode".into())}
 let dir=root.join(format!("build-{}",m.build));fs::DirBuilder::new().mode(0o700).create(&dir).map_err(err)?;
 let result=(||{let p=dir.join("candidate.spu");let mut f=OpenOptions::new().write(true).create_new(true).mode(0o600).open(p).map_err(err)?;stream(source,&c.base_url,"candidate.spu",m.package_bytes,|r|copy_verified(r,&mut f,m))?;f.sync_all().map_err(err)?;write_new(&dir.join("catalog.json"),raw)?;write_new(&dir.join("catalog.sig"),sig)?;File::open(&dir).and_then(|f|f.sync_all()).map_err(err)?;write_new(&dir.join("READY_REVIEW_ONLY"),b"Verified catalog and package digest. No install permission.\n")?;File::open(&dir).and_then(|f|f.sync_all()).map_err(err)?;File::open(root).and_then(|f|f.sync_all()).map_err(err)?;Ok(())})();
 if result.is_err(){let _=fs::remove_file(dir.join("READY_REVIEW_ONLY"));let _=fs::remove_dir_all(&dir);}result
}
pub fn run(args:&[String])->Result<()> {
 let [op,config,rest @ ..]=args else{return Err("ota-check|ota-stage CONFIG [OFFLINE_FEED_DIRECTORY]".into())};if rest.len()>1{return Err("too many arguments".into())}
 let source=rest.first().map(|p|Path::new(p));if source.is_none(){use std::os::unix::fs::MetadataExt;let md=fs::symlink_metadata(config).map_err(err)?;if !md.file_type().is_file()||md.uid()!=0||md.mode()&0o077!=0{return Err("network config must be root-owned private file".into())}}let c:Config=serde_json::from_slice(&small(Path::new(config),META)?).map_err(err)?;let raw=fetch_small(source,&c,"catalog.json",META)?;let sig=fetch_small(source,&c,"catalog.sig",64)?;let now=SystemTime::now().duration_since(UNIX_EPOCH).map_err(err)?.as_secs();let m=validated(&raw,&sig,&c,now)?;
 if op=="ota-stage"{if source.is_none() && (c.staging_dir.as_path()!=Path::new("/var/lib/spyder-update/staging") || !Command::new("/usr/bin/mountpoint").args(["-q","/var/lib/spyder-update/staging"]).status().map_err(err)?.success()){return Err("network staging requires dedicated mounted volume".into())}stage(source,&c,&m,&raw,&sig)?;}println!("{}",serde_json::json!({"status":if op=="ota-stage"{"staged_review_only"}else{"available_review_only"},"build":m.build,"package_bytes":m.package_bytes,"install_allowed":false,"flash_allowed":false}));Ok(())
}
#[cfg(test)]mod tests{use super::*;use ed25519_dalek::{Signer,SigningKey};fn fixture()->(Config,Vec<u8>,Vec<u8>){let key=SigningKey::from_bytes(&[7;32]);let c=Config{base_url:"https://example.test/releases".into(),release_public_key:hex::encode(key.verifying_key().to_bytes()),installed_build:8,staging_dir:"/tmp".into()};let r=serde_json::json!({"schema":1,"product":"Spyder OS","model":"SM-G960F","codename":"starlte","purpose":"review-only","build":9,"valid_from":100,"valid_until":200,"package_bytes":3,"package_sha256":hex::encode(Sha256::digest(b"abc"))}).to_string().into_bytes();let mut msg=DOMAIN.to_vec();msg.extend_from_slice(&r);let sig=key.sign(&msg).to_bytes().to_vec();(c,r,sig)}#[test]fn policy(){let(c,r,s)=fixture();assert!(validated(&r,&s,&c,150).is_ok());assert!(validated(&r,&s,&c,200).is_err());let mut c=c;c.installed_build=9;assert!(validated(&r,&s,&c,150).is_err());}#[test]fn tamper(){let(c,r,mut s)=fixture();s[0]^=1;assert!(validated(&r,&s,&c,150).is_err());}#[test]fn streaming(){let(c,r,s)=fixture();let m=validated(&r,&s,&c,150).unwrap();assert!(copy_verified(&mut &b"abc"[..],&mut Vec::new(),&m).is_ok());for b in [&b"ab"[..],&b"abcd"[..],&b"abd"[..]]{assert!(copy_verified(&mut &*b,&mut Vec::new(),&m).is_err());}}#[test]fn origin(){assert!(url_ok("https://example.test/updates/starlte"));for s in ["http://example.test/x","https://user@example.test/x","https://example.test/a/../b","https://example.test/x?foo","https://example.test/x/"]{assert!(!url_ok(s));}}}
