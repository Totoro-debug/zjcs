"""Bind installed furniture repair effects to the selected current source."""
import hashlib
import json
import re
import urllib.request

from bind_current_unchanged_map14_prefab_graphs import graph
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource
from prepare_current_partner_native import documents, pointer
from prepare_home_repair_effect_native import FURNITURE, HOUSE_SLOTS


HISTORY = 'assets/reference/home-repair-effect-native-source-manifest.json'
RECEIPT = 'assets/reference/current-home-repair-effects-source-manifest.json'
SCENE = 'unity/Assets/StreamingAssets/Home/scene.json'
CATALOG = 'unity/Assets/Game/Resources/Home/HomeRepairEffectAssets.asset'
BASE = 'unity/Assets/Official/Home/RepairEffectsNative/'
DEPENDENCIES = ('assets/reference/current-identical-native-assets-source-manifest.json',
                'assets/reference/current-existing-native-textures-source-manifest.json',
                'assets/reference/current-native-shader-domains-source-manifest.json')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value, assets_file):
    if isinstance(value, dict):
        if set(value) == {'m_FileID', 'm_PathID'}:
            index = value['m_FileID']
            cab = assets_file.name if index == 0 else assets_file.externals[index - 1].path if index > 0 else str(index)
            return dict(cab=cab.lower().rsplit('/', 1)[-1], path=value['m_PathID'])
        return {key: canonical(child, assets_file) for key, child in value.items()}
    if isinstance(value, list):
        return [canonical(child, assets_file) for child in value]
    return value


def old_bundle(record):
    name = record['bundle_hash'] + '.bundle'
    candidates = (ROOT / '.tools/source-packages/cloud/runtime/202610291150884/DefaultPackage' / name,
                  ROOT / '.tools/source-packages/cloud/DefaultPackage' / name)
    path = next((item for item in candidates if item.is_file()), None)
    if path:
        raw = path.read_bytes()
    else:
        url = 'https://zhangjcsdl.leiting.com/patch/202610291150884/Android/DefaultPackage/' + name
        with urllib.request.urlopen(url, timeout=30) as response:
            raw = response.read()
    if (len(raw) != record['raw_size'] or sha(raw) != record['raw_sha256']
            or hashlib.md5(raw).hexdigest() != record['bundle_hash']):
        raise ValueError('A historical furniture bundle differs from its source receipt')
    return UnityPy.load(Apk.decode(raw))


