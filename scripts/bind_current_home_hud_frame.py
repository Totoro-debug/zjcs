"""Bind the already-installed home frame to its matching 911 source projection."""
import argparse
import collections
import hashlib
import json
import subprocess
from pathlib import Path

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_partner_native import documents
from prepare_home_hud_frame_native import HomeHudFrameBinding

HISTORY = 'assets/reference/home-hud-frame-native-source-manifest.json'
TARGET = 'unity/Assets/Official/Home/UI/HudFrame/HomeHudFrame.prefab'
RECEIPT = 'assets/reference/current-home-hud-frame-source-manifest.json'
DEPENDENCIES = {
    'unity/Assets/Official/Home/UI/ScreenFrame/Image/UI/Loading/ImgBg_loading_0.asset':
        'assets/reference/current-home-screen-images-source-manifest.json',
    'unity/Assets/Official/Home/UI/ScreenFrame/Converted/34302e790a07c4f2.asset':
        'assets/reference/current-home-screen-images-source-manifest.json',
    'unity/Assets/Official/Partners/UI/Card/Image/UI/Common/Common_Atlas/C_none_0.asset':
        'assets/reference/current-partner-panel-images-source-manifest.json',
    'unity/Assets/Official/Partners/UI/Card/Converted/65b73523b080e5e7.asset':
        'assets/reference/current-partner-atlas-duplicates-source-manifest.json',
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def paths(docs):
    games = {key: value['GameObject'] for key, value in docs.items() if 'GameObject' in value}
    transforms = {key: value.get('RectTransform', value.get('Transform')) for key, value in docs.items()
                  if 'RectTransform' in value or 'Transform' in value}
    result = collections.defaultdict(list)
    for key, game in games.items():
        matches = [transforms[row['component']['fileID']] for row in game['m_Component']
                   if row['component']['fileID'] in transforms]
        if len(matches) != 1:
            continue
        names = [game['m_Name']]
        parent = matches[0]['m_Father']['fileID']
        seen = set()
        while parent:
            if parent in seen or parent not in transforms:
                break
            seen.add(parent)
            transform = transforms[parent]
            owner = transform['m_GameObject']['fileID']
            if owner not in games:
                break
            names.insert(0, games[owner]['m_Name'])
            parent = transform['m_Father']['fileID']
        else:
            result['/'.join(names)].append(key)
    return result


class CurrentFrameBinding(HomeHudFrameBinding):
    def __init__(self, work, expected_paths):
        self.expected_paths = expected_paths
        super().__init__(work, allow_checkpoint=True)

    def frame_ids(self, docs):
        current = paths(docs)
        assert len(self.expected_paths) == 10
        assert all(len(current[path]) == 1 for path in self.expected_paths)
        return {current[path][0] for path in self.expected_paths}


def identify(docs):
    result = {}
    by_path = paths(docs)
    assert len(by_path) == 10 and all(len(values) == 1 for values in by_path.values())
    for path, values in by_path.items():
        key = values[0]
        result[key] = path + ':GameObject'
        counters = collections.Counter()
        for row in docs[key]['GameObject']['m_Component']:
            component = row['component']['fileID']
            kind, fields = next(iter(docs[component].items()))
            script = fields.get('m_Script', {}).get('guid') if kind == 'MonoBehaviour' else ''
            label = kind + (':' + script if script else '')
            counters[label] += 1
            result[component] = f'{path}:{label}:{counters[label]}'
    assert len(result) == len(docs) == 39 and len(set(result.values())) == len(result)
    return result


def canonical(value, ids, guid_map):
    if isinstance(value, dict):
        if set(value) == {'fileID'} and value['fileID']:
            return {'local': ids[value['fileID']]}
        return {key: guid_map.get(item, item) if key == 'guid' else canonical(item, ids, guid_map)
                for key, item in value.items()}
    if isinstance(value, list):
        return [canonical(item, ids, guid_map) for item in value]
    return value


def bind(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    marker = json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    assert not (ROOT / RECEIPT).exists()
    assert not any((work / name).exists() for name in
                   ('screen-native', 'frame-assets', 'home-hud-frame-native-source-manifest.json'))
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT)
                .decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent change', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    source = OfficialSource()
    assert source.version == '911_156995'
    history = json.loads(read(HISTORY))
    assert history['manifest'] == '884_156692'
    old_raw, meta = read(TARGET), read(TARGET + '.meta')
    expected = history['installed_output_sha256']
    assert expected[TARGET] in (sha(old_raw), sha(old_raw.replace(b'\r\n', b'\n')))
    assert expected[TARGET + '.meta'] in (sha(meta), sha(meta.replace(b'\r\n', b'\n')))
    old_docs = documents(old_raw.decode('utf-8-sig').replace('\r\n', '\n'))
    old_paths = paths(old_docs)
    assert len(old_paths) == 10 and all(len(value) == 1 for value in old_paths.values())
    CurrentFrameBinding(work, set(old_paths)).build()
    staged = json.loads((work / 'home-hud-frame-native-source-manifest.json').read_bytes())
    assert staged['manifest'] == source.version
    current_prefab = staged['native_recovery']['prefabs'][0]['originalSource']
    assert current_prefab['manifest'] == source.version
    assert current_prefab['bundle'] == 'defaultpackage_assets_prefabs_ui_main.bundle'
    assert current_prefab['path_id'] == history['native_recovery']['prefabs'][0]['originalSource']['path_id']
    new_raw = (work / 'frame-assets/HomeHudFrame.prefab').read_bytes()
    assert sha(new_raw) == staged['outputs']['HomeHudFrame.prefab']
    new_docs = documents(new_raw.decode('utf-8-sig').replace('\r\n', '\n'))

    # Native asset conversion generates scope-specific GUIDs. Both current
    # Sprite identities are already installed through their own 911 receipts.
    guid_map = {}
    sprite_identities = []
    for identity, old in history['objects'].items():
        if old['type'] != 'Sprite':
            continue
        current = staged['objects'][identity]
        assert current['type'] == 'Sprite' and current['original_sha256'] == old['original_sha256']
        guid_map[current['guid']] = old['guid']
        sprite_identities.append(identity)
    assert len(guid_map) == 2

    dependencies = []
    for path, receipt_path in DEPENDENCIES.items():
        proof = json.loads(read(receipt_path))
        assert proof['manifest'] == source.version
        rows = [row for row in proof['outputs'] if row.get('path') == path]
        assert len(rows) == 1
        raw, asset_meta = read(path), read(path + '.meta')
        assert sha(raw) == rows[0]['sha256'] and sha(asset_meta) == rows[0]['meta_sha256']
        sprite_rows = [row for row in proof.get('sprites', []) if row.get('path') == path]
        if sprite_rows:
            assert len(sprite_rows) == 1 and sprite_rows[0]['identity'].lower() in sprite_identities
            assert sprite_rows[0]['guid'] in guid_map.values()
            assert ('guid: ' + sprite_rows[0]['guid']).encode() in asset_meta
        dependencies.append(dict(path=path, sha256=sha(raw), meta_sha256=sha(asset_meta),
                                 receipt=receipt_path, receipt_sha256=inputs[receipt_path]))

    old_ids, new_ids = identify(old_docs), identify(new_docs)
    old_objects = {label: canonical(old_docs[key], old_ids, {}) for key, label in old_ids.items()}
    new_objects = {label: canonical(new_docs[key], new_ids, guid_map) for key, label in new_ids.items()}
    assert old_objects == new_objects, 'Current frame projection differs from the installed frame.'
    native = json.loads((work / 'screen-native/MainCanvas.json').read_bytes())
    selected = {int(value) for value in staged['selection']['objects']}
    assert selected == set(new_ids)
    source_ids = {key: value for key, value in native['objectMap'].items() if value in selected}
    assert len(source_ids) == len(selected)
    cache = source.prepared_path / 'native-conversion'
    with CurrentNativeApk(cache, source.version) as apk:
        objects = {obj.assets_file.name.lower() + ':' + str(obj.path_id): obj
                   for obj in apk.objects(current_prefab['bundle'])}
        assert all(key in objects for key in source_ids)
        original_objects = [dict(identity=key, type=objects[key].type.name,
                                 sha256=sha(objects[key].get_raw_data())) for key in sorted(source_ids)]
        union = apk.native_union_identity
        assert sha(read(union['path'])) == union['sha256']
    inputs['scripts/prepare_home_hud_frame_native.py'] = sha(
        (ROOT / 'scripts/prepare_home_hud_frame_native.py').read_bytes())
    read('scripts/prepare_current_partner_native.py')
    read('scripts/prepare_partner_card_native.py')
    read('scripts/prepare_home_screen_native.py')
    read('scripts/bind_current_home_hud_frame.py')
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, ('Changed during binding', path)
    receipt = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
                   historical_receipt=HISTORY, current_source=current_prefab,
                   original_objects=original_objects, paths=sorted(old_paths),
                   sprite_identities=sorted(sprite_identities), dependencies=dependencies,
                   output=dict(path=TARGET, sha256=sha(old_raw), meta_sha256=sha(meta)),
                   format='The current official projection has the same components, fields and references; '
                          'retain existing local IDs and already-current Sprite GUIDs.')
    (ROOT / RECEIPT).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n',
                                encoding='utf8', newline='\n')
    print('Bound current home frame:', len(original_objects), 'original objects,', len(dependencies), 'existing dependencies')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    bind(parser.parse_args().work)
