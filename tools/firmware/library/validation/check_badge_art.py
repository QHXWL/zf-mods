"""Independent checks of the composed icon table, Nikon artwork and menu bindings."""
from hashlib import sha256
from struct import unpack_from

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN, CS_OP_IMM

if __package__:
    from .check_resources import check_png
    from .verify_stock_trace import filepos, require
else:
    from check_resources import check_png
    from verify_stock_trace import filepos, require


# Hash the unfiltered pixels so the comparison is independent of PNG encoding.
# S-Log3 from the two profile assets, Log3G10 from ZR entries 1B69/1B6A/1B68.
DONOR = {
    0x734a: '24eda29f701dd1f12f2c0ec7338cece05e096d6a84453595fdc5c3968a1585ab',
    0x734b: 'db7e09f7ae400356c981280ee031b191135da00c8e217445b2d5a158f0622e06',
    0x734c: '332fa94a832bcb96971a669a60812161def7e46b854bbbcefae118386c71b59e',
    0x734d: 'ae9bf71004339b165dc0d0d0ea7132fb6e9fb865f0e62517505bf9f5fd9cf91e',
    0x7358: '0dbb66bb061024b7f79cd485addccf5151f1fdbfcb4c9072cb60253ab630c935',
    # Generated condensed wordmark and the two reconstructed picker digits.
    0x7359: '2e6a100bdbf8993b5fb885287a05d77713530a786d73262a9ca73456966a3f2e',
    0x735b: 'c05352cb3a768a0c392f5c6434c11e3c8b3f6e6170e5397a244681e8beadc197',
    0x735c: 'b62bedb4d7319213b6455cf68bf5e92162a1649ce7504221bb67343dd1805aae',
}
# Decoded pixel fingerprints from the burst PNG header and HWFIX5 crop artwork.
STILL_ART = {
    0x7021: (72, 36, '5390af4a8910ee90ea558137ff760c87b2f5294466778bd7ac4c2915436d59ad'),
    0x7023: (64, 32, '76d1a97496b7f36a127ab8bd30b8b4191381684c8909c4db04645ee0410c7f36'),
    0x7025: (68, 36, '4101e0b85aaae87a599dba6c622d031e6b8ffe492a83b2bbea754ea33c68cc6f'),
    0x7110: (36, 36, 'f3cc04a930c5a535236ef6fca50a75c32d299281d9309f8f85e7d4d5373f881f'),
    0x7111: (36, 36, 'f259196d4081876d41dadfdb4dc694d045ee7e9220723071ef5dac61fdb21bfd'),
    0x7112: (36, 36, '4e75d39fcb37b999490ec389e18e1648d2f3846b4e440bcd8093fa5b9e55ef99'),
    0x7113: (36, 32, '52990ea842a13fa2e027ba4aff74a53fd731757fc987603b6170194ba5cc233a'),
    0x7114: (36, 32, 'a812046601aed439e98935a71f3b0c28b3cfa9f0ea5cd66c8e5e2d5e421f2151'),
    0x7115: (36, 32, '25c8743294423b6347dcb370fb6344875b9df80760613f080f847a5390b32bb0'),
    0x7116: (36, 36, 'b07fae0410578cea741df761a996b36e14a96a6fa730348ca39216a83d2ce335'),
    0x7117: (36, 32, '26d7820f2a5795358709ee275ad83bf5418271e7006de9e3f0a6bcad044439c4'),
    0x7118: (28, 28, '1d67c54d97283695dd971305d8b52bb2194d5075721fa1bd4b8ee55222926d4c'),
    0x7119: (28, 28, '2d1f2c543cfa5d23f7cb07d9fb94ee0a15e568210cb3e12b1913b0335683d808'),
    0x711a: (28, 28, '883f5fdefcb51a80af7b06f7543c782be17448f5fc10753168c29ed80e6a72ee'),
    0x711b: (28, 28, '1fbeeee4d0db19f6334f8d38b4d1c964dc9bbc7a3a6b43f2c67ec4cde2595e50'),
}
DONOR.update({i: v[2] for i, v in STILL_ART.items()})
HPLUS = (0xdb5, 0x10bf, 0x1493, 0x735b, 0x735c)
# Six C15/C30 pair icons in f17a PAIRS order; hashes match causal_stage2.ART.
PAIR_ART = {
    0x7350: (72, 36, '7d36b0267cbe2cb9e17f4e86ddf578feef4fcd9a2b830dfa21bdda1227d1a855'),
    0x7351: (72, 36, 'dc36eed8025e44537375430036d268c4220884903ac77b1a688c1c185b3e6612'),
    0x7352: (72, 36, '84574e9a9f89e535fadb481cc64cff8ba8440077cb4f065b1a5ce709be6142e2'),
    0x7353: (72, 36, '6d825d39b9cb13b80eb7302cf50a4f472bf7b2f192e836089bea59699ebf17af'),
    0x7354: (72, 36, 'bbad887db39cd8830f0f96c534a54b5bc474deb2dfa0a799186a276dbf67bea8'),
    0x7355: (72, 36, '1a0f373cdebd3c885fbc383071a33246e5602becef8257f32b526e80dec57f9e'),
}
STOCK_RANGES = ((0x7021, 1), (0x7023, 1), (0x7025, 1), (0x7110, 12),
                (0x734a, 4), (0x7358, 2), (0x735b, 2), (0x7400, 102))
