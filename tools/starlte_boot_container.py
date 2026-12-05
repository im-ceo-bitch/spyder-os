#!/usr/bin/env python3
"""Offline, review-only Samsung legacy boot container preparation. Never flashes."""
import argparse
import gzip
import hashlib
import json
import struct
from pathlib import Path

from boot_layout_review import assess, cell_count, overlaps, regions
from review_kernel import parse_dtb, review

PAGE = 2048
HEADER_SIZE = 1632
TRAILER = b'SEANDROIDENFORCE'
REFERENCE_HASH = '3bef07a451c7f0986abd0322db77b2a6a4de62def783ec5a98c094cb68a67441'
IMAGE_HASH = 'c8cf22ca88bae373ce2202919f65aae633863f5ba2f1bb95a3fe9781dc0a55d0'
DTB_HASH = '4c48172f37c027ea4cd6c8c114d52fe9ec6e4e60074cc295b1500b1cf9abece1'
# gzip -n of empty input, as used in the supplied upstream port.
EMPTY_GZIP = bytes.fromhex('1f8b080000000000000303000000000000000000')
TEXT = 0x87000000
PAYLOAD = 0x92000000
RAMDISK = 0x84000000
LIMITS = {'BOOT': 57671680, 'RECOVERY': 68149248}  # published LineageOS hints, not device measurements
MAX_BYTES = 96 * 1024 * 1024


def sha(data): return hashlib.sha256(data).hexdigest()


def read(path, maximum=MAX_BYTES):
    if not path.is_file() or path.is_symlink() or not 0 < path.stat().st_size <= maximum:
        raise ValueError('Invalid input file: ' + str(path))
    return path.read_bytes()


def pad(data): return data + bytes(-len(data) % PAGE)


def legacy_id(*parts):
    h = hashlib.sha1()
    for part in parts:
        h.update(part)
        h.update(struct.pack('<I', len(part)))
    return h.digest().ljust(32, b'\0')


