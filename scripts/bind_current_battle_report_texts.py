"""Bind the existing battle report texts to the current official Chinese language."""
import hashlib
import json
from pathlib import Path

from official_apk import Apk, ROOT
from prepare_map16_story_source import decode_localization


TARGET = 'unity/Assets/Game/Resources/Combat/BattleReport/report-texts.json'
LOADER = 'unity/Assets/Game/Runtime/Official/WorldUI/WorldBattleReportTextService.cs'
RECEIPT = 'assets/reference/battle-hud/current-report-text-source-manifest.json'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    assert not (ROOT / RECEIPT).exists()
    before = (ROOT / TARGET).read_bytes()
    loader = (ROOT / LOADER).read_bytes()
    catalog = json.loads(before)
    assert set(catalog) == {'manifest', 'language', 'texts'}
    assert catalog['manifest'] == '854_156383' and catalog['language'] == 'zh_CN'
    rows = catalog['texts']
    assert all(set(row) == {'key', 'text'} for row in rows)
    keys = {row['key'] for row in rows}
    assert len(keys) == len(rows)
    with Apk.current() as apk:
        assert apk.version == '911_156995'
        texts, sources = decode_localization(apk, keys, keys)
        assert all(texts[row['key']] == row['text'] for row in rows)
        apk_sha256 = apk.source.apk_sha256
    assert before.count(b'854_156383') == 1 and loader.count(b'854_156383') == 1
    assert (ROOT / TARGET).read_bytes() == before and (ROOT / LOADER).read_bytes() == loader
    updated = before.replace(b'854_156383', b'911_156995')
    new_loader = loader.replace(b'854_156383', b'911_156995')
    proof = dict(format=1, manifest='911_156995', apk_sha256=apk_sha256, format_changed=False,
                 language_sources=sources, tool_sha256=sha(Path(__file__).read_bytes()), entries=len(rows),
                 outputs=[dict(path=TARGET, previous_sha256=sha(before), sha256=sha(updated),
                               meta_sha256=sha((ROOT / (TARGET + '.meta')).read_bytes())),
                          dict(path=LOADER, previous_sha256=sha(loader), sha256=sha(new_loader))],
                 operation='Compare every existing report text with current Chinese language payloads; preserve entries and resource identity.')
    (ROOT / TARGET).write_bytes(updated)
    (ROOT / LOADER).write_bytes(new_loader)
    (ROOT / RECEIPT).write_bytes((json.dumps(proof, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode('utf8'))
    print('Bound existing battle report texts to the current source.')


if __name__ == '__main__':
    main()
