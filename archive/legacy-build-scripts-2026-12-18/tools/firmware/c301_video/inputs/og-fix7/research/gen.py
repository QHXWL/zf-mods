from fw import *
import json, hashlib
P=[]   # (id, va, before_hex, after_hex, note)
def b_ins(src,dst,link=False):
    return struct.pack('<I',(0x94000000 if link else 0x14000000)|(((dst-src)>>2)&0x3FFFFFF))
def add(pid,va,after,note,before=None):
    n=len(after); bb=rd('base',va,n)
    if before is not None: assert bb==before,(hex(va),bb.hex(),before.hex())
    P.append((pid,va,bb.hex(),after.hex(),note))
U=lambda *v: struct.pack('<%dI'%len(v),*v)
NOP=bytes.fromhex('1f2003d5')
# ---------- C1 menu ----------
lines=open('menu_fn.txt').read().split('\n')
def hide_site(iid):
    for i,l in enumerate(lines):
        if l.endswith('mov w1, #%#x'%iid):
            for l2 in lines[i:i+8]:
                if 'bl #0x403bae00' in l2 or ' nop' in l2: return int(l2.split(':')[0],16)
    raise SystemExit('no site %x'%iid)
for iid in (0x300D,0x300E,0x300F,0x3011,0x3012,0x3013):
    va=hide_site(iid); before=rd('base',va,4)
    assert md.disasm(before,va).__next__().op_str=='#0x403bae00'
    add('C1-H%04X'%iid,va,NOP,'unhide N-RAW row %#x (NOP set_row_hidden)'%iid)
for iid,row,rate in ((0x3011,57,6),(0x3012,58,7),(0x3013,59,8)):
    a=0x42A1D700+24*row; assert u32('base',a)==iid
    add('C1-T%04X'%iid,a+8,U(rate,3),'row %#x commit pair (rate,size) -> (%d,3) [FX 3:2] 4032x2688'%(iid,rate))
for i,(row,tid) in enumerate(((53,0x6009),(54,0x600A),(55,0x600B),(57,0x600C),(58,0x600D),(59,0x600E))):
    a=0x439E3074+44*row; add('C1-L%d'%row,a,U(tid),'row %#x label 0x0404 -> %#x'%(u32('base',a+24),tid),before=U(0x404))
add('C1-I3012',0x42A1DFCC,U(0x16DA),'0x3012 Normal 72x36 icon: shared ProRes-RAW 0x1634 -> retired 0x16DA',before=U(0x1634))
add('C1-I3013',0x42A1DFD8,U(0x1636),'0x3013 Normal 72x36 icon: shared ProRes-RAW 0x1632 -> retired 0x1636',before=U(0x1632))
# ---------- C2 i-Menu ----------
MODES=[(6,6),(6,7),(6,8),(3,6),(3,7),(3,8),(4,6),(4,7),(4,8),(5,6),(5,7),(5,8)]
CODE={(6,6):0x47,(6,7):0x49,(6,8):0x4B,(3,6):0x4D,(3,7):0x4F,(3,8):0x51,(4,6):0x55,(4,7):0x57,(4,8):0x59,(5,6):0x63,(5,7):0x65,(5,8):0x67}
RULE=[0x98,0x99,0x9A,0x9C,0x9D,0x9E,0x9F,0xA0,0xA1,0x211,0x211,0x211]
TID=[0x6009,0x600A,0x600B,0x600C,0x600D,0x600E,0x6000,0x6001,0x6002,0x6003,0x6004,0x6005]
ICH=[0x1607,0x1605,0x1603,0x15F1,0x15EF,0x15EB,0x15E3,0x15DF,0x15DB,0x15FB,0x15F7,0x15F3]
ICN=[0x1617,0x1615,0x1613,0x16CF,0x16CD,0x15ED,0x15E5,0x15E1,0x15DD,0x15FD,0x15F9,0x15F5]
# sanity vs stock 19-slot data for the modes that existed
st={tuple(words('stock',0x42A07A44+24*i,2)):i for i in range(19)}
for k,m in enumerate(MODES):
    if m in st:
        i=st[m]; assert words('stock',0x42A07A44+24*i,6)[5]==CODE[m]; assert u16('stock',0x44987758+2*i)==ICH[k] or m[0] in (4,5)
