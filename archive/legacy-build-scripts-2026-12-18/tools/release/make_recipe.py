#!/usr/bin/env python3
"""Maintainer tool: generate a reviewed sparse-delta recipe from two local firmware files.

Reads the exact stock Nikon Zf C3.01 update package and a reviewed output candidate
from explicit local paths, computes merged changed windows, and writes:

- presets/recipes/<id>.json     (identities, merged extents, delta-blob digest)
- presets/recipes/<id>.delta    (concatenated replacement bytes for those windows)

The recipe and blob contain replacement bytes only. No stock bytes, key material,
XOR stream, or private card image is written. This tool is repository-only and is
never shipped in the toolkit archive.

Every check is enforced with require(); python -O does not disable them.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
RECIPES = ROOT / 'presets' / 'recipes'

STOCK_BYTES = 107820261
STOCK_SHA256 = 'bfc1ef4ec1588ef10c85e06bf1bf5bcaa7456e49bb2b7160dd4043ab8934d1a6'

MERGE_GAP = 64  # bytes of equal context allowed inside one merged window


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def changed_windows(stock, candidate):
    """Merged (offset, length) windows covering every differing byte.

    Windows may include up to MERGE_GAP equal bytes between nearby changes so the
    recipe stays reviewable; windows never overlap and are sorted by offset.
    """
    require(len(stock) == len(candidate), 'Input and candidate lengths differ')
    raw = []
    i, n = 0, len(stock)
    while i < n:
        if stock[i] != candidate[i]:
            j = i
            while j < n and stock[j] != candidate[j]:
                j += 1
            raw.append((i, j))
            i = j
        else:
            i += 1
    windows = []
    for start, end in raw:
        if windows and start - (windows[-1][0] + windows[-1][1]) <= MERGE_GAP:
            windows[-1] = (windows[-1][0], end - windows[-1][0])
        else:
            windows.append((start, end - start))
    return windows, sum(e - s for s, e in raw)


def generate(recipe_id, stock_path, candidate_path, title, provenance, presets=()):
    require(re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', recipe_id), 'Invalid recipe ID')
    require(not presets or (len(presets) >= 2 and len(set(presets)) == len(presets) and
                            all(re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', name) for name in presets)),
            'Composed recipe needs at least two distinct preset IDs in catalog order')
    stock = stock_path.read_bytes()
    candidate = candidate_path.read_bytes()
    require(len(stock) == STOCK_BYTES and sha256(stock) == STOCK_SHA256,
            'Input is not the exact stock Nikon Zf C3.01 package')
    windows, changed = changed_windows(stock, candidate)
    require(changed > 0, 'Candidate equals stock; nothing to encode')
    extents = []
    blob = bytearray()
    for offset, length in windows:
        old = stock[offset:offset + length]
        new = candidate[offset:offset + length]
        extents.append({
            'offset': offset,
            'bytes': length,
            'old_sha256': sha256(old),
            'new_sha256': sha256(new),
        })
        blob += new
    blob = bytes(blob)
    recipe = {
        'schema': 1,
        'id': recipe_id,
        'title': title,
        'merge_gap': MERGE_GAP,
        'changed_bytes': changed,
        'input': {'bytes': len(stock), 'sha256': sha256(stock)},
        'output': {'bytes': len(candidate), 'sha256': sha256(candidate)},
        'delta': {'file': recipe_id + '.delta', 'bytes': len(blob), 'sha256': sha256(blob)},
        'extents': extents,
        'provenance': provenance,
    }
    if presets:
        recipe['presets'] = list(presets)
    # Round-trip proof before anything is written.
    rebuilt = bytearray(stock)
    at = 0
    for e in extents:
        rebuilt[e['offset']:e['offset'] + e['bytes']] = blob[at:at + e['bytes']]
        at += e['bytes']
    require(bytes(rebuilt) == candidate, 'Delta does not rebuild the candidate')
    delta_path = RECIPES / (recipe_id + '.delta')
    json_path = RECIPES / (recipe_id + '.json')
    require(not delta_path.exists() and not json_path.exists(),
            'Recipe files already exist; refusing to overwrite')
    RECIPES.mkdir(parents=True, exist_ok=True)
    delta_path.write_bytes(blob)
    json_path.write_text(json.dumps(recipe, indent=2) + '\n')
    return recipe, sha256(json_path.read_bytes())


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--id', required=True, help='Recipe/preset identifier')
    ap.add_argument('--title', required=True)
    ap.add_argument('--stock', type=Path, required=True, help='Exact stock package')
    ap.add_argument('--candidate', type=Path, required=True, help='Reviewed output candidate')
    ap.add_argument('--provenance', type=Path, required=True,
                    help='JSON file with source/output hashes and receipts')
    ap.add_argument('--presets', nargs='+', default=(), help='Constituent preset IDs in catalog order')
    a = ap.parse_args()
    provenance = json.loads(a.provenance.read_text())
    recipe, recipe_sha = generate(a.id, a.stock, a.candidate, a.title, provenance, a.presets)
    print(json.dumps({
        'status': 'RECIPE_GENERATED',
        'id': a.id,
        'extents': len(recipe['extents']),
        'delta_bytes': recipe['delta']['bytes'],
        'recipe_sha256': recipe_sha,
        'output_sha256': recipe['output']['sha256'],
    }, indent=2))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, KeyError) as e:
        raise SystemExit('ERROR: ' + str(e))
