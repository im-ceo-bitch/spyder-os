//! Canonical, domain-separated release/app verification. Trust configuration and
//! rollback floors MUST come from a protected local authority, never a package.
use crate::{codec, crypto};
use std::collections::BTreeSet;

pub const MAX_PAYLOAD: usize = 64 * 1024 * 1024; // review cap, not production OTA limit
const MAX_KEYS: usize = 16;
const MAX_VALIDITY: u64 = 31 * 24 * 60 * 60;
const DOMAIN: &[u8] = b"SPYDER-OS/TRUST-REVIEW/V1\0";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Role { SystemRelease, Application, Witness }
impl Role { fn tag(self) -> u8 { match self { Self::SystemRelease => 1, Self::Application => 2, Self::Witness => 3 } } }

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum Error { InvalidPolicy, InvalidManifest, WrongScope, Expired, InvalidClock, Rollback, PayloadMismatch, InsufficientSignatures, DuplicateSigner, UnknownSigner, BadSignature, ChainUnverified }

#[derive(Clone, Debug)]
pub struct Manifest {
    pub role: Role,
    pub target: String,
    pub product: String,
    pub epoch: u64,
    pub version: u64,
    pub valid_from: u64,
    pub valid_until: u64,
    pub payload_len: u64,
    pub payload_hash: [u8;32],
}
fn token(s: &str) -> bool {
    !s.is_empty() && s.len() <= 96 && s.bytes().all(|b| b.is_ascii_alphanumeric() || matches!(b,b'.'|b'_'|b'-'))
}
impl Manifest {
    pub fn preimage(&self) -> Result<Vec<u8>, Error> {
        if !token(&self.target) || !token(&self.product) || self.epoch == 0 || self.version == 0 || self.valid_from == 0 || self.valid_until <= self.valid_from || self.valid_until-self.valid_from > MAX_VALIDITY || self.payload_len == 0 || self.payload_len > MAX_PAYLOAD as u64 {
            return Err(Error::InvalidManifest);
        }
        let mut b = DOMAIN.to_vec();
        codec::push_u8(&mut b, self.role.tag());
        codec::push_str(&mut b, &self.target);
        codec::push_str(&mut b, &self.product);
        for x in [self.epoch,self.version,self.valid_from,self.valid_until,self.payload_len] { codec::push_u64(&mut b,x); }
        b.extend_from_slice(&self.payload_hash);
        Ok(b)
    }
}
#[derive(Clone, Debug)]
pub struct SignedBy { pub key: [u8;32], pub signature: [u8;64] }
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Policy {
    pub role: Role,
    pub target: String,
    pub product: String,
    pub epoch: u64,
    pub threshold: usize,
    pub keys: Vec<[u8;32]>,
}
impl Policy {
    pub fn validate(&self) -> Result<(), Error> {
        if !token(&self.target) || !token(&self.product) || self.epoch == 0 || self.keys.is_empty() || self.keys.len() > MAX_KEYS || self.threshold == 0 || self.threshold > self.keys.len() || (self.role != Role::Application && self.threshold < 2) {
            return Err(Error::InvalidPolicy);
        }
        let mut seen = BTreeSet::new();
        for k in &self.keys {
            let key = ed25519_dalek::VerifyingKey::from_bytes(k).map_err(|_| Error::InvalidPolicy)?;
            if key.is_weak() || !seen.insert(*k) { return Err(Error::InvalidPolicy); }
        }
        Ok(())
    }
}
/// Review result only: verification of bytes under supplied local policy, not installation authority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Verified { manifest_hash: [u8;32], version: u64, payload_hash: [u8;32], role: Role, target: String, product: String, epoch: u64, policy: Policy }
impl Verified {
    pub fn manifest_hash(&self) -> [u8;32] { self.manifest_hash }
    pub fn version(&self) -> u64 { self.version }
    pub fn payload_hash(&self) -> [u8;32] { self.payload_hash }
}
/// `now` must originate in a trusted time source. `floor` is the last committed
/// version for this role, target, product and epoch. A caller-provided floor is
/// not rollback protection until it is persisted atomically and protected.
pub fn verify(policy: &Policy, manifest: &Manifest, payload: &[u8], signatures: &[SignedBy], now: Option<u64>, floor: u64) -> Result<Verified, Error> {
    policy.validate()?;
    let preimage = manifest.preimage()?;
    if (manifest.role, manifest.target.as_str(), manifest.product.as_str(), manifest.epoch) != (policy.role,policy.target.as_str(),policy.product.as_str(),policy.epoch) { return Err(Error::WrongScope); }
    let t = now.filter(|v| *v > 0).ok_or(Error::InvalidClock)?;
    if t < manifest.valid_from || t >= manifest.valid_until { return Err(Error::Expired); }
    if manifest.version <= floor { return Err(Error::Rollback); }
    if payload.len() > MAX_PAYLOAD || payload.len() as u64 != manifest.payload_len || codec::hash(payload) != manifest.payload_hash { return Err(Error::PayloadMismatch); }
    if signatures.len() < policy.threshold || signatures.len() > policy.keys.len() { return Err(Error::InsufficientSignatures); }
    let mut seen = BTreeSet::new();
    for s in signatures {
        if !seen.insert(s.key) { return Err(Error::DuplicateSigner); }
        if !policy.keys.contains(&s.key) { return Err(Error::UnknownSigner); }
        if !crypto::verify(&s.key,&preimage,&s.signature) { return Err(Error::BadSignature); }
    }
    Ok(Verified { manifest_hash: codec::hash(&preimage), version: manifest.version, payload_hash: manifest.payload_hash, role: manifest.role, target: manifest.target.clone(), product: manifest.product.clone(), epoch: manifest.epoch, policy: policy.clone() })
}

/// Optional independent witness approval of the release manifest digest. This is
/// NOT chain finality. Both policies must be supplied by the local trust store.
pub fn verify_witness(release: &Verified, release_policy: &Policy, witness_policy: &Policy, witness: &Manifest, signatures: &[SignedBy], now: Option<u64>, floor: u64) -> Result<Verified, Error> {
    release_policy.validate()?; witness_policy.validate()?;
    if &release.policy != release_policy || release.role != Role::SystemRelease || release.target != release_policy.target || release.product != release_policy.product || release.epoch != release_policy.epoch || release_policy.role != Role::SystemRelease || witness_policy.role != Role::Witness || release_policy.target != witness_policy.target || release_policy.product != witness_policy.product || release_policy.epoch != witness_policy.epoch || witness.version != release.version || release_policy.keys.iter().any(|k| witness_policy.keys.contains(k)) {
        return Err(Error::InvalidPolicy);
    }
    // This witness binds the manifest, not merely the OS payload hash.
    verify(witness_policy,witness,&release.manifest_hash,signatures,now,floor)
}
