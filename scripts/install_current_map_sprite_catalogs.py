"""Rebuild existing map Sprite package directories and current renderer edges."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re

import UnityPy
import yaml

from current_native_apk import CurrentNativeApk
from install_current_map13_flag_data import clean_yaml
from install_current_map_scene_tiles import ROOT, encode, historical, install, sha
from install_current_weapon_prefabs import schemas
from inventory_resource_source_versions import records
from official_source import OfficialSource
from prepare_current_partner_native import documents
from refresh_current_battle_bgm_assets import Dumper


RECEIPT = 'assets/reference/official-map/current-map-sprite-catalogs-source-manifest.json'
TARGETS = {
    12: ('unity/Assets/Game/Resources/Map12/Native/stele-sprite-catalog.asset', 'map12-stele-entity-input'),
    13: ('unity/Assets/Game/Resources/Map13/Native/entity-sprite-catalog.asset', 'map13-native-entity-input'),
    14: ('unity/Assets/Game/Resources/Map14/Native/entity-sprite-catalog.asset', 'map14-native-entity-input'),
}


def stage(work, removal_path, selection_path, maps):
    assert work.parent == (ROOT / 'output/validation').resolve() and not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    removal, selection = json.loads(removal_path.read_bytes()), json.loads(selection_path.read_bytes())
    assert removal['manifest'] == selection['manifest'] == source.version
    scope = {r['path']: r for r in removal['removal'] if r['kind'] == 'obsolete_payload'}
    inputs, staged, outputs, packages, sprite_sources, renderer_sources, proofs = {}, {}, [], {}, [], [], {}

    def read(path):
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw), path
        inputs[path] = sha(raw)
        return raw

    candidates = {}
    for row in selection['covered']:
        path = row['path']
        if not path.endswith('.bytes') or not (ROOT / path).is_file() or not (ROOT / (path + '.meta')).is_file():
            continue
        token = re.search(rb'(?m)^guid: ([a-f0-9]{32})', (ROOT / (path + '.meta')).read_bytes())[1].decode()
        candidates.setdefault(token, []).append(row)
    scripts = {}
    for metadata in (ROOT / 'unity/Assets/Game/Runtime').rglob('*.cs.meta'):
        token = re.search(rb'(?m)^guid: ([a-f0-9]{32})', metadata.read_bytes())[1].decode()
        scripts[token] = metadata.relative_to(ROOT).as_posix()[:-5]
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        native_bundles = {}
        aliases = {}
        for map_id in maps:
            path, history_name = TARGETS[map_id]
            assert path in scope and not (ROOT / path).exists() and not (ROOT / (path + '.meta')).exists()
            old = historical(removal['head'], path)
            if sha(old) != scope[path]['sha256']:
                old = old.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
            assert sha(old) == scope[path]['sha256']
            docs = documents(old.decode('utf-8-sig').replace('\r\n', '\n'))
            local_id, = docs
            value = deepcopy(docs[local_id]['MonoBehaviour'])
            script = scripts[value['m_Script']['guid']]
            read(script)
            read(script + '.meta')
            history = json.loads(historical(removal['head'], 'assets/reference/official-map/' + history_name + '-source-manifest.json'))
            bundles = {r['serialized_file'].lower(): r['source'] for r in history['serialized_files']}

            def original(key):
                cab, identity = key.rsplit(':', 1)
                bundle = bundles[cab.lower()]
                if bundle not in native_bundles:
                    native_bundles[bundle] = {str(obj.path_id): obj for obj in apk.objects(bundle)}
                return native_bundles[bundle][identity]

            for package in value['packages']:
                token = package['data']['guid']
                if token not in packages:
                    candidate, = candidates[token]
                    package_path = candidate['path']
                    raw, meta = read(package_path), read(package_path + '.meta')
                    matching = []
                    for proof in candidate['proofs']:
                        if proof['sha256'] != sha(raw):
                            continue
                        name = proof['receipt']
                        if name not in proofs:
                            receipt_raw = historical(selection['head'], name)
                            receipt = json.loads(receipt_raw)
                            assert receipt['manifest'] == source.version
                            proofs[name] = receipt, sha(receipt_raw)
                        receipt, digest = proofs[name]
                        assert (package_path, sha(raw), source.version) in {(p, h, v) for p, h, v, _, _ in records(receipt)}
                        assert proof['meta_sha256'] in (sha(meta), sha(meta.replace(b'\r\n', b'\n')))
                        matching.append(dict(receipt=name, revision=selection['head'], receipt_sha256=digest, pointer=proof['pointer']))
                    assert matching, ('Sprite package has no current authenticated coverage', package_path)
                    env = UnityPy.Environment()
                    env.load_file(raw)
                    bundle_obj, = [obj for obj in env.objects if obj.type.name == 'AssetBundle']
                    container = bundle_obj.read().m_Container
                    aliases[token] = {name: info.asset.deref() for name, info in container}
                    packages[token] = dict(path=package_path, sha256=sha(raw), meta_sha256=sha(meta), proof=matching[0])
                package['sha256'] = packages[token]['sha256']
            package_guids = {r['key']: r['data']['guid'] for r in value['packages']}
            natives = {}
            for sprite in value['sprites']:
                obj = original(sprite['key'])
                assert obj.type.name == 'Sprite' and obj.peek_name() == sprite['originalName']
                local_sprite = aliases[package_guids[sprite['package']]][sprite['assetName']]
                assert local_sprite.type.name == 'Sprite' and local_sprite.peek_name() == obj.peek_name()
                assert str(local_sprite.path_id) == str(obj.path_id)
                natives[sprite['key']] = obj
                sprite_sources.append(dict(mapClassId=map_id, local_key=sprite['key'], source=apk.provenance(obj),
                    object_sha256=sha(obj.get_raw_data()), package_guid=package_guids[sprite['package']], alias=sprite['assetName']))
            retained_renderers = []
            for renderer in value['renderers']:
                obj = original(renderer['sourceKey'])
                assert obj.type.name == renderer['kind']
                ref = obj.read().m_Sprite
                if not ref.path_id:
                    renderer_sources.append(dict(mapClassId=map_id, local_key=renderer['sourceKey'], source=apk.provenance(obj),
                        object_sha256=sha(obj.get_raw_data()), sprite_source=None,
                        operation='Current native renderer has no Sprite; omit its old nonempty override'))
                    continue
                native_sprite = ref.deref()
                matches = [key for key, selected in natives.items()
                    if apk.provenance(native_sprite)['bundle'] == apk.provenance(selected)['bundle']
                    and native_sprite.path_id == selected.path_id]
                assert len(matches) == 1, ('Current renderer Sprite is outside existing catalog', renderer['sourceKey'], apk.provenance(native_sprite))
                renderer['spriteKey'] = matches[0]
                retained_renderers.append(renderer)
                renderer_sources.append(dict(mapClassId=map_id, local_key=renderer['sourceKey'], source=apk.provenance(obj),
                    object_sha256=sha(obj.get_raw_data()), sprite_source=apk.provenance(native_sprite)))
            value['renderers'] = retained_renderers
            value['manifest'] = source.version
            payload = clean_yaml((f'%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &{local_id}\n' +
                yaml.dump(dict(MonoBehaviour=value), Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)).encode())
            assert schemas(old) == schemas(payload), ('Sprite directory format changed', path)
            meta = clean_yaml(historical(removal['head'], path + '.meta'))
            staged[path], staged[path + '.meta'] = payload, meta
            outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta), mapClassId=map_id,
                format='Same native Sprite package directory and renderer-reference layout; direct replacement'))
            print('Staged current map Sprite catalog:', map_id, len(value['sprites']), flush=True)
    staged[RECEIPT] = encode(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=[dict(path=p, sha256=h) for p, h in sorted(inputs.items())], packages=packages,
        sprite_sources=sprite_sources, renderer_sources=renderer_sources, outputs=outputs,
        operation='Rebuild only existing map Sprite loading directories from current-covered complete Windows image packages and actual current native renderer-to-Sprite edges; preserve local lookup aliases, package GUIDs, object IDs, ordering and field layout. Historical CAB names locate existing selections only'))
    for path, raw in staged.items():
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    (work / 'install-plan.json').write_bytes(encode(dict(inputs=inputs,
        outputs={p: sha(raw) for p, raw in staged.items()})))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('stage', 'install'))
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--removal-plan', type=Path)
    parser.add_argument('--selection', type=Path)
    parser.add_argument('--map', action='append', type=int, choices=tuple(TARGETS), default=[])
    args = parser.parse_args()
    if args.action == 'stage':
        stage(args.work.resolve(), args.removal_plan.resolve(), args.selection.resolve(), args.map or tuple(TARGETS))
    else:
        install(args.work.resolve())