RANGES = STOCK_RANGES[:5] + ((0x7350, len(PAIR_ART)),) + STOCK_RANGES[5:]
CATALOGUE = 0x4311b9b0


def icon_table(image):
    """Follow both real accessors and their ADRs. No generated cave or ELF inputs."""
    md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
    md.detail = True
    tables, counts = [], []
    for site in (0x40338a1c, 0x40338aec):
        off = filepos(site, 4)
        hook = next(md.disasm(image[off:off+4], site), None)
        require(hook and hook.mnemonic == 'b', f'icon hook at {site:#x}')
        entry = hook.operands[0].imm
        pos = filepos(entry, 32)
        code = list(md.disasm(image[pos:pos+32], entry))
        pairs = [(adr, count) for adr, count in zip(code, code[1:])
                 if adr.mnemonic == 'adr' and adr.op_str.startswith('x11,')]
        require(len(pairs) == 1, f'icon range lookup at {site:#x}')
        adr, count = pairs[0]
        require(count.mnemonic == 'mov' and count.op_str.startswith('w12,') and
                count.operands[1].type == CS_OP_IMM, f'icon range count at {site:#x}')
        tables.append(adr.operands[1].imm)
        counts.append(count.operands[1].imm)
    require(tables[0] == tables[1] and counts[0] == counts[1],
            'icon ABI tables or counts disagree')
    require(counts[0] in (len(STOCK_RANGES), len(RANGES)), 'icon range count')
    ranges = RANGES if counts[0] == len(RANGES) else STOCK_RANGES
    table = filepos(tables[0], len(ranges)*8)
    records = {}
    for index, expected in enumerate(ranges):
        first, count, start = unpack_from('<HHI', image, table+index*8)
        require((first, count) == expected and start % 8 == 0, f'icon range {index}')
        pos = filepos(start, count*16)
        for i in range(count):
            flags, size, address = unpack_from('<IIQ', image, pos+i*16)
            require(flags == 0x100 and size > 0, f'icon {first+i:#x} descriptor')
            filepos(address, size)
            records[first+i] = (flags, size, address)
    return records


