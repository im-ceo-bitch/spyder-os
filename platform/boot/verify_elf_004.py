#!/usr/bin/env python3
"""Independent ELF64 section/program validation and payload equality. Offline only."""
import argparse, hashlib, json, struct
from pathlib import Path

def validate(elf, raw, kernel, dtb):
    if len(elf)<64 or elf[:7]!=b'\x7fELF\x02\x01\x01': raise ValueError('Expected ELF64 LE')
    (_,typ,mach,ver,entry,phoff,shoff,flags,ehsize,phsize,phnum,shsize,shnum,shstr)=struct.unpack_from('<16sHHIQQQIHHHHHH',elf)
    if (typ,mach,ver,ehsize,phsize,shsize)!=(2,183,1,64,56,64) or not (0<phnum<=64 and 0<shnum<=256 and shstr<shnum): raise ValueError('Unexpected ELF geometry')
    if phoff+phnum*phsize>len(elf) or shoff+shnum*shsize>len(elf): raise ValueError('Truncated ELF')
    loads=[]
    for i in range(phnum):
        t,f,o,v,p,fs,ms,al=struct.unpack_from('<IIQQQQQQ',elf,phoff+i*phsize)
        if t!=1: continue
        if f&3==3 or fs>ms or o+fs>len(elf) or v!=p: raise ValueError('Invalid or writable/executable LOAD segment')
        loads.append((o,v,fs,ms,f))
    if not loads or entry!=min(x[1] for x in loads) or not any(v<=entry<v+fs and f&1 for o,v,fs,ms,f in loads): raise ValueError('Unexpected entry point')
    base=entry; sections=[struct.unpack_from('<IIQQQQIIQQ',elf,shoff+i*shsize) for i in range(shnum)]
    st=sections[shstr]; names=elf[st[4]:st[4]+st[5]]; found={}; spans=[]
    for n,t,f,v,o,sz,*_ in sections:
        if n>=len(names) or b'\0' not in names[n:]: raise ValueError('Invalid section name')
        name=names[n:].split(b'\0',1)[0].decode('ascii')
        if name in ('.bss','.stack'):
            if t!=8 or v<base+len(raw): raise ValueError('BSS or stack not NOLOAD')
            found[name]=True
        if f&2 and t!=8 and sz:
            if o+sz>len(elf) or v<base or v-base+sz>len(raw): raise ValueError('Allocated section outside binary')
            data=elf[o:o+sz]
            if raw[v-base:v-base+sz]!=data: raise ValueError('Flat binary mismatch: '+name)
            spans.append((v-base,v-base+sz))
            if name in ('.kernel','.dtb'): found[name]=data
    if found.get('.kernel')!=kernel or found.get('.dtb')!=dtb or not found.get('.bss') or not found.get('.stack'): raise ValueError('Payload or NOLOAD section missing/mismatch')
    end=0
    for start,stop in sorted(spans):
        if start<end or any(raw[end:start]): raise ValueError('Overlapping sections or nonzero padding')
        end=stop
    if end!=len(raw): raise ValueError('Unaccounted binary tail')
    return {'schema':1,'entry':hex(entry),'load_segments':len(loads),'writable_executable_segments':0,'noload_bss_stack':True,'all_allocated_file_sections_match':True,'embedded_kernel_sha256':hashlib.sha256(kernel).hexdigest(),'embedded_dtb_sha256':hashlib.sha256(dtb).hexdigest(),'raw_sha256':hashlib.sha256(raw).hexdigest(),'raw_bytes':len(raw),'scope':'static ELF permissions only; MMU state and device handoff not verified','flash_allowed':False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('elf','raw','kernel','dtb','output'): p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args(); result=validate(*(getattr(a,n).read_bytes() for n in ('elf','raw','kernel','dtb')))
    with a.output.open('x') as f: json.dump(result,f,indent=2); f.write('\n')
    print('ELF and embedded payload verification passed; no flash permission')
if __name__=='__main__': main()
