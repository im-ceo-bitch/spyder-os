#!/usr/bin/env python3
"""Offline review signing and CI artifact inventory. Never signs an install release."""
import argparse, hashlib, json, os, re, shutil, tempfile, time, zipfile
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization

DOMAIN = b'SPYDER-SPU-REVIEW-V1\0'
CATALOG_DOMAIN = b'SPYDER-OTA-REVIEW-009\0'
VARIANTS = ('005','006','007','013','014','015')
LIMIT = 8 * 1024**3

def require(ok, message):
    if not ok: raise ValueError(message)

def raw(m): return json.dumps(m, sort_keys=True, separators=(',',':')).encode()
def regular(p):
    require(p.is_file() and not p.is_symlink(), f'Expected regular file: {p}')
    return p

def hash_file(p, dst=None):
    h=hashlib.sha256(); n=0
    with regular(p).open('rb') as f:
        while b:=f.read(1024*1024):
            n+=len(b); require(n<=12*1024**3+1024*1024,'File too large'); h.update(b)
            if dst is not None: dst.write(b)
    return n,h.hexdigest()

def read_json(p):
    require(regular(p).stat().st_size<=1024*1024,'Metadata too large')
    def unique(pairs):
        out={}
        for k,v in pairs: require(k not in out,'Duplicate metadata key');out[k]=v
        return out
    return json.loads(p.read_text(),object_pairs_hook=unique)

def inventory(root):
    root=root.resolve(); m=read_json(root/'manifest.json'); require(m.get('target')=='starlte-arm64' and m.get('flash_allowed') is False,'Not a starlte review build')
    p=root/'spyder-rootfs.ext4';n,h=hash_file(p);meta=m['files'][p.name];require(n==meta['bytes'] and h==meta['sha256'],'RootFS hash mismatch')
    with p.open('rb') as f:f.seek(1080);require(f.read(2)==b'\x53\xef','Not ext4')
    out={'schema':1,'purpose':'review-only','model':'SM-G960F','codename':'starlte','rootfs':{'path':p.name,'size':n,'sha256':h},'boot':{},'flash_allowed':False,'install_allowed':False,'hardware_verified':False,'blockers':['hardware_acceptance','verified_pit_and_units','recovery_and_backup','device_verified_boot','trusted_release_key','single_slot_recovery_transaction','power_and_storage_validation']}
    for v in VARIANTS:
        d=root/f'hardware-{v}';require(d.is_dir() and not d.is_symlink(),'Missing candidate directory');r=read_json(d/'validation.json');require(r.get('flash_allowed') is False and r.get('physical_boot_verified') is False and r.get('kernel_rebuilt') is True,'Unexpected boot policy')
        p=d/f'starlte-container-{v}-REVIEW-ONLY.bin';n,h=hash_file(p);require(n==r['container_bytes'] and h==r['container_sha256'] and n<=128*1024**2,'BOOT hash or size mismatch')
        with p.open('rb') as f:require(f.read(8)==b'ANDROID!','Not Android boot container')
        out['boot'][v]={'path':str(p.relative_to(root)),'size':n,'sha256':h}
    for name in ('stability-006.json','stability-008.json','display-013.json','cpu-014.json','sleep-015.json'):
        report=read_json(root/name);require(report.get('flash_allowed') is False and report.get('hardware_verified') is False and report.get('rootfs_sha256')==out['rootfs']['sha256'],'Wrong stability report')
    return out

def keygen(directory):
    directory.mkdir(mode=0o700);key=Ed25519PrivateKey.generate()
    fd=os.open(directory/'review-private.key',os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    with os.fdopen(fd,'wb') as f:f.write(key.private_bytes(serialization.Encoding.Raw,serialization.PrivateFormat.Raw,serialization.NoEncryption()))
    (directory/'review-public.key').write_bytes(key.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw))

def pack(root,output,keypath,version,build,variant,valid_days):
    require(re.fullmatch(r'[0-9]+(?:\.[0-9]+){1,3}(?:-[A-Za-z0-9.-]+)?',version) and len(version)<=64,'Invalid version');require(0<build<=2**31-1 and 1<=valid_days<=30,'Invalid build or validity');require(not output.exists(),'Output already exists')
    require(regular(keypath).stat().st_size==32,'Expected raw private review key');key=Ed25519PrivateKey.from_private_bytes(keypath.read_bytes());inv=inventory(root);require(inv==read_json(root/'release-009.json'),'CI release inventory differs')
    output.parent.mkdir(parents=True,exist_ok=True)
    # Build in private sibling directory. Copy/hash exact bytes; publish only on success.
    with tempfile.TemporaryDirectory(prefix='.spu-review-',dir=output.parent) as td:
        t=Path(td);items=[]
        for role,meta in [('boot',inv['boot'][variant]),('rootfs',inv['rootfs'])]:
            with (t/role).open('xb') as dst:n,h=hash_file(root/meta['path'],dst)
            require(n==meta['size'] and h==meta['sha256'] and n<=LIMIT,'Image changed while packaging');items.append(dict(role=role,path=f'images/{role}.img',size=n,sha256=h))
        manifest=dict(schema=1,product='Spyder OS',model='SM-G960F',codename='starlte',version=version,build=build,purpose='review-only',images=items);m=raw(manifest)
        with zipfile.ZipFile(t/'candidate.spu','w',compression=zipfile.ZIP_STORED,allowZip64=True) as z:
            z.writestr('manifest.json',m);z.writestr('signature.ed25519',key.sign(DOMAIN+m))
            for i in items:z.write(t/i['role'],i['path'])
        n,h=hash_file(t/'candidate.spu');now=int(time.time());c=raw(dict(schema=1,product='Spyder OS',model='SM-G960F',codename='starlte',purpose='review-only',build=build,valid_from=now-60,valid_until=now-60+valid_days*86400,package_bytes=n,package_sha256=h));(t/'catalog.json').write_bytes(c);(t/'catalog.sig').write_bytes(key.sign(CATALOG_DOMAIN+c))
        output.mkdir(mode=0o700)
        try:
            for name in ('candidate.spu','catalog.json','catalog.sig'):os.link(t/name,output/name)
        except BaseException:shutil.rmtree(output);raise
    return manifest

def main():
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='cmd',required=True)
    i=s.add_parser('inventory');i.add_argument('artifact',type=Path)
    k=s.add_parser('keygen');k.add_argument('directory',type=Path)
    b=s.add_parser('pack');b.add_argument('artifact',type=Path);b.add_argument('output',type=Path);b.add_argument('--private-key',type=Path,required=True);b.add_argument('--version',required=True);b.add_argument('--build',type=int,required=True);b.add_argument('--variant',choices=VARIANTS,default='005');b.add_argument('--valid-days',type=int,default=7)
    a=p.parse_args()
    if a.cmd=='inventory':
        with (a.artifact/'release-009.json').open('x') as f:json.dump(inventory(a.artifact),f,indent=2);f.write('\n')
    elif a.cmd=='keygen':keygen(a.directory)
    else:print(json.dumps(pack(a.artifact,a.output,a.private_key,a.version,a.build,a.variant,a.valid_days),indent=2))
if __name__=='__main__':main()
