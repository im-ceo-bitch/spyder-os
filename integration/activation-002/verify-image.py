#!/usr/bin/env python3
"""Review-only image assertions; no hardware or flash permission."""
import hashlib,json,struct,subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parent;out=Path(sys.argv[1]);bins=Path(sys.argv[2]);img=out/'spyder-rootfs.ext4'
assert img.is_file() and not img.is_symlink()
def cmd(q):return subprocess.run(['debugfs','-R',q,str(img)],check=True,capture_output=True).stdout
def cat(p):return cmd('cat '+p)
def verify(p,b):assert cat(p)==b,p
sha={}
for name in ('spyder-framebuffer-shell','spyder-device-lifecycle'):
 b=(bins/name).read_bytes();assert b[:7]==b'\x7fELF\x02\x01\x01' and struct.unpack_from('<H',b,18)[0]==183,name
 verify('/opt/spyder-major-review/bin/'+name,b);sha[name]=hashlib.sha256(b).hexdigest()
for name,target in {'spyder-device-lifecycle.service':'/etc/systemd/system/spyder-device-lifecycle.service','logind-spyder.conf':'/etc/systemd/logind.conf.d/90-spyder-device.conf','idle-seconds':'/etc/spyder-device/idle-seconds','lifecycle-shell.conf':'/etc/systemd/system/spyder-shell.service.d/lifecycle.conf','input-report-timer.conf':'/etc/systemd/system/spyder-input-report.timer.d/lifecycle.conf'}.items():verify(target,(root/'overlay'/name).read_bytes())
assert b'Fast link dest: "../spyder-device-lifecycle.service"' in cmd('stat /etc/systemd/system/multi-user.target.wants/spyder-device-lifecycle.service')
for name,target in {'journal-hardware.conf':'/etc/systemd/journald.conf.d/99-spyder-hardware.conf','hardware-evidence.sh':'/usr/local/lib/spyder/hardware-evidence.sh','hardware-evidence.service':'/etc/systemd/system/spyder-hardware-evidence.service','usb-diagnostics.sh':'/usr/local/lib/spyder/usb-diagnostics.sh','usb-diagnostics.service':'/etc/systemd/system/spyder-usb-diagnostics.service'}.items(): verify(target,(root/'overlay'/name).read_bytes())
# Validate installed bytes rather than only the source drop-in. The legacy
# performance file is preserved except for incompatible watchdog settings.
legacy=(root.parents[1]/'core/performance-012/runtime/spyder-shell-performance.conf').read_bytes()
expected=b''.join(line for line in legacy.splitlines(keepends=True) if not line.lstrip().startswith((b'WatchdogSec=',b'NotifyAccess=')))
verify('/etc/systemd/system/spyder-shell.service.d/performance.conf',expected)
verify('/etc/systemd/system/spyder-shell.service.d/zz-spyder-supervisor.conf',(root/'overlay/zz-spyder-supervisor.conf').read_bytes())
# No unexpected specific drop-ins in the packaged image. debugfs -p uses slash-delimited fields.
listing=cmd('ls -p /etc/systemd/system/spyder-shell.service.d').decode()
names={line.split('/')[5] for line in listing.splitlines() if line.startswith('/') and len(line.split('/'))>6}
assert names-{'.','..'}=={'activation.conf','lifecycle.conf','performance.conf','zz-spyder-supervisor.conf'},listing
verify('/usr/lib/systemd/system-sleep/spyder-resume',(root/'overlay/spyder-resume.sh').read_bytes())
verify('/etc/systemd/sleep.conf.d/99-spyder-review.conf',(root/'overlay/sleep-015.conf').read_bytes())
verify('/usr/local/lib/spyder/sleep-015.sh',(root/'overlay/sleep-015.sh').read_bytes())
assert b'Fast link dest: "/dev/null"' in cmd('stat /etc/systemd/system/spyder-boot-smoke.service')
for marker in ('suspend-approved','poweroff-approved','reboot-approved'): assert not cat('/etc/spyder-device/'+marker)
assert not cat('/etc/spyder-device/suspend-approved')
verify('/etc/spyder-device/usb-diagnostics-enabled',b'engineering-read-only\n')
for name,target in {'usb-diagnostics-report.sh':'/usr/local/lib/spyder/usb-diagnostics-report.sh','usb-diagnostics-report.service':'/etc/systemd/system/spyder-usb-diagnostics-report.service'}.items(): verify(target,(root/'overlay'/name).read_bytes())
assert b'Fast link dest: "../spyder-usb-diagnostics-report.service"' in cmd('stat /etc/systemd/system/multi-user.target.wants/spyder-usb-diagnostics-report.service')

verify('/etc/systemd/system/spyder-update@.service',(root/'overlay/spyder-update-template.service').read_bytes())
verify('/usr/local/lib/spyder/update-review.sh',(root/'overlay/update-review.sh').read_bytes())
assert not cat('/etc/spyder-update/config.json')
verify('/opt/spyder-major-review/device-smoke.txt',b'ACTIVATION_002_CONTAINER_PROBE_OK\n')
report={'schema':1,'status':'ACTIVATION_002_REVIEW_ONLY','binaries_sha256':sha,'lifecycle_enabled':True,'native_framebuffer_fallback':True,'hardware_verified':False,'deep_suspend_approved':False,'poweroff_verified':False,'touch_verified':False,'usb_independence_verified':False,'flash_allowed':False,'ota_install_enabled':False,'kernel_rebuilt':False,'shell_sd_notify_watchdog_disabled':True,'usb_review_report_configured':True}
(out/'activation-002.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
