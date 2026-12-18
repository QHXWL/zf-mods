"""Scan the candidate itself for new PNGs and restricted UI resources."""
from pathlib import Path
import argparse
import json
import struct
import zlib
if __package__:
    from .verify_stock_trace import require, filepos
else:
    from verify_stock_trace import require, filepos

PNG=b'\x89PNG\r\n\x1a\n'


def check_png(image, start):
    p=start+8
    stream=bytearray()
    chunks=[]
    while p+12 <= len(image):
        n,kind=struct.unpack_from('>I4s',image,p)
        require(p+12+n<=len(image),'truncated PNG')
        crc=struct.unpack_from('>I',image,p+8+n)[0]
        require(zlib.crc32(image[p+4:p+8+n])==crc, f'PNG chunk CRC at {p:#x}')
        chunks.append(kind)
        if kind==b'IHDR':
            require(n==13 and len(chunks)==1,'PNG header')
            w,h,depth,color,compression,filt,interlace=struct.unpack_from('>IIBBBBB',image,p+8)
            require(0<w<=4096 and 0<h<=4096 and compression==filt==interlace==0,'PNG dimensions or encoding')
        if kind==b'IDAT':
            stream.extend(image[p+8:p+8+n])
        p+=12+n
        if kind==b'IEND':
            require(n==0,'PNG IEND length')
            break
    require(chunks and chunks[0]==b'IHDR' and chunks[-1]==b'IEND' and len(stream)>=2,'incomplete PNG')
    bits=8+(stream[0]>>4)
    require(bits<=11,f'PNG window {bits} at offset {start:#x}')
    channels={0:1,2:3,3:1,4:2,6:4}[color]
    stride=1+(w*channels*depth+7)//8
    decoder=zlib.decompressobj(11)
    pixels=decoder.decompress(stream,h*stride+1)
    require(len(pixels)==h*stride and decoder.eof and not decoder.unused_data,'PNG stream length')
    require(all(x<5 for x in pixels[::stride]),'PNG filter')
    return p,bits


def option_lists(stock,image):
    # The Nikon reader validates the caller's size against capacity but copies
    # the live count. A larger count can cross both source and destination.
    def raw(va,n):
        p=filepos(va,n)
        return image[p:p+n]
    count,=struct.unpack('<I',raw(0xa02bae61c,4))
    require(count==291,'option registry size')
    spans=[]
    ids=set()
    for i in range(count):
        va=0xa0294db08+i*40
        row=raw(va,40)
        key,_,n,_,base,capacity=struct.unpack_from('<4IQI',row)
        require(key not in ids and n<=capacity,f'option list {key:#x} count {n} exceeds capacity {capacity} or duplicate key')
        ids.add(key)
        pos=filepos(va,40)
        require(row==stock[pos:pos+40],f'changed Nikon option descriptor {key:#x}')
        spans.append((base,base+4*capacity,key))
    spans.sort()
    for (_,end,key),(start,_,_) in zip(spans,spans[1:]):
        require(end<=start,f'overlapping option storage {key:#x}')
    for start,n in ((0x403f6384,4),(0x40fdaf74,0xf8),(0x40fdb27c,0x1ec),(0xa0294da68,12)):
        p=filepos(start,n)
        require(raw(start,n)==stock[p:p+n],f'option path changed at {start:#x}')
    return count


