//! Deny-by-default policy model, not an OS sandbox. Actual credentials must be
//! supplied by a trusted process manager; callers must never self-assert a grant.
#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub enum Capability { OwnFiles, Network, Camera, Microphone, Location, ChainRead, RequestSignature }
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Operation { Use(Capability), ReadRawKey, InstallSystem, WriteSystemPartition, ReadOtherAppData }
#[derive(Clone, Debug, Default)]
pub struct Grants { pub declared: std::collections::BTreeSet<Capability>, pub user_approved: std::collections::BTreeSet<Capability> }
/// Even granted signature requests are requests for a broker, not key access or
/// user consent for a specific transaction. No kernel enforcement is installed.
pub fn allows(grants: &Grants, operation: Operation) -> bool {
    match operation {
        Operation::Use(c) => grants.declared.contains(&c) && grants.user_approved.contains(&c),
        _ => false,
    }
}
