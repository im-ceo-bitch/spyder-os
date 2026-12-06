//! Password-protected experimental envelope, deliberately NOT the released SPY format.
//! Uses upstream libsodium (Argon2id + XChaCha20-Poly1305); no custom primitive.
//! No file writes, no key escrow, no recovery promise. Callers must protect input/output.
use std::os::raw::{c_int,c_ulonglong,c_void};
const MAGIC: &[u8;8] = b"SPY2EXP\0";
const SALT: usize = 16;
const NONCE: usize = 24;
const TAG: usize = 16;
const HEADER: usize = 8 + SALT + NONCE + 8;
pub const MAX_PLAINTEXT: usize = 16 * 1024 * 1024;
const OPS: c_ulonglong = 3;
const MEM: usize = 64 * 1024 * 1024;
#[derive(Debug,Eq,PartialEq)]
pub enum Error { Init, InvalidPassword, InvalidFormat, TooLarge, Resource, Authentication }
#[link(name="sodium")]
extern "C" {
    fn sodium_init() -> c_int;
    fn sodium_memzero(p:*mut c_void, len:usize);
    fn randombytes_buf(p:*mut c_void, len:usize);
    fn crypto_pwhash_alg_argon2id13() -> c_int;
    fn crypto_pwhash(out:*mut u8,outlen:c_ulonglong,passwd:*const u8,passwdlen:c_ulonglong,salt:*const u8,opslimit:c_ulonglong,memlimit:usize,alg:c_int)->c_int;
    fn crypto_aead_xchacha20poly1305_ietf_encrypt(c:*mut u8,clen:*mut c_ulonglong,m:*const u8,mlen:c_ulonglong,ad:*const u8,adlen:c_ulonglong,nsec:*const u8,npub:*const u8,k:*const u8)->c_int;
    fn crypto_aead_xchacha20poly1305_ietf_decrypt(m:*mut u8,mlen:*mut c_ulonglong,nsec:*mut u8,c:*const u8,clen:c_ulonglong,ad:*const u8,adlen:c_ulonglong,npub:*const u8,k:*const u8)->c_int;
}
fn init() -> Result<(),Error> { if unsafe { sodium_init() } < 0 { Err(Error::Init) } else { Ok(()) } }
struct Key([u8;32]);
impl Drop for Key { fn drop(&mut self) { unsafe { sodium_memzero(self.0.as_mut_ptr().cast(),self.0.len()) } } }
/// Avoids a Debug/Clone implementation; caller must avoid copying plaintext.
pub struct Plaintext(Vec<u8>);
impl Plaintext { pub fn as_bytes(&self)->&[u8] { &self.0 } }
impl Drop for Plaintext { fn drop(&mut self) { unsafe { sodium_memzero(self.0.as_mut_ptr().cast(), self.0.len()) } } }
fn derive(password:&[u8],salt:&[u8;SALT])->Result<Key,Error> {
    if password.len()<12 || password.len()>1024 { return Err(Error::InvalidPassword); }
    let mut key=Key([0;32]);
    // All buffers have the ABI-required sizes. Fixed cost prevents attacker-selected KDF parameters.
    let rc=unsafe { crypto_pwhash(key.0.as_mut_ptr(),32,password.as_ptr(),password.len() as _,salt.as_ptr(),OPS,MEM,crypto_pwhash_alg_argon2id13()) };
    if rc!=0 { Err(Error::Resource) } else { Ok(key) }
}
pub fn seal(password:&[u8], data:&[u8])->Result<Vec<u8>,Error> {
    if data.len()>MAX_PLAINTEXT { return Err(Error::TooLarge); }
    init()?;
    let mut salt=[0u8;SALT]; let mut nonce=[0u8;NONCE];
    unsafe { randombytes_buf(salt.as_mut_ptr().cast(),SALT); randombytes_buf(nonce.as_mut_ptr().cast(),NONCE); }
    let key=derive(password,&salt)?;
    let mut header=Vec::with_capacity(HEADER);
    header.extend_from_slice(MAGIC);header.extend_from_slice(&salt);header.extend_from_slice(&nonce);header.extend_from_slice(&(data.len() as u64).to_be_bytes());
    let mut ciphertext=vec![0u8;data.len()+TAG]; let mut n=0;
    let rc=unsafe { crypto_aead_xchacha20poly1305_ietf_encrypt(ciphertext.as_mut_ptr(),&mut n,data.as_ptr(),data.len() as _,header.as_ptr(),header.len() as _,std::ptr::null(),nonce.as_ptr(),key.0.as_ptr()) };
    if rc!=0 || n as usize!=ciphertext.len() {return Err(Error::Resource);}
    header.extend_from_slice(&ciphertext);Ok(header)
}
pub fn open(password:&[u8], envelope:&[u8])->Result<Plaintext,Error> {
    if envelope.len()<HEADER+TAG || &envelope[..8]!=MAGIC { return Err(Error::InvalidFormat); }
    if envelope.len()>HEADER+TAG+MAX_PLAINTEXT { return Err(Error::TooLarge); }
    let salt: &[u8;SALT]=envelope[8..8+SALT].try_into().map_err(|_|Error::InvalidFormat)?;
    let nonce=&envelope[8+SALT..8+SALT+NONCE];
    let len=u64::from_be_bytes(envelope[HEADER-8..HEADER].try_into().map_err(|_|Error::InvalidFormat)?);
    if len>MAX_PLAINTEXT as u64 || len as usize!=envelope.len()-HEADER-TAG {return Err(Error::InvalidFormat);}
    init()?;
    let key=derive(password,salt)?;
    // Allocate at least one byte to give C a valid non-null output even for an empty message.
    let mut plaintext=Plaintext(vec![0u8;(len as usize).max(1)]);let mut n=0;
    let rc=unsafe { crypto_aead_xchacha20poly1305_ietf_decrypt(plaintext.0.as_mut_ptr(),&mut n,std::ptr::null_mut(),envelope[HEADER..].as_ptr(),(envelope.len()-HEADER) as _,envelope.as_ptr(),HEADER as _,nonce.as_ptr(),key.0.as_ptr()) };
    if rc!=0 || n!=len {return Err(Error::Authentication);}
    if len==0 { plaintext.0[0]=0; plaintext.0.clear(); }
    Ok(plaintext)
}
