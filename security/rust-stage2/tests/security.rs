use spyder_trust_candidate::{address,chain,codec,crypto,identity,policy,trust,vault};
use ed25519_dalek::SigningKey;
use trust::{Role,Manifest,Policy,SignedBy,Error};
fn key(n:u8)->SigningKey {SigningKey::from_bytes(&[n;32])}
fn pubkey(k:&SigningKey)->[u8;32]{k.verifying_key().to_bytes()}
fn policy_for(role:Role,keys:&[SigningKey])->Policy {Policy{role,target:"starlte".into(),product:"spyder-os".into(),epoch:1,threshold:2,keys:keys.iter().map(pubkey).collect()}}
fn manifest(role:Role,data:&[u8])->Manifest {Manifest{role,target:"starlte".into(),product:"spyder-os".into(),epoch:1,version:5,valid_from:100,valid_until:200,payload_len:data.len() as u64,payload_hash:codec::hash(data)}}
fn sign(m:&Manifest,k:&SigningKey)->SignedBy {SignedBy{key:pubkey(k),signature:crypto::sign(k,&m.preimage().unwrap())}}
#[test] fn imported_crypto_known_vector(){
    let k=SigningKey::from_bytes(&hex::decode("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60").unwrap().try_into().unwrap());
    assert_eq!(hex::encode(pubkey(&k)),"d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a");
    let sig=crypto::sign(&k,b"");
    assert_eq!(hex::encode(sig),"e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b");
    assert!(crypto::verify(&pubkey(&k),b"",&sig));assert!(!crypto::verify(&pubkey(&k),b"modified",&sig));
    assert_eq!(codec::hex_hash(b"abc"),"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
    assert!(address::validate(&chain::chain_address(&pubkey(&k))));assert!(!address::validate("spider1bad"));
}
#[test] fn trust_rejects_tampering_and_replay(){
    let keys=[key(1),key(2),key(3)];let p=policy_for(Role::SystemRelease,&keys);let data=b"release";let m=manifest(Role::SystemRelease,data);let a=sign(&m,&keys[0]);let b=sign(&m,&keys[1]);let sigs=[a.clone(),b.clone()];
    let v=trust::verify(&p,&m,data,&sigs,Some(150),4).unwrap();assert_eq!(v.version(),5);
    assert_eq!(trust::verify(&p,&m,b"Release",&sigs,Some(150),4),Err(Error::PayloadMismatch));
    assert_eq!(trust::verify(&p,&m,data,&sigs,Some(150),5),Err(Error::Rollback));
    assert_eq!(trust::verify(&p,&m,data,&sigs,Some(200),4),Err(Error::Expired));
    assert_eq!(trust::verify(&p,&m,data,&sigs,None,4),Err(Error::InvalidClock));
    assert_eq!(trust::verify(&p,&m,data,&[a.clone()],Some(150),4),Err(Error::InsufficientSignatures));
    assert_eq!(trust::verify(&p,&m,data,&[a.clone(),a.clone()],Some(150),4),Err(Error::DuplicateSigner));
    assert_eq!(trust::verify(&p,&m,data,&[a.clone(),sign(&m,&key(9))],Some(150),4),Err(Error::UnknownSigner));
    let mut bad=b.clone();bad.signature[0]^=1;assert_eq!(trust::verify(&p,&m,data,&[a.clone(),bad],Some(150),4),Err(Error::BadSignature));
    let mut other=m.clone();other.role=Role::Application;assert_eq!(trust::verify(&p,&other,data,&sigs,Some(150),4),Err(Error::WrongScope));
    let mut changed=m.clone();changed.version+=1;assert_eq!(trust::verify(&p,&changed,data,&sigs,Some(150),4),Err(Error::BadSignature));
    assert_eq!(chain::require_chain_confirmation(&v,chain::ChainStatus::Offline),Err(Error::ChainUnverified));
    assert_eq!(chain::require_chain_confirmation(&v,chain::ChainStatus::ResearchDevnetUnverified),Err(Error::ChainUnverified));
}
#[test] fn policy_validation(){
    let keys=[key(1),key(2)];let mut p=policy_for(Role::SystemRelease,&keys);p.threshold=1;assert_eq!(p.validate(),Err(Error::InvalidPolicy));p.threshold=2;p.keys[1]=p.keys[0];assert_eq!(p.validate(),Err(Error::InvalidPolicy));
}
#[test] fn witness_is_independent_and_bound_to_manifest(){
    let keys=[key(1),key(2)];let wkeys=[key(3),key(4)];let p=policy_for(Role::SystemRelease,&keys);let wp=policy_for(Role::Witness,&wkeys);let data=b"update";let m=manifest(Role::SystemRelease,data);let v=trust::verify(&p,&m,data,&[sign(&m,&keys[0]),sign(&m,&keys[1])],Some(150),4).unwrap();
    let w=manifest(Role::Witness,&v.manifest_hash());let sigs=[sign(&w,&wkeys[0]),sign(&w,&wkeys[1])];assert!(trust::verify_witness(&v,&p,&wp,&w,&sigs,Some(150),4).is_ok());
    let overlap=policy_for(Role::Witness,&[key(1),key(4)]);assert_eq!(trust::verify_witness(&v,&p,&overlap,&w,&sigs,Some(150),4),Err(Error::InvalidPolicy));
    let wrong=manifest(Role::Witness,&[7;32]);assert_eq!(trust::verify_witness(&v,&p,&wp,&wrong,&[sign(&wrong,&wkeys[0]),sign(&wrong,&wkeys[1])],Some(150),4),Err(Error::PayloadMismatch));
}
#[test] fn app_role_and_capabilities(){
    let k=key(8);let mut p=policy_for(Role::Application,&[key(8)]);p.threshold=1;let data=b"app";let m=manifest(Role::Application,data);assert!(trust::verify(&p,&m,data,&[sign(&m,&k)],Some(150),4).is_ok());
    use policy::{Capability as C,Operation as O};let mut g=policy::Grants::default();assert!(!policy::allows(&g,O::Use(C::Camera)));g.declared.insert(C::Camera);assert!(!policy::allows(&g,O::Use(C::Camera)));g.user_approved.insert(C::Camera);assert!(policy::allows(&g,O::Use(C::Camera)));assert!(!policy::allows(&g,O::ReadRawKey));assert!(!policy::allows(&g,O::InstallSystem));assert!(!policy::allows(&g,O::WriteSystemPartition));assert!(!policy::allows(&g,O::ReadOtherAppData));
}
#[test] fn challenge_is_domain_bound(){
    let k=key(8);let c=identity::Challenge{nonce:[1;32],audience:"spyder-local".into(),expires:200};let s=crypto::sign(&k,&c.preimage().unwrap());assert!(c.verify(&pubkey(&k),&s,"spyder-local",Some(150)));assert!(!c.verify(&pubkey(&k),&s,"other",Some(150)));assert!(!c.verify(&pubkey(&k),&s,"spyder-local",Some(200)));assert!(!c.verify(&pubkey(&key(9)),&s,"spyder-local",Some(150)));let mut other=c.clone();other.nonce[0]^=1;assert!(!other.verify(&pubkey(&k),&s,"spyder-local",Some(150)));
}
#[test] fn vault_roundtrip_and_negative_cases(){
    let password=b"test-only-password-123";let data=b"private document";let a=vault::seal(password,data).unwrap();let b=vault::seal(password,data).unwrap();assert_ne!(a,b);assert_eq!(vault::open(password,&a).unwrap().as_bytes(),data);assert!(!a.windows(data.len()).any(|w|w==data));
    assert!(matches!(vault::open(b"incorrect password",&a),Err(vault::Error::Authentication)));let mut changed=a.clone();changed[9]^=1;assert!(matches!(vault::open(password,&changed),Err(vault::Error::Authentication)));let mut changed=a.clone();*changed.last_mut().unwrap()^=1;assert!(matches!(vault::open(password,&changed),Err(vault::Error::Authentication)));assert!(vault::open(password,&a[..a.len()-1]).is_err());assert!(vault::seal(b"short",data).is_err());assert_eq!(vault::open(password,&vault::seal(password,b"").unwrap()).unwrap().as_bytes(),b"");
}
#[test] fn independent_reference_vector(){
    let v:serde_json::Value=serde_json::from_str(include_str!("reference-vector.json")).unwrap();
    let bytes=|name:&str|hex::decode(v[name].as_str().unwrap()).unwrap();
    let m=manifest(Role::SystemRelease,b"release");assert_eq!(m.preimage().unwrap(),bytes("manifest_preimage_hex"));
    let key:[u8;32]=bytes("public_key_hex").try_into().unwrap();let sig:[u8;64]=bytes("signature_hex").try_into().unwrap();assert!(crypto::verify(&key,&m.preimage().unwrap(),&sig));
    assert_eq!(vault::open(&bytes("password_hex"),&bytes("envelope_hex")).unwrap().as_bytes(),bytes("plaintext_hex").as_slice());
}
