"""Bind installed summon lifecycle graphs and role data to current originals."""
import argparse
import hashlib
import json
import urllib.request
import uuid

from UnityPy.classes import PPtr
from bind_current_unchanged_map14_prefab_graphs import graph
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource
from verify_battle_skill_graph_rules import verify_selected_components


HISTORY = 'assets/reference/battle-animation/summon-role-views-source-manifest.json'
RECEIPT = 'assets/reference/battle-animation/current-summon-role-views-source-manifest.json'
BASE = 'unity/Assets/Official/Combat/SummonRoleViews/Resources/Combat/SummonRoleViews/'
CONFIGS = (BASE + 'graphs.json', BASE + 'role-views.json')
RULES = 'unity/Assets/Official/Combat/battle-rules.json'
DEPENDENCIES = ('assets/reference/current-existing-material-payloads-source-manifest.json',
                'assets/reference/current-additional-native-textures-source-manifest.json',
                'assets/reference/current-existing-mesh-payloads-source-manifest.json',
                'assets/reference/current-existing-shaders-coverage-source-manifest.json')
ENTITY_PATHS = {str(i): 'Assets/Config/EC/FightMonster_part21.g.bytes' for i in (3932, 3935)}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bundle_hash(record):
    return record.get('raw_sha256', record.get('bundle_sha256'))


def bundle_size(record):
    return record.get('raw_size', record.get('bundle_size'))


def historical_bundle(record):
    name = record['bundle_hash'] + '.bundle'
    candidates = (ROOT / '.tools/source-packages/cloud/runtime/202610291150884/DefaultPackage' / name,
                  ROOT / '.tools/source-packages/cloud/DefaultPackage' / name)
    path = next((path for path in candidates if path.is_file()), None)
    if path is not None:
        raw = path.read_bytes()
    else:
        url = record.get('url', 'https://zhangjcsdl.leiting.com/patch/202610291150884/Android/DefaultPackage/' + name)
        with urllib.request.urlopen(url, timeout=30) as response:
            raw = response.read()
    if (len(raw) != bundle_size(record) or sha(raw) != bundle_hash(record)
            or hashlib.md5(raw).hexdigest() != record['bundle_hash']):
        raise ValueError('A historical summon bundle differs from its source receipt')
    return UnityPy.load(Apk.decode(raw))


