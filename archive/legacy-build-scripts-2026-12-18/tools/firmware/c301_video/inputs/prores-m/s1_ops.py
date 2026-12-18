"""S1 ProRes RAW HQ (ft=5) menu / settings / i-Menu / PTP ops, verbatim from
build/zf-prores-raw-re-20261204/slices/S1-menu-ui-ptp.md Appendix B (85 ops, preimages = tiers EG 3a52e11d...).
The 380-B cave hex here is cross-checked against prores_raw_ui_cave.S by build_zf_prores_raw.py."""
# p(group, va, new_bytes, reason, expected_current_bytes_in_TARGET or None)
import sys, struct
U=lambda *v: struct.pack('<%dI'%len(v),*v)
H=lambda *v: struct.pack('<%dH'%len(v),*v)
NOP=bytes.fromhex('1f2003d5')
P=[]  # (group, va, new_bytes, reason, expected_current or None)
def p(g,va,new,why,exp=None): P.append((g,va,new,why,exp))
cave=bytes.fromhex(
  'a8028c523f00086bc1c7ff541f700071290080520990891a0ad48dd2ca52a8f24a51298b4b0140f94c0940b9420000b4'
  '4b0000f9430000b46c0000b9c0035fd6f57bbea9f60b00f980ca815200a0a07272d90794f503002ac0ca815200a0a072'
  '6ed90794f603002aa81200511f05007188000054c81a00511f0900712901005480ca815200a0a0728100805264d90794'
  'c0ca815200a0a072c100805260d90794f60b40f9f57bc2a8c0035fd61f2003d5e9c0815209c0a0721f00096b214ff454'
  'f37bbea9f40b00f9f403012a75a2ff97f303002a9f1600716100005453000036d8ffff97e003132af40b40f9f37bc2a8'
  'c0035fd61f2003d51f2003d51f2003d5f37bbda9f45701a9f61300f9f30300aaf40301aaf503022a92a2ff97f603002a'
  '56020036330200b4140200b4f5010034e8031f2aeac081520ac0a072695a68b83f010a6bc1000054895a68b83f150071'
  'c1000054bbffff9704000014080500111f01156bc3feff54e003162af61340f9f45741a9f37bc3a8c0035fd6')  # 380 B, linked at 0x401FFB00
# A file-type row
p('A',0x40576A74,bytes.fromhex('e2031f2a'),'unhide Video file type row 0x3000 (ProRes RAW HQ) - same as 0x2FFF @0x40576A58',bytes.fromhex('e2030032'))
p('A',0x439E2994,U(0x6015),'row 0x3000 label tid 0x0404 -> 0x6015 (new: Z6III tid 0x07ED "ProRes RAW HQ 12-bit (MOV)")',U(0x404))
p('A',0x439E2998,U(0x6007),'row 0x3000 help tid 0x0404 -> 0x6007 (same help as 0x2FFF/0x3034..0x3037)',U(0x404))
p('A',0x439E2DA8,U(0x6008),'tone row 0x3003 (SDR under ft=5) help 0x0404 -> 0x6008 (as 0x3001/0x2F76)',U(0x404))
p('A',0x439E2DD4,U(0x6008),'tone row 0x3004 (N-Log under ft=5) help 0x0404 -> 0x6008 (as 0x3002/0x2F77)',U(0x404))
p('A',0x401FFB00,cave[:0x40],'text cave tid 0x6015 (64 B), else b 0x401FF400 (ProRes 422 cave, unchanged)',bytes(0x40))
p('A',0x40338EE8,bytes.fromhex('061bfb17'),'text hook: b 0x401FF400 -> b 0x401FFB00 (chain 0x6015 -> 0x6014 -> Log3G10 -> link81)',bytes.fromhex('4619fb17'))
# B frame size page
for row,bl,old in ((0x3020,0x40576620,'f811f997'),(0x3021,0x4057663C,'f111f997'),(0x3022,0x40576658,'ea11f997'),(0x3023,0x40576674,'e311f997'),(0x3024,0x40576690,'dc11f997'),(0x3025,0x405766AC,'d511f997')):
    p('B',bl,NOP,'frame-size row 0x%04X: nop the explicit hide call (N-RAW pattern), ft-loop 0x40576058 keeps it hidden for ft!=5'%row,bytes.fromhex(old))
for k,row in enumerate(range(0x3020,0x3026)):
    p('B',0x439E3AC4+(row-0x3014)*44,U(0x6000+k),'row 0x%04X label 0x0404 -> 0x%04X (same 29-lang text as N-RAW row)'%(row,0x6000+k),U(0x404))
