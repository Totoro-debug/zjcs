"""Bind the installed monster Animator state and clip references to current originals."""
import hashlib
import json
from pathlib import Path

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from prepare_battle_game_animators import GUID, documents, verify_graph
from prepare_battle_live_monsters import entity_prefab_family, verify_monster_motion
from UnityPy.classes import PPtr


BASE = 'unity/Assets/Official/Combat/NativeMonsters'
INVENTORY = BASE + '/inventory.json'
SOURCE_RECEIPT = 'assets/reference/battle-animation/live-monsters-source-manifest.json'
OUTPUT = 'unity/Assets/Game/Resources/Combat/monster-animator-bindings.json'
HISTORY = 'assets/reference/battle-animation/monster-animator-bindings-source-manifest.json'
RECEIPT = 'assets/reference/battle-animation/current-monster-animator-bindings-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build():
    source = OfficialSource()
    if source.version != '911_156995':
        raise ValueError('Review the selected monster Animator source')
    inputs = {}

    def read(path):
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    before = read(OUTPUT)
    metadata = read(OUTPUT + '.meta')
    history = json.loads(read(HISTORY))
    receipt = json.loads(read(SOURCE_RECEIPT))
    inventory_raw = read(INVENTORY)
    inventory = json.loads(inventory_raw)
    bindings = json.loads(before)
    if (history['manifest'] != '884_156692' or bindings['manifest'] != history['manifest']
            or inventory['manifest'] != receipt['manifest'] or history['outputs'][OUTPUT] != sha(before)
            or history['outputs'][OUTPUT + '.meta'] != sha(metadata)
            or receipt['outputs'][INVENTORY] != sha(inventory_raw)):
        raise ValueError('Existing monster Animator inputs differ from their source receipts')
    by_id = {row['entityId']: row for row in inventory['models']}
    if (len(by_id) != len(inventory['models'])
            or len({row['entityId'] for row in bindings['models']}) != len(bindings['models'])):
        raise ValueError('Existing monster Animator identities are ambiguous')

    names, clips_by_guid = {}, {}
    extraction = receipt['source_extraction']
    for model in bindings['models']:
        for state in model['states']:
            if not state['clip']:
                continue
            path = BASE + '/' + state['clip']
            for item in (path, path + '.meta'):
                if sha(read(item)) != history['inputs'][item]:
                    raise ValueError('Existing monster animation input changed: ' + item)
            guid = GUID.search((ROOT / (path + '.meta')).read_text(encoding='utf-8'))[1]
            clip_doc, = documents((ROOT / path).read_bytes()).values()
            if clip_doc['m_Name'] != state['animation'] or (guid in names and names[guid] != state['animation']):
                raise ValueError('Existing monster clip name or identity differs: ' + path)
            names[guid] = state['animation']
            native_path = 'ExportedProject/Assets/' + state['clip'].removeprefix('animators/')
            native = extraction['nativeAnimatorSources'][native_path]
            old = extraction['sources'][native['original']]
            row = dict(path=path, name=state['animation'], original=native['original'],
                       original_sha256=old['payload_sha256'])
            if guid in clips_by_guid and clips_by_guid[guid] != row:
                raise ValueError('Existing monster clip GUID is ambiguous: ' + guid)
            clips_by_guid[guid] = row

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
    metadata_path = (source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix()
    if sha(read(metadata_path)) != code['metadata_sha256']:
        raise ValueError('Current original metadata differs')
    official_code = source.verify_code_files([
        source.prepared_path / 'official-code/client-source/AnimationController.cs',
        source.prepared_path / 'official-code/client-source/MyPlayableOverrideAnimator.cs'])
    schemas = CurrentSchemas(managed)
    originals = []
    with CurrentNativeApk(cache, source.version) as apk:
        union = apk.native_union_identity
        if sha(read(union['path'])) != union['sha256']:
            raise ValueError('Current original bundle union differs')
        for binding in bindings['models']:
            entity = binding['entityId']
            row = by_id[entity]
            path = BASE + '/' + row['nativeController']
            for item in (path, path + '.meta'):
                expected = history['inputs'].get(item, receipt['outputs'].get(item))
                if expected is None or sha(read(item)) != expected:
                    raise ValueError('Existing monster Animator asset differs: ' + item)
            native = documents((ROOT / path).read_bytes())
            family = entity_prefab_family(apk, entity)
            objects = apk.objects(f'prefabs_ecentity_fight_{family}_{entity}')
            component, = [obj for obj in objects if obj.type.name == 'MonoBehaviour'
                          and obj.read(check_read=False).m_Script.read().m_ClassName == 'AnimationController']
            fields = schemas.read(component)
            animator = PPtr(**fields['myAnimator'], assetsfile=component.assets_file).deref()
            controller = animator.read().m_Controller.deref()
            if controller.type.name != 'AnimatorController':
                raise ValueError('Current actor has another original controller type: ' + str(entity))
            selected = []

            def verify_current_motion(original_controller, state, converted, native_docs, native_names):
                verify_monster_motion(original_controller, state, converted, native_docs, native_names)
                trees = state['m_BlendTreeConstantArray']
                if not trees:
                    return
                if len(trees) != 1 or len(trees[0]['data']['m_NodeArray']) != 1:
                    raise ValueError('Current state has an unsupported blend-tree motion')
                source_node = trees[0]['data']['m_NodeArray'][0]['data']
                if source_node['m_ChildIndices']:
                    raise ValueError('Current state has an unsupported blended motion')
                obj = original_controller.read().m_AnimationClips[source_node['m_ClipID']].deref()
                clip = clips_by_guid[converted['m_Motion']['guid']]
                old_cab, old_id = clip['original'].rsplit(':', 1)
                if (obj.assets_file.name.lower() != old_cab.lower() or obj.path_id != int(old_id)
                        or obj.read().m_Name != clip['name'] or sha(obj.get_raw_data()) != clip['original_sha256']):
                    raise ValueError('Current exact state clip differs: ' + clip['path'])
                selected.append(dict(path=clip['path'], original=clip['original'],
                    source=apk.provenance(obj), cab=obj.assets_file.name, sha256=sha(obj.get_raw_data())))

            graph = verify_graph(controller, native, names, verify_current_motion)
            original_states = [layer['layer'] + '.' + state for layer in graph['layers'] for state in layer['states']]
            if original_states != [state['state'] for state in binding['states']]:
                raise ValueError('Current state ordering differs from the installed binding: ' + str(entity))
            if len(selected) != sum(bool(state['clip']) for state in binding['states']):
                raise ValueError('Current state clip count differs from the installed binding: ' + str(entity))
            originals.append(dict(entityId=entity, graph=graph, component=dict(source=apk.provenance(component),
                sha256=sha(component.get_raw_data())), controller=dict(source=apk.provenance(controller),
                cab=controller.assets_file.name, sha256=sha(controller.get_raw_data())), clips=selected))

    for path in ('scripts/bind_current_monster_animator_bindings.py', 'scripts/prepare_battle_game_animators.py',
                 'scripts/prepare_battle_live_monsters.py', 'scripts/prepare_partner_native_battle_animators.py',
                 'scripts/current_component_schemas.py', 'scripts/current_native_apk.py', 'scripts/official_apk.py',
                 'unity/Assets/Game/Runtime/Presentation/Combat/OfficialBattleMonsterAnimatorBindings.cs'):
        read(path)
    for path, expected in inputs.items():
        if sha((ROOT / path).read_bytes()) != expected:
            raise ValueError('Monster Animator input changed during extraction: ' + path)
    previous_version = b'"manifest":"884_156692"'
    if before.count(previous_version) != 1:
        raise ValueError('Preserve the original monster Animator binding serialization')
    after = before.replace(previous_version, b'"manifest":"911_156995"', 1)
    updated = json.loads(after)
    if updated['models'] != bindings['models'] or updated['manifest'] != source.version:
        raise ValueError('Unexpected monster Animator binding payload change')
    receipt_path = ROOT / RECEIPT
    if receipt_path.exists():
        raise ValueError('Preserve the existing current monster Animator receipt')
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, official_code=official_code, schemas=schemas.records, originals=originals,
        outputs=[dict(path=OUTPUT, previous_sha256=sha(before), sha256=sha(after), meta_sha256=sha(metadata))],
        operation='Compare each current original Animator state graph and the actual clip PPtr for every installed binding. Preserve identical ordered states, clip identities, JSON layout and Unity metadata; update the source version only. Clip and controller assets retain their separately recorded provenance.')
    (ROOT / OUTPUT).write_bytes(after)
    receipt_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print('Bound existing monster Animator state graphs to current originals:', len(originals))


if __name__ == '__main__':
    build()
