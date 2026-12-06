#!/usr/bin/env python3
import hashlib,importlib.util,json,struct,sys
from pathlib import Path
root=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('f029',root/'integration/foundation-029/release.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
out=Path(sys.argv[1]);binaries=Path(sys.argv[2]);meta=m.verify_rootfs(out);image=out/'spyder-rootfs.ext4'
result={}
for name in ('spyder-native-runtime','spyder-experience-preview','spyder-update-review'):
    b=m.cat_image(image,'/opt/spyder-major-review/bin/'+name)
    assert len(b)>=64 and b[:7]==b'\x7fELF\x02\x01\x01' and struct.unpack_from('<H',b,18)[0]==183,name
    assert b==(binaries/name).read_bytes(),name
    result[name]=hashlib.sha256(b).hexdigest()
assert m.cat_image(image,'/opt/spyder-major-review/major-smoke.txt')==b'MAJOR_STAGE4_ARM64_REVIEW_SMOKE_OK\n'
assert m.cat_image(image,'/opt/spyder-major-review/REVIEW-ONLY.txt')==(root/'integration/major-stage4/REVIEW-ONLY.txt').read_bytes()
report={'schema':1,'status':'ARM64_COMBINED_ROOTFS_REVIEW_ONLY','binaries_sha256':result,'image':meta,'expected_existing_boot_sha256':m.BOOT_SHA,'expected_legacy_root_device':'/dev/sda18','default_shell_replaced':False,'ota_install_enabled':False,'chain_finality_verified':False,'physical_verified':False,'flash_allowed':False}
(out/'major-stage4.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
