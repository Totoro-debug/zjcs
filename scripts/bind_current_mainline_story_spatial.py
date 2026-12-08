"""Bind the existing Map11–13 story spatial records to the current source."""
import hashlib
import json
import os
import subprocess
from pathlib import Path

from current_component_schemas import CurrentSchemas
from official_apk import Apk, ROOT

DATA = {i: f'unity/Assets/Official/World/Map/{i}/Resources/Map{i}/story-spatial.json' for i in (11, 12, 13)}
LOADER = 'unity/Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.StorySpatial.cs'
RECEIPT = 'assets/reference/official-map/current-mainline-story-spatial-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def clean():
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT)
                .decode().split('\0'))
    for path in (LOADER, *DATA.values(), *(p + '.meta' for p in DATA.values())): assert path not in dirty, path


def bind():
    clean()
    assert not (ROOT / RECEIPT).exists()
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip()
    originals = {i: (ROOT / path).read_bytes() for i, path in DATA.items()}
    old = {i: json.loads(raw) for i, raw in originals.items()}
    assert all(old[i]['manifest'] == ('854_156383' if i == 11 else '871_156598')
               and old[i]['mapClassId'] == i and len(old[i]['Entities']) == {11:113, 12:138, 13:150}[i]
               for i in DATA)
    metas = {path: sha((ROOT / (path + '.meta')).read_bytes()) for path in DATA.values()}
    loader_raw = (ROOT / LOADER).read_bytes()
    ids = sorted({row['EntityClassId'] for value in old.values() for row in value['Entities']})
    os.environ['PATH'] = 'D:/Tool/Unity/Editor/Data/NetCoreRuntime' + os.pathsep + os.environ.get('PATH', '')
    schemas, records, sources = CurrentSchemas(), {}, []
    with Apk.current() as apk:
        assert apk.version == '911_156995'
        index_obj = next(pointer.deref() for path, pointer in apk.container('config_ec')
                         if path.endswith('/index.g.txt'))
        index = json.loads(index_obj.read().m_Script)
        for class_id in ids:
            directory, = [key for key, values in index.items() if class_id in values]
            path = ('assets/prefabs/ecentity/' + directory + '/' + str(class_id) + '.prefab').lower()
            bundle_key = 'defaultpackage_' + path.replace('/', '_')
            bundles = sorted((name for name in apk.index if bundle_key.startswith(name.removesuffix('.bundle'))),
                             key=len, reverse=True)
            root = next(pointer.deref() for bundle in bundles for name, pointer in apk.container(bundle)
                        if name.lower() == path and pointer.type.name == 'GameObject')
            record = {'EntityClassId': class_id, 'TagType': 0, 'RegisterKeys': []}
            source = {'class_id': class_id, 'root': apk.provenance(root), 'components': []}
            for reference in root.read().m_Component:
                component = reference.component.deref()
                if component.type.name != 'MonoBehaviour': continue
                name = component.read(check_read=False).m_Script.read().m_ClassName
                if name not in ('MapEntityTag', 'StoryNodeRegister'): continue
                fields = schemas.read(component)
                source['components'].append({'class': name, 'source': apk.provenance(component),
                                             'sha256': sha(component.get_raw_data())})
                if name == 'MapEntityTag': record['TagType'] = fields['TagType']
                else:
                    assert len(fields['StoryNodeKeys']) == len(fields['StoryNodes'])
                    for key, target in zip(fields['StoryNodeKeys'], fields['StoryNodes']):
                        assert target == {'m_FileID': 0, 'm_PathID': root.path_id}
                        record['RegisterKeys'].append(key)
            records[class_id] = record
            sources.append(source)
        settings_obj = apk.asset('scriptableconfig_modules_story', '/StorySettings.asset')
        settings = schemas.read(settings_obj)
        for map_id, value in old.items():
            assert [records[row['EntityClassId']] for row in value['Entities']] == value['Entities'], map_id
            for key in ('GetEntityPosOffset', 'PlayerArroundRangeSize', 'PlayerTalkDistException'):
                assert settings[key] == value[key], (map_id, key)
        code_root = apk.source.prepared_path / 'official-code'
        code = apk.source.verify_code_files([code_root / 'client-source/MapEntityTag.cs',
            code_root / 'client-source/StoryNodeRegister.cs', code_root / 'common-source/StorySettings.cs'])
        apk_hash = apk.source.apk_sha256
        index_source = {'source': apk.provenance(index_obj), 'sha256': sha(index_obj.get_raw_data())}
        settings_source = {'source': apk.provenance(settings_obj), 'sha256': sha(settings_obj.get_raw_data())}
    payloads = {}
    for map_id, raw in originals.items():
        version = b'854_156383' if map_id == 11 else b'871_156598'
        assert raw.count(version) == 1
        payloads[DATA[map_id]] = raw.replace(version, b'911_156995')
    before = b'(mapClassId == 14 ? "911_156995" : mapClassId == 11 ? "854_156383" : "871_156598")'
    after = b'(mapClassId >= 11 && mapClassId <= 14 ? "911_156995" : "871_156598")'
    assert loader_raw.count(before) == 1
    new_loader = loader_raw.replace(before, after)
    proof = {'manifest': '911_156995', 'apk_sha256': apk_hash, 'previous_head': head,
             'index': index_source, 'story_settings': settings_source, 'entities': sources,
             'schemas': schemas.records, 'official_code': code,
             'binding_tool': {'path': Path(__file__).relative_to(ROOT).as_posix(),
                              'sha256': sha(Path(__file__).read_bytes())},
             'operation': 'Bind existing Map11–13 spatial records to current native prefabs and StorySettings; all projected fields match.',
             'meta_sha256': metas,
             'previous_outputs': {**{DATA[i]: sha(raw) for i, raw in originals.items()}, LOADER: sha(loader_raw)},
             'outputs': {**{path: sha(raw) for path, raw in payloads.items()}, LOADER: sha(new_loader)}}
    receipt = (json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    clean()
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip() == head
    for map_id, raw in originals.items(): assert (ROOT / DATA[map_id]).read_bytes() == raw
    assert (ROOT / LOADER).read_bytes() == loader_raw
    for path, digest in metas.items(): assert sha((ROOT / (path + '.meta')).read_bytes()) == digest
    for path, raw in payloads.items(): (ROOT / path).write_bytes(raw)
    (ROOT / LOADER).write_bytes(new_loader)
    (ROOT / RECEIPT).write_bytes(receipt)
    print('Bound existing Map11–13 story spatial records to the current source.')


if __name__ == '__main__':
    bind()
