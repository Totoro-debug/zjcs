"""Stage the current player attachment hierarchy and its added sorting group."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from bind_current_map14_environment_prefabs import pointers
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource
from refresh_current_home_tip_source_objects import encode, sha

HISTORY = 'assets/reference/battle-animation/player-attachments-source-manifest.json'
TARGET = 'unity/Assets/Game/Resources/Combat/player-attachments.json'
ADAPTER = 'unity/Assets/Game/Runtime/Offline/ProfessionUI/ProfessionNativeBattlePlayerAttachments.cs'
BUNDLE = 'defaultpackage_assets_prefabs_ecentity_fight_fightcharacter_3100.bundle'
CHANGED_GAMEOBJECT = '-8211715200056364490'
SORTING_GROUP = '-5545844699243810250'


def stage(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'player-attachments-current-stage'
    assert not folder.exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        data = (ROOT / path).read_bytes()
        inputs[path] = sha(data)
        return data

    source = OfficialSource()
    history = json.loads(read(HISTORY))
    assert history['manifest'] == '884_156692' and len(history['originals']) == 145
    before, meta, adapter, adapter_meta = read(TARGET), read(TARGET + '.meta'), read(ADAPTER), read(ADAPTER + '.meta')
    assert sha(before) == history['output']['sha256'] and sha(meta) == history['metadata']['sha256']
    assert sha(read('scripts/prepare_battle_player_attachments.py')) == history['generator_sha256']
    payload = json.loads(before)
    assert payload['manifest'] == history['manifest'] and payload['entityId'] == 3100
    previous_source = history['originals'][0]['source']
    assert previous_source['bundle'] == BUNDLE and previous_source['manifest'] == history['manifest']
    raw = (work / 'grid-motion-884-inputs' / (previous_source['bundle_hash'] + '.bundle')).read_bytes()
    assert len(raw) == previous_source['bundle_size'] and sha(raw) == previous_source['bundle_sha256']
    assert hashlib.md5(raw).hexdigest() == previous_source['bundle_hash']
    old_env = UnityPy.load(Apk.decode(raw))
    old_objects = {str(o.path_id): o for o in old_env.objects}
    code_path = (source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()
    code = json.loads(read(code_path))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, record in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT).as_posix())) == record['decoded_sha256']
    metadata = (source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix()
    assert sha(read(metadata)) == code['metadata_sha256']
    tags = read('unity/ProjectSettings/TagManager.asset')
    assert b'  - name: "UI"\n    uniqueID: 3676197599\n' in tags.replace(b'\r\n', b'\n')
    schemas = CurrentSchemas(managed)
    objects = []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        assert sha(read(union['path'])) == union['sha256']
        current_objects = {str(o.path_id): o for o in apk.objects(BUNDLE)}
        component = current_objects[SORTING_GROUP]
        assert component.type.name == 'SortingGroup'
        fields = component.read_typetree(check_read=True)
        assert fields == dict(m_GameObject=dict(m_FileID=0, m_PathID=int(CHANGED_GAMEOBJECT)), m_Enabled=1,
                              m_SortingLayerID=-618769697, m_SortingLayer=22, m_SortingOrder=0, m_SortAtRoot=False)
        changed = 0
        for row in history['originals']:
            previous = row['source']
            assert previous['manifest'] == history['manifest'] and previous['bundle_hash'] == previous_source['bundle_hash']
            original, current = old_objects[previous['path_id']], current_objects[previous['path_id']]
            assert original.type == current.type and original.assets_file.version == current.assets_file.version
            assert original.assets_file.name.lower() == current.assets_file.name.lower()
            assert sha(original.get_raw_data()) == row['sha256']
            if previous['path_id'] == CHANGED_GAMEOBJECT:
                assert original.type.name == 'GameObject'
                a, b = original.read_typetree(check_read=True), current.read_typetree(check_read=True)
                ac, bc = a.pop('m_Component'), b.pop('m_Component')
                assert a == b and bc == ac + [dict(component=dict(m_FileID=0, m_PathID=int(SORTING_GROUP)))]
                changed += 1
            else:
                assert original.get_raw_data() == current.get_raw_data()
                current_fields = schemas.read(current) if current.type.name == 'MonoBehaviour' else current.read_typetree(check_read=True)
                old_external = [x.path.lower() for x in original.assets_file.externals]
                current_external = [x.path.lower() for x in current.assets_file.externals]
                for _, pointer in pointers(current_fields):
                    if pointer['m_FileID']:
                        assert old_external[pointer['m_FileID'] - 1] == current_external[pointer['m_FileID'] - 1]
            objects.append(dict(historical_source=previous, historical_sha256=row['sha256'],
                                source=apk.provenance(current), object_sha256=sha(current.get_raw_data())))
        assert changed == 1
        game_key = component.assets_file.name + ':' + CHANGED_GAMEOBJECT
        selected, = [row for row in payload['nodes'] if row['gameObjectKey'].lower() == game_key.lower()]
        assert selected['path'] == '3100_view/ui/StatusContent' and selected['components'] == []
        selected['components'].append(dict(type='SortingGroup', sourceKey=component.assets_file.name + ':' + SORTING_GROUP,
                                           fields=fields, references={'/m_GameObject': dict(sourceKey=game_key, type='GameObject')}))
        component_proof = dict(source=apk.provenance(component), object_sha256=sha(component.get_raw_data()), fields=fields)
    payload['manifest'] = source.version
    updated = (json.dumps(payload, ensure_ascii=False, indent=2) + '\n').encode('utf8')
    marker = b'data["manifest"], "884_156692"'
    assert adapter.count(marker) == 1
    updated_adapter = adapter.replace(marker, b'data["manifest"], "911_156995"')
    marker = b'                if (Equals(component["type"], "AttachAgent"))'
    replacement = b'''                if (Equals(component["type"], "SortingGroup"))
                {
                    if (go.GetComponent<UnityEngine.Rendering.SortingGroup>())
                        throw new InvalidOperationException("Original sorting group already exists.");
                    var sorting = go.AddComponent<UnityEngine.Rendering.SortingGroup>();
                    sorting.sortingLayerID = Convert.ToInt32(fields["m_SortingLayerID"]);
                    sorting.sortingOrder = Convert.ToInt32(fields["m_SortingOrder"]);
                    sorting.sortAtRoot = Flag(fields, "m_SortAtRoot");
                    sorting.enabled = Flag(fields, "m_Enabled");
                }
                else if (Equals(component["type"], "AttachAgent"))'''
    assert updated_adapter.count(marker) == 1
    updated_adapter = updated_adapter.replace(marker, replacement)
    for path in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/current_component_schemas.py',
                 'scripts/official_unity_schema.py', 'scripts/official_apk.py', 'scripts/bind_current_map14_environment_prefabs.py'):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    folder.mkdir()
    (folder / 'player-attachments.json').write_bytes(updated)
    (folder / 'ProfessionNativeBattlePlayerAttachments.cs').write_bytes(updated_adapter)
    plan = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
                historical_bundle=dict(source=previous_source, sha256=sha(raw), bytes=len(raw)), native_objects=objects,
                added_component=component_proof, format_changed=True, installed=False,
                outputs=[dict(path=TARGET, previous_sha256=sha(before), sha256=sha(updated), meta_sha256=sha(meta)),
                         dict(path=ADAPTER, previous_sha256=sha(adapter), sha256=sha(updated_adapter), meta_sha256=sha(adapter_meta))],
                generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
                operation='Stage the existing player attachment hierarchy with its current StatusContent sorting group. Unity compilation, actual battle rendering, interaction and save recovery are required before installation.')
    (folder / 'plan.json').write_bytes(encode(plan))
    print('Staged current player attachments and sorting group; runtime validation remains required.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--work', type=Path, required=True)
    stage(parser.parse_args().work)