def parse_container(data):
    if len(data) < PAGE or data[:8] != b'ANDROID!':
        raise ValueError('Invalid legacy boot magic')
    ks, ka, rs, ra, ss, sa, ta, page, ds, os_version = struct.unpack_from('<10I', data, 8)
    if page != PAGE or not ks or not rs or ss or not ds:
        raise ValueError('Unsupported Samsung legacy header')
    sections = []
    pos = page
    for n in (ks, rs, ss, ds):
        end = pos+n
        stop = pos+((n+PAGE-1)//PAGE)*PAGE
        if stop > len(data) or any(data[end:stop]):
            raise ValueError('Truncated or nonzero section padding')
        sections.append(data[pos:end]); pos = stop
    if data[pos:] != TRAILER:
        raise ValueError('Unexpected trailing bytes')
    if data[576:608] != legacy_id(*sections):
        raise ValueError('Legacy image ID mismatch')
    return {'header': data[:HEADER_SIZE], 'kernel': sections[0], 'ramdisk': sections[1], 'dt': sections[3],
            'addresses': {'kernel': ka, 'ramdisk': ra, 'second': sa, 'tags': ta}, 'os_version_field': os_version}


def inspect_dtbh(table):
    if len(table) < PAGE or struct.unpack_from('<4sII', table) != (b'DTBH', 2, 1):
        raise ValueError('Expected single-entry DTBH v2')
    chip, platform, subtype, first, last, offset, length, flags = struct.unpack_from('<8I', table, 12)
    if chip != 9810 or not first <= 26 <= last or offset < 44 or offset+length > len(table) or length < 40:
        raise ValueError('Invalid reference DTBH selector')
    if offset % PAGE or length % PAGE:
        raise ValueError('Unaligned DTBH entry')
    magic, total = struct.unpack_from('>II', table, offset)
    if magic != 0xd00dfeed or not 40 <= total <= length:
        raise ValueError('Invalid reference FDT')
    dtb = table[offset:offset+total]
    nodes = parse_dtb(dtb)
    if nodes['/'].get('compatible') != b'Samsung, Star rev26\0Samsung,EXYNOS9810\0':
        raise ValueError('Reference DTB is not the supplied Star rev26 table')
    return {'chip': chip, 'platform': platform, 'subtype': subtype, 'revision_min': first, 'revision_max': last,
            'flags': flags, 'table_sha256': sha(table), 'fdt_sha256': sha(dtb), 'fdt_bytes': total}, dtb


def inspect_reference(data):
    if sha(data) != REFERENCE_HASH:
        raise ValueError('Reference is not the reviewed ztOS source artifact')
    parts = parse_container(data)
    dt_info, dtb = inspect_dtbh(parts['dt'])
    return parts, dt_info, dtb


def reservations(dtb):
    nodes = parse_dtb(dtb)
    root = nodes['/reserved-memory']
    ac, sc = cell_count(root, '#address-cells'), cell_count(root, '#size-cells')
    fixed = [(p, r) for p, v in nodes.items() if p.startswith('/reserved-memory/') and p.count('/') == 2 and 'reg' in v
             for r in regions(v['reg'], ac, sc)]
    dynamic = [p for p,v in nodes.items() if p.startswith('/reserved-memory/') and p.count('/') == 2 and 'reg' not in v]
    # FDT header memreserve table is separate from /reserved-memory.
    begin, stop = struct.unpack_from('>I', dtb, 16)[0], struct.unpack_from('>I', dtb, 8)[0]
    for pos in range(begin, stop-15, 16):
        addr, n = struct.unpack_from('>QQ', dtb, pos)
        if addr == n == 0: break
        if not n or addr+n > 1<<64: raise ValueError('Invalid FDT memreserve entry')
        fixed.append((f'FDT memreserve[{pos-begin}]', (addr,addr+n)))
    else:
        raise ValueError('Missing FDT memreserve terminator')
    return fixed, dynamic


def span_audit(candidate, reference, address, size):
    result = assess(parse_dtb(candidate), address, size)
    span = (address, address+size)
    cref, cdyn = reservations(candidate)
    rref, rdyn = reservations(reference)
    result['candidate_fixed_intersections'] = [p for p,r in cref if overlaps(span,r)]
    result['reference_fixed_intersections'] = [p for p,r in rref if overlaps(span,r)]
    result['unresolved_dynamic_candidate'] = cdyn
    result['unresolved_dynamic_reference'] = rdyn
    result['static_pass'] = (result['inside_single_ram_bank'] and not result['candidate_fixed_intersections']
                             and not result['reference_fixed_intersections'])
    return result


def pack(reference, loader):
    if not loader: raise ValueError('Empty loader')
    header = bytearray(reference['header'])
    dt = reference['dt']
    for off, data in ((8,loader), (16,EMPTY_GZIP), (24,b''), (40,dt)):
        struct.pack_into('<I', header, off, len(data))
    # Do not copy the donor command line or its extra command line.
    cmd = b'console=tty0'
    header[64:576] = cmd.ljust(512,b'\0')
    header[608:1632] = bytes(1024)
    header[576:608] = legacy_id(loader, EMPTY_GZIP, b'', dt)
    return pad(bytes(header))+pad(loader)+pad(EMPTY_GZIP)+pad(dt)+TRAILER


def elf_layout(data):
    if len(data)<64 or data[:7]!=b'\x7fELF\x02\x01\x01': raise ValueError('Not ELF64 little endian')
    t, machine, ver, entry, phoff, shoff, flags, ehsize, phsize, phnum, shsize, shnum, shstr = struct.unpack_from('<HHIQQQIHHHHHH',data,16)
    if (t,machine,ver)!=(2,183,1) or entry!=TEXT or ehsize!=64 or shsize!=64 or not 0<shstr<shnum or shoff+shnum*64>len(data):
        raise ValueError('Unexpected AArch64 loader ELF header')
    rows=[struct.unpack_from('<IIQQQQIIQQ',data,shoff+i*64) for i in range(shnum)]
    def content(row):
        off,n=row[4:6]
        if off+n>len(data): raise ValueError('ELF section outside file')
        return data[off:off+n]
    names=content(rows[shstr])
    def string(buf, start):
        end=buf.find(b'\0',start)
        if start>=len(buf) or end<0: raise ValueError('Invalid ELF name')
        return buf[start:end].decode('ascii')
    sections={}
    syms={}
    for row in rows[1:]:
        name=string(names,row[0]); kind, fl, addr, off, n, link, info, align, ent=row[1:]
        if name in sections: raise ValueError('Duplicate ELF section')
        if fl&2:
            if addr<TEXT or addr+n>TEXT+MAX_BYTES: raise ValueError('Unexpected loader section placement')
            sections[name]={'address':addr,'size':n,'data':None if kind==8 else content(row)}
        if kind==2:
            if not 0<link<shnum or ent!=24 or n%24: raise ValueError('Malformed ELF symbols')
            strings=content(rows[link]); raw=content(row)
            for i in range(0,n,24):
                off, stinfo, other, index, value, size=struct.unpack_from('<IBBHQQ',raw,i)
                if off and index:
                    syms[string(strings,off)]=value
    for key in ('.text','.kernel','.dtb','.ramdisk','.stack'):
        if key not in sections: raise ValueError('Missing ELF section '+key)
    for key in ('_head','_reloc_start','_reloc_end','_reloc_size','_stack_end','kernel','kernel_size','dtb','ramdisk','ramdisk_size'):
        if key not in syms: raise ValueError('Missing ELF symbol '+key)
    if syms['_head']!=TEXT or syms['_reloc_start']!=TEXT or syms['_reloc_end']!=syms['_stack_end'] or syms['_reloc_size']!=syms['_reloc_end']-TEXT or syms['_reloc_size']%16:
        raise ValueError('Unexpected relocation bounds')
    if any(s['address']+s['size']>syms['_reloc_end'] for s in sections.values()):
        raise ValueError('Allocated section outside relocation span')
    for name, sym in (('.kernel','kernel'),('.dtb','dtb'),('.ramdisk','ramdisk')):
        if syms[sym]!=sections[name]['address']: raise ValueError('ELF symbol/section mismatch')
    if syms['kernel_size']!=sections['.kernel']['size'] or syms['ramdisk_size']!=sections['.ramdisk']['size']:
        raise ValueError('ELF size symbol mismatch')
    return sections, syms


def verify_loader(elf, binary, image, dtb):
    sections, syms=elf_layout(elf)
    for name, expected in (('.kernel',image),('.dtb',dtb),('.ramdisk',EMPTY_GZIP)):
        if sections[name]['data']!=expected: raise ValueError('Embedded payload mismatch: '+name)
    for name,s in sections.items():
        if s['data'] is not None:
            at=s['address']-TEXT
            if binary[at:at+s['size']]!=s['data']: raise ValueError('Flat loader / ELF mismatch: '+name)
    last=max(s['address']-TEXT+s['size'] for s in sections.values() if s['data'] is not None and s['size'])
    if len(binary)!=last: raise ValueError('Unexpected flat binary size')
    return syms['_reloc_size'], {name: {'address':hex(s['address']),'bytes':s['size']} for name,s in sections.items()}


def preflight(candidate, reviewed, ref_data):
    r=review(candidate,reviewed,'bsp')
    image=read(candidate/'Image'); dt=read(candidate/'starlte.dtb')
    if sha(image)!=IMAGE_HASH or sha(dt)!=DTB_HASH: raise ValueError('Expected exact BSP 002')
    parts, table, rd=inspect_reference(ref_data)
    memsize=r['image_memory_bytes']
    old=span_audit(dt,rd,0x90000000,memsize); new=span_audit(dt,rd,PAYLOAD,memsize)
    if not new['static_pass']: raise ValueError('Alternative candidate kernel address fails static review')
    # Even before the loader is compiled its embedded kernel gives a strict lower bound on size.
    lower=PAGE+len(pad(image))+len(pad(EMPTY_GZIP))+len(parts['dt'])+len(TRAILER)
    return {'schema':1,'scope':'offline review only','target':'SM-G960F','board_revision':26,
            'reference_sha256':sha(ref_data),'reference_header_addresses':{k:hex(v) for k,v in parts['addresses'].items()},
            'reference_dtbh':table,'reference_is_third_party_not_stock':True,
            'reference_has_memory_node': any(v.get('device_type')==b'memory\0' for v in parse_dtb(rd).values()),
            'reference_fixed_reservations': [{'node':p,'start':hex(a),'end_exclusive':hex(b)} for p,(a,b) in reservations(rd)[0]],
            'candidate_fixed_reservations': [{'node':p,'start':hex(a),'end_exclusive':hex(b)} for p,(a,b) in reservations(dt)[0]],
            'kernel_sha256':sha(image),'dtb_sha256':sha(dt),'kernel_file_bytes':len(image),'kernel_memory_bytes':memsize,
            'original_layout':old,'alternative_layout':new,'container_lower_bound_bytes':lower,
            'published_partition_size_hints_bytes':LIMITS,'published_boot_lower_bound_headroom_bytes':LIMITS['BOOT']-lower,
            'partition_sizes_verified':False,'stock_memory_verified':False,'physical_boot_verified':False,'flash_allowed':False}, parts,rd,image,dt


def build_review(candidate, reviewed, ref_data, elf, binary):
    report,parts,rd,image,dt=preflight(candidate,reviewed,ref_data)
    extent, sections=verify_loader(elf,binary,image,dt)
    spans={'loader':(TEXT,extent),'kernel':(PAYLOAD,report['kernel_memory_bytes']),'ramdisk':(RAMDISK,len(EMPTY_GZIP))}
    layout={k:span_audit(dt,rd,*v) for k,v in spans.items()}
    if not all(v['static_pass'] for v in layout.values()): raise ValueError('Loader static layout conflict')
    intervals=[(a,a+n) for a,n in spans.values()]
    if any(overlaps(a,b) for i,a in enumerate(intervals) for b in intervals[i+1:]): raise ValueError('Loader/kernel/ramdisk overlap')
    data=pack(parts,binary)
    parsed=parse_container(data)
    if parsed['kernel']!=binary or parsed['ramdisk']!=EMPTY_GZIP or parsed['dt']!=parts['dt']: raise ValueError('Container roundtrip mismatch')
    if len(data)>LIMITS['BOOT']: raise ValueError('Container exceeds published BOOT size hint')
    report.update({'loader_binary_sha256':sha(binary),'loader_elf_sha256':sha(elf),'loader_bytes':len(binary),'loader_relocation_bytes':extent,
                   'loader_sections':sections,'static_spans':layout,'container_sha256':sha(data),'container_bytes':len(data),
                   'published_boot_headroom_bytes':LIMITS['BOOT']-len(data),'container_roundtrip_verified':True,
                   'remaining_blockers':['Actual S-Boot source load address and full relocation copy range unknown',
                       'Actual partition sizes/PIT and live memory map not verified','Loader handoff not physically tested',
                       'OEM unlock, power reliability and emergency recovery not verified']})
    return report,data


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('candidate',type=Path);p.add_argument('--reviewed-config',required=True,type=Path);p.add_argument('--reference',required=True,type=Path);p.add_argument('--output',required=True,type=Path);p.add_argument('--loader-elf',type=Path);p.add_argument('--loader-binary',type=Path);a=p.parse_args()
    if bool(a.loader_elf)!=bool(a.loader_binary): p.error('Both loader inputs or neither')
    if a.output.exists(): p.error('Output must be new')
    try:
        if a.loader_elf:
            result, data=build_review(a.candidate,a.reviewed_config,read(a.reference),read(a.loader_elf),read(a.loader_binary))
        else:
            result,*_=preflight(a.candidate,a.reviewed_config,read(a.reference)); data=None
        a.output.mkdir(parents=True)
        (a.output/'boot-container-review.json').write_text(json.dumps(result,indent=2)+'\n')
        if data is not None: (a.output/'starlte-container-REVIEW-ONLY.bin').write_bytes(data)
        print('Offline review complete. flash_allowed=false')
    except (OSError,ValueError,KeyError,struct.error) as e: p.exit(1,'BLOCKED: '+str(e)+'\n')

if __name__=='__main__': main()
