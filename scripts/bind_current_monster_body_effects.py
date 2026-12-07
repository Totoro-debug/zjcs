"""Bind the five installed 3803 body-effect graphs to their current originals."""
import collections
import hashlib
import json
import urllib.request
import uuid
from pathlib import Path

from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource


HISTORY = 'assets/reference/battle-animation/monster-body-effects-source-manifest.json'
RECEIPT = 'assets/reference/battle-animation/current-monster-body-effects-source-manifest.json'
CONFIG = 'unity/Assets/Game/Resources/Combat/monster-body-effects.json'
BASE = 'unity/Assets/Official/Combat/MonsterBodyEffects/Resources/Combat/MonsterBodyEffects/'
TEXTURES = 'assets/reference/current-additional-native-textures-source-manifest.json'
MATERIALS = 'assets/reference/current-existing-material-payloads-source-manifest.json'
MESHES = 'assets/reference/current-existing-mesh-payloads-source-manifest.json'
SHADERS = 'assets/reference/current-existing-shaders-coverage-source-manifest.json'
OLD_ROOT = '.tools/source-packages/cloud/runtime/202610291150884/DefaultPackage/'
OLD_URL = 'https://zhangjcsdl.leiting.com/patch/202610291150884/Android/DefaultPackage/'
GRAPH_TYPES = {'GameObject', 'Transform', 'ParticleSystem', 'ParticleSystemRenderer'}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def changed_slot_pointers(value):
    if isinstance(value, dict):
        if value.get('m_FileID') == 1 and value.get('m_PathID'):
            yield value['m_PathID']
        for child in value.values():
            yield from changed_slot_pointers(child)
    elif isinstance(value, list):
        for child in value:
            yield from changed_slot_pointers(child)


