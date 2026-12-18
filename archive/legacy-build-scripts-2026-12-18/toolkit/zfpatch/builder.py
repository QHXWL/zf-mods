"""Pure builder: stock package bytes plus a validated preset selection in,
reviewed output bytes and a build report out. No filesystem output here."""
from zfpatch.common import require, sha256
from zfpatch.catalog import Catalog
from zfpatch.recipe import Recipe


def build_pair(catalog_path, data, ids):
    """Apply the selected reviewed recipes to the exact stock package.

    Returns (output_bytes, report). Raises ValueError on any failed check;
    nothing is written anywhere on failure.
    """
    catalog = Catalog(catalog_path)
    chosen = catalog.select(ids)
    path, raw, expected = catalog.recipe(chosen)
    recipe = Recipe(path, raw)
    for key in ('bytes', 'sha256'):
        require(recipe.input[key] == catalog.input[key], 'Recipe input differs from the catalog identity')
        require(recipe.output[key] == expected[key], 'Recipe output differs from the catalog identity')
    recipe.check_input(data)
    windows = [(start, start + size) for start, size, _ in recipe.extents]
    out = recipe.apply(data)
    require(len(out) == expected['bytes'] and sha256(out) == expected['sha256'],
            'Result differs from the reviewed output identity')
    end, extents = 0, []
    for lo, hi in windows:
        require(out[end:lo] == data[end:lo], 'Change outside declared windows')
        extents.append({'offset': lo, 'bytes': hi - lo,
                        'before_sha256': sha256(data[lo:hi]),
                        'after_sha256': sha256(out[lo:hi])})
        end = hi
    require(out[end:] == data[end:], 'Unlisted final change')
    report = {
        'status': 'BUILT',
        'presets': chosen,
        'input_sha256': sha256(data),
        'input_bytes': len(data),
        'output_sha256': expected['sha256'],
        'output_bytes': expected['bytes'],
        'output_name': expected['name'],
        'changed_windows': extents,
        'changed_window_bytes': sum(hi - lo for lo, hi in windows),
        'all_bytes_outside_windows_preserved': True,
        'scope': 'Sparse reviewed delta only; local integrity, not camera evidence',
    }
    return out, report
