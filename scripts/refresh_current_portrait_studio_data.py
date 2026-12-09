"""Synchronize only the installed player portrait studio hierarchy and settings."""
import argparse
import json
from pathlib import Path
import re
import subprocess

import yaml
from UnityPy.classes.PPtr import PPtr
from official_source import ROOT, OfficialSource
from current_native_apk import CurrentNativeApk
from current_component_schemas import CurrentSchemas
from inventory_resource_source_versions import sha, records

HISTORY = 'assets/reference/partner-player-portraits-source-manifest.json'
RECEIPT = 'assets/reference/current-portrait-studio-data-source-manifest.json'
BASE = 'unity/Assets/Official/Partners/PlayerPortraits/'


def refresh(work):
    assert work.resolve().parent == (ROOT / 'output/validation').resolve()
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs, dependencies = {}, [], {}

    def read(name):
        assert name not in dirty, ('Concurrent change', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    assert history['manifest'] == '884_156692'
    selection = json.loads((work / 'resource-source-selection.json').read_bytes())
    assert selection['manifest'] == source.version
    covered = {r['path']: r['proofs'] for r in selection['covered']}
    lookup = json.loads((work / 'guid-paths.json').read_bytes())

    def dependency(ref):
        name, = lookup[ref['guid']]
        raw, meta = read(name), read(name + '.meta')
        assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode() == ref['guid']
        assert re.search(rb'(?m)^--- !u!\d+ &' + str(ref['fileID']).encode() + rb'\r?$', raw)
        for row in covered[name]:
            if row['sha256'] not in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))):
                continue
            proof_raw = read(row['receipt'])
            assert sha(proof_raw) == selection['receipts'][row['receipt']]
            assert (name, row['sha256'], source.version, row['pointer'], row.get('meta_sha256')) in set(records(json.loads(proof_raw)))
            if row.get('meta_sha256'):
                assert sha(meta) == row['meta_sha256']
            dependencies[name] = dict(path=name, sha256=sha(raw), meta_sha256=sha(meta), proof=row)
            return
        raise AssertionError(('Current dependency proof absent', name))

    cache = source.prepared_path / 'native-conversion'
    code = json.loads(read((source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    for name, row in code['assemblies'].items():
        assert sha(read((cache / 'inputs/Managed' / name).relative_to(ROOT).as_posix())) == row['decoded_sha256']
    schemas = CurrentSchemas(cache / 'inputs/Managed')
    plans, objects = {}, []
    with CurrentNativeApk(cache, source.version) as apk:
        path = BASE + 'portrait-hierarchy.json'
        raw, meta = read(path), read(path + '.meta')
        assert history['installed_output_sha256'][path] in (sha(raw), sha(raw.replace(b'\r\n', b'\n')))
        data = json.loads(raw)
        assert data['manifest'] == history['manifest'] and set(data) == {'manifest', 'nodes'}
        apk.load(history['studio']['originalSource']['bundle'])
        for node in data['nodes']:
            for component in node['components']:
                cab, pid = component['original'].split(':')
                obj = apk.env.get_cab(cab).objects[int(pid)]
                fields = schemas.read(obj) if obj.type.name == 'MonoBehaviour' else obj.read_typetree(check_read=True)
                assert sha(obj.get_raw_data()) == component['original_sha256'] and fields == component['fields']
                owner = PPtr(**fields['m_GameObject'], assetsfile=obj.assets_file).deref()
                assert owner.peek_name() == node['name']
                objects.append(dict(identity=component['original'], source=apk.provenance(obj), sha256=sha(obj.get_raw_data())))
        payload, count = re.subn(rb'("manifest"\s*:\s*")884_156692(")', lambda m: m[1] + source.version.encode() + m[2], raw)
        assert count == 1
        expected = dict(data, manifest=source.version)
        assert json.loads(payload) == expected
        plans[path] = payload
        outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(payload), meta_sha256=sha(meta)))

        path = BASE + 'PlayerPortraitSettings.asset'
        raw, meta = read(path), read(path + '.meta')
        assert history['installed_output_sha256'][path] in (sha(raw), sha(raw.replace(b'\r\n', b'\n')))
        row, = [r for r in history['native_assets'].values() if 'PlayerPortraitSettings.asset' in str(r.get('native_path', ''))]
        obj, = [o for o in apk.objects(row['source']['bundle']) if str(o.path_id) == row['source']['path_id']]
        fields = schemas.read(obj)
        assert fields == row['original_fields'] and sha(obj.get_raw_data()) == row['original_sha256']
        assert obj.read(check_read=False).m_Script.read().m_ClassName == 'PlayerPortraitSettings'
        installed = yaml.load(raw.split(b'\n', 3)[3], Loader=yaml.CSafeLoader)['MonoBehaviour']
        script, = lookup[installed['m_Script']['guid']]
        assert Path(script).name == 'PlayerPortraitSettings.cs'
        read(script)
        assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', read(script + '.meta'))[1].decode() == installed['m_Script']['guid']

        def project(value, field=''):
            if field == 'm_Script':
                return installed[field]
            if isinstance(value, dict):
                if set(value) == {'m_FileID', 'm_PathID'}:
                    if not value['m_PathID']:
                        return dict(fileID=0)
                    linked = PPtr(**value, assetsfile=obj.assets_file).deref()
                    identity = linked.assets_file.name.lower() + ':' + str(linked.path_id)
                    old = history['native_assets'][identity]
                    assert sha(linked.get_raw_data()) == old['original_sha256']
                    ref = installed[field]
                    assert ref['guid'] == old['guid']
                    dependency(ref)
                    return ref
                return {k: project(v, k) for k, v in value.items()}
            if isinstance(value, list):
                return [project(v) for v in value]
            return value

        projected = project(fields)
        projected.update(m_ObjectHideFlags=0, m_CorrespondingSourceObject=dict(fileID=0),
                         m_PrefabInstance=dict(fileID=0), m_PrefabAsset=dict(fileID=0), m_EditorHideFlags=0, m_EditorClassIdentifier='')
        assert installed == projected
        objects.append(dict(source=apk.provenance(obj), sha256=sha(obj.get_raw_data()), fields=fields))
        outputs.append(dict(path=path, sha256=sha(raw), meta_sha256=sha(meta)))
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
    for name in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/current_component_schemas.py', 'scripts/inventory_resource_source_versions.py'):
        read(name)
    generator = Path(__file__).relative_to(ROOT).as_posix()
    inputs[generator] = sha(Path(__file__).read_bytes())
    for name, expected in inputs.items():
        assert sha((ROOT / name).read_bytes()) == expected, name
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, format_changed=False, inputs=inputs,
        outputs=outputs, objects=objects, dependencies=list(dependencies.values()),
        operation='Compare complete current typed studio component fields and portrait settings with retained original fields and installed projection; resolve actual Sprite pointers and current installed dependency proofs. Preserve serialized layout, parameters, object IDs, metadata and GUIDs; update only hierarchy provenance version. Runtime code, other settings and the resource adapter retain separate provenance.')
    for name, payload in plans.items():
        (ROOT / name).write_bytes(payload)
    (ROOT / RECEIPT).write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode())
    print('Synchronized existing current portrait data:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    refresh(parser.parse_args().work)
