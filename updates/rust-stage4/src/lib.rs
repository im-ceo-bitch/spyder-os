#![forbid(unsafe_code)]
//! Review-only update protocol. No partition, bootloader, mount or reboot operations.
use serde::{Deserialize, Serialize};
use spyder_trust_candidate::trust::{self, Manifest, Policy, Role, SignedBy};
use std::io::{self, Read};

pub const MAGIC: &[u8; 8] = b"SPUREV01";
pub const MAX_HEADER: usize = 64 * 1024;
pub const MAX_BUNDLE: usize = 12 + MAX_HEADER + trust::MAX_PAYLOAD;
pub const TARGET: &str = "starlte";
pub const PRODUCT: &str = "spyder-os";
pub type Result<T> = std::result::Result<T, String>;

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct LocalPolicy {
    pub epoch: u64,
    pub release_threshold: usize,
    pub release_keys: Vec<String>,
    pub witness_threshold: usize,
    pub witness_keys: Vec<String>,
}
fn decode<const N: usize>(value: &str) -> Result<[u8; N]> {
    if value.len() != N * 2 { return Err("invalid hex length".into()); }
    let mut out = [0; N];
    hex::decode_to_slice(value, &mut out).map_err(|e| e.to_string())?;
    Ok(out)
}
impl LocalPolicy {
    fn policies(&self) -> Result<(Policy, Policy)> {
        let make = |role, threshold, keys: &[String]| -> Result<Policy> {
            if keys.len() > 16 { return Err("too many keys".into()); }
            let p = Policy { role, target: TARGET.into(), product: PRODUCT.into(), epoch: self.epoch,
                threshold, keys: keys.iter().map(|k| decode::<32>(k)).collect::<Result<Vec<_>>>()? };
            p.validate().map_err(|e| format!("policy: {e:?}"))?;
            Ok(p)
        };
        let r = make(Role::SystemRelease, self.release_threshold, &self.release_keys)?;
        let w = make(Role::Witness, self.witness_threshold, &self.witness_keys)?;
        if r.keys.iter().any(|k| w.keys.contains(k)) { return Err("overlapping authorities".into()); }
        Ok((r,w))
    }
}
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct WireManifest {
    pub target: String, pub product: String, pub epoch: u64, pub version: u64,
    pub valid_from: u64, pub valid_until: u64, pub payload_len: u64, pub payload_hash: String,
}
impl WireManifest {
    pub fn to_manifest(&self, role: Role) -> Result<Manifest> {
        Ok(Manifest { role, target: self.target.clone(), product: self.product.clone(), epoch: self.epoch,
            version: self.version, valid_from: self.valid_from, valid_until: self.valid_until,
            payload_len: self.payload_len, payload_hash: decode(&self.payload_hash)? })
    }
}
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct WireSignature { pub key: String, pub signature: String }
fn signatures(input: &[WireSignature]) -> Result<Vec<SignedBy>> {
    if input.len() > 16 { return Err("too many signatures".into()); }
    input.iter().map(|s| Ok(SignedBy { key: decode(&s.key)?, signature: decode(&s.signature)? })).collect()
}
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Header {
    pub release: WireManifest, pub release_signatures: Vec<WireSignature>,
    pub witness: WireManifest, pub witness_signatures: Vec<WireSignature>,
}
#[derive(Debug)]
pub struct Bundle { pub header: Header, pub payload: Vec<u8> }
impl Bundle {
    pub fn read(mut input: impl Read) -> Result<Self> {
        let mut prefix = [0u8;12];
        input.read_exact(&mut prefix).map_err(|e| e.to_string())?;
        if &prefix[..8] != MAGIC { return Err("not an SPU review package".into()); }
        let len = u32::from_be_bytes(prefix[8..].try_into().map_err(|_| "header length")?) as usize;
        if len == 0 || len > MAX_HEADER { return Err("header size exceeds limit".into()); }
        let mut raw = vec![0;len]; input.read_exact(&mut raw).map_err(|e| e.to_string())?;
        let header: Header = serde_json::from_slice(&raw).map_err(|e| e.to_string())?;
        let n = header.release.payload_len;
        if n == 0 || n > trust::MAX_PAYLOAD as u64 { return Err("payload size exceeds limit".into()); }
        let mut payload = Vec::new();
        input.by_ref().take(n + 1).read_to_end(&mut payload).map_err(|e| e.to_string())?;
        if payload.len() as u64 != n { return Err("truncated or trailing payload".into()); }
        Ok(Self { header, payload })
    }
    pub fn encode(&self) -> Result<Vec<u8>> {
        let h = serde_json::to_vec(&self.header).map_err(|e| e.to_string())?;
        if h.is_empty() || h.len() > MAX_HEADER || self.payload.is_empty() || self.payload.len() > trust::MAX_PAYLOAD || self.payload.len() as u64 != self.header.release.payload_len { return Err("bundle size".into()); }
        let mut out = Vec::with_capacity(12+h.len()+self.payload.len());
        out.extend_from_slice(MAGIC); out.extend_from_slice(&(h.len() as u32).to_be_bytes()); out.extend_from_slice(&h); out.extend_from_slice(&self.payload); Ok(out)
    }
    pub fn verify(&self, local: &LocalPolicy, now: Option<u64>, floor: u64) -> Result<ReviewApproval> {
        let (rp, wp) = local.policies()?;
        let r = self.header.release.to_manifest(Role::SystemRelease)?;
        let w = self.header.witness.to_manifest(Role::Witness)?;
        let release = trust::verify(&rp, &r, &self.payload, &signatures(&self.header.release_signatures)?, now, floor).map_err(|e| format!("release: {e:?}"))?;
        trust::verify_witness(&release,&rp,&wp,&w,&signatures(&self.header.witness_signatures)?,now,floor).map_err(|e| format!("witness: {e:?}"))?;
        Ok(ReviewApproval { version: release.version(), epoch: local.epoch, digest: release.manifest_hash() })
    }
}
/// This type confers NO installation privilege. It deliberately cannot represent chain finality.
#[derive(Debug)]
pub struct ReviewApproval { version: u64, epoch: u64, digest: [u8;32] }
impl ReviewApproval {
    pub fn version(&self) -> u64 { self.version }
    pub fn epoch(&self) -> u64 { self.epoch }
    pub fn digest_hex(&self) -> String { hex::encode(self.digest) }
}

