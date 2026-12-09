"""Bind existing appearance naming rules and animator directories to current native identities."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import records, sha
from official_apk import ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from prepare_current_partner_native import documents

RECEIPT = 'assets/reference/battle-animation/current-appearance-animation-catalogs-source-manifest.json'
RULES = (
    'unity/Assets/Official/Combat/SceneCharacterAppearance/Resources/Combat/SceneAppearance/AppearanceAnimNameCombineRule.asset',
    'unity/Assets/Official/ProfessionUI/Portrait/AppearanceAnimNameCombineRule.asset',
)
CATALOGS = (
    'unity/Assets/Official/Combat/SceneCharacterAppearance/Resources/Combat/SceneAppearance/player-animators.asset',
    'unity/Assets/Official/Combat/NativePartnerAnimators/Resources/Combat/NativePartnerAnimators/catalog.asset',
)


def pointer(value, path):
    for part in path.split('/')[1:]:
        key = part.replace('~1', '/').replace('~0', '~')
        value = value[int(key)] if isinstance(value, list) else value[key]
    return value


def bind(work):
    assert work.parent == ROOT / 'output/validation' and not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, owners, dependencies, outputs = {}, {}, {}, []

    def read(name):
        assert name not in dirty, ('Concurrent edit', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw

    selection = json.loads((work / 'resource-source-selection.json').read_bytes())
    assert selection['manifest'] == source.version
    remaining = {r['path']: r for r in selection['remaining']}
    covered = {r['path']: r['proofs'] for r in selection['covered']}
    lookup = json.loads((work / 'guid-paths.json').read_bytes())

    def history(name, raw):
        selected = []
        for row in remaining[name]['historical']:
            if row['sha256'] not in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}:
                continue
            owner = row['receipt']
            if owner not in owners:
                proof_raw = read(owner)
                assert sha(proof_raw) == selection['receipts'][owner]
                owners[owner] = json.loads(proof_raw)
            assert (name, row['sha256'], row['manifest'], row['pointer'], row.get('meta_sha256')) in set(records(owners[owner]))
            selected.append(row)
        assert selected, ('No authenticated installed history', name)
        return selected

    def controller(ref, native, apk):
        name, = lookup[ref['guid']]
        raw, meta = read(name), read(name + '.meta')
        assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode() == ref['guid']
        assert re.search(rb'(?m)^--- !u!\d+ &' + str(ref['fileID']).encode() + rb'\r?$', raw)
        for row in covered[name]:
            if row['manifest'] != source.version or row['sha256'] not in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}:
                continue
            owner = row['receipt']
            if owner not in owners:
                proof_raw = read(owner)
                assert sha(proof_raw) == selection['receipts'][owner]
                owners[owner] = json.loads(proof_raw)
            value = pointer(owners[owner], row['pointer'])
            if value.get('source') != apk.provenance(native):
                continue
            assert value['original_sha256'] == sha(native.get_raw_data())
            if row.get('meta_sha256'):
                assert row['meta_sha256'] == sha(meta)
            dependencies[name] = dict(path=name, sha256=sha(raw), meta_sha256=sha(meta), proof=row,
                source=apk.provenance(native), object_sha256=sha(native.get_raw_data()))
            return name
        raise AssertionError(('No current controller projection bound to the selected native object', name))

    def controller_sources(ref):
        name, = lookup[ref['guid']]
        raw = read(name)
        found = []
        for row in covered[name]:
            if row['manifest'] != source.version or row['sha256'] not in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}:
                continue
            owner = row['receipt']
            if owner not in owners:
                proof_raw = read(owner)
                assert sha(proof_raw) == selection['receipts'][owner]
                owners[owner] = json.loads(proof_raw)
            value = pointer(owners[owner], row['pointer'])
            if value.get('source'):
                found.append(value['source'])
        assert found
        return found

    code = json.loads(read((source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, row in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT).as_posix())) == row['decoded_sha256']
    schemas = CurrentSchemas(managed)
    manifest = read_asset_manifest(source.manifest_bytes('DefaultPackage'))
    routes = {r['path']: r for r in manifest}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
        rule_path, = [r for r in routes if r.endswith('/AppearanceAnimNameCombineRule.asset')]
        native = apk.asset(routes[rule_path]['bundle'], rule_path)
        assert native.read(check_read=False).m_Script.read().m_ClassName == 'AppearanceAnimNameCombineRule'
        fields = schemas.read(native)
        assert set(fields) == {'m_GameObject', 'm_Enabled', 'm_Script', 'm_Name', 'mRules'}
        script_path = 'unity/Assets/Game/Runtime/Official/ProfessionUI/AppearanceAnimNameCombineRule.cs'
        read(script_path)
        script_meta = read(script_path + '.meta')
        script_guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', script_meta)[1].decode()
        for name in RULES:
            raw, meta = read(name), read(name + '.meta')
            docs = documents(raw.decode('utf-8-sig'))
            assert list(docs) == [11400000]
            body = docs[11400000]['MonoBehaviour']
            assert body['m_Script'] == dict(fileID=11500000, guid=script_guid, type=3)
            assert body['m_GameObject'] == {'fileID': 0} and body['m_Enabled'] == fields['m_Enabled']
            assert body['m_Name'] == fields['m_Name'] and body['mRules'] == fields['mRules']
            outputs.append(dict(path=name, sha256=sha(raw), previous_sha256=sha(raw), meta_sha256=sha(meta),
                historical=history(name, raw), source=apk.provenance(native), object_sha256=sha(native.get_raw_data()),
                configuration=fields['mRules']))
        for name in CATALOGS:
            raw, meta = read(name), read(name + '.meta')
            docs = documents(raw.decode('utf-8-sig'))
            assert list(docs) == [11400000]
            body = docs[11400000]['MonoBehaviour']
            assert len(body['entries']) == (4 if name == CATALOGS[0] else 35)
            entries = []
            for row in body['entries']:
                if name == CATALOGS[0]:
                    assert set(row) == {'Address', 'Controller'}
                    path = row['Address']
                else:
                    assert set(row) == {'NpcId', 'Controller'}
                    # Keep historical adapter IDs, including the extra common-model
                    # bindings. Resolve their actual native identities, not a guessed
                    # NPC filename: several IDs deliberately share a common controller.
                    expected_sources = controller_sources(row['Controller'])
                    bundles = {value['bundle'] for value in expected_sources}
                    candidates = [p for p in routes if routes[p]['bundle'] in bundles
                                  and p.lower().endswith(('.controller', '.overridecontroller'))]
                    matched = [p for p in candidates if apk.provenance(apk.asset(routes[p]['bundle'], p)) in expected_sources]
                    assert len(matched) == 1, (row['NpcId'], candidates, expected_sources)
                    path, = matched
                assert path in routes
                native = apk.asset(routes[path]['bundle'], path)
                assert native.type.name in {'AnimatorController', 'AnimatorOverrideController'}
                bound = controller(row['Controller'], native, apk)
                entries.append(dict(address=path, official_guid=routes[path]['guid'], installed=bound,
                    historical_adapter_npc_id=row.get('NpcId'),
                    source=apk.provenance(native), object_sha256=sha(native.get_raw_data())))
            outputs.append(dict(path=name, sha256=sha(raw), previous_sha256=sha(raw), meta_sha256=sha(meta),
                historical=history(name, raw), entries=entries))
    for name in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix(),
                 'scripts/current_component_schemas.py', 'scripts/current_native_apk.py', 'scripts/prepare_current_partner_native.py'):
        read(name)
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        dependencies=list(dependencies.values()), format_changed=False,
        operation='Bind only the two installed animation naming-rule copies and existing player/partner animator directories. Compare all seven naming rows with the strict current native configuration. Resolve every existing controller through its actual current official container identity and complete current output proof. Preserve historical adapter NPC IDs and their common-model aliases; do not infer a new NPC mapping from filenames. Retain identical fields, order, bytes, GUIDs and adapters. No new controllers, unused conversion or same-format runtime validation.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Bound four existing appearance animation resources.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selection-work', required=True, type=Path)
    bind(parser.parse_args().selection_work.resolve())