def build():
    source = OfficialSource()
    if source.version != '911_156995':
        raise ValueError('Review the selected furniture source')
    inputs = {}

    def read(path):
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    def guid(path):
        match = re.search(rb'^guid: ([0-9a-f]{32})\s*$', read(path + '.meta'), re.MULTILINE)
        if not match:
            raise ValueError('Missing or invalid Unity GUID: ' + path)
        return match.group(1).decode()

    history = json.loads(read(HISTORY))
    if history['manifest'] != '884_156692':
        raise ValueError('Historical furniture source changed')
    entries = {row['name']: row for row in history['entries']}
    if len(entries) != 10 or set(entries) != set(FURNITURE):
        raise ValueError('The installed furniture selection changed')
    previous = history['installed_output_sha256']
    candidates = {}
    for receipt_path in DEPENDENCIES:
        receipt = json.loads(read(receipt_path))
        if receipt['manifest'] != source.version or receipt['apk_sha256'] != source.apk_sha256:
            raise ValueError('A repair effect dependency belongs to another source')
        for row in receipt['outputs']:
            if row['path'] in previous:
                candidates.setdefault(row['path'], []).append((receipt_path, row))
    dependencies = {}
    for path in previous:
        if path == CATALOG or not path.endswith(('.mat', '.shader', '.asset')):
            continue
        matches = candidates.get(path, [])
        if len(matches) != 1:
            raise ValueError('A current repair effect dependency is missing or ambiguous: ' + path)
        owner, row = matches[0]
        if sha(read(path)) != row['sha256'] or sha(read(path + '.meta')) != row['meta_sha256']:
            raise ValueError('An installed repair effect dependency changed: ' + path)
        dependencies[path] = dict(receipt=owner, sha256=row['sha256'], meta_sha256=row['meta_sha256'])
    if len(dependencies) != 11:
        raise ValueError('The repair effect dependency selection changed')
    for path, expected in previous.items():
        if path in dependencies:
            expected = dependencies[path]['sha256']
        elif path.endswith('.meta') and path[:-5] in dependencies:
            expected = dependencies[path[:-5]]['meta_sha256']
        if sha(read(path)) != expected:
            raise ValueError('An installed repair effect output changed: ' + path)
    catalog = documents(read(CATALOG).decode('utf-8'))[11400000]['MonoBehaviour']
    installed = {row['Type']: row for row in catalog['Entries']}
    if len(installed) != 10 or set(installed) != set(FURNITURE.values()):
        raise ValueError('The installed repair effect catalog changed')
    scene = json.loads(read(SCENE))
    for name, row in entries.items():
        path = BASE + name + '.prefab'
        value = installed[FURNITURE[name]]
        if (value['Prefab'] != row['root'] or value['Prefab']['guid'] != guid(path)
                or [value['RootOffset'][axis] for axis in ('x', 'y', 'z')] != row['rootPosition']
                or value['ShowTime'] != row['showTime'] or value['FullTime'] != row['fullTime']):
            raise ValueError('An installed repair effect binding differs: ' + name)

    code_path = (source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()
    code = json.loads(read(code_path))
    if code['manifest'] != source.version or code['apk_sha256'] != source.apk_sha256:
        raise ValueError('Current official assembly receipt differs')
    cache = source.prepared_path / 'native-conversion'
    managed = cache / 'inputs/Managed'
    for name, row in code['assemblies'].items():
        path = (managed / name).relative_to(ROOT).as_posix()
        if sha(read(path)) != row['decoded_sha256']:
            raise ValueError('A current managed assembly differs: ' + name)
    metadata = (source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix()
    if sha(read(metadata)) != code['metadata_sha256']:
        raise ValueError('Current official metadata differs')
    official_code = source.verify_code_files([
        source.prepared_path / 'official-code/client-source/HomeEntityManagerMono.cs',
        source.prepared_path / 'official-code/client-source/Home.ActorBehaviour.Entity.Creator/HomeEntityCreateData.cs'])
    schemas = CurrentSchemas(managed)
    graphs, slots = [], []
    with CurrentNativeApk(cache, source.version) as apk:
        union = apk.native_union_identity
        if sha(read(union['path'])) != union['sha256']:
            raise ValueError('Current native input union differs')
        scene_objects = list(apk.objects('defaultpackage_assets_scenes_main.bundle'))
        manager, = [obj for obj in scene_objects if obj.type.name == 'MonoBehaviour'
                    and obj.read(check_read=False).m_Script.deref().read(check_read=False).m_ClassName == 'HomeEntityManagerMono']
        manager_fields = schemas.read(manager)
        house_row, = [row for row in manager_fields['HomeThemeSlotDict']['mSerializeBuffer'] if row['Key'] == 1]
        house_slot = pointer(house_row['Value'], manager)
        house_objects = list(apk.objects('defaultpackage_assets_prefabs_home_dynamic_theme_house.bundle'))
        house, = [obj for obj in house_objects if obj.type.name == 'GameObject' and obj.read().m_Name == 'House'
                  and not obj.read().m_Component[0].component.read().m_Father.path_id]

        def descendants(transform):
            yield transform
            for child in transform.read().m_Children:
                yield from descendants(child.deref())

        def chain(transform):
            result = []
            while transform:
                value = transform.read()
                pos, scale, rot = value.m_LocalPosition, value.m_LocalScale, value.m_LocalRotation
                if (scale.x, scale.y, scale.z) != (1, 1, 1) or (rot.x, rot.y, rot.z, rot.w) != (0, 0, 0, 1):
                    raise ValueError('A current furniture slot has non-identity rotation or scale')
                result.append(dict(name=value.m_GameObject.read().m_Name, position=[pos.x, pos.y, pos.z],
                                   cab=transform.assets_file.name, path_id=str(transform.path_id),
                                   original_sha256=sha(transform.get_raw_data()), source=apk.provenance(transform)))
                transform = value.m_Father.deref() if value.m_Father.path_id else None
            return result

        house_transforms = list(descendants(house.read().m_Component[0].component.deref()))
        outer = chain(house_slot)
        for name, kind in FURNITURE.items():
            if name in HOUSE_SLOTS:
                slot, = [obj for obj in house_transforms if obj.read().m_GameObject.read().m_Name == HOUSE_SLOTS[name]]
                current_chain = chain(slot) + outer
            else:
                slot_row, = [row for row in manager_fields['FurnitureSlotDict']['mSerializeBuffer'] if row['Key'] == kind]
                current_chain = chain(pointer(slot_row['Value'], manager))
            old_chain = history['slot_chains'][name]
            if [(x['name'], x['position']) for x in current_chain] != [(x['name'], x['position']) for x in old_chain]:
                raise ValueError('A current furniture slot chain changed: ' + name)
            position = [sum(item['position'][i] for item in current_chain) for i in range(3)]
            local, = [row for row in scene['furniture'] if row['type'] == kind]
            if local['slot'] != position:
                raise ValueError('The installed furniture position differs: ' + name)
            slots.append(dict(name=name, position=position, chain=current_chain))

        for name, row in entries.items():
            found = {}
            for field in ('sourceRoot', 'sourceController', 'sourceEffect'):
                identity = row[field]
                original = history['objects'][identity]
                cab, path_id = identity.rsplit(':', 1)
                matches = [obj for obj in apk.objects(original['source']['bundle'])
                           if obj.assets_file.name.lower() == cab.lower() and str(obj.path_id) == path_id]
                if len(matches) != 1 or sha(matches[0].get_raw_data()) != original['original_sha256']:
                    raise ValueError('A current repair effect root or controller differs: ' + name + ' ' + field)
                found[field] = matches[0]
            root, controller, effect = found['sourceRoot'], found['sourceController'], found['sourceEffect']
            root_value = root.read()
            if root_value.m_Name != name:
                raise ValueError('A current furniture root name differs: ' + name)
            root_transform = root_value.m_Component[0].component.deref().read()
            p, s, r = root_transform.m_LocalPosition, root_transform.m_LocalScale, root_transform.m_LocalRotation
            if ([p.x, p.y, p.z] != row['rootPosition'] or (s.x, s.y, s.z) != (1, 1, 1)
                    or (r.x, r.y, r.z, r.w) != (0, 0, 0, 1)):
                raise ValueError('A current furniture root transform differs: ' + name)
            fields = schemas.read(controller)
            actual_effect = pointer(fields['mRepairEffect'], controller)
            if (actual_effect.path_id != effect.path_id or actual_effect.assets_file.name != effect.assets_file.name
                    or fields['mRepairEffectShowTime'] != row['showTime']
                    or fields['mRepairEffectFullTime'] != row['fullTime']):
                raise ValueError('A current repair effect controller differs: ' + name)
            parent = effect.read().m_Component[0].component.deref().read().m_Father.read()
            p, s, r = parent.m_LocalPosition, parent.m_LocalScale, parent.m_LocalRotation
            if (parent.m_GameObject.read().m_Name.casefold() != 'other' or parent.m_Father.read().m_GameObject.path_id != root.path_id
                    or (p.x, p.y, p.z) != (0, 0, 0) or (s.x, s.y, s.z) != (1, 1, 1)
                    or (r.x, r.y, r.z, r.w) != (0, 0, 0, 1)):
                raise ValueError('A current repair effect parent differs: ' + name)
            old_source = history['objects'][row['sourceEffect']]['source']
            old_env = old_bundle(old_source)
            old_effect, = [obj for obj in old_env.objects if str(obj.path_id) == old_source['path_id']]
            before, after = graph(old_effect), graph(effect)
            if set(before) != set(after) or any(before[key]['type'] != after[key]['type'] for key in before):
                raise ValueError('A current repair effect hierarchy differs: ' + name)
            old_objects = {str(obj.path_id): obj for obj in old_env.objects}
            current_objects = {str(obj.path_id): obj for obj in apk.objects(old_source['bundle'])}
            for key in before:
                left, right = old_objects[key], current_objects[key]
                if canonical(left.read_typetree(), left.assets_file) != canonical(right.read_typetree(), right.assets_file):
                    raise ValueError('A current repair effect field or resolved pointer differs: ' + name + ' ' + key)
            graphs.append(dict(name=name, historical=old_source, source=apk.provenance(effect),
                root=apk.provenance(root), controller=apk.provenance(controller),
                original_root_sha256=sha(root.get_raw_data()), original_controller_sha256=sha(controller.get_raw_data()),
                original_effect_sha256=sha(effect.get_raw_data()), objects=after,
                changed_raw_objects=[key for key in before if before[key] != after[key]],
                comparison='All hierarchy fields and serialized pointers resolve to identical original CAB/path identities.'))

    for path in ('official-source.json', 'scripts/bind_current_home_repair_effects.py',
                 'scripts/current_native_apk.py', 'scripts/official_apk.py', 'scripts/official_source.py',
                 'scripts/current_component_schemas.py', 'scripts/prepare_current_partner_native.py',
                 'scripts/prepare_home_repair_effect_native.py', 'scripts/bind_current_unchanged_map14_prefab_graphs.py'):
        read(path)
    for path, expected in inputs.items():
        if sha((ROOT / path).read_bytes()) != expected:
            raise ValueError('A repair effect source changed during verification: ' + path)
    selected = [CATALOG] + [BASE + name + '.prefab' for name in FURNITURE]
    return dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=[dict(path=path, sha256=inputs[path], meta_sha256=inputs[path + '.meta']) for path in selected],
        graph_sources=graphs, slot_chains=slots, dependencies=dependencies, official_code=official_code,
        manager=dict(cab=manager.assets_file.name, path_id=str(manager.path_id),
                     original_sha256=sha(manager.get_raw_data()), source=apk.provenance(manager)),
        operation='Retain the existing repair effect prefabs, catalog and GUIDs. Bind current furniture slot chains, original effect hierarchy and controller fields, and current material, texture and shader dependencies.')


def main():
    receipt = build()
    target = ROOT / RECEIPT
    if target.exists():
        raise ValueError('Preserve the existing current repair effect receipt')
    target.write_bytes((json.dumps(receipt, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Bound current furniture repair effects:', len(receipt['graph_sources']),
          'slot chains:', len(receipt['slot_chains']), 'dependencies:', len(receipt['dependencies']), flush=True)


if __name__ == '__main__':
    main()
