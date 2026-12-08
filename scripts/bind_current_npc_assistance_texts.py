"""Bind the existing NPC invitation and name texts to the current official language."""
import hashlib
import json
from pathlib import Path

from official_apk import Apk, ROOT
from prepare_map16_story_source import decode_localization


TARGETS = (
    'unity/Assets/Game/Resources/Map12/Team/npc-assistance-texts.json',
    'unity/Assets/Game/Resources/Map12/Team/invite-texts.json',
)
RECEIPT = 'assets/reference/current-npc-assistance-texts-source-manifest.json'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    assert not (ROOT / RECEIPT).exists()
    before = {path: (ROOT / path).read_bytes() for path in TARGETS}
    data = {path: json.loads(raw) for path, raw in before.items()}
    keys = set()
    for path, catalog in data.items():
        assert catalog['manifest'] == '871_156598' and set(catalog) == {'manifest', 'texts'}
        assert len({row['key'] for row in catalog['texts']}) == len(catalog['texts'])
        assert all(set(row) == {'key', 'value'} for row in catalog['texts'])
        keys.update(row['key'] for row in catalog['texts'])
    with Apk.current() as apk:
        assert apk.version == '911_156995'
        texts, sources = decode_localization(apk, keys, keys)
        assert all(texts[row['key']] == row['value'] for catalog in data.values() for row in catalog['texts'])
        apk_sha256 = apk.source.apk_sha256
    outputs = []
    for path, raw in before.items():
        assert raw.count(b'871_156598') == 1 and (ROOT / path).read_bytes() == raw
        changed = raw.replace(b'871_156598', b'911_156995')
        outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(changed),
                            meta_sha256=sha((ROOT / (path + '.meta')).read_bytes()),
                            entries=len(data[path]['texts'])))
    proof = dict(format=1, manifest='911_156995', apk_sha256=apk_sha256,
                 format_changed=False, language_sources=sources, outputs=outputs,
                 tool_sha256=sha(Path(__file__).read_bytes()),
                 operation='Compare every existing NPC name and invitation text with current Chinese language payloads; preserve entries and resource identities.')
    for row in outputs:
        path = row['path']
        (ROOT / path).write_bytes(before[path].replace(b'871_156598', b'911_156995'))
    (ROOT / RECEIPT).write_bytes((json.dumps(proof, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode('utf8'))
    print('Bound existing NPC assistance texts to the current source.')


if __name__ == '__main__':
    main()
