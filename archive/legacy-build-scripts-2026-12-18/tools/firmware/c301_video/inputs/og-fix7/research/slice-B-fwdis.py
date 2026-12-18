import sys, capstone, struct
B='~/GitHub/zf-fw/'
FILES={'zf':B+'build/analysis/zf/eg2110_030100.bi','new':B+'build/zf-nraw-z52-log3g10-20261202/zf-nraw-z52-log3g10.eg.bin',
'z5':B+'build/analysis/z5ii/eg2270_0120i0.bi','z6':B+'build/analysis/z63_201/eg2010_0201i0.bi'}
BASE=0x40160000
_c={}
def data(k):
    if k not in _c: _c[k]=open(FILES[k],'rb').read()
    return _c[k]
md=capstone.Cs(capstone.CS_ARCH_ARM64,capstone.CS_MODE_ARM)
def dis(k,a,n):
    d=data(k); o=a-BASE
    for i in md.disasm(d[o:o+4*n],a):
        print(f"{k} {i.address:08x}: {d[i.address-BASE:i.address-BASE+4].hex()}  {i.mnemonic} {i.op_str}")
def word(k,a): return struct.unpack('<I',data(k)[a-BASE:a-BASE+4])[0]
def blsites(k,target,lo=0x40168000,hi=0x41700000):
    d=data(k); out=[]
    for o in range(lo-BASE,min(hi-BASE,len(d)),4):
        w=struct.unpack_from('<I',d,o)[0]
        if w>>26==0x25:
            imm=w&0x3ffffff
            if imm&0x2000000: imm-=1<<26
            if BASE+o+imm*4==target: out.append(BASE+o)
    return out
if __name__=='__main__':
    k=sys.argv[1]; a=int(sys.argv[2],16); n=int(sys.argv[3]) if len(sys.argv)>3 else 20
    dis(k,a,n)
