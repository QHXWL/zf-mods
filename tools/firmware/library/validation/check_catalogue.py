"""Decode actual C3.01 menu and recorder rows independently of Python generators."""
import argparse
from collections import Counter
from pathlib import Path
from struct import unpack_from, calcsize
if __package__:
    from .verify_stock_trace import filepos,require
else:
    from verify_stock_trace import filepos,require


# Each native getter call must resolve directly to 403F6118. The former
# wrappers silently made an unsupported scalar address the type-6 bank.
BANK_GETTERS = (0x40575fc4,0x4057a1d8,0x4057a21c,0x4057a2e8,0x4057ce28,
                0x404657d8,0x404d57c8,0x404e4bfc,0x404e4fe8,0x404e7690,
                0x404e777c,0x404eb81c,0x404eeeac,0x404ef1a4,0x404f235c,0x404e94b0)
FACTORY_WORDS = {
    0x405768e8:0x7100151f, 0x4057cfac:0x7100151f, 0x4046598c:0xb94003ea,
    0x40576014:0x321f07e1, 0x40429f60:0x7100151f, 0x40576d30:0x97fe77b4,
    0x405772b4:0x97f9fb9a, 0x40577368:0x5285ffe8, 0x40577a78:0x5285ffe8,
    0x410b02f8:0x71001abf, 0x40edf270:0x2a0e03fa, 0x40e51d0c:0x7100193f,
    0x4101926c:0x7100191f, 0x407294d8:0xb9402109, 0x40cf1210:0xaa1603e0,
    0x4087c6e4:0x7100301f, 0x40cec3e4:0x52882ae8, 0x403ab9c4:0x7100091f,
    0x40e9e3dc:0x7100055f, 0x40e9e498:0x7100099f, 0x410262b4:0x7100091f,
}