/// Pure model of a future boot-controller transaction. Never changes device state.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Slot { A, B }
impl Slot { fn other(self) -> Self { match self { Self::A => Self::B, Self::B => Self::A } } }
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Phase { Idle, Prepared { version: u64, slot: Slot }, Trial { version: u64, slot: Slot, attempts: u8 } }
#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
pub struct Model { active: Slot, floor: u64, epoch: u64, phase: Phase }
impl Model {
    pub fn new(epoch: u64, floor: u64) -> Result<Self> {
        if epoch == 0 || floor == 0 { return Err("nonzero local epoch and installed version required".into()); }
        Ok(Self { active: Slot::A, floor, epoch, phase: Phase::Idle })
    }
    pub fn phase(&self) -> &Phase { &self.phase }
    pub fn active(&self) -> Slot { self.active }
    pub fn floor(&self) -> u64 { self.floor }
    pub fn prepare(&mut self, approved: &ReviewApproval) -> Result<()> {
        if self.phase != Phase::Idle || approved.epoch != self.epoch || approved.version <= self.floor { return Err("invalid prepare transition".into()); }
        self.phase = Phase::Prepared {version: approved.version, slot:self.active.other()}; Ok(())
    }
    pub fn trial(&mut self) -> Result<()> {
        match self.phase.clone() { Phase::Prepared {version,slot} => {self.phase=Phase::Trial{version,slot,attempts:1}; Ok(())}, _=>Err("nothing prepared".into()) }
    }
    pub fn failed_boot(&mut self) -> Result<()> {
        match self.phase.clone() { Phase::Trial{version,slot,attempts:1}=>{self.phase=Phase::Trial{version,slot,attempts:2}; Ok(())}, Phase::Trial{..}=>{self.phase=Phase::Idle; Ok(())}, _=>Err("no trial boot".into()) }
    }
    pub fn healthy_boot(&mut self) -> Result<()> {
        match self.phase.clone() { Phase::Trial{version,slot,..}=>{self.active=slot;self.floor=version;self.phase=Phase::Idle;Ok(())}, _=>Err("no trial boot".into()) }
    }
    pub fn cancel(&mut self) -> Result<()> {
        if matches!(self.phase, Phase::Prepared{..}) {self.phase=Phase::Idle;Ok(())}else{Err("cannot cancel".into())}
    }
}

pub fn read_bounded(mut r: impl Read, max: usize) -> io::Result<Vec<u8>> {
    let mut bytes = Vec::new(); r.by_ref().take(max as u64+1).read_to_end(&mut bytes)?;
    if bytes.len()>max {return Err(io::Error::new(io::ErrorKind::InvalidData,"size limit"));} Ok(bytes)
}