def build():
    source = OfficialSource()
    if source.version != '911_156995':
        raise ValueError('Review the selected official source')
    inputs = {}

    def read(path):
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    if history['manifest'] != '884_156692':
        raise ValueError('The historical effect source changed')
    previous = {row['path']: row['sha256'] for row in history['outputs']}
    if len(previous) != len(history['outputs']):
        raise ValueError('Historical effect outputs are ambiguous')
    config_bytes = read(CONFIG)
    config = json.loads(config_bytes)
    if (inputs[CONFIG] != previous[CONFIG] or config['manifest'] != history['manifest']
            or config_bytes.count(b'"manifest": "884_156692"') != 1):
        raise ValueError('The existing effect configuration changed')
    if {row['id'] for row in config['graphs']} != {row['id'] for row in history['originals']}:
        raise ValueError('The installed effect graph selection changed')

    dependency_records = {}
    for receipt_path, suffix, expected_count in (
        (TEXTURES, '.texture.asset', 23), (MATERIALS, '.mat', 33),
        (MESHES, 'Sphere001_6.asset', 1), (SHADERS, '.shader', 1),
    ):
        receipt = json.loads(read(receipt_path))
        if receipt['manifest'] != source.version or receipt['apk_sha256'] != source.apk_sha256:
            raise ValueError('A dependency receipt belongs to another source: ' + receipt_path)
        selected = [row for row in receipt['outputs'] if row['path'] in previous and row['path'].endswith(suffix)]
        if len(selected) != expected_count:
            raise ValueError('The current effect dependency selection changed: ' + receipt_path)
        for row in selected:
            path = row['path']
            if path in dependency_records or sha(read(path)) != row['sha256']:
                raise ValueError('A current effect dependency changed: ' + path)
            if sha(read(path + '.meta')) != row['meta_sha256']:
                raise ValueError('A current effect dependency GUID changed: ' + path)
            dependency_records[path] = dict(receipt=receipt_path, sha256=row['sha256'], meta_sha256=row['meta_sha256'])
    for path, expected in previous.items():
        actual = sha(read(path))
        if path in dependency_records:
            expected = dependency_records[path]['sha256']
        elif path.endswith('.meta') and path[:-5] in dependency_records:
            expected = dependency_records[path[:-5]]['meta_sha256']
        if actual != expected:
            raise ValueError('An installed effect output changed: ' + path)

    old_entity = next(row for row in history['originals'] if row['id'] == '3803')
    old_source = old_entity['source']
    bundle_file = old_source['bundle_hash'] + '.bundle'
    cached = ROOT / OLD_ROOT / bundle_file
    if cached.is_file():
        old_raw = cached.read_bytes()
    else:
        with urllib.request.urlopen(OLD_URL + bundle_file, timeout=30) as response:
            old_raw = response.read()
    if (len(old_raw) != old_source['raw_size'] or sha(old_raw) != old_source['raw_sha256']
            or hashlib.md5(old_raw).hexdigest() != old_source['bundle_hash']):
        raise ValueError('Historical 3803 bundle does not match the original receipt')
    old_env = UnityPy.load(Apk.decode(old_raw))
    old_objects = {(str(obj.path_id), obj.type.name): obj for obj in old_env.objects}
    if len(old_objects) != len(old_env.objects):
        raise ValueError('Historical 3803 object identities are ambiguous')
    original_records = []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        if sha(read(union['path'])) != union['sha256']:
            raise ValueError('Current native input union changed')
        body = list(apk.objects(old_source['bundle']))
        current_objects = {(str(obj.path_id), obj.type.name): obj for obj in body}
        if len(current_objects) != len(body) or set(current_objects) != set(old_objects):
            raise ValueError('Current 3803 object identities differ')
        kinds = collections.Counter()
        for key, before in old_objects.items():
            after = current_objects[key]
            if key[1] != 'AssetBundle':
                if before.get_raw_data() != after.get_raw_data():
                    raise ValueError('A current 3803 graph object differs: ' + str(key))
                kinds[key[1]] += 1
        old_file = old_env.objects[0].assets_file
        current_file = body[0].assets_file
        external = lambda f: [(x.path, bytes(x.guid).hex(), x.type) for x in f.externals]
        old_refs, new_refs = external(old_file), external(current_file)
        if (old_file.name.lower() != current_file.name.lower() or len(old_refs) != len(new_refs)
                or [i for i, pair in enumerate(zip(old_refs, new_refs), 1) if pair[0] != pair[1]] != [1]):
            raise ValueError('The 3803 external reference table changed beyond the checked slot')
        inspected = 0
        for obj in body:
            if obj.type.name in GRAPH_TYPES:
                inspected += 1
                if list(changed_slot_pointers(obj.read_typetree())):
                    raise ValueError('An effect graph object uses the changed external reference slot')
        if inspected != sum(kinds[name] for name in GRAPH_TYPES):
            raise ValueError('Not all effect graph object types were inspected')
        for row in history['originals']:
            record = row['source']
            matches = [obj for obj in apk.objects(record['bundle'])
                       if str(obj.path_id) == record['path_id'] and obj.type.name == 'GameObject']
            if len(matches) != 1 or sha(matches[0].get_raw_data()) != row['original_game_object_sha256']:
                raise ValueError('The current effect graph root differs: ' + row['id'])
            current_source = apk.provenance(matches[0])
            if row['id'] != '3803' and (current_source['bundle_hash'] != record['bundle_hash']
                    or current_source['raw_sha256'] != record['raw_sha256']
                    or current_source['raw_size'] != record['raw_size']):
                raise ValueError('The current wing source bundle differs: ' + row['id'])
            original_records.append(dict(id=row['id'], original_sha256=row['original_game_object_sha256'],
                                         cab=matches[0].assets_file.name, source=current_source))

    config_new = config_bytes.replace(b'"manifest": "884_156692"', b'"manifest": "911_156995"')
    expected_prefabs = {BASE + row['resource'].removeprefix('Combat/MonsterBodyEffects/') + '.prefab'
                        for row in config['graphs']}
    if len(expected_prefabs) != 5 or not expected_prefabs.issubset(previous):
        raise ValueError('The installed effect prefab paths changed')
    outputs = [dict(path=path, sha256=inputs[path], meta_sha256=inputs[path + '.meta'])
               for path in sorted(expected_prefabs)]
    outputs.append(dict(path=CONFIG, sha256=sha(config_new), previous_sha256=inputs[CONFIG],
                        meta_sha256=inputs[CONFIG + '.meta']))
    for path in ('official-source.json', 'scripts/bind_current_monster_body_effects.py',
                 'scripts/current_native_apk.py', 'scripts/official_apk.py', 'scripts/official_source.py',
                 'scripts/official_bundle_reader.py', 'scripts/official_cloud_cache.py'):
        read(path)
    for path, expected in inputs.items():
        if sha((ROOT / path).read_bytes()) != expected:
            raise ValueError('An effect source changed during comparison: ' + path)
    receipt = dict(manifest=source.version, apk_sha256=source.apk_sha256,
        inputs={path: digest for path, digest in inputs.items() if path != CONFIG},
        originals=original_records, outputs=outputs, dependencies=dependency_records,
        entity_comparison=dict(historical_source=old_source, historical_url=OLD_URL + bundle_file,
            original_cab=current_file.name, same_object_counts=dict(sorted(kinds.items())),
            asset_bundle_index_changed=True, changed_external_slot=1,
            historical_external=old_refs[0], current_external=new_refs[0],
            graph_object_types=sorted(GRAPH_TYPES), graph_objects_checked=inspected,
            graph_references_to_changed_external_slot=0),
        operation='Preserve the five installed original-format effect prefabs and GUIDs. The 3803 original objects used by their particle graphs are byte-identical, and their object types do not reference the changed external table slot. The four wing bundles are byte-identical. Bind the installed textures, materials, mesh and shader through their current source receipts.')
    return config_bytes, config_new, receipt


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    before, after, receipt = build()
    if args.apply:
        target = ROOT / CONFIG
        if target.read_bytes() != before or (ROOT / RECEIPT).exists():
            raise ValueError('Effect files changed before installation')
        temp = target.with_name('.' + target.name + '.' + uuid.uuid4().hex + '.tmp')
        try:
            temp.write_bytes(after)
            temp.replace(target)
            (ROOT / RECEIPT).write_bytes((json.dumps(receipt, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
        finally:
            if temp.exists():
                temp.unlink()
    print('Current body effect roots:', len(receipt['originals']),
          'particle graph objects:', receipt['entity_comparison']['graph_objects_checked'],
          'current dependencies:', len(receipt['dependencies']), 'installed:', args.apply, flush=True)


if __name__ == '__main__':
    main()
