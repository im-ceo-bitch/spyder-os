#!/usr/bin/env python3
"""Generate PUBLIC TEST KEYS only. Independent implementation of Stage II signing wire format."""
import hashlib,json,struct,sys
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
D=b'SPYDER-OS/TRUST-REVIEW/V1\0'
def sha(b):return hashlib.sha256(b).digest()
def string(s):
    b=s.encode();return struct.pack('>I',len(b))+b
def manifest(payload):return dict(target='starlte',product='spyder-os',epoch=1,version=30,valid_from=100,valid_until=200,payload_len=len(payload),payload_hash=sha(payload).hex())
def preimage(m,role):return D+bytes([role])+string(m['target'])+string(m['product'])+struct.pack('>5Q',*(m[k] for k in ('epoch','version','valid_from','valid_until','payload_len')))+bytes.fromhex(m['payload_hash'])
def key(i):return Ed25519PrivateKey.from_private_bytes(bytes([i])*32)
def pub(i):return key(i).public_key().public_bytes(Encoding.Raw,PublicFormat.Raw).hex()
def sign(m,role,i):return dict(key=pub(i),signature=key(i).sign(preimage(m,role)).hex())
def main(out):
    out.mkdir();payload=b'SPYDER REVIEW FIXTURE ONLY\n';r=manifest(payload);w=manifest(sha(preimage(r,1)))
    header=dict(release=r,release_signatures=[sign(r,1,i) for i in (1,2)],witness=w,witness_signatures=[sign(w,3,i) for i in (3,4)])
    raw=json.dumps(header,separators=(',',':')).encode();bundle=b'SPUREV01'+struct.pack('>I',len(raw))+raw+payload
    (out/'fixture.spu').write_bytes(bundle);(out/'tampered.spu').write_bytes(bundle[:-1]+bytes([bundle[-1]^1]));(out/'policy.json').write_text(json.dumps(dict(epoch=1,release_threshold=2,release_keys=[pub(i) for i in (1,2)],witness_threshold=2,witness_keys=[pub(i) for i in (3,4)])))
    for m,role,sigs in [(r,1,header['release_signatures']),(w,3,header['witness_signatures'])]:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        for s in sigs:Ed25519PublicKey.from_public_bytes(bytes.fromhex(s['key'])).verify(bytes.fromhex(s['signature']),preimage(m,role))
    print('Independent fixture: four signatures valid; all keys PUBLIC TEST ONLY')
if __name__=='__main__':main(Path(sys.argv[1]))
