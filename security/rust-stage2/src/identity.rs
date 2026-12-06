//! Local challenge verification using the chain's strict Ed25519 primitive.
//! A trusted authentication service must generate fresh unpredictable challenges,
//! bind the expected key to the account, and consume challenges exactly once.
use crate::{codec,crypto};
#[derive(Debug,Clone)]
pub struct Challenge { pub nonce:[u8;32], pub audience:String, pub expires:u64 }
impl Challenge {
    pub fn preimage(&self)->Option<Vec<u8>> {
        if self.nonce==[0;32] || self.audience.is_empty() || self.audience.len()>96 || !self.audience.bytes().all(|b|b.is_ascii_alphanumeric()||matches!(b,b'-'|b'_'|b'.')) || self.expires==0 { return None; }
        let mut out=b"SPYDER-OS/IDENTITY-REVIEW/V1\0".to_vec();
        out.extend_from_slice(&self.nonce);codec::push_str(&mut out,&self.audience);codec::push_u64(&mut out,self.expires);Some(out)
    }
    pub fn verify(&self, expected_key:&[u8;32], signature:&[u8;64], expected_audience:&str, now:Option<u64>)->bool {
        let Some(t)=now else{return false};
        if t==0 || t>=self.expires || self.expires-t>300 || self.audience!=expected_audience{return false;}
        self.preimage().map(|p|crypto::verify(expected_key,&p,signature)).unwrap_or(false)
    }
}
