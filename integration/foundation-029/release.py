#!/usr/bin/env python3
"""Build and inspect the new rootfs. No writes to phones or block devices."""
import argparse,hashlib,importlib.util,json,os,re,shutil,stat,subprocess,sys,tempfile,zipfile
from pathlib import Path
HERE=Path(__file__).resolve().parent; REPO=HERE.parents[1]
BOOT_SHA='6c2784e06266a91c90e9d0d6e8f1fc2072d15bc0ec7a138e9ef56b716e97a731'
BOOT_SIZE=57425936
BOOT_MEMBER='spyder-boot-022/starlte-container-022-dt-repair-REVIEW-ONLY.bin'
BOOT_VALIDATION='spyder-boot-022/validation.json'
SMOKE=b'FOUNDATION_029_ARM64_UI_SMOKE_OK\n'
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for data in iter(lambda:f.read(1024*1024),b''):h.update(data)
    return h.hexdigest()
def regular(p):
    if p.is_symlink() or not p.is_file() or not stat.S_ISREG(p.stat().st_mode):raise ValueError('Not regular: '+str(p))
    return p
def verify_inventory(repo,manifest):
    repo=Path(repo).resolve();expected=json.loads(regular(manifest).read_text());errors=[]
    if not isinstance(expected,dict) or not expected:raise ValueError('Empty source inventory')
    for n,v in expected.items():
        rel=Path(n)
        if rel.is_absolute() or '..' in rel.parts or not re.fullmatch(r'[A-Za-z0-9._/+-]+',n):raise ValueError('Invalid inventory path')
        p=repo/rel
        try:
            if any(x.is_symlink() for x in (p,*p.parents) if x==repo or repo in x.parents):raise ValueError('Symlink')
            if regular(p).stat().st_size!=v['bytes'] or sha(p)!=v['sha256']:raise ValueError('Content mismatch')
        except (OSError,ValueError) as e:errors.append(f'{n}: {e}')
    if errors:raise ValueError('Source mismatch:\n'+'\n'.join(errors))
    return len(expected)
def verify_sources(repo=REPO):return verify_inventory(repo,repo/'integration/foundation-029/inputs.json')
def load_module(name,path):
    spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def stage(repo,dest):
    m=load_module('hardware028',repo/'core/hardware-028/stage_hardware.py');return m.stage(repo,dest)
def preflight(repo=REPO):
    count=verify_sources(repo)
    with tempfile.TemporaryDirectory() as t:
        d=stage(repo,Path(t)/'staged');subprocess.run(['sh','-n',str(d/'launch-shell.sh')],check=True)
        for name in ('FoundationMain.qml','FoundationSettings.qml','FoundationSystem.qml'):regular(d/'experience/shell'/name)
        for name in ('hardware-028/hardware.py','hardware-028/service_client.py','connectivity-027/broker.py','graphics-026/profile.py','input-025/input_boot.py','ui/LocalServices.h'):regular(d/name)
        if 'LocalServices.h' not in (d/'ui/CMakeLists.txt').read_text():raise ValueError('Bridge not in CMake')
    tests=['experience/design-024/test_design.py','platform/devices/samsung/starlte/input-025/tests/test_input.py','core/graphics-026/tests/test_graphics.py','core/connectivity-027/tests/test_connectivity.py','core/hardware-028/tests/test_hardware.py','integration/foundation-029/tests/test_release.py']
    env=dict(os.environ,SPYDER_REPO=str(repo),PYTHONDONTWRITEBYTECODE='1')
    failures=[]
    for p in tests:
        print('PREFLIGHT: '+p,flush=True)
        result=subprocess.run([sys.executable,str(repo/p)],env=env,cwd=repo)
        if result.returncode:failures.append(f'{p}: exit {result.returncode}')
    if failures:raise RuntimeError('Preflight suites failed:\n'+'\n'.join(failures))
    return {'verified_sources':count,'source_stage':True,'python_suites':len(tests),'physical_verified':False}