hi=b''.join(U(s,r,0,1,i,CODE[(s,r)]) for i,(s,r) in enumerate(MODES))+bytes(7*24)
no=b''.join(U(s,r,0,0,i,CODE[(s,r)]+1) for i,(s,r) in enumerate(MODES))+bytes(7*24)
add('C2-TH',0x42A07A44,hi,'High i-Menu rows 12x{size,rate,0,1,idx,code}+7 zero')
add('C2-TN',0x42A07C0C,no,'Normal i-Menu rows 12x{size,rate,0,0,idx,code}+7 zero')
add('C2-BH',0x42A07F9C,b''.join(U(i,CODE[m]) for i,m in enumerate(MODES))+bytes(7*8),'High badge map 12x{idx,code}')
add('C2-BN',0x42A08034,b''.join(U(i,CODE[m]+1) for i,m in enumerate(MODES))+bytes(7*8),'Normal badge map 12x{idx,code}')
add('C2-GR',0x437FD7A4,U(*RULE)+bytes(7*4),'i-Menu greyout rules (FX/3:2 -> cond 0x29 DX-lens; DX -> 0x211 none)')
for va,reg in ((0x404E782C,8),(0x404EB8CC,8),(0x404EF024,1),(0x404EF26C,8),(0x404E4FAC,1),(0x404659C8,9)):
    add('C2-K%X'%va,va,U(0x52800000|(12<<5)|reg),'mov w%d,#6 -> #12'%reg,before=U(0x52800000|(6<<5)|reg))
for va in (0x438020C8,0x42A04794,0x44982BF0,0x4495C4F8,0x44978618):
    add('C2-C%X'%va,va,U(12),'count 6 -> 12',before=U(6))
