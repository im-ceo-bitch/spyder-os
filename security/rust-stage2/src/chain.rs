//! Explicitly fail closed until a pinned-genesis, authenticated chain proof verifier
//! and a release registry protocol have been independently validated.
use crate::trust::{Error, Verified};
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ChainStatus { Offline, ResearchDevnetUnverified }
/// No remote claims are accepted as authority in this candidate. No bypass flag.
pub fn require_chain_confirmation(_release: &Verified, _status: ChainStatus) -> Result<(), Error> {
    Err(Error::ChainUnverified)
}
/// Existing chain address scheme, not a local device identity or authentication proof.
pub fn chain_address(public_key: &[u8;32]) -> String { crate::address::from_public_key(public_key) }
