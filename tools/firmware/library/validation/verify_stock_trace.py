"""Independent stock replay and structural checks. This is not release certification."""
import argparse
import binascii
from hashlib import sha256
import json
from pathlib import Path
import struct

STOCK = '0b53631396314e17e5b5a46a6758a35ae521c1e8bddc2fb59b61bcf72e4889f8'


def require(ok, why):
    if not ok:
        raise ValueError(why)


def filepos(va, count):
    for start, base, limit in ((0x40160000, 0, 0x4777000), (0xa02808000, 0x4777000, 79144341)):
        offset = base + va - start
        if base <= offset < offset + count <= limit:
            return offset
    raise ValueError(f'outside mapped EG {va:#x}+{count}')


def direct_branch(va, word):
    if word & 0x7c000000 == 0x14000000:
        imm, bits = word, 26
    elif word & 0xff000010 == 0x54000000 or word & 0x7e000000 == 0x34000000:
        imm, bits = word >> 5, 19
    elif word & 0x7e000000 == 0x36000000:
        imm, bits = word >> 5, 14
    else:
        return None
    sign = 1 << (bits - 1)
    return va + 4 * ((imm & (sign - 1)) - (imm & sign))


def verify(stock, candidate, trace):
    require(len(stock) == len(candidate) == 79144343, 'EG length')
    require(sha256(stock).hexdigest() == trace['stock'] == STOCK, 'stock SHA-256')
    require(trace['version'] in ('03.01.00', '03.01.01', '03.01.02'), 'EG slot')
    claims = set()
    for ns, key, owner, why in trace['claims']:
        require((ns,key) not in claims and owner and why, f'duplicate or empty {ns} claim')
        claims.add((ns,key))
    limit = 0
    for a,b,owner,why in sorted(trace['caves']):
        require(a >= limit and a % 16 == 0 and owner and why, f'cave collision {a:#x}')
        i = filepos(a,b-a)
        require(stock[i:i+b-a] in (bytes(b-a),b'\xff'*(b-a)), f'non-padding cave {a:#x}')
        limit = b
    replay = bytearray(stock)
    end = branches = changed = 0
    for row in sorted(trace['rows'],key=lambda r:r['offset']):
        va, n = int(row['va'],16), row['size']
        i = filepos(va,n)
        require(i == row['offset'] and i >= end, f'VA collision {va:#x}')
        end = i+n
        require(row['feature'] and row['reason'] and row['kind'] in ('code','data'), 'missing ownership')
        for a,b,owner,_ in trace['caves']:
            if a < va+n and va < b:
                require(a <= va and va+n <= b and row['feature'] == owner, f'foreign cave {va:#x}')
        require(stock[i:end].hex() == row['expect'], f'preimage {va:#x}')
        data = bytes.fromhex(row['post'])
        require(len(data) == n, 'postimage size')
        replay[i:end] = data
        changed += sum(x != y for x,y in zip(stock[i:end],data))
        if row['kind'] != 'code':
            continue
        require(not (va % 4 or n % 4), f'split instruction {va:#x}')
        # Inspect direct hook words. Pools embedded inside assembled cave sections
        # require symbol-aware verification in the individual feature checks.
        if any(a <= va < b for a,b,*_ in trace['caves']):
            continue
        for k,(word,) in enumerate(struct.iter_unpack('<I', data)):
            target = direct_branch(va+4*k,word)
            if target is not None:
                j = filepos(target,4)
                require(j < 0x4777000 and candidate[j:j+4] not in (bytes(4), b'\xff'*4), f'empty target {target:#x}')
                branches += 1
    for i in (0x14eaa8c,0x4a9a5b2,0x4b7a588):
        require(replay[i:i+12] == ('Ver.'+trace['version']).encode(), f'version mismatch {i:#x}')
    replay[-2:] = binascii.crc_hqx(memoryview(replay)[:-2],0).to_bytes(2,'big')
    require(replay == candidate, 'unclaimed or incorrect byte')
    require(trace['crc'] == candidate[-2:].hex() and not binascii.crc_hqx(candidate,0), 'CRC')
    require(sha256(candidate).hexdigest() == trace['sha256'], 'output SHA-256')
    return dict(changed_excluding_crc=changed, direct_hook_targets=branches, records=len(trace['rows']), crc_residue=0)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('build',type=Path)
    p.add_argument('--stock',type=Path,default=Path(__file__).resolve().parents[5]/'zf-fw/firmware/qemu-inputs/eg2110_030100.bi')
    args=p.parse_args()
    print(verify(args.stock.read_bytes(), (args.build/'development.eg.bin').read_bytes(), json.loads((args.build/'trace.json').read_bytes())))
