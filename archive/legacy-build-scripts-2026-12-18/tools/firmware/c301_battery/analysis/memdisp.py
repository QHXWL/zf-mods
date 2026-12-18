import sys
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from capstone.arm64 import ARM64_OP_MEM
EG=sys.argv[1]; DISPS={int(x,16) for x in sys.argv[2].split(',')}
OPS=(set(sys.argv[3].split(",")) if len(sys.argv)>3 and sys.argv[3] != "-" else None)
SPANS=[(int(a,16),int(b,16)) for a,b in (s.split('-') for s in sys.argv[4].split(','))] if len(sys.argv)>4 else [(0x40160000,0x40B00000)]
BASE=0x40160000; data=open(EG,'rb').read()
md=Cs(CS_ARCH_ARM64,CS_MODE_ARM); md.detail=True
for START,END in SPANS:
    code=data[START-BASE:END-BASE]; off=0
    while off<len(code):
        got=list(md.disasm(code[off:off+16],START+off,1))
        if not got: off+=4; continue
        ins=got[0]; off+=ins.size
        if OPS and ins.mnemonic not in OPS: continue
        for o in ins.operands:
            if o.type==ARM64_OP_MEM and o.mem.disp in DISPS:
                print(f"{ins.address:#x}\t{ins.mnemonic}\t{ins.op_str}\tdisp={o.mem.disp:#x}")
