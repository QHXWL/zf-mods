"""Recover a structural trace from the release deltas and the user's own stock EG."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from library.validation.verify_stock_trace import filepos, require, verify
from library.validation import check_catalogue

VERSION_OFFSETS = (0x14EAA8C, 0x4A9A5B2, 0x4B7A588)


def recover(stock, image, library):
    index = json.loads((library / 'library.json').read_bytes())
    layout = (library / 'layout.json').read_bytes()
    require(sha256(layout).hexdigest() == index['layout_sha256'], 'layout changed')
    trace = json.loads(layout)
    code = set(trace.pop('code'))
    trace['claims'].extend(['PT', i, '00-platform', 'Fenestra native namespace'] for i in range(0x7000, 0x9500))
    version = image[VERSION_OFFSETS[0]+4:VERSION_OFFSETS[0]+12].decode('ascii')
    require(version in index['versions'], 'unknown firmware version')
    target = index['versions'][version]
    trace.update(stock=index['stock_eg_sha256'], version=version, sha256=target['eg_sha256'],
                 crc=image[-2:].hex(), features=[], rows=[])
    for entry in index['features']:
        name = entry['id']
        trace['features'].append(name)
        raw = (library / 'features' / (name + '.json')).read_bytes()
        require(sha256(raw).hexdigest() == entry['sha256'], name + ' hash')
        for va, n, expected, ops in json.loads(raw)['records']:
            at = filepos(int(va, 16), n)
            old = stock[at:at+n]
            require(sha256(old).hexdigest()[:16] == expected, 'preimage ' + va)
            [(kind, mask)] = ops
            require(kind == 'x' and len(mask) == n * 2, 'mask ' + va)
            post = bytes(a ^ b for a, b in zip(old, bytes.fromhex(mask)))
            trace['rows'].append(dict(feature=name, va=va, offset=at, size=n, expect=old.hex(),
                                      post=post.hex(), kind='code' if va in code else 'data', reason=entry['title']))
    if version != '03.01.00':
        for at in VERSION_OFFSETS:
            va = at + (0x40160000 if at < 0x4777000 else 0x9FE091000)
            trace['rows'].append(dict(feature='version', va=hex(va), offset=at, size=12, kind='data',
                                      expect=b'Ver.03.01.00'.hex(), post=('Ver.' + version).encode().hex(),
                                      reason='EG version'))
    return trace


def validate(stock, image, library, deep=False):
    index = json.loads((library / 'library.json').read_bytes())
    trace = recover(stock, image, library)
    report = verify(stock, image, trace)
    require(report['direct_hook_targets'] == index['hook_targets'], 'incomplete hook inventory')
    catalogue = check_catalogue.check(image)
    require(catalogue['menu_rows'] == 82 and catalogue['file_types'] == 6, 'movie menu matrix')
    checks = [f'Stock replay {report}', f'Movie menu {catalogue}']
    if deep:
        from library.validation import check_badge_art, check_flow, check_hook_frames, check_resources
        resources = check_resources.check(stock, image, trace)
        require(resources['pngs'] == len(check_badge_art.check(stock, image)) == index['pngs'], 'badge coverage')
        checks.append(f'Menu, icon, capture and ISP checks {resources}')
        checks.append(f'Control flow {check_flow.check(image, trace)}')
        checks.append(f'Stack frames {check_hook_frames.check(stock, image, trace)}')
        checks.append(f'{check_catalogue.test_commit_mutations(image)} damaged bindings rejected')
    return checks, []
