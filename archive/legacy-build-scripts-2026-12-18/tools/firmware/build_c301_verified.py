#!/usr/bin/env python3
"""Build the full C301 pair from stock and compare a separate patch of the previous pair."""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from patch_c301_shutter import patch, HERE, OLD


def verify(previous, out):
    report = {}
    receipt = json.loads((out/'stock/rebuild.json').read_bytes())
    patch_result = json.loads((out/'route/patch.json').read_bytes())
    for suffix, prior_digest in OLD.items():
        version = '03.01.'+suffix
        stage = 'src'+suffix
        def trace(folder):
            return json.loads((folder/stage/'trace.json').read_bytes())
        old, new = trace(previous), trace(out/'stock')
        if any(old[key] != new[key] for key in ('features','claims','caves','issues')):
            raise ValueError('feature or reservation changes')
        def indexed(t):
            result = {int(row['va'],16):row for row in t['rows']}
            if len(result)!=len(t['rows']):
                raise ValueError('duplicate row')
            return result
        left, right = indexed(old), indexed(new)
        delta = sorted(k for k in left.keys() | right.keys() if left.get(k)!=right.get(k))
        allowed = [0x40961480, 0x409ac3c0, 0x41030828]
        if delta != allowed or any(right[k]['feature']!='16-image-area' for k in delta):
            raise ValueError(f'unexpected change set {delta}')
        if hashlib.sha256((previous/stage/'development.eg.bin').read_bytes()).hexdigest()!=prior_digest:
            raise ValueError('prior EG identity')
        entry = receipt['versions'][version]
        if not (entry['expected']==entry['actual']==entry['comparison_sha256']==patch_result['versions'][version]):
            raise ValueError('independent digest mismatch')
        for relative,key in [(stage+'/development.eg.bin','eg'),('pkg'+suffix+'/Z_f_0301.bin','package')]:
            data=(out/'stock'/relative).read_bytes()
            if data!=(out/'route'/relative).read_bytes() or hashlib.sha256(data).hexdigest()!=entry['actual'][key]:
                raise ValueError('independent binary mismatch')
        report[version] = dict(changes=[hex(k) for k in delta], owners=len(new['features']),
                               sha256=entry['actual'],byte_equal=True)
    (out/'comparison.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('previous',type=Path,help='pinned physical-crop build with src00 and src01')
    parser.add_argument('output',type=Path,help='new directory')
    args=parser.parse_args()
    previous,out=args.previous.resolve(),args.output.resolve()
    out.mkdir(mode=0o700,parents=True,exist_ok=False)
    patch(previous,out/'route')
    subprocess.run([sys.executable,'-B',HERE/'rebuild_c301.py','--output-dir',out/'stock','--compare',out/'route'],check=True)
    verify(previous,out)
