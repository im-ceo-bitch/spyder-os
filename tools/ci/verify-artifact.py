#!/usr/bin/env python3
"""Final review artifact gate; not an authorization to flash."""
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

def require(ok, message):
    if not ok:
        raise SystemExit(message)

def file(root, name):
    require(re.fullmatch(r'[A-Za-z0-9._/+-]+', name) and not name.startswith('/') and all(x not in ('', '.', '..') for x in name.split('/')), f'Invalid path: {name}')
    p = root / name
    require(p.is_file() and not any(x.is_symlink() for x in (p, *p.parents) if x == root or root in x.parents), f'Expected regular file: {name}')
    return p

def digest(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()

def main(root):
    require(root.is_dir() and not root.is_symlink(), 'Artifact directory missing')
    root = root.resolve()
    manifest = json.loads(file(root, 'manifest.json').read_text())
    require(manifest.get('target') == 'starlte-arm64' and manifest.get('flash_allowed') is False, 'Unexpected target or flash policy')
    entries = manifest['files']
    require('spyder-rootfs.ext4' in entries and 'packages.tsv' in entries, 'Incomplete RootFS manifest')
    for name, meta in entries.items():
        p = file(root, name)
        require(p.stat().st_size == meta['bytes'] and digest(p) == meta['sha256'], f'RootFS manifest mismatch: {name}')
    with file(root, 'spyder-rootfs.ext4').open('rb') as f:
        f.seek(1024 + 56)
        require(f.read(2) == b'\x53\xef', 'Expected ext filesystem magic')
    review = root / 'review'
    lines = file(root, 'review/SHA256SUMS').read_text().splitlines()
    checked = set()
    for line in lines:
        m = re.fullmatch(r'([a-f0-9]{64})  (bin/[A-Za-z0-9._+-]+)', line)
        require(m is not None, 'Invalid review checksum record')
        sha, name = m.groups()
        require(name not in checked, 'Duplicate checksum record')
        p = file(review, name)
        require(digest(p) == sha, f'Binary checksum mismatch: {name}')
        with p.open('rb') as f:
            head = f.read(20)
        require(len(head) == 20 and head[:7] == b'\x7fELF\x02\x01\x01' and struct.unpack_from('<H', head, 18)[0] == 183, f'Not ARM64 ELF: {name}')
        checked.add(name)
    expected = {'bin/' + p.name for p in (review / 'bin').iterdir()}
    require(checked and checked == expected, 'Binary inventory mismatch')
    for report in ('activation-001.json', 'activation-002.json'):
        meta = json.loads(file(root, report).read_text())
        require(meta.get('flash_allowed') is False and meta.get('hardware_verified') is False, f'Unexpected review policy: {report}')
    require(json.loads(file(root, 'activation-002.json').read_text()).get('shell_sd_notify_watchdog_disabled') is True, 'Hardware 011 watchdog policy not verified in RootFS')
    require(json.loads(file(root, 'activation-002.json').read_text()).get('usb_review_report_configured') is True, 'Hardware 012 USB report not configured in RootFS')
    file(root, 'build-info.txt')
    import subprocess, os
    repo = Path(__file__).resolve().parents[2]
    boot_reports = {}
    for variant, profile in (('005','hardware-005-touch-power-review'),('006','hardware-006-cpufreq-review'),('007','hardware-007-gpu-review'),('013','hardware-013-display-review'),('014','hardware-014-cpu-power-review'),('015','hardware-015-system-sleep-review')):
        prefix = 'hardware-'+variant+'/'
        report = json.loads(file(root, prefix+'validation.json').read_text())
        require(report.get('flash_allowed') is False and report.get('physical_boot_verified') is False and report.get('kernel_rebuilt') is True, 'Invalid hardware boot policy')
        require(report.get('profile') == profile, 'Wrong hardware profile')
        expected = file(root, prefix+f'starlte-container-{variant}-REVIEW-ONLY.bin')
        require(digest(expected) == report['container_sha256'] and expected.stat().st_size == report['container_bytes'], 'Boot container mismatch')
        seen = set()
        for line in file(root, prefix+'SHA256SUMS.txt').read_text().splitlines():
            m = re.fullmatch(r'([a-f0-9]{64})  ([A-Za-z0-9._+-]+)', line)
            require(m is not None and m[2] not in seen, 'Invalid or duplicate boot checksum record')
            seen.add(m[2])
            require(digest(file(root, prefix+m[2])) == m[1], 'Boot checksum mismatch')
        required = {'validation.json', expected.name, 'starlte.dtb.review-only', 'initramfs.cpio.gz', 'kernel.config','bsp-manifest.json','patched-drivers.sha256','starlte.dts','build.log'}
        require(seen == required, 'Boot artifact inventory mismatch')
        config = file(root,prefix+'kernel.config'); dtb=file(root,prefix+'starlte.dtb.review-only')
        require(digest(config)==report['kernel_config_sha256'], 'Kernel config not bound to BOOT manifest')
        subprocess.run([sys.executable,str(repo/'platform/boot/hardware-005/profile.py'),'verify',str(config),str(dtb)], env=dict(os.environ,SPYDER_HW_VARIANT=variant),check=True)
        args=subprocess.check_output(['fdtget','-t','s',str(dtb),'/chosen','bootargs'],text=True).strip().split()
        require(('maxcpus=8' if variant=='006' else 'maxcpus=4' if variant=='014' else 'maxcpus=1') in args and ('cpuidle.off=1' in args)==(variant!='014') and not any(a.startswith('initcall_blacklist=') for a in args),'Boot arguments mismatch')
        if variant=='014': require('nr_cpus=4' in args and not any(a.startswith('cpuidle.off=') for a in args),'CPU014 isolation args mismatch')
        if variant=='015': require('mem_sleep_default=s2idle' in args and 'maxcpus=1' in args,'Sleep015 boot arguments mismatch')
        boot_reports[variant]={'profile':profile,'sha256':report['container_sha256'],'kernel_config_sha256':report['kernel_config_sha256'],'physical_verified':False}
    # Validate the new report directly against the packaged image, not source-only claims.
    import subprocess
    evidence = subprocess.run(['debugfs','-R','cat /usr/local/lib/spyder/hardware-evidence.sh',str(root/'spyder-rootfs.ext4')],check=True,capture_output=True).stdout
    require(evidence == (Path(__file__).resolve().parents[2]/'integration/activation-002/overlay/hardware-evidence.sh').read_bytes(), 'Hardware 004 evidence script mismatch')
    for name in ('CPU frequency policies','CPU idle states','Sleep and wake','Display and GPU','Thermal zones','Graphics driver binding','Display backlight interface','Service restart counters'):
        require(name.encode() in evidence, 'Missing capability section: '+name)
    stability = {'schema':2,'status':'HARDWARE_005_006_REVIEW_ONLY','boot_candidates':{k:v for k,v in boot_reports.items() if k in ('005','006')},'kernel_rebuilt':True,'hardware_verified':False,'flash_allowed':False,'deep_suspend_approved':False,'gpu_verified':False,'cpufreq_verified':False,'cpuidle_verified':False,'poweroff_verified':False,'touch_verified':False,'usb_independence_verified':False,'rootfs_sha256':entries['spyder-rootfs.ext4']['sha256'],'evidence_script_sha256':hashlib.sha256(evidence).hexdigest()}
    (root/'stability-006.json').write_text(json.dumps(stability,indent=2)+'\n')
    reliability={'schema':1,'status':'GRAPHICS_007_RELIABILITY_008_REVIEW_ONLY','gpu_candidate':boot_reports['007'],'hardware_verified':False,'flash_allowed':False,'panel_power_verified':False,'fps_verified':False,'supervisor_hardware_verified':False,'rootfs_sha256':entries['spyder-rootfs.ext4']['sha256']}
    (root/'stability-008.json').write_text(json.dumps(reliability,indent=2)+'\n')
    require(b'Panel DCS FIFO state' in evidence, 'Missing Display 013 diagnostic section')
    import importlib.util
    patch=repo/'platform/boot/display-013/harden-decon.py'
    spec=importlib.util.spec_from_file_location('decon013',patch); mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    donor=repo/'third_party/exynos9810/src/gpu/drm/s9p/s9p-decon.c'
    expected_driver=hashlib.sha256(mod.harden(donor.read_text()).encode()).hexdigest()
    driver_rows=[line.split()[0] for line in file(root,'hardware-013/patched-drivers.sha256').read_text().splitlines() if line.endswith('/drivers/gpu/drm/s9p/s9p-decon.c')]
    require(driver_rows==[expected_driver], 'Display 013 patched driver hash mismatch')
    display = {'schema':1,'status':'DISPLAY_013_REVIEW_ONLY','display_candidate':boot_reports['013'],'rootfs_sha256':entries['spyder-rootfs.ext4']['sha256'],'hardware_verified':False,'flash_allowed':False,'panel_emission_verified':False,'panel_sleep_approved':False,'brightness_verified':False,'full_panel_init_implemented':False,'backup_profile':'005','decon_patched_source_sha256':expected_driver}
    (root/'display-013.json').write_text(json.dumps(display,indent=2)+'\n')
    def load_source_module(name, path):
        spec=importlib.util.spec_from_file_location(name,path); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
    h=load_source_module('acpm014',repo/'platform/boot/hardware-005/harden-acpm.py')
    c=load_source_module('cpu014',repo/'platform/boot/cpu-014/harden-cpufreq.py')
    donor_cpu=repo/'third_party/exynos9810/src/cpufreq/s9p-cpufreq.c'
    expected_cpu=hashlib.sha256(c.harden(h.cpufreq(donor_cpu.read_text())).encode()).hexdigest()
    expected_wfi=digest(repo/'platform/boot/cpu-014/spyder-wfi.c')
    rows=file(root,'hardware-014/patched-drivers.sha256').read_text().splitlines()
    for suffix,sha in (('/drivers/cpufreq/s9p-cpufreq.c',expected_cpu),('/drivers/cpuidle/spyder-wfi.c',expected_wfi)):
        require([line.split()[0] for line in rows if line.endswith(suffix)]==[sha], 'CPU014 patched driver hash mismatch: '+suffix)
    require(b'CPU014 transition telemetry' in evidence,'Missing CPU014 evidence')
    cpu={'schema':1,'status':'CPU_014_REVIEW_ONLY','candidate':boot_reports['014'],'rootfs_sha256':entries['spyder-rootfs.ext4']['sha256'],'hardware_verified':False,'flash_allowed':False,'cpufreq_verified':False,'wfi_verified':False,'deep_idle_approved':False,'deep_suspend_approved':False,'a55_max_khz':1150500,'m3_online_allowed':False,'cpu_voltage_writes':False,'transitions_enabled_by_default':False,'cpufreq_source_sha256':expected_cpu,'wfi_source_sha256':expected_wfi}
    (root/'cpu-014.json').write_text(json.dumps(cpu,indent=2)+'\n')
    sleep_files={'/usr/local/lib/spyder/sleep-015.sh':'sleep-015.sh','/etc/systemd/sleep.conf.d/99-spyder-review.conf':'sleep-015.conf'}
    for target,source in sleep_files.items():
        installed=subprocess.run(['debugfs','-R','cat '+target,str(root/'spyder-rootfs.ext4')],check=True,capture_output=True).stdout
        require(installed==(repo/'integration/activation-002/overlay'/source).read_bytes(),'Sleep015 installed policy mismatch: '+target)
    require(b'Sleep015 engineering status' in evidence,'Missing Sleep015 evidence')
    sleep={'schema':1,'status':'SLEEP_015_REVIEW_ONLY','candidate':boot_reports['015'],'rootfs_sha256':entries['spyder-rootfs.ext4']['sha256'],'flash_allowed':False,'hardware_verified':False,'automatic_suspend_enabled':False,'device_test_verified':False,'s2idle_verified':False,'deep_suspend_approved':False,'rtc_wake_verified':False,'sleep_helper_sha256':digest(repo/'integration/activation-002/overlay/sleep-015.sh')}
    (root/'sleep-015.json').write_text(json.dumps(sleep,indent=2)+'\n')
    print(json.dumps({'verified_manifest_files' : len(entries), 'verified_arm64_binaries': len(checked), 'flash_allowed': False, 'hardware_verified': False}, indent=2))

if __name__ == '__main__':
    main(Path(sys.argv[1]))
