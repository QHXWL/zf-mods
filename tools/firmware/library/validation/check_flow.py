"""Static reachability from changed direct branches into generated A64 code."""
from pathlib import Path
import argparse
import json
import struct
from capstone import Cs, CS_ARCH_ARM64
if __package__:
    from .verify_stock_trace import direct_branch, filepos, require
else:
    from verify_stock_trace import direct_branch, filepos, require


def check(image,trace):
    decoder=Cs(CS_ARCH_ARM64,0)
    code=set()
    caves=trace['caves']
    pending=[]
    edges=set()
    for r in trace['rows']:
        if r['kind']!='code':continue
        va=int(r['va'],16)
        if any(a<=va<b for a,b,*_ in caves):
            code.update(range(va,va+r['size'],4))
        else:
            pos=filepos(va,r['size'])
            linked=image[pos:pos+r['size']]
            require(linked==bytes.fromhex(r['post']),f'linked hook differs at {va:#x}')
            for i,(op,) in enumerate(struct.iter_unpack('<I',linked)):
                src=va+4*i
                dst=direct_branch(src,op)
                if dst is not None:pending.append((src,dst))
    visited=set()
    traps=[]
    indirect=0
    while pending:
        src,pc=pending.pop()
        if pc in visited:continue
        pos=filepos(pc,4)
        require(pc%4==0 and pos<0x4777000,f'unmapped instruction {src:#x} to {pc:#x}')
        raw=image[pos:pos+4]
        # GCC emits BRK #1000 on unreachable/error paths. Record these as
        # terminal edges only in the hash-pinned Fenestra text segment.
        if raw==bytes.fromhex('007d20d4') and 0x401a0000<=pc<0x401e2b6c and '00-platform' in trace['features']:
            traps.append(hex(pc))
            visited.add(pc)
            continue
        ins=next(decoder.disasm(raw,pc),None)
        require(ins is not None and ins.mnemonic not in ('udf','brk','hlt'),f'invalid instruction {src:#x} to {pc:#x} bytes {raw.hex()}')
        if pc not in code:
            require(not any(a<=pc<b for a,b,*_ in caves),f'branch into non-code reservation {src:#x} to {pc:#x}')
            edges.add((src,pc))
            continue
        visited.add(pc)
        dst=direct_branch(pc,int.from_bytes(raw,'little'))
        if dst is not None:pending.append((pc,dst))
        if ins.mnemonic in ('br','blr'):indirect+=1
        if ins.mnemonic not in ('br','b','ret','eret'):
            pending.append((pc,pc+4))
    return dict(reached_instructions=len(visited),external_edges=len(edges),indirect_sites=indirect,platform_traps=sorted(traps))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('build',type=Path)
    d=p.parse_args().build
    print(check((d/'development.eg.bin').read_bytes(),json.loads((d/'trace.json').read_bytes())))
