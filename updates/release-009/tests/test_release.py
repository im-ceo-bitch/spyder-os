import hashlib,json,sys,tempfile,time,unittest,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import release as r
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

def fixture(root):
    root.mkdir();p=root/'spyder-rootfs.ext4';p.write_bytes(b'\0'*1080+b'\x53\xef'+b'\0'*100);n,h=r.hash_file(p)
    (root/'manifest.json').write_text(json.dumps(dict(target='starlte-arm64',flash_allowed=False,files={p.name:dict(bytes=n,sha256=h)})))
    for v in r.VARIANTS:
        d=root/f'hardware-{v}';d.mkdir();p=d/f'starlte-container-{v}-REVIEW-ONLY.bin';p.write_bytes(b'ANDROID!'+v.encode());n2,h2=r.hash_file(p)
        (d/'validation.json').write_text(json.dumps(dict(flash_allowed=False,physical_boot_verified=False,kernel_rebuilt=True,container_bytes=n2,container_sha256=h2)))
    for name in ('stability-006.json','stability-008.json','display-013.json','cpu-014.json','sleep-015.json'):(root/name).write_text(json.dumps(dict(flash_allowed=False,hardware_verified=False,rootfs_sha256=h)))
    (root/'release-009.json').write_text(json.dumps(r.inventory(root)))

class TestRelease(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.d=Path(self.tmp.name);self.root=self.d/'artifact';fixture(self.root);r.keygen(self.d/'keys');self.key=self.d/'keys/review-private.key';self.out=self.d/'feed'
    def tearDown(self):self.tmp.cleanup()
    def pack(self):return r.pack(self.root,self.out,self.key,'0.1.0-review',9,'005',1)
    def test_pack(self):
        m=self.pack();key=Ed25519PublicKey.from_public_bytes((self.d/'keys/review-public.key').read_bytes());raw=(self.out/'catalog.json').read_bytes();key.verify((self.out/'catalog.sig').read_bytes(),r.CATALOG_DOMAIN+raw);c=json.loads(raw);self.assertEqual((c['package_bytes'],c['package_sha256']),r.hash_file(self.out/'candidate.spu'));self.assertEqual(c['purpose'],'review-only');self.assertTrue(c['valid_from']<=int(time.time())<c['valid_until'])
        with zipfile.ZipFile(self.out/'candidate.spu') as z:
            self.assertEqual(set(z.namelist()),{'manifest.json','signature.ed25519','images/boot.img','images/rootfs.img'});self.assertTrue(all(i.compress_type==zipfile.ZIP_STORED for i in z.infolist()));b=z.read('manifest.json');key.verify(z.read('signature.ed25519'),r.DOMAIN+b);self.assertEqual(m,json.loads(b));self.assertEqual(m['schema'],1)
            for item in m['images']:self.assertEqual(hashlib.sha256(z.read(item['path'])).hexdigest(),item['sha256'])
    def test_changed_image(self):
        (self.root/'spyder-rootfs.ext4').write_bytes(b'changed');self.assertRaises(ValueError,self.pack);self.assertFalse(self.out.exists())
    def test_missing_kernel(self):
        (self.root/'hardware-007/starlte-container-007-REVIEW-ONLY.bin').unlink();self.assertRaises(ValueError,self.pack)
    def test_changed_policy(self):
        p=self.root/'hardware-005/validation.json';m=json.loads(p.read_text());m['flash_allowed']=True;p.write_text(json.dumps(m));self.assertRaises(ValueError,self.pack)
    def test_inventory_tamper(self):
        p=self.root/'release-009.json';m=json.loads(p.read_text());m['install_allowed']=True;p.write_text(json.dumps(m));self.assertRaises(ValueError,self.pack)
    def test_no_overwrite(self):
        self.pack();self.assertRaises(ValueError,self.pack);self.assertRaises(FileExistsError,r.keygen,self.d/'keys')
    def test_wrong_signature(self):
        self.pack();key=Ed25519PublicKey.from_public_bytes((self.d/'keys/review-public.key').read_bytes());raw=(self.out/'catalog.json').read_bytes();from cryptography.exceptions import InvalidSignature
        self.assertRaises(InvalidSignature,key.verify,(self.out/'catalog.sig').read_bytes(),r.CATALOG_DOMAIN+raw+b' ')
if __name__=='__main__':unittest.main()
