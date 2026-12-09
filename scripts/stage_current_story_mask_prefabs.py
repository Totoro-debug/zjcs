"""Stage only the two installed story masks against their complete current graphs."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import subprocess
from types import SimpleNamespace

import requests
import yaml

from bind_current_884_shifted_ui_prefabs import canonical
from bind_current_reindexed_control_subtrees import exact_numbers
from bind_current_unchanged_map14_prefab_graphs import graph
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import records, sha
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource
from prepare_current_partner_native import documents
from stage_current_partner_detail_window_prefab import PrefabDumper

HISTORY = 'assets/reference/official-map/story-mask-native-source-manifest.json'
RECEIPT = 'assets/reference/official-map/current-story-mask-prefabs-source-manifest.json'
PREFIX = 'unity/Assets/Official/StoryUI/Mask/Resources/StoryUI/Mask/'


def stage(work, selection_work):
    assert work.parent == ROOT / 'output/validation'
    assert selection_work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(name):
        assert name not in dirty, ('Concurrent edit', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw

    source = OfficialSource()
    history = json.loads(read(HISTORY))
    selection = json.loads((selection_work / 'resource-source-selection.json').read_bytes())
    lookup = json.loads((selection_work / 'guid-paths.json').read_bytes())
    covered = {r['path']: r['proofs'] for r in selection['covered']}
    assert selection['manifest'] == source.version and history['manifest'] == '884_156692'
    original = history['prefabs'][0]['originalSource']
    path = work / (original['bundle_hash'] + '.bundle')
    url = 'https://zhangjcsdl.leiting.com/patch/202610291150884/Android/DefaultPackage/' + path.name
    if not path.exists():
        response = requests.get(url, timeout=(15, 60))
        response.raise_for_status()
        path.write_bytes(response.content)
    bundle = path.read_bytes()
    assert sha(bundle) == original['raw_sha256'] and len(bundle) == original['raw_size']
    assert hashlib.md5(bundle).hexdigest() == original['bundle_hash']
    old = UnityPy.load(Apk.decode(bundle))
    small = work / 'story-mask-raw-only'
    small.mkdir(exist_ok=True)
    old.path = str(small)
    code = json.loads(read((source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, row in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT).as_posix())) == row['decoded_sha256']
    assert sha(read((source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix())) == code['metadata_sha256']
    schemas = CurrentSchemas(managed)
    outputs, comparisons, dependencies, owners = [], [], {}, {}
    script_guids = {r['pointer']['guid'] for r in history['scripts'].values()}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
        current = {str(o.path_id): o for o in apk.objects(original['bundle'])}
        previous = {str(o.path_id): o for o in old.objects}
        for record in history['prefabs']:
            target = PREFIX + record['name'] + '.prefab'
            raw, meta = read(target), read(target + '.meta')
            assert sha(raw) == history['installed'][target]
            assert sha(meta) == history['installed'][target + '.meta']
            a, b = previous[record['originalSource']['path_id']], current[record['originalSource']['path_id']]
            assert record['originalRoot'].lower() == a.assets_file.name.lower() + ':' + str(a.path_id)
            assert a.assets_file.name.lower() == b.assets_file.name.lower()
            before, after = graph(a), graph(b)
            removed, added = set(before) - set(after), set(after) - set(before)
            assert not added
            assert len(removed) == (2 if record['name'] == 'Mask' else 0)
            local = documents(raw.decode('utf-8-sig'))
            roots = [key for key, value in local.items() if 'GameObject' in value and
                     any('m_Father' in body and not body['m_Father']['fileID'] and body['m_GameObject']['fileID'] == key
                         for doc in local.values() for body in doc.values())]
            root, = roots
            mapping = {}

            def visit(obj, local_id):
                go = obj.read()
                body = local[local_id]['GameObject']
                assert go.m_Name == body['m_Name']
                mapping[str(obj.path_id)] = local_id
                components = [p.component.deref() for p in go.m_Component]
                installed = [p['component']['fileID'] for p in body['m_Component']]
                assert len(components) == len(installed)
                for component, key in zip(components, installed):
                    assert component.type.name == next(iter(local[key]))
                    assert str(component.path_id) not in mapping
                    mapping[str(component.path_id)] = key
                transform = components[0].read()
                children = local[installed[0]][components[0].type.name]['m_Children']
                assert len(transform.m_Children) == len(children)
                for child, key in zip(transform.m_Children, children):
                    visit(child.read().m_GameObject.deref(), next(iter(local[key['fileID']].values()))['m_GameObject']['fileID'])

            visit(a, root)
            assert set(mapping) == set(before) and set(mapping.values()) == set(local)
            updated = copy.deepcopy(local)
            removals = []
            for pid in removed:
                component = local[mapping[pid]]['MonoBehaviour']
                name, = [name for name, binding in history['scripts'].items()
                         if binding['pointer']['guid'] == component['m_Script']['guid']]
                assert name in {'UIBloomGroup', 'UIBloomBuiltInGroupRegister'}
                assert component['m_GameObject']['fileID'] == root
                removals.append(dict(source_id=pid, local_id=mapping[pid], script=name, previous_sha256=before[pid]['sha256']))
                del updated[mapping[pid]]
            if removed:
                assert {r['script'] for r in removals} == {'UIBloomGroup', 'UIBloomBuiltInGroupRegister'}
                updated[root]['GameObject']['m_Component'] = [p for p in updated[root]['GameObject']['m_Component']
                    if p['component']['fileID'] not in {mapping[pid] for pid in removed}]
            objects = []
            old_external, new_external = [r.path for r in a.assets_file.externals], [r.path for r in b.assets_file.externals]
            for pid in sorted(after):
                left_obj, right_obj = previous[pid], current[pid]
                assert left_obj.type.name == right_obj.type.name
                if right_obj.type.name == 'MonoBehaviour':
                    left = schemas.read(SimpleNamespace(assets_file=left_obj.assets_file, read=right_obj.read, read_typetree=left_obj.read_typetree))
                    right = schemas.read(right_obj)
                else:
                    left, right = left_obj.read_typetree(check_read=True), right_obj.read_typetree(check_read=True)
                if pid == str(a.path_id) and removed:
                    left['m_Component'] = [pair for pair in left['m_Component'] if str(pair['component']['m_PathID']) not in removed]
                x, y = exact_numbers(canonical(left, old_external)), exact_numbers(canonical(right, new_external))
                assert x == y, ('Native field changed outside the two removed components', record['name'], pid)
                objects.append(dict(source_id=pid, local_id=mapping[pid], type=right_obj.type.name,
                    previous_sha256=sha(left_obj.get_raw_data()), sha256=sha(right_obj.get_raw_data()),
                    fields_sha256=sha(json.dumps(y, sort_keys=True).encode())))
            sections = []
            for match in re.finditer(rb'(?ms)^--- !u!(\d+) &(-?\d+)\r?\n.*?(?=^--- !u!|\Z)', raw):
                key = int(match[2])
                if key not in updated:
                    continue
                if updated[key] == local[key]:
                    sections.append(match[0])
                else:
                    body = yaml.dump(updated[key], Dumper=PrefabDumper, allow_unicode=True, sort_keys=False, width=1000000)
                    sections.append(b'--- !u!' + match[1] + b' &' + match[2] + b'\n' + body.encode())
            candidate = raw[:raw.index(b'--- !u!')] + b''.join(sections)
            assert documents(candidate.decode('utf-8-sig')) == updated and len(updated) == len(after)
            for pid in removed:
                assert not re.search(rb'fileID: ' + str(mapping[pid]).encode() + rb'\b', candidate)
            for guid in set(re.findall(rb'guid:\s*([0-9a-f]{32})', candidate)):
                guid = guid.decode()
                if guid in script_guids or guid in {'0000000000000000f000000000000000', '0000000000000000e000000000000000'}:
                    continue
                name, = lookup[guid]
                payload, metadata = read(name), read(name + '.meta')
                selected = None
                for proof in covered[name]:
                    if proof['manifest'] != source.version or proof['sha256'] not in {sha(payload), sha(payload.replace(b'\r\n', b'\n'))}:
                        continue
                    owner = proof['receipt']
                    if owner not in owners:
                        owner_raw = read(owner)
                        assert sha(owner_raw) == selection['receipts'][owner]
                        owners[owner] = set(records(json.loads(owner_raw)))
                    assert (name, proof['sha256'], source.version, proof['pointer'], proof.get('meta_sha256')) in owners[owner]
                    if proof.get('meta_sha256'):
                        assert sha(metadata) == proof['meta_sha256']
                    selected = proof
                    break
                assert selected, ('Missing complete current dependency proof', name)
                dependencies[name] = dict(path=name, sha256=sha(payload), meta_sha256=sha(metadata), proof=selected)
            staged = work / ('current-story-' + record['name'] + '.prefab')
            staged.write_bytes(candidate)
            outputs.append(dict(path=target, previous_sha256=sha(raw), sha256=sha(candidate), meta_sha256=sha(meta),
                staged=staged.relative_to(ROOT).as_posix(), format_changed=bool(removed)))
            comparisons.append(dict(name=record['name'], historical_source=record['originalSource'], current_source=apk.provenance(b),
                before_objects=len(before), after_objects=len(after), removed_components=removals, objects=objects))
    for name in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix(), 'scripts/current_component_schemas.py',
                 'scripts/current_native_apk.py', 'scripts/prepare_current_partner_native.py',
                 'scripts/bind_current_884_shifted_ui_prefabs.py', 'scripts/bind_current_reindexed_control_subtrees.py',
                 'scripts/bind_current_unchanged_map14_prefab_graphs.py', 'scripts/stage_current_partner_detail_window_prefab.py'):
        read(name)
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        dependencies=list(dependencies.values()), comparison=comparisons, historical_bundle_url=url,
        format_changed=True, installed=False,
        operation='Compare every current typed field and canonical serialized reference with the authenticated historical native graphs. StoryMask is unchanged. Mask removes only the native root UIBloomGroup and UIBloomBuiltInGroupRegister. Preserve every remaining installed field, object ID, adapter and GUID. Existing art dependencies have complete current source proofs; no unused resources are converted. Validate the changed Mask before installation.')
    (work / 'story-mask-prefabs-plan.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf-8', newline='\n')
    print('Staged current story masks: StoryMask 38 -> 38; Mask 65 -> 63.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--selection-work', type=Path, required=True)
    args = parser.parse_args()
    stage(args.work.resolve(), args.selection_work.resolve())
