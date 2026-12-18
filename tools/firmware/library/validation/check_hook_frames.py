"""Trace A64 SP through direct hook paths, calls, and shared epilogues.

Run on a verified full development stage. Treat calls as balanced at return
and analyse generated callees independently. Indirect transfers are explicit
boundaries. The two nonzero indirect tails must replay exact stock prologues.
"""
from collections import Counter, defaultdict
from functools import lru_cache
from struct import unpack_from
import argparse
import json
from pathlib import Path
import sys
from capstone import Cs, CS_ARCH_ARM64
from capstone.arm64 import ARM64_REG_SP, ARM64_OP_IMM, ARM64_OP_MEM

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from library.validation.verify_stock_trace import filepos, direct_branch, verify, require


def check(stock,image,trace):
    verify(stock,image,trace)
    code=set()
    hooks=defaultdict(set)
    decoder=Cs(CS_ARCH_ARM64,0)
    decoder.detail=True

    def raw(src,pc,n=4):
        pos=filepos(pc,n)
        return src[pos:pos+n]

    for row in trace['rows']:
        if row['kind']!='code':
            continue
        va=int(row['va'],16)
        pcs=range(va,va+row['size'],4)
        if any(lo<=va<hi for lo,hi,*_ in trace['caves']):
            code.update(pcs)
            continue
        for pc in pcs:
            dst=direct_branch(pc,int.from_bytes(raw(image,pc),'little'))
            if dst is not None:
                hooks[dst].add(pc)
            require(not next(decoder.disasm(raw(stock,pc),pc)).mnemonic.startswith('adr'),
                    f'check PC-relative relocation at {pc:#x}')

    def delta(i):
        if ARM64_REG_SP not in i.regs_access()[1]:
            return 0
        if i.mnemonic in ('add','sub') and i.operands[0].reg==i.operands[1].reg==ARM64_REG_SP:
            operand=i.operands[2]
            require(operand.type==ARM64_OP_IMM, f'dynamic adjustment at {i.address:#x}')
            return (1 if i.mnemonic=='add' else -1)*(operand.imm<<operand.shift.value)
        require(i.writeback,f'unmodelled stack write at {i.address:#x}')
        mem=next(o.mem for o in i.operands if o.type==ARM64_OP_MEM)
        require(mem.base==ARM64_REG_SP, f'writeback base at {i.address:#x}')
        return mem.disp or i.operands[-1].imm

    local_calls=set()
    gate=next(((c[0],c[1]) for c in trace['caves'] if str(c[-1]).startswith('Photo gate')),(0,0))

    @lru_cache(None)
    def decode(pc):
        i=next(decoder.disasm(raw(image,pc),pc))
        op=i.mnemonic
        if op in ('ret','br','brk','hlt','eret'):
            paths=[]
        elif op=='b':
            paths=[i.operands[-1].imm]
            # `adr x17, next; b helper; next:` is a local call. The helper is
            # walked on its own from depth 0 and must return with `br x17`.
            before=next(decoder.disasm(raw(image,pc-4),pc-4),None)
            if (before and before.mnemonic=='adr' and before.op_str.startswith('x17,')
                    and before.operands[1].imm==pc+4 and paths[0] in code):
                local_calls.add(paths[0])
                paths=[pc+4]
            # Photo gate (f16_gate.S): `adr xN, next; b gate_xN; next: b miss; photo:`.
            # The gate returns with `br xN` to next or to next+4, with its own frame closed.
            elif (before and before.mnemonic=='adr' and before.operands[1].imm==pc+4
                    and gate[0]<=paths[0]<gate[1]):
                local_calls.add(paths[0])
                paths=[pc+4,pc+8]
        elif op.startswith('b.') or op in ('cbz','cbnz','tbz','tbnz'):
            paths=[pc+4,i.operands[-1].imm]
        else:
            paths=[pc+4]
        return i,delta(i),paths

    def check_exit(entry,pc,depth,op):
        if depth==0:
            return 'balanced '+op
        if op=='tail' and pc-4 in hooks[entry]:
            displaced=next(decoder.disasm(raw(stock,pc-4),pc-4))
            require(delta(displaced)==depth, f'displaced frame at {pc-4:#x}')
            return 'displaced frame'
        # The N-RAW Fine/Basic path calls the same two-instruction stock
        # prologue replay as the direct High/Normal tail. Check the whole
        # native return sequence as well as the displaced stack allocation.
        if (pc,op,depth)==(0x40d21838,'tail',-32):
            require(raw(image,entry)==raw(stock,pc-4)==bytes.fromhex('ff8300d1') and
                    decode(entry+4)[0].mnemonic=='b' and decode(entry+4)[2]==[pc] and
                    raw(image,pc,0x48)==raw(stock,pc,0x48) and
                    raw(image,pc,4)==bytes.fromhex('f37b01a9') and
                    raw(image,0x40d21874,12)==bytes.fromhex('f37b41a9ff830091c0035fd6'),
                    'N-RAW rate-copy frame replay')
            return 'shared rate-copy prologue'
        # ProRes stop (f13 .Lnative_drain): a write error calls Nikon's own
        # drain 0x40D26644, whose entry is hooked. The helper replays the one
        # displaced prologue instruction and continues at 0x40D26648, so
        # Nikon's epilogue returns to the caller of the helper.
        if (pc,op,depth)==(0x40d26648,'tail',-16):
            require(raw(image,entry)==raw(stock,pc-4)==bytes.fromhex('fe0f1ff8') and
                    decode(entry+4)[0].mnemonic=='b' and decode(entry+4)[2]==[pc] and
                    raw(image,pc,0x40)==raw(stock,pc,0x40),
                    'ProRes native drain prologue replay')
            return 'indirect prologue replay'
        if op=='br' and pc in (0x401dcad4,0x401de8ac):
            resume,=unpack_from('<Q',raw(image,pc+4,8))
            require(resume=={0x401dcad4:0x40d64e8c,0x401de8ac:0x403b8034}[pc] and
                    raw(image,pc-20,16)==raw(stock,resume-16,16) and
                    raw(image,pc-4,8)==bytes.fromhex('5000005800021fd6') and
                    depth==delta(next(decoder.disasm(raw(stock,resume-16),resume-16))),
                    f'platform veneer at {pc:#x}')
            return 'indirect prologue replay'
        if (pc,op,depth)==(0x401b3054,'brk',-720) and '00-platform' in trace['features']:
            require(raw(image,pc)==bytes.fromhex('007d20d4'),'unexpected platform trap')
            return 'terminal trap'
        # These tails explicitly finish the caller. Match the native register
        # restore sequence, including the post-indexed update of SP.
        if op=='ret':
            matched=False
            for source,restore,size,amount in ((0x405e8600,0x405e860c,20,32),
                    (0x403adb30,0x403adb34,4,16),(0x403adbcc,0x403adbd0,4,16),
                    (0x4100dcc8,0x4100dcec,12,48),(0x4100dce8,0x4100dcec,12,48)):
                if source in hooks[entry]:
                    require(depth==amount and raw(image,pc-size,size)==raw(stock,restore,size),
                            f'caller unwind at {source:#x}')
                    matched=True
            if matched:
                return 'native caller unwind'
        raise ValueError(f'unaccounted frame {entry:#x} to {pc:#x} {op} SP{depth:+}')

    roots=set(hooks)&code
    pending=set(roots)
    visited=set()
    counts=Counter()
    while pending:
        entry=pending.pop()
        work=[(entry,0)]
        seen={}
        exits=set()
        while work:
            pc,depth=work.pop()
            if pc not in code:
                exits.add((pc,depth,'tail'))
                continue
            if pc in seen:
                require(depth==seen[pc],f'conflicting stack depths at {pc:#x}')
                continue
            visited.add(pc)
            seen[pc]=depth
            i,change,paths=decode(pc)
            for target in local_calls-roots:
                pending.add(target)
                roots.add(target)
            depth+=change
            require(depth%16==0,f'unaligned stack at {pc:#x}')
            if i.mnemonic=='bl':
                target=i.operands[0].imm
                if target in code and target not in roots:
                    pending.add(target)
                    roots.add(target)
            if not paths:
                exits.add((pc,depth,i.mnemonic))
            work.extend((a,depth) for a in paths)
        for pc,depth,op in exits:
            counts[check_exit(entry,pc,depth,op)]+=1
    return dict(roots=len(roots),instructions=len(visited),exits=dict(counts))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',type=Path)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[5])
    args=parser.parse_args()
    print(check((args.root/'zf-fw/firmware/qemu-inputs/eg2110_030100.bi').read_bytes(),
                (args.stage/'development.eg.bin').read_bytes(),json.loads((args.stage/'trace.json').read_bytes())))