def build():
    source = OfficialSource()
    if source.version != '911_156995':
        raise ValueError('Review the selected summon source')
    inputs = {}

    def read(path):
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    if history['manifest'] != '884_156692':
        raise ValueError('Historical summon source changed')
    previous = {row['path']: row['sha256'] for row in history['outputs']}
    if len(previous) != len(history['outputs']):
        raise ValueError('Historical summon outputs are ambiguous')
    config_bytes = {path: read(path) for path in CONFIGS}
    for path, raw in config_bytes.items():
        if (inputs[path] != previous[path] or json.loads(raw)['manifest'] != history['manifest']
                or raw.count(b'"manifest": "884_156692"') != 1):
            raise ValueError('An existing summon configuration changed: ' + path)
    graph_config, role_config = (json.loads(config_bytes[path]) for path in CONFIGS)
    rows = {row['entityId']: row for row in role_config['roles']}
    original_roles = {row['entityId']: row for row in history['original_role_views']}
    if len(rows) != 6 or set(rows) != set(original_roles):
        raise ValueError('The installed summon selection changed')
    graph_ids = {row['id'] for row in graph_config['graphs']}
    originals = {row['id']: row for row in history['originals']}
    if len(originals) != 5 or graph_ids != set(originals):
        raise ValueError('The installed summon graph selection changed')

    current = {}
    for receipt_path in DEPENDENCIES:
        receipt = json.loads(read(receipt_path))
        if receipt['manifest'] != source.version or receipt['apk_sha256'] != source.apk_sha256:
            raise ValueError('A summon dependency belongs to another source')
        for item in receipt['outputs']:
            if item['path'] in previous:
                current.setdefault(item['path'], []).append((receipt_path, item))
    deps = {}
    for path in previous:
        if not path.endswith(('.mat', '.asset', '.shader')):
            continue
        matches = current.get(path, [])
        if len(matches) != 1:
            raise ValueError('Current summon dependency is missing or ambiguous: ' + path)
        owner, item = matches[0]
        if sha(read(path)) != item['sha256'] or sha(read(path + '.meta')) != item['meta_sha256']:
            raise ValueError('An installed summon dependency changed: ' + path)
        deps[path] = dict(receipt=owner, sha256=item['sha256'], meta_sha256=item['meta_sha256'])
    if len(deps) != 19:
        raise ValueError('The current summon dependency selection changed')
    for path, expected in previous.items():
        digest = sha(read(path))
        if path in deps:
            expected = deps[path]['sha256']
        elif path.endswith('.meta') and path[:-5] in deps:
            expected = deps[path[:-5]]['meta_sha256']
        if digest != expected:
            raise ValueError('An installed summon output changed: ' + path)
    prefab_paths = {path for path in previous if path.endswith('.prefab')}
    if len(prefab_paths) != 5:
        raise ValueError('The installed summon prefab selection changed')
    paths_by_name = {path.rsplit('/', 1)[-1][:-7]: path for path in prefab_paths}
    if set(paths_by_name) != graph_ids:
        raise ValueError('Summon prefab names are ambiguous')

    rules = json.loads(read(RULES))['entities']
    definitions = {str(entity): {'FightRoleCharacterComponent': rules[str(entity)]['FightRoleCharacterComponent']}
                   for entity in rows}
    components = verify_selected_components(definitions, source_version=source.version, entity_paths=ENTITY_PATHS)
    for section in ('runtime_source_manifests', 'formatters'):
        for item in components[section]:
            if sha(read(item['path'])) != item['sha256']:
                raise ValueError('Current summon EC source changed: ' + item['path'])
    for fragment in components['fragments']:
        for entity, record in fragment['entities'].items():
            values = record['components']['FightRoleCharacterComponent']
            if (rows[int(entity)]['DestroyOnDie'] != values['DestroyOnDie']
                    or rows[int(entity)]['DestroyDelayTime'] != values['DestroyDelayTime']):
                raise ValueError('Current summon retirement fields differ: ' + entity)

    code_path = (source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()
    code = json.loads(read(code_path))
    if code['manifest'] != source.version or code['apk_sha256'] != source.apk_sha256:
        raise ValueError('Current official assembly receipt differs')
    cache = source.prepared_path / 'native-conversion'
    managed = cache / 'inputs/Managed'
    for name, record in code['assemblies'].items():
        path = (managed / name).relative_to(ROOT).as_posix()
        if sha(read(path)) != record['decoded_sha256']:
            raise ValueError('Current managed assembly differs: ' + name)
    metadata = (source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix()
    if sha(read(metadata)) != code['metadata_sha256']:
        raise ValueError('Current official metadata differs')
    official_code = source.verify_code_files([source.prepared_path / 'official-code/client-source/ECFightRoleCharacterView.cs'])
    schemas = CurrentSchemas(managed)
    graph_records, role_records = [], []
    with CurrentNativeApk(cache, source.version) as apk:
        union = apk.native_union_identity
        if sha(read(union['path'])) != union['sha256']:
            raise ValueError('Current native input union differs')
        current_roots = {}
        for name, row in originals.items():
            old = row['source']
            found = [obj for obj in apk.objects(old['bundle'])
                     if str(obj.path_id) == old['path_id'] and obj.type.name == 'GameObject']
            if len(found) != 1 or sha(found[0].get_raw_data()) != row['original_game_object_sha256']:
                raise ValueError('A current summon graph root differs: ' + name)
            obj = found[0]
            current_source = apk.provenance(obj)
            comparison = None
            if name != 'playable_3935_generate':
                if (current_source['bundle_hash'] != old['bundle_hash']
                        or bundle_hash(current_source) != bundle_hash(old)
                        or bundle_size(current_source) != bundle_size(old)):
                    raise ValueError('A summon graph bundle differs: ' + name)
            else:
                old_env = historical_bundle(old)
                old_root, = [item for item in old_env.objects if str(item.path_id) == old['path_id']]
                old_graph, current_graph = graph(old_root), graph(obj)
                old_external = [(item.path, bytes(item.guid).hex(), item.type) for item in old_root.assets_file.externals]
                current_external = [(item.path, bytes(item.guid).hex(), item.type) for item in obj.assets_file.externals]
                if old_graph != current_graph or old_external != current_external:
                    raise ValueError('The selected 3935 generation graph or reference table differs')
                comparison = dict(objects=current_graph, historical_external=old_external, current_external=current_external)
            current_roots[name] = obj
            graph_records.append(dict(id=name, path=paths_by_name[name], historical=old,
                                      source=current_source, original_sha256=sha(obj.get_raw_data()), comparison=comparison))

        for entity, row in rows.items():
            old = original_roles[entity]
            found = [obj for obj in apk.objects(old['source']['bundle'])
                     if str(obj.path_id) == old['source']['path_id'] and obj.type.name == 'MonoBehaviour']
            if len(found) != 1 or sha(found[0].get_raw_data()) != old['object_sha256']:
                raise ValueError('A current summon view differs: ' + str(entity))
            driver = found[0]
            fields = schemas.read(driver)
            if fields != old['driver_fields']:
                raise ValueError('A current summon view schema differs: ' + str(entity))
            refs = {item['rid']: item for item in fields['references']['RefIds']}
            views = [refs[p['rid']] for p in fields['mECViews']
                     if refs[p['rid']]['type']['class'] == 'ECFightRoleCharacterView']
            if len(views) != 1 or views[0] != old['ordered_character_view']:
                raise ValueError('A current ordered summon view differs: ' + str(entity))
            data = views[0]['data']
            if (row['tryOnStart'] != bool(data['mTryDiePlayableOnStart'])
                    or row['mGenerateDelayTime'] != data['mGenerateDelayTime']
                    or row['mGeneratePlayableNeedDelay'] != bool(data['mGeneratePlayableNeedDelay'])
                    or data['mDelayVisibilityParts']):
                raise ValueError('Current summon lifecycle fields differ: ' + str(entity))
            old_env = historical_bundle(old['source'])
            old_driver, = [obj for obj in old_env.objects if str(obj.path_id) == old['source']['path_id']]
            pointer_records = []
            for field in ('mDiePlayable', 'mDieOnStartPlayable', 'mGeneratePlayable'):
                pointer = data[field]
                if not pointer['m_PathID']:
                    if row[field]:
                        raise ValueError('The summon config introduces an absent graph')
                    continue
                index = pointer['m_FileID']
                before = old_driver.assets_file.name if index == 0 else old_driver.assets_file.externals[index - 1].path
                after = driver.assets_file.name if index == 0 else driver.assets_file.externals[index - 1].path
                target = PPtr(assetsfile=driver.assets_file, **pointer).deref()
                name = target.read().m_Name
                root = current_roots.get(name)
                if (before.lower() != after.lower() or root is None or target.path_id != root.path_id
                        or target.assets_file.name.lower() != root.assets_file.name.lower()
                        or row[field] != 'Combat/SummonRoleViews/' + paths_by_name[name].removeprefix(BASE)[:-7]):
                    raise ValueError('A current summon lifecycle reference differs: ' + str(entity) + ' ' + field)
                pointer_records.append(dict(field=field, pointer=pointer, historical_external=before,
                                            current_external=after, graph=name))
            role_records.append(dict(entityId=entity, historical=old['source'], source=apk.provenance(driver),
                                     original_sha256=old['object_sha256'], references=pointer_records))

    config_new = {path: raw.replace(b'"manifest": "884_156692"', b'"manifest": "911_156995"')
                  for path, raw in config_bytes.items()}
    for path in ('official-source.json', 'scripts/bind_current_summon_role_views.py',
                 'scripts/current_native_apk.py', 'scripts/official_apk.py', 'scripts/official_source.py',
                 'scripts/current_component_schemas.py', 'scripts/verify_battle_skill_graph_rules.py',
                 'scripts/bind_current_unchanged_map14_prefab_graphs.py'):
        read(path)
    for path, expected in inputs.items():
        if sha((ROOT / path).read_bytes()) != expected:
            raise ValueError('A summon source changed during verification: ' + path)
    outputs = [dict(path=path, sha256=inputs[path], meta_sha256=inputs[path + '.meta']) for path in sorted(prefab_paths)]
    outputs.extend(dict(path=path, sha256=sha(config_new[path]), previous_sha256=inputs[path],
                        meta_sha256=inputs[path + '.meta']) for path in CONFIGS)
    receipt = dict(manifest=source.version, apk_sha256=source.apk_sha256,
        inputs={path: digest for path, digest in inputs.items() if path not in CONFIGS},
        outputs=outputs, graph_sources=graph_records, role_sources=role_records,
        selected_character_components=components, official_code=official_code, dependencies=deps,
        operation='Retain the installed original-format summon lifecycle prefabs and GUIDs. Bind the selected current native graphs, role fields, exact lifecycle pointers and character components; preserve the existing local runtime resource paths.')
    return config_bytes, config_new, receipt


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    before, after, receipt = build()
    if args.apply:
        if (ROOT / RECEIPT).exists() or any((ROOT / path).read_bytes() != raw for path, raw in before.items()):
            raise ValueError('Summon files changed before installation')
        for path, raw in after.items():
            target = ROOT / path
            temp = target.with_name('.' + target.name + '.' + uuid.uuid4().hex + '.tmp')
            try:
                temp.write_bytes(raw)
                temp.replace(target)
            finally:
                if temp.exists():
                    temp.unlink()
        (ROOT / RECEIPT).write_bytes((json.dumps(receipt, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Current summon graphs:', len(receipt['graph_sources']), 'role views:', len(receipt['role_sources']),
          'dependencies:', len(receipt['dependencies']), 'installed:', args.apply, flush=True)


if __name__ == '__main__':
    main()
