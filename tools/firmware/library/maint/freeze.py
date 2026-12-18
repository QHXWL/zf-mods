#!/usr/bin/env python3
"""Freeze two verified builds into a single stock-relative release library.

Each build is a pair: a source directory holding development.eg.bin and trace.json, and the
Z_f_0301.bin packaged from it. The first build must be 03.01.00; the other versions come from
the build traces. Only the release library belongs in version control. Keep all inputs private.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import package
import zflib

TITLES = {
    '00-platform': 'Fenestra link81 and update version checks',
    '01-language': 'All menu languages',
    '10-video-core': 'Movie file types, sizes and frame rates',
    '11-nraw': 'N-RAW recording and playback',
    '12-open-gate': '3:2 Open Gate and DX framing',
    '13-prores': 'ProRes 422 and ProRes RAW',
    '14-video-quality': 'N-RAW, ProRes and H.265 quality controls',
    '15-log': 'S-Log3 and Log3G10',
    '16-image-area': 'Photo image areas and Auto DX crop',
    '17-burst': 'High-speed capture and RAW pre-capture',
    '18-hplus-fps': 'Continuous H+ frame rate',
    '19-pixel-shift': 'Pixel Shift merge',
    '21-desqueeze': 'Anamorphic desqueeze and aspect metadata',
    '22-battery': 'Battery percentage',
    '23-log-nr': 'High ISO noise reduction in Log',
    '26-shutter-sound': 'Custom shutter sound',
    '27-sub1s-interval': 'Subsecond intervals',
    '28-localization': 'Localized labels and language fallback',
    '29-focal-length': 'Live focal length',
    '30-menus': 'Native menus, icons and My Menu',
    '31-settings': 'Settings storage and reset',
    '32-runtime': 'Shared runtime fixes',
    '33-afmodels': 'Optimized subject detection models',
}
BASE = package.BODY_OFFSET + package.EG_AT


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save(path, value, mode='xb'):
    data = (json.dumps(value, indent=1) + '\n').encode('ascii')
    with path.open(mode) as f:
        f.write(data)
    return sha(data)


def freeze(stock, eg, builds, out):
    check = zflib.require
    check(sha(stock) == package.PACKAGE_SHA and sha(eg) == zflib.STOCK_EG_SHA, 'stock identity')
    trace = json.loads((builds[0][0] / 'trace.json').read_bytes())
    app = (builds[0][0] / 'development.eg.bin').read_bytes()
    check(trace['version'] == '03.01.00' and trace['sha256'] == sha(app), 'base version')
    check(set(trace['features']) == set(TITLES) and len(trace['features']) == len(TITLES), 'feature set')
    features = []
    common = bytearray(stock)
    occupied = bytearray(len(eg))
    (out / 'features').mkdir(parents=True, exist_ok=False)
    for name in trace['features']:
        records, changed = [], 0
        for row in sorted((r for r in trace['rows'] if r['feature'] == name), key=lambda r: r['offset']):
            p, new = row['offset'], bytes.fromhex(row['post'])
            old = eg[p:p + len(new)]
            check(zflib.off(int(row['va'], 16)) == p and old.hex() == row['expect'] and
                  app[p:p+len(new)] == new, 'trace mismatch')
            mask = package.xor(old, new)
            changed += len(mask) - mask.count(0)
            records.append([row['va'], len(mask), sha(old)[:16], [['x', mask.hex()]]])
            at = BASE + p
            common[at:at+len(mask)] = package.xor(stock[at:at+len(mask)], mask)
        feature = dict(id=name, records=records)
        zflib.apply_feature(eg, bytearray(eg), feature, occupied)
        fingerprint = save(out / 'features' / (name + '.json'), feature)
        features.append(dict(id=name, title=TITLES[name], records=len(records), bytes=changed, sha256=fingerprint))
    versions = {}
    fields = [(0x240, 32), (package.BODY_OFFSET + package.LABEL_OFFSET, 16),
              *((BASE + o, 12) for o in zflib.VERSION_OFFSETS),
              (BASE + len(eg) - 2, 2), (len(stock) - 16, 2)]
    for folder, package_file in builds:
        version = json.loads((folder / 'trace.json').read_bytes())['version']
        check(version not in versions, 'duplicate version')
        image = (folder / 'development.eg.bin').read_bytes()
        data = package_file.read_bytes()
        ref = bytearray(app)
        zflib.set_version(eg, ref, version)
        zflib.seal(ref)
        check(image == ref and len(data) == len(stock), 'unexpected version difference')
        masks, result = [], common.copy()
        for p, n in fields:
            check(common[p:p+n] == stock[p:p+n], 'feature overlaps version field')
            mask = package.xor(stock[p:p+n], data[p:p+n])
            if any(mask):
                masks.append([p, mask.hex()])
                result[p:p+n] = data[p:p+n]
        check(result == data, 'package differs outside allowed fields')
        versions[version] = dict(eg_sha256=sha(image), package_sha256=sha(data), fields=masks)
    # Omit stock bytes, output bytes and the contiguous platform page range.
    claims = [row for row in trace['claims'] if not (row[0] == 'PT' and 0x7000 <= row[1] < 0x9500)]
    check(len(trace['claims']) - len(claims) == 0x2500, 'platform pages')
    layout = dict(caves=trace['caves'], claims=claims,
                  code=[row['va'] for row in trace['rows'] if row['kind'] == 'code'])
    layout_hash = save(out / 'layout.json', layout)
    index = dict(schema='zf-mod-library/v2', layout_sha256=layout_hash, stock_eg_sha256=sha(eg),
                 stock_package_sha256=sha(stock), reference_sha256=sha(app), reference_version='03.01.00',
                 features=features, versions=versions)
    # Count what the structural validators see in the base image and record it, so they compare with the library.
    save(out / 'library.json', index)
    from library.validation import check_badge_art, validate_release
    report = validate_release.verify(eg, app, validate_release.recover(eg, app, out))
    index.update(hook_targets=report['direct_hook_targets'], pngs=len(check_badge_art.check(eg, app)))
    return save(out / 'library.json', index, 'wb')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('stock', 'eg', 'out'):
        parser.add_argument('--' + option, required=True, type=Path)
    parser.add_argument('--build', nargs=2, action='append', required=True, metavar=('SRC_DIR', 'PACKAGE'), type=Path,
                        help='source directory and its Z_f_0301.bin; the first one must be 03.01.00')
    args = parser.parse_args()
    print(freeze(args.stock.read_bytes(), args.eg.read_bytes(), args.build, args.out))
