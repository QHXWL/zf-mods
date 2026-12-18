import sys
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
p=sys.argv[1]; a=int(sys.argv[2],16); b=int(sys.argv[3],16); B=0x40160000
d=open(p,'rb').read(); md=Cs(CS_ARCH_ARM64,CS_MODE_ARM)
for i in md.disasm(d[a-B:b-B],a): print(f"{i.address:#010x}  {i.mnemonic}\t{i.op_str}")