def check(stock, image):
    if __package__:
        from .validate_menus_and_icons import verify_png_wbits
    else:
        from validate_menus_and_icons import verify_png_wbits
    records = icon_table(image)
    pos = filepos(CATALOGUE, 24*0x2678)
    require(image[pos:pos+24*0x2678] == stock[pos:pos+24*0x2678], 'Nikon icon table changed')
    # H+ is an indexed factory bitmap. It must survive byte-for-byte, including its palette.
    for ident in (*HPLUS[:3], 0x17d8, *range(0xa79, 0xa7e)):
        size, address = unpack_from('<I8xQ', stock, pos+ident*24+4)
        offset = filepos(address, size)
        require(image[offset:offset+size] == stock[offset:offset+size], f'factory icon {ident:#x}')
    hashes = {}
    for ident, (_, size, address) in records.items():
        offset = filepos(address, size)
        end, bits = check_png(image, offset)
        require(end == offset+size and bits <= 11, f'icon {ident:#x} payload size or window')
        if ident >= 0x7400:
            shape = ((64, 32), (68, 36), (72, 36))[(ident-0x7400) % 3]
        elif ident in PAIR_ART:
            shape = PAIR_ART[ident][:2]
        elif ident in STILL_ART:
            shape = STILL_ART[ident][:2]
        elif ident < 0x7358:
            shape = ((64, 32), (68, 36))[ident & 1]
        else:
            shape = (72, 36) if ident in HPLUS else (108, 36)
        pixels, errors = bytearray(), []
        require(unpack_from('>II', image, offset+16) == shape, f'icon {ident:#x} dimensions')
        valid = verify_png_wbits(image[offset:end], f'icon {ident:#x}', errors, pixels=pixels)
        require(valid, ', '.join(errors))
        hashes[ident] = sha256(pixels).hexdigest()
        if ident in HPLUS:
            require(all(pixels[y*72+x] == 0 for x in (0,71) for y in (0,35)),
                    f'icon {ident:#x} background')
    require(all(hashes[k] == v for k, v in DONOR.items()), 'artwork differs from verified source')
    paired = all(ident in records for ident in PAIR_ART)
    require(paired == any(ident in records for ident in PAIR_ART), 'partial pair icon range')
    if paired:
        require(all(hashes[ident] == pixels[2] for ident, pixels in PAIR_ART.items()),
                'pair artwork differs from verified source')
    distinct = len(DONOR) + (len(PAIR_ART) if paired else 0)
    require(len({h for k,h in hashes.items() if k < 0x7400}) == distinct,
            'duplicate still, curve, pair or H+ glyphs')
    # Follow the actual page descriptor so a stale generated table cannot pass.
    page = filepos(0xa028f9458+96*0x61b, 96)
    desc, = unpack_from('<Q', image, page+80)
    rows, events, count = unpack_from('<QQH', image, filepos(desc, 40)+16)
    require(count == len(HPLUS), 'H+ row count')
    handlers = set()
    for i, (tid, ident) in enumerate(zip((0x6036,0x6031,0x6032,0x6033,0x6035), HPLUS)):
        row = unpack_from('<11I', image, filepos(rows+i*44, 44))
        require((row[0], *row[4:8]) == (tid, 0x101001, ident, 0x5b61+i, 0x50005), f'H+ row {i}')
        group, = unpack_from('<Q', image, filepos(events+i*8, 8))
        g = filepos(group, 16*32)
        require(unpack_from('<Q', image, g+15*32)[0] == 0x3dc, 'H+ event terminator')
        for slot, event in ((5,0x2af), (6,0x2b4), (11,0x2d7)):
            key, handler = unpack_from('<QQ', image, g+slot*32)
            require(key == event and handler % 4 == 0, 'H+ event binding')
            filepos(handler, 4)
            handlers.add(handler)
    require(len(handlers) == 1, 'inconsistent H+ commit handlers')
    commit, = handlers
    md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
    md.detail = True
    # The row handler is a two-instruction trampoline: adr x16, <row record>; b <shared commit>.
    head = list(md.disasm(image[filepos(commit, 8):filepos(commit, 8)+8], commit))
    require([i.mnemonic for i in head] == ['adr', 'b'] and head[0].op_str.startswith('x16,'),
            'H+ commit trampoline')
    record, shared = head[0].operands[1].imm, head[1].operands[0].imm
    start = filepos(shared, 128)
    calls = []
    for insn in md.disasm(image[start:start+128], shared):
        if insn.mnemonic == 'ret':
            break
        if insn.mnemonic == 'bl':
            calls.append(insn.operands[0].imm)
    require(calls == [0x403f611c], 'H+ commit requires the native setter')
    require(unpack_from('<Q', image, filepos(record + 16, 8))[0] != 0, 'H+ commit requires a refresh callback')
    page = filepos(0xa028f9458+96*0x10d, 96)
    desc, = unpack_from('<Q', image, page+80)
    rows, events, count = unpack_from('<QQH', image, filepos(desc, 40)+16)
    require(count == 11, 'tone page count')
    start = filepos(rows, 44*count)
    original = filepos(0x439e2d4c, 44*9)
    require(image[start:start+44*9] == stock[original:original+44*9], 'native tone choices changed')
    groups = unpack_from('<11Q', image, filepos(events, 8*count))
    require(groups[:9] == unpack_from('<9Q',stock,filepos(0x439e2ed8,72)) and
            groups[9:] == (groups[1],)*2, 'tone events')
    for i, want in enumerate(((0x7a01, 0x101000, 0xffff, 0x20002), (0x7a03, 0x101001, 0x7358, 0x50005))):
        row = unpack_from('<11I', image, start+44*(9+i))
        require((row[0], *row[4:8]) == (want[0], want[1], want[2], 0x5ba1+i, want[3]),
                f'tone row {i + 1}')
    return records
