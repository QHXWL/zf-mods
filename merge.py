#!/usr/bin/env python3
"""Build the complete Zf C3.01 update offline from an original Nikon package."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
LIB = ROOT / 'tools/firmware/library'
sys.dont_write_bytecode = True
sys.path.insert(0, str(LIB))
import package
import zflib

RELEASE = 'v0.4.0'
INDEX_SHA256 = '70c64d374c20a3169ec38dd0f8b36fbe73f9347f2566e6bf9e68aec740a20bd8'
VERSIONS = ('03.01.02', '03.01.00')
FILENAME = 'Z_f_0301.bin'
EG_START = package.BODY_OFFSET + package.EG_AT


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load_index(library):
    raw = (library / 'library.json').read_bytes()
    zflib.require(sha(raw) == INDEX_SHA256, 'release index changed, download a fresh copy')
    return json.loads(raw)


def merge(stock, version, library=LIB):
    check = zflib.require
    check(len(stock) == package.PACKAGE_SIZE and sha(stock) == package.PACKAGE_SHA,
          'expected the original Nikon Zf C3.01 package, SHA-256 ' + package.PACKAGE_SHA)
    index = load_index(library)
    target = index['versions'][version]
    result = bytearray(stock)
    spans = []

    def apply(start, mask, size):
        check(size > 0 and len(mask) == size * 2 and 0 <= start <= len(stock) - size,
              'invalid patch extent')
        spans.append((start, start + size))
        zflib.apply_ops(stock, result, start, [['x', mask]])

    for entry in index['features']:
        name = entry['id']
        data = (library / 'features' / (name + '.json')).read_bytes()
        check(sha(data) == entry['sha256'], name + ' changed, download a fresh copy')
        feature = json.loads(data)
        check(feature['id'] == name and len(feature['records']) == entry['records'], name + ' incomplete')
        for address, size, _, ops in feature['records']:
            at = zflib.off(int(address, 16))
            check(0 <= at <= zflib.EG_SIZE - 2 - size and len(ops) == 1 and ops[0][0] == 'x',
                  name + ' invalid package operation')
            apply(EG_START + at, ops[0][1], size)
    for start, mask in target['fields']:
        apply(start, mask, len(mask) // 2)
    spans.sort()
    check(all(a[1] <= b[0] for a, b in zip(spans, spans[1:])), 'overlapping patch ranges')
    check(len(result) == len(stock) and sha(result) == target['package_sha256'], 'update hash mismatch')
    return result, dict(release=RELEASE, version=version, stock_sha256=package.PACKAGE_SHA,
                        package_sha256=target['package_sha256'], bytes=len(result),
                        features=[f['id'] for f in index['features']], camera_tested=False)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stock', nargs='?', type=Path, default=Path(FILENAME), help='original Z_f_0301.bin')
    parser.add_argument('--version', choices=VERSIONS, default=VERSIONS[0], help='target EG version (default 03.01.02)')
    parser.add_argument('--out', type=Path, help='new directory (default build/<version>)')
    args = parser.parse_args(argv)
    out = args.out or Path('build') / args.version
    try:
        if out.exists() or out.is_symlink():
            raise ValueError(f'{out} already exists, use --out with a new directory')
        if not args.stock.is_file() or args.stock.stat().st_size != package.PACKAGE_SIZE:
            raise ValueError(f'expected the original {package.PACKAGE_SIZE:,}-byte Nikon Zf C3.01 file at {args.stock}')
        data, receipt = merge(args.stock.read_bytes(), args.version)
        out.mkdir(parents=True, exist_ok=False)
        path = out / FILENAME
        with path.open('xb') as f:
            f.write(data)
        zflib.require(sha(path.read_bytes()) == receipt['package_sha256'], 'file readback failed, discard this output')
        with (out / 'receipt.json').open('x', encoding='utf-8') as f:
            json.dump(receipt, f, indent=2)
            f.write('\n')
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f"Nikon Zf C3.01 | {RELEASE} | {args.version} | {len(receipt['features'])} features")
    print('SHA-256', receipt['package_sha256'])
    print('Verified', path)
    print('Experimental. Camera acceptance and installation are unverified.')


if __name__ == '__main__':
    main()
