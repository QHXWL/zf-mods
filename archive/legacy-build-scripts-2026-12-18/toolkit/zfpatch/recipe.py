"""Sparse-delta recipe validation and application.

A recipe binds input and output identities plus merged changed windows. The
companion delta blob holds concatenated replacement bytes for those windows in
extent order. Recipes contain replacement bytes only: no stock bytes, key
material, XOR streams, or card images.
"""
from zfpatch.common import require, sha256


class Recipe:
    def __init__(self, path, data):
        self.path = path
        self.data = data
        input_id = data.get('input', {})
        output_id = data.get('output', {})
        require(isinstance(input_id.get('bytes'), int) and
                isinstance(input_id.get('sha256'), str), 'Recipe input identity missing')
        require(isinstance(output_id.get('bytes'), int) and
                isinstance(output_id.get('sha256'), str), 'Recipe output identity missing')
        self.input = input_id
        self.output = output_id
        delta = data.get('delta', {})
        require(delta.get('file') == f"{data['id']}.delta", 'Unsafe or incorrect delta filename')
        blob_path = path.parent / delta['file']
        require(blob_path.is_file() and blob_path.resolve() == blob_path, 'Missing or redirected delta blob')
        self.blob = blob_path.read_bytes()
        require(len(self.blob) == delta.get('bytes') and
                sha256(self.blob) == delta.get('sha256'),
                'Delta blob differs from its recipe digest')
        extents = data.get('extents')
        require(isinstance(extents, list) and extents, 'Recipe has no extents')
        total, end = 0, -1
        checked = []
        for e in extents:
            offset, size = e.get('offset'), e.get('bytes')
            require(isinstance(offset, int) and isinstance(size, int) and size > 0,
                    'Invalid extent')
            require(offset > end, 'Overlapping or unsorted extents in ' + data['id'])
            require(offset + size <= self.input['bytes'], 'Extent outside input')
            end = offset + size
            segment = self.blob[total:total + size]
            require(len(segment) == size and sha256(segment) == e.get('new_sha256'),
                    'Extent replacement bytes differ from their digest')
            checked.append((offset, size, e.get('old_sha256')))
            total += size
        require(total == len(self.blob), 'Delta blob has trailing bytes')
        self.extents = checked

    def check_input(self, data):
        require(len(data) == self.input['bytes'] and sha256(data) == self.input['sha256'],
                'Input must match the exact stock Nikon Zf C3.01 package SHA-256; '
                'modified inputs are not supported')

    def apply(self, data):
        """Return a new bytes object with this recipe's windows replaced."""
        out = bytearray(data)
        at = 0
        for offset, size, old_sha in self.extents:
            require(sha256(data[offset:offset + size]) == old_sha,
                    'Input bytes at %#x differ from the reviewed preimage' % offset)
            out[offset:offset + size] = self.blob[at:at + size]
            at += size
        return bytes(out)
