"""Catalog loading and preset selection with conflict rules.

The catalog is trusted published data: preset ids, statuses, recipe digests and
reviewed output identities. It carries no firmware bytes. Only combinations
reviewed in the catalog (single presets, or an entry in `combinations`) may be
built.
"""
import re
from pathlib import Path
from zfpatch.common import read_json, require, sha256_file

PRESET_ID = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*$')


class Catalog:
    def __init__(self, path):
        path = Path(path)
        data = read_json(path)
        require(data.get('schema') == 1, 'Unsupported catalog schema')
        require(isinstance(data.get('input'), dict) and
                isinstance(data['input'].get('bytes'), int) and
                isinstance(data['input'].get('sha256'), str),
                'Catalog input identity missing')
        self.input = data['input']
        self.features = {f['id']: f for f in data.get('features', [])}
        presets = {}
        for p in data.get('presets', []):
            ident = p.get('id')
            require(isinstance(ident, str) and PRESET_ID.fullmatch(ident),
                    'Invalid preset id')
            require(ident not in presets, 'Duplicate preset id: ' + ident)
            require(p.get('status') in ('buildable', 'blocked'),
                    'Unknown preset status: ' + ident)
            if p['status'] == 'buildable':
                self._validate_output(p.get('output', {}))
            presets[ident] = p
        self.presets = presets
        self.default_preset = data.get('default_preset')
        if 'default_preset' in data:
            require(isinstance(self.default_preset, str) and
                    presets.get(self.default_preset, {}).get('status') == 'buildable',
                    'Catalog default preset must identify a buildable preset')
        combos = {}
        for c in data.get('combinations', []):
            key = tuple(sorted(c.get('presets', [])))
            require(len(key) >= 2 and len(key) == len(set(key)),
                    'Combination must join at least two distinct presets')
            require(key not in combos, 'Duplicate combination')
            ident = c.get('id')
            require(isinstance(ident, str) and PRESET_ID.fullmatch(ident) and ident not in presets,
                    'Combination needs its own recipe identity')
            require(isinstance(c.get('recipe'), str) and isinstance(c.get('recipe_sha256'), str),
                    'Combination needs a reviewed composed recipe')
            require(all(k in presets and presets[k]['status'] == 'buildable'
                        for k in key), 'Combination references unknown preset')
            self._validate_output(c.get('output', {}))
            combos[key] = c
        self.combinations = combos
        self.root = path.resolve().parent

    @staticmethod
    def _validate_output(out):
        name = out.get('name')
        require(isinstance(out.get('bytes'), int) and isinstance(out.get('sha256'), str),
                'Buildable preset needs an output identity')
        require(isinstance(name, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*\.research', name)
                and Path(name).name == name and name not in ('.', '..'),
                'Output name must be a plain research-suffixed basename')

    def select(self, ids):
        """Validate an explicit nonempty selection and return it in catalog order."""
        require(ids, 'Choose at least one preset explicitly')
        require(len(ids) == len(set(ids)), 'Duplicate preset selection')
        unknown = [i for i in ids if i not in self.presets]
        require(not unknown, 'Unknown preset: ' + ', '.join(unknown))
        chosen = [i for i in self.presets if i in ids]
        for ident in chosen:
            p = self.presets[ident]
            require(p['status'] == 'buildable',
                    'Preset is blocked, not buildable: %s (%s)' %
                    (ident, p.get('blocked_reason', 'no reason recorded')))
        selected = set(chosen)
        for ident in chosen:
            for other in self.presets[ident].get('conflicts', []):
                require(other not in selected,
                        'Conflicting presets: %s and %s' % (ident, other))
        return chosen

    def recipe(self, chosen):
        """Load the single reviewed recipe for a validated selection."""
        if len(chosen) == 1:
            entry = self.presets[chosen[0]]
        else:
            entry = self.combinations.get(tuple(sorted(chosen)))
            require(entry is not None, 'This preset combination is not reviewed')
        ident = entry['id']
        require(entry['recipe'] == f'recipes/{ident}.json', 'Unsafe or incorrect recipe path')
        path = self.root / entry['recipe']
        require(path.resolve() == path, 'Recipe path may not use symlinks')
        require(sha256_file(path) == entry['recipe_sha256'], 'Recipe differs from the catalog digest')
        data = read_json(path)
        require(data.get('schema') == 1 and data.get('id') == ident, 'Recipe identity mismatch: ' + ident)
        require(len(chosen) == 1 or data.get('presets') == chosen,
                'Composed recipe does not name the exact selection in catalog order')
        return path, data, entry['output']