def check(image):
    def read(va,fmt='I'):
        return unpack_from('<'+fmt,image,filepos(va,calcsize('<'+fmt)))
    def address(site,gap,reg):
        lo,=read(site)
        hi,=read(site+gap)
        require(lo&0xffe0001f==0xd2800000|reg and hi&0xffe0001f==0xf2a00000|reg,'mode table loads')
        return ((lo>>5)&65535)|(((hi>>5)&65535)<<16)
    def branch(pc,link=False):
        op,=read(pc)
        require(op>>26==(37 if link else 5),f'bad file-type branch at {pc:#x}')
        return pc+4*(((op&0x3ffffff)^0x2000000)-0x2000000)
    def work(pc):
        op,=read(pc)
        require(op&0xff00001f==0x58000008,'missing recorder state literal')
        ptr=pc+4*((((op>>5)&0x7ffff)^0x40000)-0x40000)
        require(read(ptr,'Q')==(0xa03308bf0,) and read(pc+4)==(0xb9400108,),'recorder state pointer')
    for pc,op in FACTORY_WORDS.items():
        require(read(pc)==(op,),f'file-type hook or widened bound at {pc:#x}')
    for pc in BANK_GETTERS:
        require(branch(pc,True)==0x403f6118,f'indirect file type at {pc:#x}')
    require(branch(0x405772b4,True)==0x403f611c and branch(0x40576d30,True)==0x40514c00,
            'native direct OK or badge callback')
    require(read(0x410b02fc)==(0x540003c1,), 'non-six tone side effect')
    # Both OK routes retain the same native ten-entry map and event vectors.
    parent=address(0x40577250,4,21)
    require(parent==address(0x40577abc,8,20)==0x42a1e054,'file type parent maps disagree')
    require(read(0x4057726c)==read(0x40577ad0)==(0x52800141,),'file type map count')
    require(read(parent,'20I')==(0x2fff,6,0x3000,5,0x3034,4,0x3035,3,0x3036,2,0x3037,1,
                              0x2f72,4,0x2f73,3,0x2f74,2,0x2f75,1),'file type parent ordinals')
    require(read(0xa028f9458+0x10c*96+80,'Q')==(0xa028c3770,) and
            read(0xa028c3780,'QQH')==(0x439e2968,0x439e2b20,10),'PT10C origin or extent')
    require(read(0x439e2b20,'10Q')==tuple(0x43a15168+i*512 for i in range(10)),'file type events')
    tids=(0x7502,0x7501,0x404,0x7500,0x6c5,0x6c5,0x643,0x643,0x644,0x644)
    for i,iid in enumerate((0x2fff,0x3000,0x2f72,0x3034,0x2f73,0x3035,0x2f74,0x3036,0x2f75,0x3037)):
        flags=0x404 if i in (2,6,8) else 0x919
        style,icon=(0x2010100d,0) if i<6 else (0x101000,0xffff)
        require(read(0x439e2968+44*i,'11I')==(tids[i],flags,0x4b3,0,style,icon,iid,0x40004,
                                           0xffffffff,0xffffffff,2),f'file type widget {i}')
    require(read(0x42a1f9ac,'8I')==(0,0x3037,0x3036,0x3035,0x3034,0x3000,0x2fff,0) and
            read(0x42a1fa4c,'8I')==(0,0x128c,0x128d,0x128e,0x128f,0x1644,0x1645,0),
            'file type cursor or summary map')
    require(read(0x42a1d6d0,'12I')==(4,0x7500,3,0x6c5,2,0x643,1,0x644,6,0x7502,5,0x7501),
            'frame subtitle format or label')
    require(all(read(pc)==(0x52800002,) for pc in (0x40576a58,0x40576a74,0x40576aa0)),
            'native formats 4..6 must remain visible')
    lookup=branch(0x40577a1c,True)
    require(read(lookup,'8I')==(0x528b7428,0x4b080048,0x7100051f,0x540000a8,
            0x11000508,0xb90003e8,0x52800100,0xd65f03c0) and read(0x42a1e0e4,'II')==(0x2f7a,2),'Log tone ordinal')
    tone=branch(0x40577b00,True)
    work(tone)
    require(read(tone+8,'8I')==(0x35000388,0xb9400428,0x7100091f,0x54000301,
            0xb9400028,0x51000d08,0x71000d1f,0x54000288),'tone commit guard')
    require(branch(tone+0x78)==0x40577b40 and branch(tone+0x74)==0x403f6148 and
            branch(tone+0x68,True)==0x403f611c,'paired OK entry, selector setter or busy exit')
    require(branch(0x403f6148)==0x410a23a0 and branch(0x410a2404,True)==0x410a2110
            and branch(0x410a2174,True)==0x410b45a4 and branch(0x410b45d0,True)==0x410b43bc
            and branch(0x410b4d0c,True)==0x410b0298,'file-type batch routing')
    require(read(0x410b43d0,'II')==(0xb9000520,0xb9094521),'original type/value append')
    require(read(0xa0294fcf0,'4IQI')==(0x06000e07,0,7,0,0xa0294d9d4,7) and
            read(0xa0294fd28,'Q')==(0xa0294d9f0,),'E07 storage and neighbor')
    batch=branch(0x410a21fc,True)
    require(read(batch,'II')==(0x7108005f,0x54000048) and branch(batch+8)==0x410aa50c
            and branch(0x410aac44,True)==0x410aa50c and branch(0x410aa50c)==0x40fd9fc4
            and branch(batch+0x34,True)==0x40fd9fc4 and read(batch+0x38,'II')==(0x7100001f,0x540000a1)
            and branch(0x40fd9fe0,True)==0x40fd975c and branch(0x40fd97a4,True)==0x40fdc4b8,'scalar dispatch')
    # Resolve group E and the actual type-9 word store separately from the
    # option descriptor's seven-entry active count and capacity.
    first,count=read(0x43ddd7c0+14*48+24,'HH')
    require(first==0x284 and count>0x51,'group E registry')
    for item,ram in ((7,0xa03e4dfe4),(0x51,0xa03e4e214)):
        require(read(0x43dc37c8+(first+item)*24,'IIQ')==(9,4,ram),'video scalar descriptor')
    store,=read(0xa02bae710+9*8,'Q')
    require(store==0x40fdc560 and read(store,'6I')==(0xb9400109,0x320003e0,0x6b01013f,
            0x54fffb20,0xb9000101,0x14000024),'video scalar write')
    # Six cases, then Nikon's unrelated next table. Unknown values, including
    # 7, must take the original inherited-field path, never the N-RAW arm.
    require(read(0x40edf21c,'6I')==(0x5100050a,0xb9003fe8,0x7100155f,0x29013bef,
            0xb90007f7,0x54000208),'effective format identity or switch bounds')
    require(read(0xa02b404d0,'7Q')==(0x40edf24c,0x40edf284,0x40edf2a8,0x40edf2c8,
            0x40edf2ec,0x40edf30c,0x40edf94c),'native format jump tables')
    require(read(0x40edf270,'4I')==(0x2a0e03fa,0x2a0f03fb,0x2a1603f8,0x2a1503f9)
            and branch(0x40edf280)==0x40edf330,'unknown-type fallback')
    require(read(0x40edf30c,'9I')==(0x2a1f03fb,0xb9002fff,0x321e03f9,0x321f07f8,
            0x320007f7,0x320003fa,0xb9003bf9,0x290663f7,0xb9002bfa),'native N-RAW fields')
    require(read(0x40edf350)==(0x9100f3e2,) and branch(0x40edf358,True)==0x40e99fe8,
            'effective identity publication')
    require(read(0x43ea7de0,'8I')==(1,1,1,1,2,3,3,0) and read(0x43ea7d1c,'3I')==(0,0,1),
            'single-stream and RAW proxy dispatch')
    require(read(0x429b2a8e,'4s')==(b'NRAW',) and read(0x43f615a4,'12s')==(b'MOV\0NEV\0MP4\0',),
            'native sample name or extensions')
    table=address(0x40576038,4,26)
    require(table==address(0x4057a39c,4,21)==address(0x4057ce48,8,8),'picker, commit and summary differ')
    rows,events,n=read(0xa028c3820,'QQH')
    require(n==82,'wrong frame choice count')
    seen=set()
    selected=set()
    counts=Counter()
    for i in range(n):
        iid,ft,rate,size,kind,icon=read(table+i*24,'6I')
        require(0x2829<iid<=0x4908 and iid not in seen,'invalid or duplicate menu item')
        seen.add(iid)
        counts[ft]+=1
        row=rows+i*44
        require(read(row+20,'II')==(icon,iid),'widget does not match matrix')
        handler,=read(events+8*i,'Q')
        require(0x40160000<=handler<0x448d7000 and read(handler)[0]!=0,'empty event list')
        if ft>=5 or (ft in (2,3,4) and kind):
            key=(ft,size,kind,rate)
            require(key not in selected,'duplicate format mapping')
            selected.add(key)
    require(counts=={1:8,2:15,3:15,4:12,5:12,6:20},'format totals')
    wanted={(ft,2,8,r) for ft in (2,3,4) for r in (6,7,8)}
    wanted.update((ft,size,k,r) for ft in (5,6) for size,k in ((4,0),(5,0),(3,3),(5,9)) for r in (6,7,8))
    wanted.update((6,6,k,r) for k in (0,6) for r in (6,7,8))
    wanted.update((6,5,0,r) for r in (4,5))
    require(selected==wanted,f'unsupported or missing selections {selected^wanted}')
    for base,values in ((0x429b4450,(1898,1588,1518)),(0x429b4678,(968,808,778))):
        for index,(num,den,bps) in enumerate(zip((30000,25000,24000),(1001,1000,1001),values),2):
            require(read(base+24*index,'HHIIIQ')==(6060,3410,num,den,1,bps*1000000),'6K 16:9 encoder row')
    require(read(0x42ce995c,'B')==(101,), 'wrong Log NR veto')
    return {'menu_rows':n,'raw_and_open_gate_rows':len(wanted),'six_k_rate_profiles':6,
            'file_types':len(counts),'native_getter_calls':len(BANK_GETTERS)}


def test_commit_mutations(image):
    damaged=bytearray(image)
    sites=(0x4057726c,0x40577ad0,0x405772b4,0x40577a78,0x40577a1c,0x40577b00,
           0x42a1e0e8,0x410b02f8,0x410b43d4,0x40fd97a4,0x43dc74d8,0x43dc7bc8,
           0xa02bae758,0x40fdc570,0x407294d8,0x40edf220,0x40edf270,0x40edf30c,
           0xa02b40500,0x40edf350)
    from library.validation.causal_mutations import mutate
    for va in sites:
        pos=filepos(va,1)
        with mutate(damaged, va, bytes([damaged[pos] ^ 1])):
            try:
                check(damaged)
            except ValueError:
                pass
            else:
                raise ValueError(f'file-type mutation escaped at {va:#x}')
    return len(sites)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',type=Path)
    args=p.parse_args()
    print(check((args.stage/'development.eg.bin').read_bytes()))
