"""Normalize native YAML Texture2D pointers to verified TextureImporter assets."""
import re

POINTER = re.compile(rb'(?m)^[ \t]*(?:[\w]+:[ \t]*|-[ \t]*)\{fileID:[ \t]*2800000,[ \t]*guid:[ \t]*(?P<guid>[a-f0-9]{32}),[ \t]*type:[ \t]*(?P<kind>[23])\}')


def normalize(raw, imported_guids):
    """The caller verifies each GUID against the actual TextureImporter metadata."""
    guids = {value.encode('ascii') if isinstance(value, str) else value for value in imported_guids}
    if any(re.fullmatch(rb'[a-f0-9]{32}', value) is None for value in guids):
        raise ValueError('Use complete native asset GUIDs')
    output = bytearray(raw)
    changes = []
    for match in POINTER.finditer(raw):
        if match['guid'] in guids and match['kind'] == b'2':
            offset = match.start('kind')
            output[offset] = ord('3')
            changes.append(dict(offset=offset, guid=match['guid'].decode('ascii'), previous=2, current=3))
    return bytes(output), changes


def restore(raw, changes):
    """Reverse only recorded type bytes, validating their complete pointer identity."""
    pointers = {match.start('kind'): (match['guid'].decode('ascii'), int(match['kind'])) for match in POINTER.finditer(raw)}
    output = bytearray(raw)
    seen = set()
    for change in changes:
        offset = change['offset']
        if offset in seen or change['previous'] != 2 or change['current'] != 3 or pointers.get(offset) != (change['guid'], 3):
            raise ValueError('The normalized native texture pointer differs')
        seen.add(offset)
        output[offset] = ord('2')
    return bytes(output)
