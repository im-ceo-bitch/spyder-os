#!/usr/bin/env python3
"""Foundation 013 integration. No block device access and no flash authorization."""
import argparse, hashlib, json, os, re, shutil, stat, struct, subprocess, sys, tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
BOOT_BYTES=57671680
ROOT_BYTES=2*1024**3
INPUTS={'source':'aaaa9be4d4b0c6d2ec767556b02c08c57b2fd608198e8eca6d321c10183a98b8','reference':'8cc54210ef40983a6828c31e3f1390c1b407979ce5dd656974dca938b5a45932','bsp':'492fda0e405f4d478cfc25d9f7bac6c50b40d714ca3381334e1c77eeffe87819'}

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
    return h.hexdigest()

def regular(path):
    if path.is_symlink() or not path.is_file() or not stat.S_ISREG(path.stat().st_mode): raise ValueError('Expected regular file: '+str(path))
    return path

def load(path): return json.loads(regular(path).read_text())

def check_entry(path, meta):
    regular(path)
    size=path.stat().st_size
    actual=sha(path)
    if type(meta.get('bytes')) is not int or size!=meta['bytes'] or actual!=meta.get('sha256'):
        raise ValueError(f'Artifact mismatch: {path}; expected bytes={meta.get("bytes")} sha256={meta.get("sha256")}; actual bytes={size} sha256={actual}')

def verify_sources(repo):
    repo=Path(repo).absolute()
    expected=load(repo/'integration/foundation-013/inputs-012.json')
    if not isinstance(expected,dict) or len(expected)!=89:
        raise ValueError('Unexpected Foundation 012 inventory (expected 89 entries)')
    errors=[]
    for name, meta in sorted(expected.items()):
        rel=Path(name)
        if rel.is_absolute() or '..' in rel.parts or not name or not isinstance(meta,dict):
            raise ValueError('Invalid source inventory entry: '+name)
        p=repo/rel
        try:
            if any(q.is_symlink() for q in (p,*p.parents) if q==repo or repo in q.parents):
                raise ValueError('Symlink in source path: '+name)
            check_entry(p,meta)
        except (ValueError,OSError) as exc:
            errors.append(str(exc))
    if errors:
        raise ValueError(f'Foundation source verification failed ({len(errors)}/{len(expected)} files):\n'+'\n'.join(errors))
    return len(expected)

def preflight_stage(repo):
    # Exercise the exact isolated source staging chain before spending ARM64 runner time.
    with tempfile.TemporaryDirectory(prefix='spyder-source-preflight-') as tmp:
        subprocess.run([sys.executable,str(repo/'core/performance-012/tools/stage_performance.py'),str(repo),str(Path(tmp)/'staged')],check=True,stdout=sys.stderr)
        staged=Path(tmp)/'staged'
        for name in ('FoundationMain.qml','HomeScreen.qml','FoundationSettings.qml','FoundationSystem.qml'):
            regular(staged/'experience/shell'/name)
    return True

def verify_rootfs(folder, fs_check=True):
    report=load(folder/'manifest.json')
    if report.get('schema')!=1 or report.get('target')!='starlte-arm64' or report.get('kind')!='external-rootfs-review-only' or report.get('flash_allowed') is not False: raise ValueError('Wrong RootFS identity')
    if set(report.get('files',{}))!={'spyder-rootfs.ext4','packages.tsv'}: raise ValueError('Unexpected RootFS inventory')
    image=regular(folder/'spyder-rootfs.ext4')
    if image.stat().st_size!=ROOT_BYTES: raise ValueError('Wrong RootFS image length')
    for name,meta in report['files'].items(): check_entry(folder/name,meta)
    with image.open('rb') as f:
        f.seek(1024+56)
        if f.read(2)!=b'\x53\xef': raise ValueError('Missing ext4 magic')
    if fs_check:
        subprocess.run(['e2fsck','-fn',str(image)],check=True)
        result=subprocess.run(['debugfs','-R','cat /etc/spyder-rootfs-id',str(image)],capture_output=True,check=True)
        if result.stdout!=b'SPYDER_FOUNDATION_ROOTFS_V1\n': raise ValueError('RootFS marker mismatch')
        for name in ('spyder-shell','spyder-system'):
            with tempfile.TemporaryDirectory() as tmp:
                path=Path(tmp)/name
                subprocess.run(['debugfs','-R',f'dump /usr/local/lib/spyder/{name} {path}',str(image)],check=True,capture_output=True)
                with regular(path).open('rb') as f: head=f.read(64)
                if len(head)!=64 or head[:7]!=b'\x7fELF\x02\x01\x01' or struct.unpack_from('<H',head,18)[0]!=183: raise ValueError('Non-ARM64 executable: '+name)
    return report

