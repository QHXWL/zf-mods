import sys,struct
from collections import Counter
p=sys.argv[1]; B=0x40160000
d=open(p,'rb').read()
targets=Counter(); where={}
# text region guess: until 0x0A0000000-B
end=min(len(d), 0x0A0000000-B)
for off in range(0,end-3,4):
    w=struct.unpack_from('<I',d,off)[0]
    if (w & 0xFC000000)==0x94000000:
        imm=w & 0x03FFFFFF
        if imm & 0x02000000: imm-=0x04000000
        tgt=(off+B)+ (imm<<2)
        targets[tgt]+=1
        where.setdefault(tgt,[]).append(off+B)
lo=int(sys.argv[2],16); hi=int(sys.argv[3],16)
for t,c in sorted(targets.items()):
    if lo<=t<hi and c>=1:
        print(f"{t:#x} callers={c} from={[hex(x) for x in where[t][:6]]}")