p('B',0x42A1F99C,U(0x3020),'ft=5 page default row (tbl 0x42A1F990[ft-2]) 0x301E (FX 60p, hidden) -> 0x3020 (FX 30p)',U(0x301E))
p('B',0x42A1FA20,U(0x3020),'ft=5 file-type-switch reset row (tbl 0x42A1FA10[ft-1]) 0x301E -> 0x3020',U(0x301E))
p('B',0x42A1FA3C,U(0x1630),'ft=5 parent summary fallback icon (tbl 0x42A1FA30[ft-2]) 0x1634 -> 0x1630 (row 0x3020 icon)',U(0x1634))
p('B',0x42A1D6FC,U(0x6015),'ft=5 frame-size page subtitle (tbl 0x42A1D6D0 {ft,tid}) 0x0404 -> 0x6015',U(0x404))
# C settings
p('C',0x43DEA548,U(6),'Group 0x0E ROM default 0x05000E56 (ft=5 rate) 4 (60p) -> 6 (30p); 0x05000E54 @0x43DEA540 is already 4',U(4))
p('C',0x401FFB40,cave[0x40:],'ft=5 sanitizer + wrappers (316 B): ft5_sanitize 0x401FFB40, ft5_prop_entry 0x401FFBB0, ft5_sm_entry 0x401FFC00',bytes(len(cave)-0x40))
p('C',0x410A205C,bytes.fromhex('d576c517'),'setter hook: b 0x401E85A0 -> b 0x401FFBB0 (wrapper calls 0x401E85A0 first)',bytes.fromhex('5119c517'))
p('C',0x403F6148,bytes.fromhex('ae26f817'),'SET_MULTI hook: b 0x401E8660 -> b 0x401FFC00 (wrapper calls 0x401E8660 first)',bytes.fromhex('46c9f717'))
# D i-Menu
p('D',0x404EEFDC,bytes.fromhex('c1008052'),'cycler 0x404EEE7C ft=5 arm: mov w1,#10 -> #6',bytes.fromhex('41018052'))
p('D',0x404EF220,bytes.fromhex('c8008052'),'dial sync 0x404EF1A0 ft=5 arm: mov w8,#10 -> #6',bytes.fromhex('48018052'))
p('D',0x404E77E0,bytes.fromhex('c8008052'),'value lookup 0x404E7750 ft=5 arm: mov w8,#10 -> #6',bytes.fromhex('48018052'))
p('D',0x404EB880,bytes.fromhex('c8008052'),'value lookup 0x404EB7EC ft=5 arm: mov w8,#10 -> #6',bytes.fromhex('48018052'))
p('D',0x404E4F70,bytes.fromhex('c1008052'),'tile badge map 0x404E4C00 ft=5 arm: mov w1,#10 -> #6',bytes.fromhex('41018052'))
p('D',0x40465984,bytes.fromhex('c9008052'),'DISP 0x40465884 ft=5 arm (jt 0x429ED2B0[4]): mov w9,#10 -> #6',bytes.fromhex('49018052'))
p('D',0x42A04790,U(6),'per-ft cycler modulus [ft-1] 10 -> 6',U(10))
p('D',0x43802170,U(6),'widget 0xAE (ft=5, desc 0x437FFB08) step count 10 -> 6',U(10))
stock=[(4,4,0x52),(4,5,0x54),(4,6,0x56),(4,7,0x58),(4,8,0x5A),(5,6,0x64),(5,7,0x66),(5,8,0x68),(2,4,0x6E),(2,5,0x70)]
keep=[2,3,4,5,6,7]
p('D',0x42A07DD4,b''.join(U(stock[k][0],stock[k][1],0,0,i,stock[k][2]) for i,k in enumerate(keep))+bytes(96),
  'ft=5 mode table {size,rate,0,0,idx,icon}: keep FX 30/25/24 + DX 30/25/24, idx 0..5, zero [6..9]',
  b''.join(U(s,r,0,0,i,ic) for i,(s,r,ic) in enumerate(stock)))
p('D',0x437FD77C,U(0xA4,0xA5,0xA6,0x211,0x211,0x211,0,0,0,0),'ft=5 greyout rules: kept slots [2..7] (0xA4..0xA6 = rule cond 0x29 FX-on-DX-lens, as N-RAW 0x9F..0xA1)',U(0xA2,0xA3,0xA4,0xA5,0xA6,0x211,0x211,0x211,0x211,0x211))
bstock=[0x51,0x53,0x55,0x57,0x59,0x63,0x65,0x67,0x6D,0x6F]
p('D',0x42A07F4C,b''.join(U(i,bstock[k]) for i,k in enumerate(keep))+bytes(32),'ft=5 tile badge map {idx,icon} -> 6 entries',b''.join(U(i,b) for i,b in enumerate(bstock)))
p('D',0x4495D4A0,U(6),'ft=5 Monitor popup banner count (hdr 0x4495D490, id 0x2120) 10 -> 6',U(10))
p('D',0x44979068,U(6),'ft=5 EVF popup banner count (hdr 0x44979058, id 0x2192) 10 -> 6',U(10))
p('D',0x4495D4D8,b''.join(U(i,2,0x6000+i,0,0,0) for i in range(6))+bytes(96),'ft=5 popup banner rows (shared Mon/EVF): "Disable" 0x0404 -> 0x6000..0x6005, zero [6..9]',b''.join(U(i,2,0x404,0,0,0) for i in range(10)))
istock=[0x15ED,0x15E9,0x15E5,0x15E1,0x15DD,0x15FD,0x15F9,0x15F5,0x15D5,0x15D3]
p('D',0x4495D7F8,b''.join(U(i,1,istock[k],0,0,0) for i,k in enumerate(keep))+bytes(96),'ft=5 popup tile icon list (only refs: the 20 ft=5 tile descs)',b''.join(U(i,1,c,0,0,0) for i,c in enumerate(istock)))
for i in range(6):
    p('D',0x4495D5D8+56*i,U(6),'ft=5 Monitor tile wid 0x%04X state count 10 -> 6'%(0x46C4+i),U(10))