def shutter(stock,image):
    """Follow PT 1B5 and guard the two Nikon property writes per choice."""
    def same(va,size):
        p=filepos(va,size)
        require(stock[p:p+size]==image[p:p+size],f'shutter control changed at {va:#x}')
        return image[p:p+size]
    page=same(0xa028f9458+0x1b5*96,96)
    descriptor,=struct.unpack_from('<Q',page,80)
    rows,events,count=struct.unpack_from('<QQH',same(descriptor,40),16)
    require((rows,events,count)==(0x438821d8,0x43882288,4),'shutter descriptor')
    vectors=struct.unpack('<4Q',same(events,32))
    for i,(tid,handler) in enumerate(((0x623,0x4052caec),(0x624,0x4052cb14),
                                      (0x422,0x4052cb3c),(0x7b1,0x4052cb64))):
        row=same(rows+44*i,44)
        require(struct.unpack_from('<I20xI',row)==(tid,0x355f+i),'shutter text and event ID')
        vector=same(vectors[i],512)
        for offset in (0xa8,0x148):
            require(struct.unpack_from('<Q',vector,offset)==(handler,),'shutter commit callback')
    same(0x4052c8f8,0x4052cc24-0x4052c8f8)
    same(0x42a0edb0,12)
    # Snapshot A +0x12c (04002B2B) controls whether the producer omits zero.
    # Snapshot B also has an unrelated +0x12c, selected by a different base.
    same(0x40e99d24,0x34)
    same(0x40efd69c,0x10)
    same(0x40f01ed0,0x2c)
    descriptor=same(0xa02b42cb8,48)
    key,_,_,_,options,policy,publisher=struct.unpack('<II5Q',descriptor)
    require((key,policy,publisher)==(0x6001501,0x40ed3824,0x40ed3c6c),'shutter arbitration')
    n,values=struct.unpack('<I4xQ',same(options,16))
    require(n==3 and struct.unpack('<3I',same(values,12))==(0,1,2),'shutter options')
    same(publisher,0xc8)
    same(0x40fdb258,0x20)
    # 04002B2B producer, selector 20 and its bank 11 bit-0 reader.
    for va,end in ((0x4103b0e4,0x4103b2b4),(0x41067d10,0x41067d44),
                   (0x410687e0,0x41068874),(0x41066f84,0x41066f9c),
                   (0x41066bf0,0x41066ce4),(0x41068b2c,0x41068bbc)):
        same(va,end-va)
    selector=same(0xa02b2e248+20*40,40)
    require(struct.unpack_from('<5I4xQI',selector)==(1,15,15,11,23,0x41068b2c,0),'shutter selector')
    require(struct.unpack('<Q',same(0xa02b2ba70,8))==(0x41066cb0,),'shutter bank')
    require(struct.unpack('<Q',same(0xa02b2bca8,8))==(0x41068b54,),'shutter bit')
    # The two policies return different words of the same arbitration result.
    primary=same(0xa02b431c8,48)
    require(struct.unpack_from('<I28xQ',primary)==(0x600049a,0x40edba30),'primary shutter policy')
    same(policy,publisher-policy)
    same(0x40edba30,0x40edbe4c-0x40edba30)
    same(0x40e9bc34,0x40e9bddc-0x40e9bc34)
    require(struct.unpack('<II',same(0xa02b03c60,8))==(2,0),'electronic override')
    require(struct.unpack('<II',same(0xa02b01728,8))==(1,2),'automatic fallback')
    for store in (0x40efe304,0x40f05d20,0x40f04e10,0x40f055bc):
        same(store-36,40)
    # The page and Mechanical row have different availability predicates.
    for cap,indices in ((0x199,(0x3d,0x13b,0x33,0x43)),(0x19b,(0x13c,))):
        ptr,n=struct.unpack_from('<QH',same(0x42cea6f0+cap*16,16))
        require(n==len(indices) and struct.unpack('<'+'I'*n,same(ptr,n*4))==indices,'shutter predicates')
        for index in indices:
            same(0x42ce86c0+index*8,8)
    for va,size in ((0x403aa0ec,28),(0x403aa014,32),(0x403ac464,104),
                    (0x403ad4b8,32),(0x403ad0fc,112)):
        same(va,size)
    return count


def check_capture_window(stock,image,va,n):
    """No exceptions for custom audio, including the native time-lapse reset."""
    pos=filepos(va,n)
    require(image[pos:pos+n]==stock[pos:pos+n],f'stock release or timing path changed {va:#x}')


