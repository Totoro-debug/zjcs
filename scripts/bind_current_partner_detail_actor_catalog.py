"""Bind the existing partner UI actor directory and its dynamic addresses and atlas aliases."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from bind_current_existing_font_copies import native_match, pointer as at
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import records, sha
from official_apk import ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from prepare_current_partner_native import documents

CATALOG = 'unity/Assets/Game/Resources/Partners/PartnerNativeDetailActorAssets.asset'
HISTORY = 'assets/reference/partner-detail-actor-native-source-manifest.json'
RECEIPT = 'assets/reference/current-partner-detail-actor-catalog-source-manifest.json'


def bind(work):
    assert work.parent == ROOT / 'output/validation' and not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, owners, dependencies, bindings = {}, {}, {}, {}

    def read(name):
        assert name not in dirty, ('Concurrent edit', name)
        raw = (ROOT / name).read_bytes()
        assert name not in inputs or inputs[name] == sha(raw)
        inputs[name] = sha(raw)
        return raw

    def owner(name):
        if name not in owners:
            value = json.loads(read(name))
            owners[name] = value, set(records(value))
        return owners[name]

    selection = json.loads((work / 'resource-source-selection.json').read_bytes())
    assert selection['manifest'] == source.version
    covered = {r['path']: r['proofs'] for r in selection['covered']}
    lookup = json.loads((work / 'guid-paths.json').read_bytes())
    history, historical_records = owner(HISTORY)
    raw, meta = read(CATALOG), read(CATALOG + '.meta')
    assert history['manifest'] == '884_156692'
    assert any(p == CATALOG and v == history['manifest'] and h in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}
        for p, h, v, _, _ in historical_records)
    body = documents(raw.decode('utf-8-sig').replace('\r\n', '\n'))[11400000]['MonoBehaviour']
    script, = lookup[body['m_Script']['guid']]
    assert script == 'unity/Assets/Game/Runtime/Offline/PartnersUI/PartnerNativeDetailActorAssets.cs'
    read(script)
    read(script + '.meta')
    assert not body['atlases'] and len(body['atlasSourceGuids']) == len(set(body['atlasSourceGuids']))
    routes = {r['path']: r for r in read_asset_manifest(source.manifest_bytes('DefaultPackage'))}
    by_guid = {row['guid']: row for row in routes.values() if row['guid']}
    resource_paths = {}
    for name in covered:
        if '/Resources/' in name:
            resource_paths.setdefault(name.split('/Resources/', 1)[1].rsplit('.', 1)[0], []).append(name)
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']

        def matches(value, document, native, receipt_name, path, depth=0):
            assert depth < 8
            current = apk.provenance(native)
            if native_match(value, native, apk):
                return True
            identity = value.get('native', {}).get('identity')
            if identity and identity in document.get('native_objects', {}):
                return native_match(document['native_objects'][identity], native, apk)
            if value.get('source') == current:
                # A complete output proof may identify a hierarchy by its root
                # PathID in an authenticated whole bundle rather than recording
                # a second hash for the root's individual serialized bytes.
                if re.fullmatch('[a-f0-9]{64}', current.get('bundle_sha256', current.get('raw_sha256', ''))):
                    return True
                if value.get('native_object_sha256') == sha(native.get_raw_data()):
                    return True
                entry = value.get('native_objects', {}).get(str(native.path_id), {})
                if entry.get('sha256') == sha(native.get_raw_data()):
                    return True
            if receipt_name == 'assets/reference/current-existing-appearance-config-source-manifest.json':
                assert value['path'] == path
                return native_match(document['native'], native, apk)
            if receipt_name == 'assets/reference/current-identical-native-assets-source-manifest.json':
                if value.get('bundle') == current['bundle'] and str(value.get('original_path_id')) == str(native.path_id):
                    bundle = document['bundles'][current['bundle']]
                    return bundle['bundle_hash'] == current['bundle_hash'] and bundle['sha256'] == current.get('raw_sha256', current.get('bundle_sha256'))
            parent = value.get('proof')
            if isinstance(parent, dict) and {'path', 'pointer', 'sha256'} <= parent.keys():
                parent_document, rows = owner(parent['path'])
                assert inputs[parent['path']] == parent['sha256']
                parent_value = at(parent_document, parent['pointer'])
                assert parent_value['path'] == path and parent_value['sha256'] == value['sha256']
                assert parent_document['manifest'] == source.version
                assert (path, parent_value['sha256'], source.version, parent['pointer'], parent_value.get('meta_sha256')) in rows
                return matches(parent_value, parent_document, native, parent['path'], path, depth + 1)
            return False

        def dependency(ref, native):
            name, = lookup[ref['guid']]
            payload, metadata = read(name), read(name + '.meta')
            assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', metadata)[1].decode() == ref['guid']
            assert re.search(rb'(?m)^--- !u!\d+ &' + str(ref['fileID']).encode() + rb'\r?$', payload)
            selected = None
            for proof in covered.get(name, []):
                if proof['manifest'] != source.version or proof['sha256'] not in {sha(payload), sha(payload.replace(b'\r\n', b'\n'))}:
                    continue
                document, rows = owner(proof['receipt'])
                assert (name, proof['sha256'], source.version, proof['pointer'], proof.get('meta_sha256')) in rows
                if proof.get('meta_sha256'):
                    assert sha(metadata) == proof['meta_sha256']
                value = at(document, proof['pointer'])
                if matches(value, document, native, proof['receipt'], name):
                    selected = proof
                    break
            assert selected, ('No complete current output bound to the actual native resource', name, apk.provenance(native))
            dependencies[name] = dict(path=name, sha256=sha(payload), meta_sha256=sha(metadata), proof=selected,
                source=apk.provenance(native), object_sha256=sha(native.get_raw_data()))
            return name

        config_path = 'Assets/ScriptableConfig/Modules/Appearance/AppearanceConfig.asset'
        location = routes[config_path]
        bindings['config'] = dependency(body['config'], apk.asset(location['bundle'], config_path))
        for field, path_key, object_key in [('assets', 'Path', 'Asset'), ('prefabs', 'Path', 'Prefab')]:
            bindings[field] = []
            for row in body[field]:
                path = row[path_key] if field == 'assets' else 'Assets/Prefabs/' + row[path_key] + '.prefab'
                location = routes[path]
                native = apk.asset(location['bundle'], path)
                ref = row[object_key]
                if not ref['fileID']:
                    assert ref == dict(fileID=0) and row['Resource']
                    installed, = resource_paths[row['Resource']]
                    guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', read(installed + '.meta'))[1].decode()
                    if field == 'assets':
                        file_id = 11400000
                    else:
                        docs = documents(read(installed).decode('utf-8-sig').replace('\r\n', '\n'))
                        roots = [value[key]['m_GameObject']['fileID'] for value in docs.values() for key in ('Transform', 'RectTransform')
                            if key in value and value[key]['m_Father'] == dict(fileID=0)]
                        file_id, = roots
                        assert docs[file_id]['GameObject']['m_Name'] == native.peek_name()
                    ref = dict(fileID=file_id, guid=guid, type=2 if field == 'assets' else 3)
                else:
                    assert not row.get('Resource')
                installed = dependency(ref, native)
                bindings[field].append(dict(address=row[path_key], native_path=path, path=installed,
                    source=apk.provenance(native), object_sha256=sha(native.get_raw_data())))
        bindings['textures'] = []
        for row in body['textures']:
            location = by_guid[row['Guid']]
            native = apk.asset(location['bundle'], location['path'])
            assert native.type.name == 'Texture2D'
            name, = resource_paths[row['Resource']]
            guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', read(name + '.meta'))[1].decode()
            dependency(dict(fileID=2800000, guid=guid, type=2), native)
            bindings['textures'].append(dict(guid=row['Guid'], resource=row['Resource'], path=name, native_path=location['path']))
        bindings['atlas_aliases'] = []
        aliases = {}
        for name in covered:
            if '/Partners/UI/DetailActors/ActorData/' not in name or not name.endswith('.asset'):
                continue
            payload = (ROOT / name).read_bytes()
            if b'  sourceGuid:' not in payload:
                continue
            atlas = documents(read(name).decode('utf-8-sig').replace('\r\n', '\n'))[11400000]['MonoBehaviour']
            alias = atlas['sourceGuid']
            if alias not in body['atlasSourceGuids']:
                continue
            assert alias not in aliases
            aliases[alias] = name, atlas
        assert set(aliases) == set(body['atlasSourceGuids'])
        for alias in body['atlasSourceGuids']:
            name, atlas = aliases[alias]
            path = 'Assets/' + atlas['sourcePath'].removeprefix('Assets/')
            location = routes[path]
            native = apk.asset(location['bundle'], path)
            guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', read(name + '.meta'))[1].decode()
            dependency(dict(fileID=11400000, guid=guid, type=2), native)
            bindings['atlas_aliases'].append(dict(path=name, native_path=path, retained_extraction_alias=alias))
    for name in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix()):
        read(name)
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, ('Changed during binding', name)
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, dependencies=list(dependencies.values()),
        outputs=[dict(path=CATALOG, previous_sha256=sha(raw), sha256=sha(raw), meta_sha256=sha(meta), bindings=bindings)], format_changed=False,
        operation='Bind only the existing partner UI actor resource directory. Resolve every retained config, loader, prefab and texture address through the current official manifest, including Resources-loaded assets and prefabs. Resolve each retained atlas extraction alias to its unique existing current wrapper and actual native atlas. Require complete current output proofs bound to those native identities; follow authenticated parent output and identical full-bundle proofs explicitly. Preserve bytes, loading addresses, private references, alias order and existing actor scope; no additional partners, conversion or same-format runtime validation.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Bound current partner UI actor directory:', {key: len(value) for key, value in bindings.items() if isinstance(value, list)}, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selection-work', type=Path, required=True)
    bind(parser.parse_args().selection_work.resolve())
