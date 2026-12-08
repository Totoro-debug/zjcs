"""Compare the complete native hierarchies of the two installed Map16 playables."""
import argparse
import json
from pathlib import Path
import subprocess
from collections import Counter

from official_source import ROOT, OfficialSource
from official_apk import Apk, UnityPy
from current_native_apk import CurrentNativeApk
from bind_current_unchanged_map14_prefab_graphs import graph
from prepare_unity_map16_story_playable_prefabs import pointer_identity, object_reader, sha
from prepare_unity_map10_battle_data import json_bytes

HISTORY = 'assets/reference/official-map/map16-native-story-playables-source-manifest.json'


def stage(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))['repository']).resolve() == ROOT
    official = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty or path == Path(__file__).relative_to(ROOT).as_posix(), ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    assert history['manifest'] == '884_156692' and history['mapClassId'] == 16
    story_path = 'unity/Assets/Official/World/Map/16/Source/story-source.json'
    story_receipt = json.loads(read('assets/reference/official-map/current-map16-story-source-manifest.json'))
    stories = json.loads(read(story_path))
    assert inputs[story_path] == next(row['sha256'] for row in story_receipt['outputs'] if row['path'] == story_path)
    def refs(value):
        if isinstance(value, dict):
            if value.get('mAssetGuid'):
                yield value['mAssetGuid']
            for child in value.values():
                yield from refs(child)
        elif isinstance(value, list):
            for child in value:
                yield from refs(child)
    assert set(refs(stories['graphs'])) == {row['official_guid'] for row in history['official_assets']}
    items = []
    with CurrentNativeApk(official.prepared_path / 'native-conversion', official.version) as apk:
        read_object = object_reader(apk)
        union = apk.native_union_identity
        assert sha(read(union['path'])) == union['sha256']
        for row in history['official_assets']:
            origin = row['official_source']
            bundle_path = '.tools/source-packages/cloud/DefaultPackage/' + origin['bundle_hash'] + '.bundle'
            raw = read(bundle_path)
            assert sha(raw) == origin['bundle_sha256']
            env = UnityPy.load(Apk.decode(raw))
            old, = [obj for obj in env.objects if str(obj.path_id) == origin['path_id']]
            assert sha(old.get_raw_data()) == row['root_payload_sha256']
            new = apk.asset(row['official_asset']['bundle'], row['official_asset']['path'])
            before, after = graph(old), graph(new)
            old_external = [entry.path for entry in old.assets_file.externals]
            new_external = [entry.path for entry in new.assets_file.externals]
            old_kinds = Counter(record['type'] for record in before.values())
            new_kinds = Counter(record['type'] for record in after.values())
            assert dict(old_kinds) == row['hierarchy_counts']
            assert dict(new_kinds) == dict(old_kinds)
            print(row['official_asset']['path'], 'same graph:', before == after, 'same external:', old_external == new_external, flush=True)
            # Do not dereference external pointers through the standalone old
            # environment. Its dependencies are pinned by the historical receipt;
            # read current objects explicitly through the verified CAB registry.
            current_materials, current_meshes = {}, {}
            for identity, record in after.items():
                if record['type'] != 'ParticleSystemRenderer':
                    continue
                renderer = new.assets_file.objects[int(identity)]
                fields = renderer.read_typetree(check_read=True)
                for pointer in fields['m_Materials']:
                    if pointer['m_PathID']:
                        key = pointer_identity(pointer, renderer)
                        current_materials[key] = read_object(*key)
                pointer = fields.get('m_Mesh')
                if pointer and pointer['m_PathID']:
                    key = pointer_identity(pointer, renderer)
                    current_meshes[key] = read_object(*key)
            output = row['output']['path']
            assert sha(read(output)) == row['output']['sha256']
            assert sha(read(output + '.meta')) == row['output_meta']['sha256']
            items.append(dict(path=output, original_path=row['official_asset']['path'], official_guid=row['official_guid'],
                sha256=inputs[output], meta_sha256=inputs[output + '.meta'], historical_source=origin,
                current_source=apk.provenance(new), old_graph=before, current_graph=after,
                old_external=old_external, current_external=new_external,
                changed_objects=[key for key in sorted(set(before) | set(after)) if before.get(key) != after.get(key)],
                same_graph=before == after, same_external_table=old_external == new_external,
                old_materials=[dict(identity=material['identity'], sha256=material['payload_sha256']) for material in row['materials']],
                current_materials=[dict(cab=key[0], path_id=key[1], sha256=sha(obj.get_raw_data())) for key, obj in current_materials.items()],
                old_meshes=[dict(identity=mesh['identity'], sha256=mesh['payload_sha256']) for mesh in row['meshes']],
                current_meshes=[dict(cab=key[0], path_id=key[1], sha256=sha(obj.get_raw_data())) for key, obj in current_meshes.items()]))
    for name in ('official-source.json', 'scripts/stage_current_map16_story_playable_graphs.py',
                 'scripts/prepare_unity_map16_story_playable_prefabs.py', 'scripts/bind_current_unchanged_map14_prefab_graphs.py'):
        read(name)
    folder = work / 'map16-story-playables-current'
    folder.mkdir(exist_ok=True)
    (folder / 'plan.json').write_bytes(json_bytes(dict(manifest=official.version, apk_sha256=official.apk_sha256,
        mapClassId=16, inputs=inputs, items=items, installed=False)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    stage(parser.parse_args().work.resolve())
