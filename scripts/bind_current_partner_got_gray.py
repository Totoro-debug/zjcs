"""Bind the installed dialogue reward attachment to its complete current native graph."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from official_source import ROOT, OfficialSource
from official_apk import Apk, UnityPy
from current_native_apk import CurrentNativeApk
from current_component_schemas import CurrentSchemas
from bind_current_region_label_graphs import pointers
from official_manifest import read_asset_manifest
from inventory_resource_source_versions import records
from bind_current_unchanged_map14_prefab_graphs import graph
from prepare_unity_map16_battle_data import sha
from prepare_unity_map10_battle_data import json_bytes

HISTORY = 'assets/reference/partner-dialogue-reward-assets-source-manifest.json'
TARGET = 'unity/Assets/Official/Partners/UI/DialoguePlayback/Rewards/Attachments/GotGrayObj.prefab'
RECEIPT = 'assets/reference/current-partner-got-gray-prefab-source-manifest.json'


def stage(work, selection_path):
    assert work.parent == ROOT / 'output/validation' and selection_path.is_relative_to(ROOT / 'output/validation')
    assert Path(json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))['repository']).resolve() == ROOT
    source, old_source = OfficialSource(), OfficialSource('884_156692')
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs = {}
    def read(name):
        assert name not in dirty or name == Path(__file__).relative_to(ROOT).as_posix(), ('Concurrent edit', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw
    history = json.loads(read(HISTORY))
    assert history['manifest'] == old_source.version
    original = history['got_gray_attachment']['record']
    old_manifest_raw = old_source.manifest_bytes('DefaultPackage')
    bundle, = [row for row in old_source.manifest('DefaultPackage')['bundles'] if row['name'] == original['bundle']]
    bundle_path = old_source.cloud_path / 'DefaultPackage' / bundle['file']
    old_raw = read(bundle_path.relative_to(ROOT).as_posix())
    assert len(old_raw) == bundle['size'] and hashlib.md5(old_raw).hexdigest() == bundle['hash']
    env = UnityPy.load(Apk.decode(old_raw))
    # Environment.container also resolves every unrelated preload dependency.
    # Read only this explicit asset-container entry from the verified bundle.
    references = [info.asset for obj in env.objects if obj.type.name == 'AssetBundle'
                  for path, info in obj.read().m_Container if path.casefold() == original['path'].casefold()]
    reference, = references
    assert reference.file_id == 0
    old, = [obj for obj in env.objects if obj.type.name == 'GameObject' and obj.path_id == reference.path_id]
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        manifest_raw = source.manifest_bytes('DefaultPackage', apk.archive)
        asset, = [row for row in read_asset_manifest(manifest_raw) if row['guid'] == original['guid']]
        assert asset['path'] == original['path']
        current = apk.asset(asset['bundle'], asset['path'])
        before, after = graph(old), graph(current)
        old_external = [row.path for row in old.assets_file.externals]
        current_external = [row.path for row in current.assets_file.externals]
        folder = work / 'got-gray-current'
        folder.mkdir(exist_ok=True)
        (folder / 'comparison.json').write_bytes(json_bytes(dict(old_graph=before, current_graph=after,
            old_external=old_external, current_external=current_external,
            changed_objects=[key for key in sorted(set(before) | set(after)) if before.get(key) != after.get(key)])))
        assert before == after and len(old_external) == len(current_external), 'Attachment format/fields changed; review and validate before installation'
        changed_slots = [index + 1 for index, (a, b) in enumerate(zip(old_external, current_external)) if a != b]
        schemas, schema_inputs = None, {}
        used_slots = set()
        if changed_slots:
            code_path = source.prepared_path / 'code-manifest.json'
            code = json.loads(read(code_path.relative_to(ROOT).as_posix()))
            assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
            managed = source.prepared_path / 'native-conversion/inputs/Managed'
            for name, record in code['assemblies'].items():
                path = (managed / name).relative_to(ROOT).as_posix()
                digest = sha(read(path))
                assert digest == record['decoded_sha256']
                schema_inputs[path] = digest
            schemas = CurrentSchemas(managed)
            for identity, record in after.items():
                obj = current.assets_file.objects[int(identity)]
                fields = schemas.read(obj) if record['type'] == 'MonoBehaviour' else obj.read_typetree(check_read=True)
                used_slots.update(pointer['m_FileID'] for pointer in pointers(fields) if pointer['m_PathID'])
            assert not set(changed_slots) & used_slots, 'Changed external references require dependency migration'
        current_source = apk.provenance(current)
    raw, meta = read(TARGET), read(TARGET + '.meta')
    assert sha(raw) == history['outputs'][TARGET] and sha(meta) == history['outputs'][TARGET + '.meta']
    script_guids = set(re.findall(rb'm_Script: \{fileID: -?\d+, guid: ([a-f0-9]{32})', raw))
    dependencies = set(re.findall(rb'guid: ([a-f0-9]{32})', raw)) - script_guids
    selection = json.loads(selection_path.read_bytes())
    assert selection['manifest'] == source.version
    covered = {row['path']: row for row in selection['covered']}
    proof_cache, bindings = {}, []
    for value in sorted(dependencies):
        result = subprocess.check_output(['rg', '-l', '-F', 'guid: ' + value.decode(), 'unity/Assets', '--glob', '*.meta']).decode().splitlines()
        paths = [Path(name[:-5]).as_posix() for name in result if re.search(rb'(?m)^guid: ([a-f0-9]{32})', Path(name).read_bytes())[1] == value]
        local, = paths
        payload, metadata = read(local), read(local + '.meta')
        selected = None
        for proof in covered[local]['proofs']:
            if proof['manifest'] != source.version or proof['sha256'] not in (sha(payload), sha(payload.replace(b'\r\n', b'\n'))):
                continue
            proof_name = proof['receipt']
            if proof_name not in proof_cache:
                proof_raw = read(proof_name)
                assert sha(proof_raw) == selection['receipts'][proof_name]
                proof_cache[proof_name] = set((path, digest, version, pointer) for path, digest, version, pointer, _ in records(json.loads(proof_raw)))
            if (local, proof['sha256'], source.version, proof['pointer']) in proof_cache[proof_name]:
                selected = proof
                break
        assert selected, ('Current attachment dependency source missing', local)
        if selected.get('meta_sha256'):
            assert sha(metadata) == selected['meta_sha256']
        bindings.append(dict(path=local, sha256=sha(payload), meta_sha256=sha(metadata), guid=value.decode(),
            current_proof=dict(path=selected['receipt'], sha256=inputs[selected['receipt']], pointer=selected['pointer'])))
    for name in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix(), 'scripts/bind_current_unchanged_map14_prefab_graphs.py'):
        read(name)
    folder = work / 'got-gray-current'
    folder.mkdir(exist_ok=True)
    (folder / 'plan.json').write_bytes(json_bytes(dict(manifest=source.version, apk_sha256=source.apk_sha256, format_changed=False,
        inputs=inputs, historical_manifest_sha256=sha(old_manifest_raw), historical_bundle=bundle,
        current_asset_manifest_sha256=sha(manifest_raw), current_asset=asset, current_source=current_source,
        native_graph_sha256=sha(json_bytes(after)), native_objects=len(after), external_table=current_external,
        unused_external_changes=[dict(file_id=index, previous=old_external[index - 1], current=current_external[index - 1]) for index in changed_slots],
        used_external_file_ids=sorted(used_slots), schema_inputs=schema_inputs, schemas=schemas.records if schemas else [],
        dependencies=bindings, outputs=[dict(path=TARGET, sha256=sha(raw), meta_sha256=sha(meta))],
        operation='Bind only the installed GotGrayTip reward attachment. Its complete native hierarchy and every object byte match the current prefab. Decode every hierarchy object to exclude the changed unused external-table slot; preserve existing Unity payload, GUID and current sprite dependency bindings.')))
    print('Staged identical current GotGrayObj attachment:', len(after), 'native objects', flush=True)


def install(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))['repository']).resolve() == ROOT
    plan = json.loads((work / 'got-gray-current/plan.json').read_bytes())
    source = OfficialSource()
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert not plan['format_changed'] and not (ROOT / RECEIPT).exists()
    for name, expected in plan['inputs'].items():
        assert sha((ROOT / name).read_bytes()) == expected, name
    for row in plan['outputs']:
        path = ROOT / row['path']
        raw = path.read_bytes()
        assert sha(raw) == row['sha256'] and sha(Path(str(path) + '.meta').read_bytes()) == row['meta_sha256']
        path.write_bytes(raw)
    (ROOT / RECEIPT).write_bytes(json_bytes(dict(plan, installed=True)))
    print('Bound current existing GotGrayObj attachment.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('stage', 'install'))
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--selection', type=Path)
    args = parser.parse_args()
    if args.mode == 'stage':
        assert args.selection
        stage(args.work.resolve(), args.selection.resolve())
    else:
        install(args.work.resolve())
