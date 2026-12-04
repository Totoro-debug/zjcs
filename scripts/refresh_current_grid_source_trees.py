"""Refresh only installed grid prefab source JSONs from the selected native APK."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_source import ROOT, OfficialSource
from finalize_current_grid_entity_assets import layout


DIRECTORY = 'unity/Assets/Official/Combat/GridItemSources'
HISTORY = 'assets/reference/battle-animation/grid-item-views-source-manifest.json'
PLAYBACK = 'assets/reference/battle-animation/current-grid-entity-assets-source-manifest.json'
RECEIPT = 'assets/reference/battle-animation/current-grid-item-source-trees-source-manifest.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def refresh(work, install=False):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    source = OfficialSource()
    cache = source.prepared_path / 'native-conversion'
    history = json.loads((ROOT / HISTORY).read_bytes())
    playback = json.loads((ROOT / PLAYBACK).read_bytes())
    assert playback['manifest'] == source.version
    expected = {row['entity_id']: row for row in playback['managed_views']['registrations']}
    assert len(expected) == 41
    for row in playback['outputs']:
        assert sha(ROOT / row['path']) == row['sha256'], ('Current playback changed', row['path'])
    inputs = {HISTORY: sha(ROOT / HISTORY), PLAYBACK: sha(ROOT / PLAYBACK)}
    outputs, roots, objects = [], [], []
    schemas = CurrentSchemas(cache / 'inputs/Managed')
    selected = sorted(row['path'] for row in history['outputs']
        if row['path'].startswith(DIRECTORY + '/') and row['path'].endswith('-source.json'))
    assert len(selected) == 41
    with CurrentNativeApk(cache, source.version) as apk:
        for name in selected:
            target = ROOT / name
            before = target.read_bytes()
            old = json.loads(before)
            key = old['root']
            inputs[name] = hashlib.sha256(before).hexdigest()
            metadata = Path(name + '.meta')
            inputs[metadata.as_posix()] = sha(ROOT / metadata)
            bundle = expected[key]['source']['bundle']
            candidates = [obj for obj in apk.objects(bundle)
                if obj.type.name == 'GameObject' and obj.peek_name() == str(key)]
            root, = candidates
            nodes, seen = [], set()

            def record(obj):
                fields = schemas.read(obj) if obj.type.name == 'MonoBehaviour' else obj.read_typetree()
                row = dict(type=obj.type.name, source=apk.provenance(obj),
                    payload_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest(), fields=fields)
                if obj.type.name == 'MonoBehaviour':
                    script = obj.read(check_read=False).m_Script.read()
                    row['script'] = dict(assembly=script.m_AssemblyName,
                        namespace=script.m_Namespace, name=script.m_ClassName)
                    if script.m_ClassName == 'ECViewDriver':
                        assert row['source'] == expected[key]['source']
                        assert row['payload_sha256'] == expected[key]['object_sha256']
                        assert fields == expected[key]['fields'], ('Validated managed fields differ', key)
                objects.append(dict(type=row['type'], source=row['source'], payload_sha256=row['payload_sha256']))
                return row

            def visit(obj):
                identity = (obj.assets_file.name, obj.path_id)
                assert identity not in seen, ('Cyclic native hierarchy', key)
                seen.add(identity)
                go = obj.read(check_read=False)
                components = [ref.component.deref() for ref in go.m_Component]
                transform, = [component for component in components if component.type.name in ('Transform', 'RectTransform')]
                nodes.append(dict(game_object=record(obj), components=[record(component) for component in components]))
                for child in transform.read(check_read=False).m_Children:
                    visit(child.deref().read(check_read=False).m_GameObject.deref())

            visit(root)
            current = dict(manifest=source.version, root=key, nodes=nodes)
            assert len(nodes) == 2
            assert sum(component.get('script', {}).get('name') == 'ECViewDriver'
                for node in nodes for component in node['components']) == 1
            staged = work / 'staged' / name
            staged.parent.mkdir(parents=True, exist_ok=True)
            staged.write_text(json.dumps(current, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
            fields_before = [(node['game_object']['type'], layout(node['game_object']['fields']),
                [(component.get('script', {}).get('name', component['type']), layout(component['fields'])) for component in node['components']])
                for node in old['nodes']]
            fields_after = [(node['game_object']['type'], layout(node['game_object']['fields']),
                [(component.get('script', {}).get('name', component['type']), layout(component['fields'])) for component in node['components']])
                for node in nodes]
            outputs.append(dict(path=name, previous_sha256=inputs[name], sha256=sha(staged),
                meta_sha256=inputs[metadata.as_posix()], format_changed=fields_before != fields_after))
            roots.append(dict(id=key, source=apk.provenance(root), nodes=len(nodes),
                components=sum(len(node['components']) for node in nodes)))
            print('Current source tree:', key, 'nodes:', len(nodes), flush=True)
    receipt = dict(manifest=source.version, apk_sha256=source.apk_sha256, roots=roots, objects=objects,
        schemas=schemas.records, outputs=outputs,
        source_inputs={name: digest for name, digest in inputs.items() if not name.startswith('unity/')},
        validated_playback_source=dict(path=PLAYBACK, sha256=inputs[PLAYBACK]),
        format_validation='Validate every node/component tree and its managed fields against the exact current native objects and the already validated grid playback source. The corresponding runtime prefabs retain their verified payload hashes.',
        tools=[dict(path=name, sha256=sha(ROOT / name)) for name in (
            'scripts/refresh_current_grid_source_trees.py', 'scripts/current_component_schemas.py')],
        operation='Refresh the complete native records in the existing 41 source JSON files only. Preserve all node/component fields and native pointers; keep Unity asset identities and the installed selection unchanged.')
    (work / 'source-trees-plan.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    if install:
        for name, digest in inputs.items():
            assert sha(ROOT / name) == digest, ('Concurrent input change', name)
        for row in outputs:
            backup = work / 'installed-preimages' / row['path']
            assert not backup.exists()
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / row['path'], backup)
            assert sha(backup) == row['previous_sha256']
            shutil.copy2(work / 'staged' / row['path'], ROOT / row['path'])
            actual = json.loads((ROOT / row['path']).read_bytes())
            assert actual['manifest'] == source.version and actual['root'] in expected and len(actual['nodes']) == 2
            assert sha(ROOT / row['path']) == row['sha256']
            assert sha(ROOT / (row['path'] + '.meta')) == row['meta_sha256']
        (ROOT / RECEIPT).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Source trees:', len(outputs), 'changed formats:', sum(row['format_changed'] for row in outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    refresh(args.work, args.install)