for i in range(6):
    p('D',0x449790B0+56*i,U(6),'ft=5 EVF tile wid 0x%04X state count 10 -> 6'%(0x47B9+i),U(10))
p('D',0x44931F80,bytes(64),'ft=5 Monitor group slots [6..9] zeroed (group 0x44931EE0)',None)
p('D',0x4493F0B0,bytes(64),'ft=5 EVF group slots [6..9] zeroed (group 0x4493F010)',None)
p('D',0x449829C0,U(6),'Monitor screen 0x0628 (only widget 0xAE, tbl 0x42A03798) tile count 10 -> 6',U(10))
p('D',0x44983FA0,U(0x01180006),'EVF screen 0x066E (only widget 0xAE, tbl 0x42A03B48) tile count 0x0118000A -> 0x01180006',U(0x0118000A))
monx=[0x015A0009,0x015A007F,0x015A00F5,0x015A016B,0x015A01E1,0x015A0257]
evfx=[0x03300121,0x03300197,0x0330020D,0x03300283,0x033002F9,0x0330036F]
for k in range(6):
    p('D',0x4380EC04+44*k+32,U(monx[k]),'Monitor 0x0628 tile[%d] (wid 0x%04X) w[8] -> N-RAW 6-tile centered x (= 0x4380FC84[%d])'%(k,0x46C4+k,k),None)
p('D',0x4380ED0C,bytes(176),'Monitor 0x0628 tile records [6..9] zeroed',None)
for k in range(6):
    p('D',0x4383D360+44*k+32,U(evfx[k]),'EVF 0x066E tile[%d] (wid 0x%04X) w[8] -> N-RAW 6-tile x (= 0x4383E3E0[%d])'%(k,0x47B9+k,k),None)
p('D',0x4383D468,bytes(176),'EVF 0x066E tile records [6..9] zeroed',None)
p('D',0x4498771C,H(*[istock[k] for k in keep])+bytes(8),'DISP ft=5 icons (u16) -> 6',H(*istock))
p('D',0x44987730,U(*range(0x6000,0x6006))+bytes(16),'DISP ft=5 labels "Disable" -> 0x6000..0x6005',U(*[0x404]*10))
# E PTP
p('E',0x42966614,U(0x00110C00),'PTP 0xD0A0 enum 6th value 0x00110C00 (Z6III enum 0x45392B88[5])',U(0))
p('E',0x42966648,U(0x00110C00,5),'PTP 0xD0A0 map 6th pair 0x00110C00 -> 5 (Z6III map 0x441E4510[5])',U(0,0))
for va in (0x40851F24,0x40851F78,0x40852034,0x40852058,0x40852100,0x40852154):
    p('E',va,bytes.fromhex('c1008052'),'PTP 0xD0A0 map count mov w1,#5 -> #6',bytes.fromhex('a1008052'))
p('E',0x4085203C,bytes.fromhex('d7008052'),'PTP 0xD0A0 GetDevicePropDesc enum count mov w23,#5 -> #6',bytes.fromhex('b7008052'))
p('E',0x44A5AE50,U(0x1E0000,0x0FC008DC,0x190000,0x0FC008DC,0x180000,0x0FC008DC,0x1E0000,0x0F9008C0,0x190000,0x0F9008C0,0x180000,0x0F9008C0)+bytes(32),
  'PTP MovScreenSize ft=5 table (VMA 0xA0298BE50): Z8 5.4K/4.1K/UHD -> FX 4032x2268 & DX 3984x2240 30/25/24 (= ft=6 table 0x44A5ADB8)',None)
p('E',0x40852308,bytes.fromhex('c0008052'),'PTP MovScreenSize ft=5 count mov w0,#10 -> #6 (jt 0x43ECE990[4])',bytes.fromhex('40018052'))