def check_fcbd(stock, image):
    """Resolve the single CapSnd exception and pin both signal continuations."""
    def data(va,n):
        pos=filepos(va,n)
        return image[pos:pos+n]
    for a,b in ((0x40f6424c,0x40f64620),(0x40f64624,0x40f6466c)):
        pos=filepos(a,b-a)
        require(data(a,b-a)==stock[pos:pos+b-a],f'CapSnd path changed at {a:#x}')
    pc=0x40f64620
    op,=struct.unpack('<I',data(pc,4))
    guard=pc+4*(((op&0x3ffffff)^0x2000000)-0x2000000)
    require(op>>26==5 and 0x4092a900<=guard<0x4092c000,'CapSnd drain branch')
    # The shared drain first reads and clears the request owner latch at
    # cache+16, replays Nikon's displaced load for every Pixel Shift stage,
    # and routes Default-source / native-owned requests to stock_drain while
    # keeping the FCBD-armed guard only for custom-owned requests.
    entry=guard
    owner_ldr,owner_rd,owner_clr=struct.unpack('<3I',data(entry,12))
    owner_ptr=entry+4*((((owner_ldr>>5)&0x7ffff)^0x40000)-0x40000)
    require(owner_ldr&0xff00001f==0x58000008 and data(owner_ptr,8)==struct.pack('<Q',0xa02815e00)
            and (owner_rd,owner_clr)==(0xb940110a,0xb900111f),
            'CapSnd drain owner latch read+clear')
    guard=entry+96
    stock_drain=guard+60
    for i,addr in enumerate((0xa03cd0c50,0xa03cd0a84,0xa03ca5b0c)):
        at=entry+12+12*i
        load,acquire,jump=struct.unpack('<3I',data(at,12))
        ptr=at+4*((((load>>5)&0x7ffff)^0x40000)-0x40000)
        require(load&0xff00001f==0x58000008 and data(ptr,8)==struct.pack('<Q',addr)
                and acquire==0x88dffd08 and jump==0x35000008|(((stock_drain-at-8)//4)<<5),
                f'Pixel Shift native drain guard {addr:#x}')
    src_at=entry+48
    src_words=struct.unpack('<12I',data(src_at,48))
    src_ptr=src_at+4*((((src_words[0]>>5)&0x7ffff)^0x40000)-0x40000)
    require(src_words[0]&0xff00001f==0x58000008 and data(src_ptr,8)==struct.pack('<Q',0xa03e5438c)
            and src_words[1:]==(0x88dffd09,0x12001d29,0x7100053f,0x54000080,
                                0x7100055f,0x540002a1,0x14000005,
                                0x7100095f,0x54000240,0x7100055f,0x54000201),
            'CapSnd drain source/owner gate')
    words=struct.unpack('<17I',data(guard,68))
    literal=guard+4*((((words[0]>>5)&0x7ffff)^0x40000)-0x40000)
    require(words[0]&0xff00001f==0x58000008 and data(literal,8)==struct.pack('<Q',0xa02815e00),
            'CapSnd worker snapshot base')
    # Non-card requests replay MOV X8,#FCB4. Custom requests preserve an
    # armed timer, or exclusively clear the low word and restore FCB4.
    require(words[1:14]==(0xf9400508,0xb40001a8,0xc85ffe68,0xd368bd09,0xb50000e9,
                          0x92607d08,0xc809fe68,0x35ffff69,0x52800389,0xb81fc269,
                          0x14000002,0xd5033f5f,0xd100c260) and words[15]==0xd29f9688,
            'CapSnd request, armed timer or exclusive clear')
    for i,target in ((14,0x40f64660),(16,0x40f64624)):
        require(words[i]==0x14000000|(((target-guard-4*i)//4)&0x3ffffff), 'CapSnd continuation')
    return entry


def release_page(stock,image,trace):
    def read(va,n,unchanged=True):
        pos=filepos(va,n)
        data=image[pos:pos+n]
        if unchanged:
            check_capture_window(stock,image,va,n)
        return data
    if '26-shutter-sound' in trace['features']:
        check_fcbd(stock,image)
    else:
        read(0x40f6424c,0x420)
    page=read(0xa028f9458+0x85*96,96)
    entry,descriptor=struct.unpack_from('<Q32xQ',page,40)
    rows,groups,count=struct.unpack_from('<QQH',read(descriptor,40),16)
    require((entry,rows,groups,count)==(0xa028ec4b0,0x43bcca00,0x43bccb38,7),'release descriptor')
    original=read(rows,44*7)
    read(0x42a28a70,28)
    read(0x405fd668,0x405fda00-0x405fd668)
    # Single writes only the first two properties. A retained submode is
    # harmless to the HSFC decision only while the drive flag gates it.
    keys=struct.unpack('<3I',read(0x42a2778c,12))
    require(keys==(0x06000204,0x06000203,0x06000205),'release commit keys')
    modes=[]
    for address in (0x42a2775c,0x42a27768,0x42a27774,0x42a27780,0x42a27798):
        timer,drive,sub=struct.unpack('<3I',read(address,12))
        require((timer,drive)==(0,1),'continuous release commit')
        modes.append(sub)
    require(modes==[0,1,2,6,3],'continuous release order')
    for begin,end in ((0x40f003b8,0x40f003e4),(0x40f07a68,0x40f07a94),
                      (0x40efffac,0x40efffe8),(0x40eff2e4,0x40eff30c),
                      (0x40e9bc34,0x40e9bc98),(0x40f75c48,0x40f75c7c),
                      (0x40fa2d8c,0x40fa2f74),(0x40fa38b0,0x40fa3944),
                      (0x40fa2a88,0x40fa2c40),(0x40e2a3f0,0x40e2a488),
                      (0x40e2a4e4,0x40e2a548),(0x40fa5258,0x40fa5480),
                      (0xa02ae5428,0xa02ae5490),(0x40fa6100,0x40fa6124),
                      (0x40fa61e4,0x40fa6208)):
        read(begin,end-begin)
    # Keep the audio queue distinct from the full-press and sensor paths.
    for begin,end in ((0x40e29650,0x40e296bc),(0x40e297f4,0x40e29844),
                      (0x40e2adb8,0x40e2b5e4),(0x40e2b784,0x40e2b838),
                      (0x40f77398,0x40f77414),(0x40f77c7c,0x40f77cbc),
                      (0x40f9eaf8,0x40f9eb28),(0x40fa3944,0x40fa3948),
                      (0x410038ac,0x41003928),(0x40f12ef0,0x40f12ef4),
                      (0x40f23e24,0x40f23f30),(0x4112ac74,0x4112ac78),
                      (0x41136a84,0x41136b60)):
        read(begin,end-begin)
    audio=struct.unpack('<9Q',read(0x43d915f0,72))
    require((audio[1],audio[3])==(0x40e2aeb0,0x40e2af30),'audio request and stop')
    require(read(0x43d917e1,30)==b'AudioApplicationServiceBeep.c\x00','audio service identity')
    classes=struct.unpack('<20Q',read(0xa02bbe5d0,160))
    require([i for i,n in enumerate(classes) if (0x7b0>>(n&63))&1]==[11,12,14,15,16,18,19],
            'sensor class predicate')
    from capstone import Cs, CS_ARCH_ARM64, CS_OP_IMM
    decoder=Cs(CS_ARCH_ARM64,0)
    decoder.detail=True
    def destination(pc,link=False):
        op=next(decoder.disasm(read(pc,4,False),pc),None)
        require(op and op.mnemonic==('bl' if link else 'b') and op.operands[0].type==CS_OP_IMM,
                f'drive branch opcode at {pc:#x}')
        return op.operands[0].imm
    # RawAdBits and the release timing cache are distinct from the HSFC
    # sensor template. Follow both paths in the actual image.
    require(struct.unpack('<IIQQ',read(0x43dc4668,24))==
            (9,4,0xa03e4ab2c,0x43de718c) and read(0x43de718c,4)==b'\x01\0\0\0',
            'RAW depth scalar or default')
    require(struct.unpack('<II5Q',read(0xa02b411e8,48))==
            (0x0600040a,0,0,0xa02b494d8,0xa02b494e8,0x40e9a244,0x40e9ada0),
            'RAW depth policy')
    require(struct.unpack('<I4xQ',read(0xa02b494d8,16))==(61,0xa02b4d018),
            'RAW depth dependency vector')
    keys=struct.unpack('<61I',read(0xa02b4d018,244))
    require(keys[1:3]==(0x0600040a,0x1f16) and keys[50:52]==(0x2000,0x1f26),
            'RAW depth drive dependencies')
    unchanged_windows = [(0x40f04468,0x40f0448c),
                      (0x40e9a244,0x40e9a680),(0x40e9a684,0x40e9a744),
                       (0x40e9a748,0x40e9a894),(0x40eef7d4,0x40eef868),
                       (0x40f04b54,0x40f04b78),(0x40f05870,0x40f05894),
                       (0x40f045f4,0x40f04618),(0xa02954204,0xa02954218),
                       (0xa0295421c,0xa02954228),(0x40fdddbc,0x40fdde54),
                       (0xa029534f0,0xa029534f0+103*24),(0x40fd8970,0x40fd8974),(0x40fd8b34,0x40fd8b38),
                       (0x40f45e1c,0x40f45e34),
                       (0x40f888d8,0x40f88958),(0xa0291e3b8,0xa0291e478),
                       (0x40f760e8,0x40f760f0),(0x40eed15c,0x40eed160),
                       (0x40fa071c,0x40fa0720),
                      (0x40f4b130,0x40f4b140),(0x40f545e4,0x40f54650),
                      (0x40f3af8c,0x40f3afac),(0x40f7639c,0x40f763b0),
                      (0x40f78b58,0x40f78b64),
                      (0x410261ec,0x410262a0),(0x410262c4,0x410262e0),
                      (0x4103002c,0x4103003c),(0x4102ea30,0x4102ea70),
                      (0x4102eb40,0x4102eb94),(0x4102ebc0,0x4102ebc8),
                      (0x4102ebf8,0x4102ec00),(0x40e4dbd8,0x40e4dc84),
                      (0x40e4dd54,0x40e4dd8c)]
    if '18-hplus-fps' not in trace['features']:
        # The H+ verify path owns this normalized 040A callback when linked.
        unchanged_windows.append((0x40f07934,0x40f0795c))
    for begin,end in unchanged_windows:
        read(begin,end-begin)
    require(struct.unpack('<Q',read(0xa02b795f8,8))==(0x410262c4,),'HSFC lane dispatch')
    require(struct.unpack('<8H',read(0xa02bae588,16))==(781,512,1792,12,12,12,153,0),
            'HSFC 12-bit frontend template')
    if '11-nraw' in trace['features']:
        aux=destination(0x4102ea2c)
        require(struct.unpack('<4I',read(aux,16,False))==(0xb9400048,0x71002d1f,0x7a4d1904,0x54000161)
                and read(aux+56,4,False)==struct.pack('<I',0xa9bf7bf3)
                and destination(aux+60)==0x4102ea30,'HSFC must bypass RAW video frontend')
        budget=destination(0x40e4dd50)
        require(struct.unpack('<12I',read(budget,48,False))==(
                0xb980ba89,0x7100093f,0x54000141,0xb9400288,0x7100211f,0x540000e1,
                0x5282f588,0x6b0802ff,0x54000081,0x713f231f,0x52800108,0x1a890109),
                '6K budget must exclude HSFC strip width')
        end=budget+48
        if '14-video-quality' in trace['features']:
            guards=struct.unpack('<26I',read(end,104,False))
            require(guards[:3]==(0xb9400288,0x7100211f,0x54000301) and
                    guards[3]&0x9f00001f==0x1000000a and guards[4:13]==(
                        0x9102a14b,0x2a1842e8,0xb940054c,0x6b0c011f,0x540000a0,
                        0x9100714a,0xeb0b015f,0x54ffff63,0x1400000e), 'N-RAW movie geometry guard')
            geom=end+12+((guards[3]>>5&0x7ffff)<<2)+(guards[3]>>29&3)
            require(tuple(struct.unpack('<HH',read(geom+28*i+4,4,False)) for i in range(6))==(
                (4040,2276),(3996,2248),(6060,3410),(4040,2692),(6060,4040),(3996,2664)),
                'N-RAW coded rectangles')
            end+=104
        require(destination(end)==0x40e4dd54,'N-RAW factor lookup continuation')
    else:
        read(0x4102ea2c,4)
        read(0x40e4dd50,4)
    if any(name in trace['features'] for name in ('17b','17-burst')):
        require(struct.unpack('<3I',read(0x40e9a910,12,False))==
                (0x7100195f,0x54000122,0x14000003),'recall drive bounds')
        require(struct.unpack('<6I',read(0xa02b40cd0,24,False))==(0,1,1,1,1,1),'recalled drive flags')
        hook=destination(0x40e9ab00)
        # sub w13,w5,#1; uxtb w13,w13: values 0x101 to 0x105 of older versions mean rows 1 to 5.
        require(struct.unpack('<6I',read(hook,24,False))==
                (0x510004ad,0x53001dad,0x710015bf,0x54000082,0x100000a1,0x386d4821),'recall submode bounds')
        hook+=4
        require(destination(hook+20)==destination(hook+28)==0x40e9ab28,'recall continuation')
        require(read(hook+24,4,False)==struct.pack('<I',0x2a0003e1),'Single retains live submode')
        require(list(read(hook+32,5,False))==modes,'recall and native drive disagree')
        inverse=struct.unpack('<7I',read(0x43ed21e0,28,False))
        require([inverse[m] for m in modes]==[1,2,3,4,5],'recall save mapping')
    # Physical S2 enters synchronously. The initial deferral and the later
    # state-1/state-3 choice are separate tests of release readiness.
    require(struct.unpack('<3I',read(0xa02ae49cc,12))==(0x40,0,1),'physical S2 payload')
    require(struct.unpack('<3I',read(0xa02ae2f6c,12))==(0x10,1,0),'deferred S2 payload')
    for begin,end in ((0x40d5eb40,0x40d5ebe8),(0x40d54bdc,0x40d54c08),
                      (0x40f7f0f0,0x40f7f14c),(0x40f9e998,0x40f9ec24),
                      (0x40f99004,0x40f99010),(0x40fa0d04,0x40fa0d74),
                      (0x40f9c418,0x40f9c7f0),(0x40f9f754,0x40f9f878),
                      (0x40fa62c8,0x40fa634c),(0x40f9fbdc,0x40fa071c),
                      (0x40fa0720,0x40fa0b90),(0xa02ae51e0,0xa02ae52c8),
                      (0x40f758e8,0x40f758fc),(0x40f75a50,0x40f75ab8),
                      (0x40f75bb4,0x40f75c04),(0x40f75f24,0x40f75f34),
                      (0xa02ae37a0,0xa02ae3850),(0x40fa2c58,0x40fa2c94),
                      (0x40fa2f78,0x40fa2f90),(0x40fa307c,0x40fa3114),
                      (0x40e8da20,0x40e8dafc),(0xa02b71fd0,0xa02b7201c)):
        read(begin,end-begin)
    if '18-hplus-fps' in trace['features']:
        require(read(0xa02954218,4,False)==struct.pack('<I',2),'H+ RawAdBits snapshot kind')
        depth=destination(0x40e9a680)
        policy=[(a,b) for a,b,owner,label in trace['caves']
                if owner=='18-hplus-fps' and label=='H+ drive policy']
        require(len(policy)==1 and policy[0][0]<=depth<=policy[0][1]-180,'H+ depth target')
        try:
            from stock_features.f18_verify import (check_interlocks, check_pacing,
                                                    check_menu, check_labels)
        except ImportError:
            # The downloadable library ships without generator internals; its
            # core H+ snapshot/continuation invariants below remain enforced.
            pass
        else:
            def hplus_get(va,n):
                pos=filepos(va,n)
                return image[pos:pos+n]
            try:
                check_interlocks(hplus_get, check_pacing(hplus_get))
                check_menu(hplus_get, trace)
                check_labels(trace, hplus_get)
            except AssertionError as exc:
                raise ValueError(f'H+ verify: {exc}') from exc
        require(read(0x40e9a744,4,False)==struct.pack('<I',0xb9406bf5),
                'H+ second depth lookup')
    else:
        read(0xa02954218,4)
        read(0x40e9a680,4)
        read(0x40e9a744,4)
    for ptr in struct.unpack('<7Q',read(groups,56)):
        group=read(ptr,15*32)
        require(struct.unpack_from('<Q',group,14*32)==(0x3dc,),'release event sentinel')
    enabled=any(name in trace['features'] for name in ('17a','17-burst'))
    target,=struct.unpack('<Q',read(entry,8,not enabled))
    if enabled:
        require(0x408d8000<=target<0x408df000,'release entry outside burst code')
        branch,=struct.unpack('<I',read(target+0x74,4,False))
        require(branch==(0x14000000|(((0x405fd668-target-0x74)//4)&0x3ffffff)),'release entry return')
        for preset in range(5):
            variant=read(0x40994000+0x140*preset,len(original),False)
            for i in range(7):
                row=variant[i*44:i*44+44]
                expected=bytearray(original[i*44:i*44+44])
                if i in (4,5):
                    expected[:4]=row[:4]
                    expected[20:24]=row[20:24]
                require(row==expected,f'release preset {preset+1} changes row {i}')
    return count


def check_af_masks(stock, image, active):
    """Lock effective AF membership independently of the emitted trace."""
    sites = ((0x40eefda4,1), (0x40ef7c7c,1), (0x40ef30dc,0),
             (0x40ef77b0,0), (0x40ef78dc,0), (0x40ef861c,0))
    targets=set()
    for pc,bias in sites:
        pos=filepos(pc,4)
        current=int.from_bytes(image[pos:pos+4],'little')
        if active and bias:
            # bl window_mask (stock_features/f16_focus.S): the stock mask in movie, 0x45 in photo
            require(current>>26==0x25, f'AF slot dispatch at {pc:#x} is not the window mask call')
            targets.add(pc+4*(((current&0x3ffffff)^0x2000000)-0x2000000))
        else:
            require(stock[pos:pos+4]==image[pos:pos+4], f'AF slot dispatch at {pc:#x} is not stock')
        require(stock[pos+4:pos+16]==image[pos+4:pos+16], f'AF mask consumer at {pc:#x}')
    for va in targets:
        pos=filepos(va,28)
        words=struct.unpack_from('<7I',image,pos)
        require(len(targets)==1 and words[3:]==(0x528008aa,0xd65f03c0,0x52800eaa,0xd65f03c0),
                f'AF window mask routine at {va:#x}')
    for va,size in ((0xa02b63d70,8),(0x40ef30f8,12),(0x40efcc28,48),
                    (0x40c7c824,4),(0x40c7c87c,4)):
        pos=filepos(va,size)
        require(stock[pos:pos+size]==image[pos:pos+size],f'AF dimensions or scaling at {va:#x}')
    return sites


def check(stock,image,trace):
    check_af_masks(stock,image,'16-image-area' in trace['features'])
    # A PNG may span multiple declarations. Only consider new/modified objects.
    p=count=0
    while (p:=image.find(PNG,p))>=0:
        if image[p+8:p+16] != b'\x00\x00\x00\rIHDR' and image[p:p+16] == stock[p:p+16]:
            # Nikon's own signature constant has no IHDR or PNG stream.
            p+=8
            continue
        if stock[p:p+8]==PNG:
            end=image.find(b'IEND\xaeB`\x82',p+8)
            if end>=0 and image[p:end+8]==stock[p:end+8]:
                p=end+8
                continue
        p,_=check_png(image,p)
        count+=1
    for text in ('Secondary slot video','Proxy to secondary','Black level flicker',
                 'Save video orientation','M43 (17×13)','CX (13×9)','AF subject models'):
        for variant in {text,text.replace('×','x')}:
            for enc in ('utf-8','utf-16le'):
                token=variant.encode(enc)
                at=0
                while (at:=image.find(token,at))>=0:
                    require(stock[at:at+len(token)]==token, f'unrequested text at {at:#x}')
                    at+=len(token)
    for ns,num,*_ in trace['claims']:
        if ns=='string':
            require(num not in range(0x6155,0x615a),'unexpected resolution ID')
        if ns=='PT':
            require(num not in (0x85,0x183,0x1b5,0x629,0x62a),'protected page claimed')
    protected=(0x85,0x183,0x1b5,0x629,0x62a)
    for page in protected:
        pos=filepos(0xa028f9458+page*0x60,0x60)
        require(stock[pos:pos+0x60]==image[pos:pos+0x60],f'protected PT[{page:#x}] changed')
    # Mechanical H+ retains Nikon's frame floor, flicker synchronization,
    # LV waits and release setter. Protect the HSFC sound/stop sequence too.
    windows=((0x40f45e2c,0x24),(0x40f888d8,0x80),(0x40f5e5b8,4),
             (0x40f46878,0xc4),(0x40f6424c,0x3d4),(0x40f64624,0x48),(0x40f0b264,0x3bc),
             (0x40fa2b7c,0xbc),(0x41134abc,0x560),(0x40f1c3f4,0x2c),(0x41125850,0x90))
    for va,length in windows:
        check_capture_window(stock,image,va,length)
    return dict(pngs=count, protected_pages=len(protected), protected_capture_windows=len(windows),
                shutter_rows=shutter(stock,image),option_lists=option_lists(stock,image),
                release_rows=release_page(stock,image,trace))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('build',type=Path)
    p.add_argument('--stock',type=Path,default=Path(__file__).resolve().parents[5]/'zf-fw/firmware/qemu-inputs/eg2110_030100.bi')
    args=p.parse_args()
    print(check(args.stock.read_bytes(),(args.build/'development.eg.bin').read_bytes(),json.loads((args.build/'trace.json').read_bytes())))