add('C2-C449841D0',0x449841D0,U(0x0118000C),'EVF 0x0675 count 6 -> 12 (hi16 0x0118 kept)',before=U(0x01180006))
def grid(lx,ly,px,py,wid0):
    out=b''
    for i in range(12):
        L=(ly[i//6]<<16)|lx[i%6]; Pp=(py[i//4]<<16)|px[i%4]
        out+=U(0,0xffff,0xffff,0,0x10,0xffff,wid0+i,0x2C002C,L,Pp,0)
    return out+bytes(7*44)
# verify the native 2x6 grid sources
assert [u32('stock',0x4380DFD4+44*i+32)&0xffff for i in range(6)]==[4,123,243,363,483,603]
assert sorted({u32('stock',0x4380DFD4+44*i+32)>>16 for i in range(12)})==[284,356]
assert sorted({u32('stock',0x4383C774+44*i+32)>>16 for i in range(12)})==[754,826]
MON=grid([4,123,243,363,483,603],[284,356],[4,123,243,363],[452,524,596],0x46C4)
EVF=grid([284,403,523,643,763,883],[754,826],[244,363,483,603],[928,1000,1072],0x47B9)
add('C2-MON',0x4380FC84,MON,'Monitor 0x062F 12 tiles 2x6 (coords = Nikon 12-tile grid 0x4380DFD4)')
add('C2-EVF',0x4383E3E0,EVF,'EVF 0x0675 12 tiles 2x6 (coords = Nikon 12-tile grid 0x4383C774)')
add('C2-GM',0x44931B90,rd('stock',0x44931B90,96),'Monitor Widget 0xAD group slots 9..14 restored from stock',before=bytes(96))
add('C2-GE',0x4493ECC0,rd('stock',0x4493ECC0,96),'EVF Widget 0xAD group slots 9..14 restored from stock',before=bytes(96))
add('C2-BAN',0x4495C530,b''.join(U(i,2,t,0,0,0) for i,t in enumerate(TID))+bytes(7*24),'banner labels 12x{idx,2,tid}')
add('C2-ICH',0x4495CF48,b''.join(U(i,1,l,0,0,0) for i,l in enumerate(ICH))+bytes(7*24),'tile icon list High')
add('C2-ICN',0x4495D110,b''.join(U(i,1,l,0,0,0) for i,l in enumerate(ICN))+bytes(7*24),'tile icon list Normal')
for base,nm in ((0x4495C6F8,'MonH'),(0x4495CB20,'MonN'),(0x44978650,'EvfH'),(0x44978A78,'EvfN')):
    for i in range(12):
        va=base+56*i+0x10; add('C2-S%s%d'%(nm,i),va,U(12),'%s tile[%d] state count -> 12'%(nm,i))
add('C2-DH',0x44987758,struct.pack('<12H',*ICH)+bytes(14),'Info Display High icons u16[12]')
add('C2-DN',0x4498777E,struct.pack('<12H',*ICN)+bytes(14),'Info Display Normal icons u16[12]')
add('C2-DL',0x449877A4,U(*TID)+bytes(28),'Info Display labels u32[12]')
# ---------- C3 text hook ----------
add('C3-HOOK',0x40338EE8,b_ins(0x40338EE8,0x41380000),'text resolver: b 0x401E9800 -> b 0x41380000 (chain 0x41380000->0x401E9800->0x401E88A0->0x401DE680)',before=b_ins(0x40338EE8,0x401E9800))
cave=open('slicec_cave.bin','rb').read()
add('C3-CAVE',0x41380000,cave,'Slice C cave 0x41380000..0x413804AF (text entry, quality_vis, tier cursor/commit/text, 4 quality rows, 4 event ptrs)',before=bytes(len(cave)))
# ---------- C4 quality ----------
add('C4-HOOK',0x4057C9BC,b_ins(0x4057C9BC,0x41380050),'hide-list tail b 0x403BAFF0 -> b cave_quality_vis',before=b_ins(0x4057C9BC,0x403BAFF0))
add('C4-L3030',0x439E0814,U(0x600F),'row 0x3030 label 0x0404 -> 0x600F Video quality (N-RAW)',before=U(0x404))
# 4-tier subpage: rows relocated to cave 0x41380400 (4 x 44 B, built in slicec_cave.S); page record VMA = LMA+0x9BDF31000
add('C4-PGB',0x44992870,struct.pack('<Q',0x41380400),'quality page rows begin 0x439E41C8 -> cave rows 0x41380400',before=struct.pack('<Q',0x439E41C8))
add('C4-PGE',0x44992878,struct.pack('<Q',0x413804B0),'quality page per-row event-table ptr array 0x439E4220 -> cave_quality_events 0x413804B0 (4 x u64)',before=struct.pack('<Q',0x439E4220))
add('C4-PGN',0x44992880,struct.pack('<H',4),'quality page row count (u16, read by 0x403B835C/0x403B8BBC) 2 -> 4',before=struct.pack('<H',2))
add('C4-OPEN',0x40576834,b_ins(0x40576834,0x413800A0,True)+NOP*4,'open: e58->cursor iid (mov/cmp/cinc/cmp/csel) -> bl cave_tier_cursor + 4 nop',before=bytes.fromhex('280686521f0000710915881a1f0400711401891a'))
add('C4-COMMIT',0x405768B0,b_ins(0x405768B0,0x413800E0),'commit: mov w9,#0x3032 -> b cave_tier_commit (stores tier byte, SET e58=(tier<2))',before=bytes.fromhex('49068652'))
add('C4-TEXT',0x4057CD50,b_ins(0x4057CD50,0x41380140,True),'parent summary: strb wzr,[sp,#0xc] -> bl cave_tier_text (HIGH/FINE/NORM/BASC)',before=bytes.fromhex('ff330039'))
# ---------- C5 sanitizer / PTP ----------
add('C5-S1',0x401E8600,U(0x51000EC8),'sanitizer: sub w8,w22,#4 -> #3 (size window 3..6)',before=U(0x510012C8))
add('C5-S2',0x401E8604,U(0x71000D1F),'sanitizer: cmp w8,#1 -> #3',before=U(0x7100051F))
R=lambda w,h:(w<<16)|h
M=[(R(6048,4032),6),(R(4032,2688),3),(R(4032,2268),4),(R(3984,2240),5),(R(3840,2160),2),(R(1920,1080),1),(R(1280,720),0)]
mapb=b''.join(U(a,b) for a,b in M)
add('C5-M1',0x43ECBA90,mapb,'movie size map #1: 7 entries (drops dead 7680x4320->3)')
add('C5-M1N',0x408277C8,bytes.fromhex('e10b0032'),'map #1 count mov w1,#6 -> #7 (stock bytes)',before=bytes.fromhex('e1071f32'))
add('C5-M2T',0x41380800,mapb,'PTP size map #2 relocated (7 entries; old slot 0x43ECE9E0 has only 6)',before=bytes(56))
add('C5-M2a',0x40850DE4,U(0xD2800000|(0x0800<<5)|0),'movz x0,#0xe9e0 -> #0x0800',before=bytes.fromhex('003c9dd2'))
add('C5-M2b',0x40850DE8,U(0xF2A00000|(0x4138<<5)|0),'movk x0,#0x43ec,lsl16 -> #0x4138',before=bytes.fromhex('807da8f2'))
add('C5-M2N',0x40850DF4,bytes.fromhex('e10b0032'),'map #2 count #6 -> #7',before=bytes.fromhex('e1071f32'))
PT=[]
for s,(w,h) in ((6,(6048,4032)),(3,(4032,2688)),(4,(4032,2268)),(5,(3984,2240))):
    for f in (30,25,24): PT.append(U(f<<16,R(w,h)))
add('C5-PTP',0x44A5ADB8,b''.join(PT)+bytes(7*8),'PTP N-RAW MovScreenSize list 12x{fps<<16,(w<<16)|h}')
add('C5-PTPN',0x40852320,U(0x52800180),'PTP N-RAW count mov w0,#6 -> movz w0,#12',before=bytes.fromhex('e0071f32'))
json.dump([dict(id=a,va=hex(b),before=c,after=d,note=e) for a,b,c,d,e in P],open('slicec_patches.json','w'),indent=1)
# png repoint table (records; payload VA assigned by builder)
T=0x4311B9B0
REP=[('menu72',0x1641,'Z6III',0x1830),('menu72',0x1640,'Z6III',0x1832),('menu72',0x163F,'Z6III',0x1834),
     ('menu72',0x1668,'Z6III',0x1831),('menu72',0x1667,'Z6III',0x1833),('menu72',0x1666,'Z6III',0x1835),
     ('menu72',0x1635,'NEW','4K3:2 P* 30'),('menu72',0x1633,'NEW','4K3:2 P* 25'),('menu72',0x1631,'NEW','4K3:2 P* 24'),
     ('menu72',0x16D9,'NEW','4K3:2 P 30'),('menu72',0x16DA,'NEW','4K3:2 P 25'),('menu72',0x1636,'NEW','4K3:2 P 24')]
for hid,nid,z6h,z6n,r in ((0x1607,0x1617,0x185B,0x185D,30),(0x1605,0x1615,0x1867,0x1869,25),(0x1603,0x1613,0x1863,0x1865,24)):
    REP+= [('osd64',hid,'Z6III',z6h),('imenu68',hid+1,'Z6III',z6h+1),('osd64',nid,'Z6III',z6n),('imenu68',nid+1,'Z6III',z6n+1)]
for hid,nid,r in ((0x15F1,0x16CF,30),(0x15EF,0x16CD,25),(0x15EB,0x15ED,24)):
    REP+= [('osd64',hid,'NEW','4K3:2 P* %d'%r),('imenu68',hid+1,'NEW','4K3:2 P* %d'%r),('osd64',nid,'NEW','4K3:2 P %d'%r),('imenu68',nid+1,'NEW','4K3:2 P %d'%r)]
rows=[]
T6=0x43315698
for kind,lid,src,s in REP:
    a,w0,ln,p=png_rec('base',T,lid); dims=png_dims('base',p)
    want={'menu72':(72,36),'osd64':(64,32),'imenu68':(68,36)}[kind]; assert dims==want,(hex(lid),dims)
    if src=='Z6III':
        a6,_,ln6,p6=png_rec('z6',T6,s); assert png_dims('z6',p6)==want
        sh=hashlib.sha256(rd('z6',p6,ln6)).hexdigest()[:16]; srcs='Z6III %#x @%#x len %d sha256:%s'%(s,p6,ln6,sh)
    else: srcs='NEW 8-bit gray %dx%d: %s'%(want[0],want[1],s)
    rows.append((kind,hex(lid),hex(a),rd('base',a,24).hex(),'%dx%d'%want,srcs))
json.dump(rows,open('slicec_png.json','w'),indent=1)
print(len(P),'patches;',len(rows),'png records; total patched bytes',sum(len(x[3])//2 for x in P))
