"""Bind existing Map14 story locations and registration tags to the current source."""
import hashlib
import json
import os
import subprocess
from pathlib import Path

from current_component_schemas import CurrentSchemas
from official_apk import Apk, ROOT

DATA = 'unity/Assets/Game/Resources/Map14/story-spatial.json'
LOADER = 'unity/Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.StorySpatial.cs'
RECEIPT = 'assets/reference/official-map/current-map14-story-spatial-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def clean():
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT)
                .decode().split('\0'))
    for path in (DATA, DATA + '.meta', LOADER): assert path not in dirty, path


def bind():
    clean()
    assert not (ROOT / RECEIPT).exists()
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip()
    old_raw, loader_raw = (ROOT / DATA).read_bytes(), (ROOT / LOADER).read_bytes()
    meta = sha((ROOT / (DATA + '.meta')).read_bytes())
    old = json.loads(old_raw)
    assert old['manifest'] == '871_156598' and old['mapClassId'] == 14 and len(old['Entities']) == 158
    os.environ['PATH'] = 'D:/Tool/Unity/Editor/Data/NetCoreRuntime' + os.pathsep + os.environ.get('PATH', '')
    schemas, records, sources = CurrentSchemas(), [], []
    with Apk.current() as apk:
        assert apk.version == '911_156995'
        index_obj = next(pointer.deref() for path, pointer in apk.container('config_ec')
                         if path.endswith('/index.g.txt'))
        index = json.loads(index_obj.read().m_Script)
        for row in old['Entities']:
            class_id = row['EntityClassId']
            directories = [key for key, values in index.items() if class_id in values]
            directory, = directories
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
            records.append(record)
            sources.append(source)
        settings_obj = apk.asset('scriptableconfig_modules_story', '/StorySettings.asset')
        settings = schemas.read(settings_obj)
        for key in ('GetEntityPosOffset', 'PlayerArroundRangeSize', 'PlayerTalkDistException'):
            assert settings[key] == old[key], key
        assert records == old['Entities']
        code_root = apk.source.prepared_path / 'official-code'
        code = apk.source.verify_code_files([code_root / 'client-source/MapEntityTag.cs',
            code_root / 'client-source/StoryNodeRegister.cs', code_root / 'common-source/StorySettings.cs'])
        apk_hash = apk.source.apk_sha256
        index_source = {'source': apk.provenance(index_obj), 'sha256': sha(index_obj.get_raw_data())}
        settings_source = {'source': apk.provenance(settings_obj), 'sha256': sha(settings_obj.get_raw_data())}
    assert old_raw.count(b'871_156598') == 1
    payload = old_raw.replace(b'871_156598', b'911_156995')
    before = b'(mapClassId == 11 ? "854_156383" : "871_156598")'
    after = b'(mapClassId == 14 ? "911_156995" : mapClassId == 11 ? "854_156383" : "871_156598")'
    assert loader_raw.count(before) == 1
    new_loader = loader_raw.replace(before, after)
    proof = {'manifest': '911_156995', 'apk_sha256': apk_hash, 'previous_head': head,
             'index': index_source, 'story_settings': settings_source, 'entities': sources,
             'schemas': schemas.records, 'official_code': code,
             'binding_tool': {'path': Path(__file__).relative_to(ROOT).as_posix(),
                              'sha256': sha(Path(__file__).read_bytes())},
             'operation': 'Bind the existing Map14 spatial records to current native prefabs and StorySettings; all projected fields match.',
             'meta_sha256': meta, 'previous_outputs': {DATA: sha(old_raw), LOADER: sha(loader_raw)},
             'outputs': {DATA: sha(payload), LOADER: sha(new_loader)}}
    receipt = (json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    clean()
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip() == head
    assert (ROOT / DATA).read_bytes() == old_raw and (ROOT / LOADER).read_bytes() == loader_raw
    assert sha((ROOT / (DATA + '.meta')).read_bytes()) == meta
    (ROOT / DATA).write_bytes(payload)
    (ROOT / LOADER).write_bytes(new_loader)
    (ROOT / RECEIPT).write_bytes(receipt)
    print('Bound 158 existing Map14 story spatial records to the current source.')


if __name__ == '__main__':
    bind()
