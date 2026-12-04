"""Replace the installed health HUD configuration using the selected current tables."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from current_native_apk import CurrentNativeApk
from official_source import ROOT, OfficialSource
from official_tables import Constructors

TARGET = 'unity/Assets/Game/Resources/Home/player-health-ui.json'
RECEIPT = 'assets/reference/current-home-health-configuration-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def refresh(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    assert TARGET not in dirty and TARGET + '.meta' not in dirty
    old_raw = (ROOT / TARGET).read_bytes()
    old = json.loads(old_raw)
    source = OfficialSource()
    assert old['manifest'] != source.version
    code = source.prepared_path / 'official-code'
    constructors = Constructors(code)
    mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in
        re.findall(r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
    tables, sources, inputs = {}, {}, {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for obj in apk.objects('defaultpackage_assets_config_luban.bundle'):
            if obj.type.name != 'TextAsset':
                continue
            name = obj.read().m_Name.rsplit('/', 1)[-1].removesuffix('.g')
            if name not in ('game_settings', 'item', 'cooking'):
                continue
            raw = obj.read().m_Script.encode('utf-8', 'surrogateescape')
            assert name not in tables
            tables[name] = constructors.table(raw, mapping[name])
            sources[name] = dict(source=apk.provenance(obj), sha256=sha(raw), constructor=mapping[name])
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    assert set(tables) == {'game_settings', 'item', 'cooking'}
    cooking = {row['Id']: row for row in tables['cooking']}
    items = {row['ClassId']: row for row in tables['item']}
    assert len(cooking) == len(tables['cooking']) and len(items) == len(tables['item'])
    selected_cooking = [dict(Id=row['Id'], Type=cooking[row['Id']]['Type']) for row in old['cooking']]
    selected_items = [dict(id=row['id'], type=items[row['id']]['ItemType']) for row in old['itemTypes']]
    cooking_types = {items[row['Id']]['ItemType'] for row in selected_cooking}
    assert len(cooking_types) == 1
    current = dict(manifest=source.version,
        playerHpRedDotThreshold=tables['game_settings']['PlayerHpRedDotThreshold'],
        cookingItemType=cooking_types.pop(), cooking=selected_cooking, itemTypes=selected_items)
    assert current.keys() == old.keys()
    assert all(type(current[key]) is type(value) for key, value in old.items())
    for category in ('cooking', 'itemTypes'):
        assert len(current[category]) == len(old[category])
        for previous, incoming in zip(old[category], current[category]):
            assert incoming.keys() == previous.keys()
            assert all(type(incoming[key]) is type(value) for key, value in previous.items())
    # The consumer's enum boundary must still identify the selected cooking type.
    assert current['cookingItemType'] == old['cookingItemType']
    changed = [key for key in old if key != 'manifest' and current[key] != old[key]]
    source_files = []
    for name in constructors.sources:
        path = code / 'common-source/Common' / (name + '.cs')
        if not path.is_file():
            path = code / 'common-source/Common.LubanGen' / (name + '.cs')
        assert path.is_file(), name
        source_files.append(path)
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    source.verify_code_files(source_files)
    for name in ('official-source.json', 'scripts/official_tables.py', 'scripts/current_native_apk.py'):
        inputs[name] = sha((ROOT / name).read_bytes())
    payload = old_raw.replace(old['manifest'].encode(), source.version.encode()) if not changed else (json.dumps(current, ensure_ascii=False, indent=2) + '\n').encode()
    if changed and b'\r\n' in old_raw: payload = payload.replace(b'\n', b'\r\n')
    assert json.loads(payload) == current
    meta = (ROOT / (TARGET + '.meta')).read_bytes()
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    assert (ROOT / TARGET).read_bytes() == old_raw
    backup = work / 'preimage.json'
    assert not backup.exists()
    backup.write_bytes(old_raw)
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=[dict(path=TARGET, sha256=sha(payload), previous_sha256=sha(old_raw), meta_sha256=sha(meta))],
        configuration=sources, changed_fields=changed,
        selection=dict(cooking_ids=[row['Id'] for row in selected_cooking], item_ids=[row['id'] for row in selected_items]),
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
        operation='Read current native game settings, cooking and item tables using authenticated current official constructors. Replace only the existing health HUD threshold and existing ordered cooking/item-type rows. Preserve JSON field types, row identities, paths and Unity metadata; do not add newly introduced or unused rows. The cooking enum boundary remains compatible. No runtime code migration or unused resource conversion. Same format: no runtime validation.')
    (ROOT / TARGET).write_bytes(payload)
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Updated current health HUD configuration:', len(selected_cooking), 'existing cooking rows,', len(selected_items), 'existing item rows; changed fields:', changed, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    refresh(parser.parse_args().work)
