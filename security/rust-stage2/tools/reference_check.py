#!/usr/bin/env python3
"""Independent reference check. Does NOT execute Rust code."""
import ctypes as C, ctypes.util, hashlib, json, struct
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from cryptography.exceptions import InvalidSignature
P=Path(__file__).resolve().parents[1]
S=C.CDLL(ctypes.util.find_library('sodium') or 'libsodium.so')
U=C.c_ulonglong; V=C.c_void_p; Z=C.c_size_t; I=C.c_int
S.sodium_init.restype=I
assert S.sodium_init()>=0
S.crypto_pwhash_alg_argon2id13.restype=I
S.crypto_pwhash.argtypes=[V,U,V,U,V,U,Z,I];S.crypto_pwhash.restype=I
enc=S.crypto_aead_xchacha20poly1305_ietf_encrypt; enc.argtypes=[V,C.POINTER(U),V,U,V,U,V,V,V];enc.restype=I
dec=S.crypto_aead_xchacha20poly1305_ietf_decrypt; dec.argtypes=[V,C.POINTER(U),V,V,U,V,U,V,V];dec.restype=I
# Public, deterministic test-only vector. Never reuse salts/nonces in a real vault.
password=b'test-vector-password'; data=b'Spyder test vector';salt=bytes(range(16));nonce=bytes(range(24));header=b'SPY2EXP\0'+salt+nonce+struct.pack('>Q',len(data));key=C.create_string_buffer(32)
assert S.crypto_pwhash(key,32,password,len(password),salt,3,64*1024*1024,S.crypto_pwhash_alg_argon2id13())==0
cipher=C.create_string_buffer(len(data)+16); n=U()
assert enc(cipher,C.byref(n),data,len(data),header,len(header),None,nonce,key)==0 and n.value==len(data)+16
ciphertext=cipher.raw
out=C.create_string_buffer(len(data));m=U()
assert dec(out,C.byref(m),None,ciphertext,len(ciphertext),header,len(header),nonce,key)==0 and out.raw==data
bad=bytes([ciphertext[0]^1])+ciphertext[1:];assert dec(out,C.byref(m),None,bad,len(bad),header,len(header),nonce,key)!=0
# Cross-language canonical manifest bytes + signature.
field=lambda b:struct.pack('>I',len(b))+b
payload=b'release';preimage=b'SPYDER-OS/TRUST-REVIEW/V1\0'+b'\x01'+field(b'starlte')+field(b'spyder-os')+struct.pack('>QQQQQ',1,5,100,200,len(payload))+hashlib.sha256(payload).digest()
k=Ed25519PrivateKey.from_private_bytes(bytes([1])*32); sig=k.sign(preimage); pub=k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw);k.public_key().verify(sig,preimage)
try:k.public_key().verify(sig,preimage+b'!')
except InvalidSignature:pass
else:raise AssertionError('tampered signature accepted')
vector={'envelope_hex':(header+ciphertext).hex(),'password_hex':password.hex(),'plaintext_hex':data.hex(),'manifest_preimage_hex':preimage.hex(),'signature_hex':sig.hex(),'public_key_hex':pub.hex()}
path=P/'tests/reference-vector.json'
if path.exists():assert json.loads(path.read_text())==vector
else:path.write_text(json.dumps(vector,indent=2)+'\n')
print('PASS independent libsodium/Ed25519 reference; Rust execution NOT tested')
