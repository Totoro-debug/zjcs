"""Refresh only the installed partner card and gift image metadata catalogs."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re
import subprocess

from official_source import ROOT, OfficialSource
from official_manifest import read_asset_manifest
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import records, sha
from npc_travel_language import language

RECEIPT = 'assets/reference/current-partner-card-gift-catalogs-source-manifest.json'
TARGETS = ('Card/partner-card-images', 'Gifts/partner-gift-images')


def refresh(work):
    assert work.resolve().parent == (ROOT / 'output/validation').resolve()
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, dependencies, cache, plans, outputs = {}, {}, {}, {}, []

    def read(name):
        assert name not in dirty, ('Concurrent edit', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw

    selection = json.loads((work / 'resource-source-selection.json').read_bytes())
    assert selection['manifest'] == source.version
    covered = {r['path']: r['proofs'] for r in selection['covered']}
    remaining = {r['path']: r for r in selection['remaining']}
    lookup = json.loads((work / 'guid-paths.json').read_bytes())
    manifest = source.manifest_bytes('DefaultPackage')
    assets = {r['guid']: r for r in read_asset_manifest(manifest)}

    def dependency(ref):
        path, = lookup[ref['guid']]
        raw, meta = read(path), read(path + '.meta')
        assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode() == ref['guid']
        if path not in dependencies:
            for proof in covered[path]:
                if proof['sha256'] not in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))):
                    continue
                owner = proof['receipt']
                if owner not in cache:
                    payload = read(owner)
                    assert sha(payload) == selection['receipts'][owner]
                    cache[owner] = set(records(json.loads(payload)))
                assert (path, proof['sha256'], source.version, proof['pointer'], proof.get('meta_sha256')) in cache[owner]
                if proof.get('meta_sha256'):
                    assert sha(meta) == proof['meta_sha256']
                dependencies[path] = dict(path=path, sha256=sha(raw), meta_sha256=sha(meta), proof=proof)
                break
            else:
                raise AssertionError(('No current dependency', path))
        if raw.startswith(b'%YAML'):
            assert re.search(rb'(?m)^--- !u!\d+ &' + str(ref['fileID']).encode() + rb'\r?$', raw)
        else:
            assert ref['fileID'] == 12800000 and path.lower().endswith(('.ttf', '.otf'))
        return path

    def pointers(value):
        if isinstance(value, dict):
            if set(value) == {'fileID', 'guid', 'type'}:
                dependency(value)
            else:
                for v in value.values():
                    pointers(v)
        elif isinstance(value, list):
            for v in value:
                pointers(v)

    texts_proof = {}
    fallback_path = source.prepared_path / 'official-code/framework-firstpass-source/Framework/LocalizationTextService.cs'
    reader_path = source.prepared_path / 'official-code/framework-firstpass-source/Framework/LocalizationBinaryTextService.cs'
    inputs.update(source.verify_code_files([fallback_path, reader_path]))
    fallback = read(fallback_path.relative_to(ROOT).as_posix()).decode()
    reader = read(reader_path.relative_to(ROOT).as_posix()).decode()
    assert re.search(r'GetMissingKeyText\(string key, bool isShowMissingKeyText\)\s*{\s*return key;\s*}', fallback)
    assert 'result = key;' in reader and 'LocalizationTextService.GetMissingKeyText(result,' in reader
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        native_cache = {}

        def native(row, kind):
            origin = row['source']
            bundle = origin['bundle']
            if bundle not in native_cache:
                native_cache[bundle] = {str(o.path_id): o for o in apk.objects(bundle)}
            obj = native_cache[bundle][origin['path_id']]
            assert obj.type.name == kind
            assert obj.assets_file.name.lower() + ':' + str(obj.path_id) == row['original'].lower()
            row['source'] = apk.provenance(obj)
            row['original_sha256'] = sha(obj.get_raw_data())
            return obj

        for name in TARGETS:
            target = 'unity/Assets/Official/Partners/UI/' + name + '.json'
            raw, meta = read(target), read(target + '.meta')
            history = remaining[target]['historical']
            assert any(r['manifest'] == '884_156692' and r['sha256'] == sha(raw) for r in history)
            for h in history:
                assert (target, h['sha256'], h['manifest'], h['pointer'], h.get('meta_sha256')) in set(records(json.loads(read(h['receipt']))))
            data = json.loads(raw)
            assert data['manifest'] == '884_156692'
            updated = deepcopy(data)
            for row in updated['sprites']:
                asset = assets[row['manifest_asset']['guid']]
                assert 'Assets/Image/' + row['address'] in (asset['address'], asset['path'].removesuffix('.png')), (asset, row['address'])
                row['manifest_asset'] = asset
                native(row, 'Sprite')
            for row in updated['font']['configs']:
                expected = row['original_sha256']
                obj = native(row, 'TextAsset')
                assert sha(obj.get_raw_data()) == expected, 'Review changed font configuration before replacement'
            pointers(updated)
            text_values, text_sources = language([r['key'] for r in data['texts']], source=source)
            missing = {r['key'] for r in data['texts']} - set(text_values)
            assert missing <= {'ui_npc_name_10609'}, missing
            text_values.update({key: key for key in missing})
            for row in updated['texts']:
                row['text'] = text_values[row['key']]
            texts_proof[target] = text_sources
            updated['manifest'] = source.version
            updated['asset_manifest_sha256'] = sha(manifest)
            if 'language_manifest_sha256' in updated:
                updated['language_manifest_sha256'] = sha(source.manifest_bytes('WwiseBnk'))
            # Existing deferred entries are user choices, not a conversion queue.
            assert len(updated['sprites']) == len(data['sprites'])
            assert set(updated) == set(data)
            assert [r['pointer'] for r in updated['sprites']] == [r['pointer'] for r in data['sprites']]
            payload = (json.dumps(updated, ensure_ascii=False, indent=2) + '\n').encode()
            plans[target] = payload
            outputs.append(dict(path=target, previous_sha256=sha(raw), sha256=sha(payload), meta_sha256=sha(meta), historical=history))
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
    for name in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/official_manifest.py', 'scripts/npc_travel_language.py', 'scripts/inventory_resource_source_versions.py', Path(__file__).relative_to(ROOT).as_posix()):
        read(name)
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, ('Concurrent change', name)
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, format_changed=False, inputs=inputs,
        outputs=outputs, dependencies=list(dependencies.values()), language_sources=texts_proof,
        operation='Synchronize existing card/gift image catalog provenance, original Sprite identities, asset addresses, fonts and selected localized texts with the current source. All existing local resource pointers have current output proofs. Complete font configuration objects are unchanged. Preserve runtime field structure, sprite selection, consumer selection, pointers, GUIDs and deferred user scope; add no unused images or characters. Business rules and owning UI prefabs retain separate provenance.')
    for name, payload in plans.items():
        (ROOT / name).write_bytes(payload)
    (ROOT / RECEIPT).write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode())
    print('Updated existing partner card/gift catalogs:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    refresh(parser.parse_args().work)
