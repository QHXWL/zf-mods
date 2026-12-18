import struct, capstone, sys
BASE=0x40160000
P='~/GitHub/zf-fw/build/'
EG={'base':P+'zf-nraw-z52-log3g10-20261202/zf-nraw-z52-log3g10.eg.bin','stock':P+'analysis/zf/eg2110_030100.bi','z5':P+'analysis/z5ii/eg2270_0120i0.bi','z6':P+'analysis/z63_201/eg2010_0201i0.bi'}
_c={}
def img(k):
    if k not in _c: _c[k]=open(EG[k],'rb').read()
    return _c[k]
def rd(k,va,n): o=va-BASE; return img(k)[o:o+n]
def u32(k,va): return struct.unpack('<I',rd(k,va,4))[0]
def u16(k,va): return struct.unpack('<H',rd(k,va,2))[0]
def u64(k,va): return struct.unpack('<Q',rd(k,va,8))[0]
def words(k,va,n): return struct.unpack('<%dI'%n,rd(k,va,4*n))
md=capstone.Cs(capstone.CS_ARCH_ARM64,capstone.CS_MODE_ARM)
def dis(k,va,n):
    out=[]
    for i in md.disasm(rd(k,va,4*n),va): out.append(f'{i.address:#x}: {i.bytes.hex()}  {i.mnemonic} {i.op_str}')
    return '\n'.join(out)
def find(k,pat,start=None,end=None):
    d=img(k); res=[]; s=0 if start is None else start-BASE; e=len(d) if end is None else end-BASE
    i=d.find(pat,s,e)
    while i>=0: res.append(i+BASE); i=d.find(pat,i+1,e)
    return res
import re
def xrefs(k,target,start=0x40168000,end=0x41647000):
    """find movz/movk (x or w) materializing target"""
    lo=target&0xffff; hi=(target>>16)&0xffff
    d=img(k); res=[]
    for rd_ in range(31):
        for movk_base in (0xF2A00000,0x72A00000):
            pat=struct.pack('<I',movk_base|(hi<<5)|rd_)
            for a in find(k,pat,start,end):
                if (a-BASE)%4: continue
                # look back up to 6 insns for movz with lo into rd
                for back in range(1,8):
                    w=u32(k,a-4*back)
                    if (w&0xFFE0001F) in (0xD2800000|rd_,0x52800000|rd_) and ((w>>5)&0xffff)==lo:
                        res.append(a-4*back); break
                    if (w & 0x7F800000)==0x12800000 and False: pass
    return sorted(set(res))
def png_rec(k,tbl,lid):
    a=tbl+lid*24; w0,ln,w2,w3,p=struct.unpack('<4IQ',rd(k,a,24)); return a,w0,ln,p
def png_dims(k,p):
    h=rd(k,p,24)
    if h[:8]!=b'\x89PNG\r\n\x1a\n': return None
    return struct.unpack('>II',h[16:24])
