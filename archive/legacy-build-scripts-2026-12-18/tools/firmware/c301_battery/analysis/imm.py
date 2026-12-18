import sys
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from capstone.arm64 import ARM64_OP_REG, ARM64_OP_IMM, ARM64_OP_MEM
EG=sys.argv[1]; IMMS={int(x,16) for x in sys.argv[2].split(',')}
SPANS=[(int(a,16),int(b,16)) for a,b in (s.split('-') for s in sys.argv[3].split(','))] if len(sys.argv)>3 else [(0x40160000,0x40B00000)]
BASE=0x40160000; data=open(EG,'rb').read()
md=Cs(CS_ARCH_ARM64,CS_MODE_ARM); md.detail=True
for START,END in SPANS:
    code=data[START-BASE:END-BASE]; off=0
    while off<len(code):
        got=list(md.disasm(code[off:off+16],START+off,1))
        if not got: off+=4; continue
        ins=got[0]; off+=ins.size
        hit=False
        for o in ins.operands:
            if o.type==ARM64_OP_IMM and (o.imm & 0xffffffff) in IMMS and ins.mnemonic in ('mov','movz','cmp','add','sub','orr','ldr','str'):
                hit=True
        if hit: print(f"{ins.address:#x}\t{ins.mnemonic}\t{ins.op_str}")