def verify_boot(archive):
    regular(archive)
    with zipfile.ZipFile(archive) as z:
        if z.namelist().count(BOOT_MEMBER)!=1 or z.namelist().count(BOOT_VALIDATION)!=1:raise ValueError('Ambiguous boot archive')
        meta=json.loads(z.read(BOOT_VALIDATION));i=z.getinfo(BOOT_MEMBER)
        if i.file_size!=BOOT_SIZE or meta.get('container_sha256')!=BOOT_SHA or meta.get('root_device')!='/dev/sda18' or meta.get('runtime_mount_mode')!='developer-rw-after-marker':raise ValueError('Wrong BOOT 022 metadata')
        h=hashlib.sha256()
        with z.open(i) as f:
            if (first:=f.read(8))!=b'ANDROID!':raise ValueError('Wrong boot magic')
            h.update(first)
            for data in iter(lambda:f.read(1024*1024),b''):h.update(data)
        if h.hexdigest()!=BOOT_SHA:raise ValueError('Wrong BOOT 022 bytes')
    return {'boot_sha256':BOOT_SHA,'root_device':'/dev/sda18','boot_unchanged':True,'physical_verified':False}
def cat_image(image,inner):
    p=subprocess.run(['debugfs','-R','cat '+inner,str(image)],capture_output=True,check=True)
    return p.stdout
def verify_rootfs(out,repo=REPO):
    out=Path(out).resolve();m=load_module('foundation013',repo/'integration/foundation-013/release.py');meta=m.verify_rootfs(out)
    image=out/'spyder-rootfs.ext4'
    if cat_image(image,'/usr/local/lib/spyder/release-smoke.txt')!=SMOKE:raise ValueError('Missing successful new ARM64 UI smoke marker')
    with tempfile.TemporaryDirectory() as t:
        d=stage(repo,Path(t)/'staged')
        for rel in ('hardware-028/hardware.py','hardware-028/service_client.py','hardware-028/hardware_broker.py','connectivity-027/broker.py','graphics-026/profile.py','input-025/input_boot.py','experience/shell/FoundationMain.qml','experience/shell/FoundationSettings.qml','experience/shell/FoundationSystem.qml','launch-shell.sh'):
            if cat_image(image,'/usr/local/lib/spyder/'+rel)!=(d/rel).read_bytes():raise ValueError('Packaged source mismatch: '+rel)
        for name in ('spyder-hardware-028.socket','spyder-hardware-028@.service'):
            if cat_image(image,'/etc/systemd/system/'+name)!=(repo/'core/hardware-028/system'/name.replace('@.service','-template.service')).read_bytes():raise ValueError('Missing unit: '+name)
    return meta
def build(out):
    out=Path(out).resolve()
    if out.exists() or out.is_relative_to(REPO):raise ValueError('New external output required')
    preflight()
    if not shutil.which('docker'):raise ValueError('Docker Buildx unavailable: full ARM64 build not performed')
    subprocess.run(['docker','buildx','build','--progress=plain','--platform','linux/arm64','--file',str(REPO/'core/hardware-028/Dockerfile'),'--target','artifacts','--output','type=local,dest='+str(out),str(REPO)],check=True)
    meta=verify_rootfs(out)
    result={'schema':1,'release':'foundation-029','status':'ARM64_ROOTFS_REVIEW_READY','rootfs':meta,'expected_existing_boot_sha256':BOOT_SHA,'expected_root_device':'/dev/sda18','flash_allowed':False,'physical_verified':False,'kernel_rebuilt':False,'remaining':['touch hardware','GPU','Wi-Fi','Bluetooth','camera/audio/biometrics','suspend','measured performance','rollback']}
    (out/'integration-029.json').write_text(json.dumps(result,indent=2)+'\n');return result
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);q=p.add_subparsers(dest='action',required=True);q.add_parser('preflight');b=q.add_parser('build-rootfs');b.add_argument('--output',required=True,type=Path);v=q.add_parser('verify-boot');v.add_argument('archive',type=Path);r=q.add_parser('verify-rootfs');r.add_argument('directory',type=Path);a=p.parse_args()
    print(json.dumps(preflight() if a.action=='preflight' else build(a.output) if a.action=='build-rootfs' else verify_boot(a.archive) if a.action=='verify-boot' else verify_rootfs(a.directory),indent=2))
