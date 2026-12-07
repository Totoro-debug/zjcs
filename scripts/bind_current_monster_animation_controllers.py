"""Bind installed monster application-controller settings to current originals."""
import hashlib
import json
from pathlib import Path

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from prepare_battle_live_monsters import entity_prefab_family
from UnityPy.classes import PPtr


INVENTORY = 'unity/Assets/Official/Combat/NativeMonsters/inventory.json'
INVENTORY_RECEIPT = 'assets/reference/battle-animation/live-monsters-source-manifest.json'
OUTPUT = 'unity/Assets/Game/Resources/Combat/monster-animation-controllers.json'
HISTORY = 'assets/reference/battle-animation/monster-animation-controllers-source-manifest.json'
RECEIPT = 'assets/reference/battle-animation/current-monster-animation-controller-bindings-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build():
    source = OfficialSource()
    if source.version != '911_156995':
        raise ValueError('Review the selected monster controller source')
    inputs = {}

    def read(path):
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    inventory_raw = read(INVENTORY)
    inventory = json.loads(inventory_raw)
    inventory_receipt = json.loads(read(INVENTORY_RECEIPT))
    before = read(OUTPUT)
    meta = read(OUTPUT + '.meta')
    history = json.loads(read(HISTORY))
    if sha(inventory_raw) != inventory_receipt['outputs'][INVENTORY]:
        raise ValueError('Existing native monster inventory differs from its source')
    if (history['manifest'] != '884_156692' or history['outputs'][OUTPUT] != sha(before)
            or history['outputs'][OUTPUT + '.meta'] != sha(meta)):
        raise ValueError('Existing monster controller bindings differ from their source')
    bindings = json.loads(before)
    if bindings['manifest'] != history['manifest']:
        raise ValueError('Existing monster controller version differs')
    by_id = {row['entityId']: row for row in inventory['models']}
    selected = bindings['models']
    if len(by_id) != len(inventory['models']) or len({row['entityId'] for row in selected}) != len(selected):
        raise ValueError('Existing monster controller identities are ambiguous')

    code_path = (source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()
    code = json.loads(read(code_path))
    if code['manifest'] != source.version or code['apk_sha256'] != source.apk_sha256:
        raise ValueError('Current official assembly receipt differs')
    cache = source.prepared_path / 'native-conversion'
    managed = cache / 'inputs/Managed'
    for name, row in code['assemblies'].items():
        path = (managed / name).relative_to(ROOT).as_posix()
        if sha(read(path)) != row['decoded_sha256']:
            raise ValueError('Current managed assembly differs: ' + name)
    metadata = (source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix()
    if sha(read(metadata)) != code['metadata_sha256']:
        raise ValueError('Current official metadata differs')
    official_code = source.verify_code_files([
        source.prepared_path / 'official-code/client-source/AnimationController.cs'])
    schemas = CurrentSchemas(managed)
    originals = []
    with CurrentNativeApk(cache, source.version) as apk:
        union = apk.native_union_identity
        if sha(read(union['path'])) != union['sha256']:
            raise ValueError('Current original bundle union differs')
        for previous in selected:
            entity = previous['entityId']
            row = by_id[entity]
            family = entity_prefab_family(apk, entity)
            objects = apk.objects(f'prefabs_ecentity_fight_{family}_{entity}')
            component, = [obj for obj in objects if obj.type.name == 'MonoBehaviour'
                          and obj.read(check_read=False).m_Script.read().m_ClassName == 'AnimationController']
            fields = schemas.read(component)
            owner = component.read(check_read=False).m_GameObject.deref()
            root_transform, = [ref.component.deref() for ref in owner.read().m_Component
                               if ref.component.deref().type.name == 'Transform']
            if root_transform.read().m_Father.path_id or owner.read().m_Name != row['transforms'][0]['name']:
                raise ValueError('Current controller is not on the installed entity root: ' + str(entity))
            animator = PPtr(**fields['myAnimator'], assetsfile=component.assets_file).deref()
            if animator.type.name != 'Animator':
                raise ValueError('Current controller does not reference an Animator: ' + str(entity))
            node, = [ref.component.deref() for ref in animator.read().m_GameObject.read().m_Component
                     if ref.component.deref().type.name == 'Transform']
            path = []
            while node.path_id != root_transform.path_id:
                path.append(node.read().m_GameObject.read().m_Name)
                node = node.read().m_Father.deref()
            path.reverse()
            if path != [value['name'] for value in row['transforms'][1:]]:
                raise ValueError('Current Animator hierarchy differs from the installed actor: ' + str(entity))
            current = dict(entityId=entity, animatorPath='/'.join(path),
                initOnAwake=bool(fields['InitOnAwake']), createOverride=bool(fields['CreateOverrideController']),
                notCreateGraph=bool(fields['NotCreateGraph']), resetOnDisable=bool(fields['mResetAnimatorInitedOnDisable']),
                enabled=bool(fields['m_Enabled']))
            if current != previous:
                raise ValueError('Current monster controller fields changed: ' + str(entity))
            originals.append(dict(entityId=entity, fields=fields, objects=[
                dict(source=apk.provenance(obj), sha256=sha(obj.get_raw_data()))
                for obj in (component, animator, root_transform)]))

    for path in ('scripts/bind_current_monster_animation_controllers.py',
                 'scripts/prepare_battle_monster_animation_controllers.py',
                 'scripts/prepare_battle_live_monsters.py', 'scripts/current_component_schemas.py',
                 'scripts/current_native_apk.py', 'scripts/official_apk.py',
                 'unity/Assets/Game/Runtime/Presentation/Combat/OfficialBattleMonsterAnimationController.cs'):
        read(path)
    for path, expected in inputs.items():
        if sha((ROOT / path).read_bytes()) != expected:
            raise ValueError('Monster controller input changed during extraction: ' + path)
    previous_version = b'"manifest":"884_156692"'
    if before.count(previous_version) != 1:
        raise ValueError('Preserve the original monster controller serialization')
    after = before.replace(previous_version, b'"manifest":"911_156995"', 1)
    updated = json.loads(after)
    if updated['models'] != selected or updated['manifest'] != source.version:
        raise ValueError('Unexpected monster controller payload change')
    receipt_path = ROOT / RECEIPT
    if receipt_path.exists():
        raise ValueError('Preserve the existing current monster controller receipt')
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, official_code=official_code, schemas=schemas.records, originals=originals,
        outputs=[dict(path=OUTPUT, previous_sha256=sha(before), sha256=sha(after), meta_sha256=sha(meta))],
        operation='Read the current controller, actual Animator pointer and complete parent chain for every existing binding. Preserve identical controller fields, entity order, JSON format and Unity metadata; update the source version only.')
    (ROOT / OUTPUT).write_bytes(after)
    receipt_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print('Bound existing monster animation controllers to current originals:', len(originals))


if __name__ == '__main__':
    build()