def verify_boot(folder, root_device):
    if not re.fullmatch(r'/dev/(?:mmcblk[0-9]+p[1-9][0-9]*|sd[a-z][1-9][0-9]*)',root_device or ''): raise ValueError('Explicit reviewed physical partition required')
    report=load(folder/'validation.json')
    if report.get('target')!='SM-G960F/starlte' or report.get('root_device')!=root_device or report.get('flash_allowed') is not False or report.get('source_inputs')!=INPUTS: raise ValueError('Wrong boot provenance or missing root binding')
    image=regular(folder/'starlte-container-008-REVIEW-ONLY.bin')
    check_entry(image,{'bytes':report['container_bytes'],'sha256':report['container_sha256']})
    if not 0<image.stat().st_size<=BOOT_BYTES: raise ValueError('BOOT exceeds target partition')
    with image.open('rb') as f:
        if f.read(8)!=b'ANDROID!': raise ValueError('Wrong boot container magic')
    sys.path.insert(0,str(REPO/'tools'))
    from review_kernel import parse_dtb
    dt=regular(folder/'starlte.dtb.review-only').read_bytes()
    args=parse_dtb(dt)['/chosen']['bootargs'].rstrip(b'\0').split()
    if [a for a in args if a.startswith(b'spyder.root=')]!=[b'spyder.root='+root_device.encode()]: raise ValueError('DT root binding mismatch')
    # Verify exact DT actually appears in the container, not just sidecar.
    if image.read_bytes().count(dt)!=1: raise ValueError('Embedded DT mismatch')
    return report

def new_output(path):
    path=path.absolute()
    if path.exists() or path.is_symlink() or path.resolve().is_relative_to(REPO): raise ValueError('Output must be new and outside source tree')
    return path

def build_rootfs(out):
    out=new_output(out); verify_sources(REPO)
    if not shutil.which('docker'): raise ValueError('Docker Buildx unavailable')
    subprocess.run(['docker','buildx','build','--platform','linux/arm64','-f',str(REPO/'core/performance-012/Dockerfile'),'--target','artifacts','--output','type=local,dest='+str(out),str(REPO)],check=True)
    report=verify_rootfs(out)
    result={'schema':1,'status':'ROOTFS_REVIEW_READY','git_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=REPO,text=True).strip() if (REPO/'.git').exists() else None,'flash_allowed':False,'physical_verified':False,'rootfs':report,'remaining':['Root device and physical boot','Display/input/GPU/power acceptance']}
    (out/'integration-013.json').write_text(json.dumps(result,indent=2)+'\n')
    return result

def build_pair(args):
    verify_sources(REPO); root=verify_rootfs(args.rootfs)
    # The explicit root device is a review input, not an automatic storage choice.
    if not re.fullmatch(r'/dev/(?:mmcblk[0-9]+p[1-9][0-9]*|sd[a-z][1-9][0-9]*)',args.root_device): raise ValueError('Invalid reviewed root device')
    for n in INPUTS:
        if sha(regular(getattr(args,n)))!=INPUTS[n]: raise ValueError('Wrong pinned '+n)
    out=new_output(args.output); out.mkdir(parents=True)
    with tempfile.TemporaryDirectory() as t:
        work=Path(t)/'boot'
        cmd=[sys.executable,str(REPO/'platform/boot/native-008/build_candidate.py'),'--output',str(work),'--root-device',args.root_device]
        for n in INPUTS: cmd+=['--'+n,str(getattr(args,n))]
        subprocess.run(cmd,check=True)
        boot=verify_boot(work/'review',args.root_device)
        shutil.copytree(work/'review',out/'boot')
    shutil.copytree(args.rootfs,out/'rootfs')
    report={'schema':1,'target':'SM-G960F/starlte','status':'PAIRED_REVIEW_ONLY','flash_allowed':False,'physical_verified':False,'root_device':args.root_device,'boot_sha256':boot['container_sha256'],'rootfs_sha256':root['files']['spyder-rootfs.ext4']['sha256'],'remaining':['Independent storage ownership and capacity verification','Successful physical Linux handoff','Physical display, touch, GPU and stability','Battery reliability and rollback test']}
    (out/'pair.json').write_text(json.dumps(report,indent=2)+'\n');return report

def main():
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='action',required=True)
    s.add_parser('verify-sources'); q=s.add_parser('build-rootfs');q.add_argument('--output',type=Path,required=True)
    q=s.add_parser('verify-rootfs');q.add_argument('folder',type=Path)
    q=s.add_parser('build-pair');q.add_argument('--rootfs',type=Path,required=True);q.add_argument('--root-device',required=True);q.add_argument('--output',type=Path,required=True)
    for n in INPUTS:q.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    if a.action=='verify-sources':result={'verified_files':verify_sources(REPO),'stage_preflight':preflight_stage(REPO)}
    elif a.action=='build-rootfs':result=build_rootfs(a.output)
    elif a.action=='verify-rootfs':result=verify_rootfs(a.folder)
    else:result=build_pair(a)
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
