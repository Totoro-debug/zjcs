"""Rebuild only installed NPC fighter skeleton/atlas/PNG resources from current inputs."""
import argparse
from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess

from PIL import Image
from UnityPy.classes.PPtr import PPtr
from official_apk import ROOT
from official_source import OfficialSource
from official_manifest import read_asset_manifest
from current_native_apk import CurrentNativeApk
from current_component_schemas import CurrentSchemas
from bind_current_minimap_prefab_graphs import sha
from official_spine_binary_reader import parse_split_binary_object


HISTORY = 'assets/reference/partner-battle-fighters-source-manifest.json'
RECEIPT = 'assets/reference/current-npc-fighter-resources-source-manifest.json'
PREFIX = 'unity/Assets/Official/Combat/NpcFighters/'


def source_key(obj):
    return obj.assets_file.name + ':' + str(obj.path_id)


def as_existing(value, prototype):
    if isinstance(prototype, dict):
        assert isinstance(value, dict) and value.keys() == prototype.keys(), 'NPC renderer field layout changed'
        return {k: as_existing(value[k], v) for k, v in prototype.items()}
    if isinstance(prototype, list):
        if isinstance(value, dict) and value.keys() == {'x', 'y'}:
            assert len(prototype) == 2
            value = [value['x'], value['y']]
        assert isinstance(value, list)
        return [as_existing(v, prototype[0]) for v in value] if prototype else value
    if isinstance(prototype, bool):
        assert value in (0, 1)
        return bool(value)
    return value


def aliases_for(controller, record):
    """Read current controller and override pointers rather than a historical catalog."""
    overrides = {}
    selected = controller
    while controller.type.name == 'AnimatorOverrideController':
        record(controller)
        fields = controller.read_typetree(check_read=True)
        for row in fields['m_Clips']:
            original = PPtr(**row['m_OriginalClip'], assetsfile=controller.assets_file).deref()
            if row['m_OverrideClip']['m_PathID']:
                replacement = PPtr(**row['m_OverrideClip'], assetsfile=controller.assets_file).deref()
                overrides.setdefault(source_key(original), record(replacement))
        controller = PPtr(**fields['m_Controller'], assetsfile=controller.assets_file).deref()
    assert controller.type.name == 'AnimatorController'
    record(controller)
    fields = controller.read_typetree(check_read=True)
    strings = dict(fields['m_TOS'])
    clips = []
    for pointer in controller.read().m_AnimationClips:
        obj = record(pointer.deref())
        clips.append(overrides.get(source_key(obj), obj).peek_name())
    result = {}
    for machine in fields['m_Controller']['m_StateMachineArray']:
        for row in machine['data']['m_StateConstantArray']:
            state = row['data']
            name = strings[state['m_NameID']]
            for tree in state['m_BlendTreeConstantArray']:
                for node in tree['data']['m_NodeArray']:
                    index = node['data']['m_ClipID']
                    if index >= len(clips):
                        continue
                    clip = clips[index]
                    result[name] = result[name.lower()] = clip
                    result[clip.rsplit('/', 1)[-1]] = clip
    result.update(idle_01=result['Idle'], run_01=result['Run'], die_01=result['Die'],
        hit_01=result['Damage'], skill_01=result['Skill'], attack_01=result['Skill'])
    return result, source_key(selected)


def stage(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    work.mkdir(parents=True, exist_ok=True)
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, native, original, originals, jobs, fighters = {}, {}, {}, {}, {}, []

    def read(path):
        assert path not in dirty, ('Concurrent input edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    assert json.loads(read('official-source.json'))['active'] == source.version
    history = json.loads(read(HISTORY))
    previous = history['fight_npc_appearance']
    installed = {r['path']: r for r in history['outputs']}
    for path in installed:
        raw, meta = read(path), read(path + '.meta')
        original[path] = dict(sha256=sha(raw), meta_sha256=sha(meta), historical_sha256=installed[path]['sha256'])
        originals[path] = raw
        inputs.pop(path)
    old_config = json.loads(originals[PREFIX + 'fighters.json'])
    assert old_config['fighters'] == previous['fighters']
    basis = json.loads(read('assets/reference/official-map/current-region-label-native-graphs-source-manifest.json'))
    assert basis['manifest'] == source.version and basis['apk_sha256'] == source.apk_sha256
    for path, digest in basis['inputs'].items():
        if path.endswith(('.dll', '/code-manifest.json', '/global-metadata.dat')):
            assert sha(read(path)) == digest
    schemas = CurrentSchemas(source.prepared_path / 'native-conversion/inputs/Managed')
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        def record(obj):
            native[source_key(obj)] = dict(source=apk.provenance(obj), type=obj.type.name,
                name=obj.peek_name(), object_sha256=sha(obj.get_raw_data()))
            return obj

        def pointer(value, owner):
            return record(PPtr(**value, assetsfile=owner.assets_file).deref())

        def text(obj, suffix):
            record(obj)
            raw = obj.read().m_Script
            raw = raw if isinstance(raw, bytes) else raw.encode('utf8', 'surrogateescape')
            target = work / 'raw' / (sha(raw) + suffix)
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists():
                target.write_bytes(raw)
            assert sha(target.read_bytes()) == sha(raw)
            return target

        current_routes = read_asset_manifest(source.manifest_bytes('DefaultPackage', apk.archive))
        embedded = read_asset_manifest(apk.archive.read(f'assets/yoo/DefaultPackage/PackageManifest_DefaultPackage_{source.apk_version}.v3.bytes'))
        routes = {r['path']: r for r in embedded if r['bundle'] in apk.index}
        routes.update({r['path']: r for r in current_routes})
        by_guid = {r['guid']: r for r in routes.values() if r['guid']}
        pages_by_name = {}
        for row in routes.values():
            if row['path'].startswith('Assets/AppearanceAssets/Npc/') and '/Atlas/High/' in row['path']:
                pages_by_name.setdefault(Path(row['path']).name, []).append(row)
        states = {}
        for old in previous['fighters']:
            stem = old['stem']
            bundle = f"defaultpackage_assets_prefabs_ecentity_fight_fightnpc_{old['entityClassId']}.bundle"
            components = {}
            for obj in apk.objects(bundle):
                if obj.type.name != 'MonoBehaviour':
                    continue
                script = obj.read(check_read=False).m_Script.read()
                if script.m_ClassName in ('AppearanceCombineSkin', 'SpineLazyAnimLoad', 'SkeletonMecanim'):
                    assert script.m_ClassName not in components, 'More than one current NPC rig component'
                    components[script.m_ClassName] = record(obj)
            assert len(components) == 3, ('Current NPC rig components changed', old['classId'], list(components))
            renderer = components['SkeletonMecanim']
            fields = schemas.read(renderer)
            projected = {k: v for k, v in fields.items() if k not in ('m_GameObject', 'm_Enabled', 'm_Script', 'm_Name')}
            projected = as_existing(projected, old['renderer'])
            skeleton = pointer(fields['skeletonDataAsset'], renderer)
            skeleton_fields = schemas.read(skeleton)
            assert len(skeleton_fields['atlasAssets']) == 1
            assert skeleton_fields['defaultMix'] == 0.20000000298023224
            atlas = pointer(skeleton_fields['atlasAssets'][0], skeleton)
            atlas_fields = schemas.read(atlas)
            assert atlas_fields['textureLoadingMode'] == 0 and not atlas_fields['onDemandTextureLoader']['m_PathID']
            atlas_file = pointer(atlas_fields['atlasFile'], atlas)
            binary = pointer(skeleton_fields['skeletonJSON'], skeleton)
            skin_fields = schemas.read(components['AppearanceCombineSkin'])
            assert not skin_fields['IsUI'] and not skin_fields['UseRandomSkin'] and skin_fields['WorkOnPlaying']
            skins = skin_fields['CombineSkins']
            lazy = components['SpineLazyAnimLoad']
            lazy_fields = schemas.read(lazy)
            split = pointer(lazy_fields['mSplitBinarySo'], lazy)
            split_fields = schemas.read(split)
            definition = parse_split_binary_object(split.get_raw_data())
            assert definition['strings'] == split_fields['StringArray']
            assert definition['no_split_animations'] == split_fields['ListNoSplitAnimationNames']
            assert definition['animations'] == [dict(name=r['ContentName'], asset_guid=r['TextAsset']['mAssetGuid'].lower()) for r in split_fields['ListAnimationContent']]
            go = renderer.read(check_read=False).m_GameObject.deref()
            animator, = [p.component.deref() for p in go.read().m_Component if p.component.type.name == 'Animator']
            record(animator)
            controller = record(animator.read().m_Controller.deref())
            aliases, controller_key = aliases_for(controller, record)
            required = set(aliases.values())
            split_animations = {}
            for row in definition['animations']:
                if row['name'] not in required:
                    continue
                route = by_guid[row['asset_guid']]
                obj = apk.asset(route['bundle'], route['path'])
                split_animations[row['name']] = str(text(obj, '.anim.bytes'))
            missing = required - split_animations.keys() - set(definition['no_split_animations'])
            assert not missing - {'BoolTemplate', 'EntrySkill', 'LoopSkill', 'EscapeSkill', 'Skill'}, ('Current NPC animation missing', stem, missing)
            aliases = {k: v for k, v in aliases.items() if v not in missing}
            transforms = []
            transform, = [p.component.deref() for p in go.read().m_Component if p.component.type.name == 'Transform']
            while True:
                record(transform)
                value = transform.read()
                owner = record(value.m_GameObject.deref())
                transforms.append(dict(name=owner.peek_name(),
                    position={k: getattr(value.m_LocalPosition, k) for k in 'xyz'},
                    rotation={k: getattr(value.m_LocalRotation, k) for k in 'xyzw'},
                    scale={k: getattr(value.m_LocalScale, k) for k in 'xyz'}))
                if not value.m_Father.path_id:
                    break
                transform = value.m_Father.deref()
            transforms.reverse()
            job = dict(skeleton=str(text(binary, '.skel.bytes')), atlas=str(text(atlas_file, '.atlas.txt')),
                split_animations=split_animations, string_table=definition['strings'], keep_skins=skins,
                output=str(work / 'staged' / (PREFIX + stem + '.skel.bytes')),
                output_atlas=str(work / 'staged' / (PREFIX + stem + '.atlas.txt')))
            jobs[stem] = job
            fighter = dict(classId=old['classId'], entityClassId=old['entityClassId'], stem=stem,
                scale=skeleton_fields['scale'], skins=skins, renderer=projected, controller=controller_key,
                modelTransforms=transforms, animations=[dict(name=k, spineName=v) for k, v in sorted(aliases.items())])
            assert fighter.keys() == old.keys() - {'pages'}
            fighters.append(fighter)
            states[stem] = dict(renderer=source_key(renderer), skeleton=source_key(skeleton), atlas=source_key(atlas),
                binary=source_key(binary), atlas_text=source_key(atlas_file), split_definition=source_key(split),
                skin_component=source_key(components['AppearanceCombineSkin']))
            print('Prepared current NPC fighter:', old['classId'], len(aliases), 'aliases', flush=True)
        job_path = work / 'jobs.json'
        job_path.write_text(json.dumps(jobs, ensure_ascii=False, indent=2), 'utf8')
        result_path = work / 'reassembly.json'
        subprocess.run(['node', str(ROOT / 'scripts/repack_battle_spine.mjs'), str(job_path), str(result_path)], cwd=ROOT, check=True)
        results = json.loads(result_path.read_bytes())
        outputs, textures, dependencies = [], {}, {}

        def output(path, payload, provenance):
            assert path in original or path in dependencies, ('Unselected new dependency', path)
            target = work / 'staged' / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(payload)
            previous = original.get(path, {})
            meta_sha = previous.get('meta_sha256') or dependencies[path]['meta_sha256']
            outputs.append(dict(path=path, previous_sha256=previous.get('sha256'), sha256=sha(payload),
                meta_sha256=meta_sha, historical_sha256=previous.get('historical_sha256'),
                required_dependency=dependencies.get(path), **provenance))

        for fighter in fighters:
            stem = fighter['stem']
            result = results[stem]
            assert result['version'] == previous['reassembly'][stem]['version'] == '4.2.28', 'Spine binary version changed'
            assert result['pages']
            body_name = 'npc_' + str(fighter['classId']) + '.png'
            body, = pages_by_name[body_name]
            folder = 'npc_big_model' if '/npc_big_model/' in body['path'] else 'npc_middle_model'
            fighter['pages'] = []
            for name in result['pages']:
                route, = [r for r in pages_by_name[name] if '/' + folder + '/Atlas/High/' in r['path']]
                path = PREFIX + name
                texture = record(apk.asset(route['bundle'], route['path']))
                assert texture.type.name == 'Texture2D'
                value = texture.read()
                image = value.image
                if path in originals:
                    with Image.open(BytesIO(originals[path])) as old_image:
                        assert old_image.format == 'PNG' and old_image.mode == image.mode
                        previous_dimensions = list(old_image.size)
                        old_pixels = old_image.tobytes()
                else:
                    assert image.mode == 'RGBA' and not (ROOT / path).exists() and not (ROOT / (path + '.meta')).exists()
                    template = PREFIX + body_name + '.meta'
                    metadata = read(template)
                    identity = sha(('zjcs-current-npc-fighter-dependency:' + path).encode())[:32]
                    metadata, count = re.subn(rb'(?m)^guid: [a-f0-9]{32}', b'guid: ' + identity.encode(), metadata)
                    assert count == 1
                    target_meta = work / 'staged' / (path + '.meta')
                    target_meta.parent.mkdir(parents=True, exist_ok=True)
                    if path in dependencies:
                        assert dependencies[path]['meta_sha256'] == sha(metadata), 'Required page importer templates differ'
                    target_meta.write_bytes(metadata)
                    dependencies.setdefault(path, dict(meta_sha256=sha(metadata), metadata_template=template,
                        reason='Atlas page referenced by the retained current default/selected skin graph of existing NPC fighters', users=[]))
                    dependencies[path]['users'].append(fighter['classId'])
                    old_pixels = None
                    previous_dimensions = None
                stream = BytesIO()
                image.save(stream, format='PNG')
                payload = originals[path] if old_pixels == image.tobytes() else stream.getvalue()
                if path in textures:
                    assert textures[path]['sha256'] == sha(payload), 'Current users split an existing NPC texture'
                else:
                    output(path, payload, dict(source=apk.provenance(texture), object_sha256=sha(texture.get_raw_data()),
                        width=image.width, height=image.height, mode=image.mode, pixels_sha256=sha(image.tobytes()),
                        previous_dimensions=previous_dimensions,
                        format='Existing PNG channel format and path retained; current page dimensions and pixels paired with the current atlas'))
                    textures[path] = outputs[-1]
                fighter['pages'].append(dict(name=name, file=name))
            for suffix in ('.skel.bytes', '.atlas.txt'):
                path = PREFIX + stem + suffix
                payload = (work / 'staged' / path).read_bytes()
                assert sha(payload) == result['output_sha256' if suffix == '.skel.bytes' else 'atlas_sha256']
                output(path, payload, dict(fighter_id=fighter['classId'], current_native_graph=states[stem],
                    format='Existing Spine 4.2.28 skeleton and atlas syntax; original current skin/timeline bytes reassembled through the existing decoder/repacker'))
        assert len(fighters) == len(previous['fighters']) == 51
        config = deepcopy(old_config)
        config['manifest'] = source.version
        config['fighters'] = fighters
        payload = (json.dumps(config, ensure_ascii=False, indent=2) + '\n').encode()
        if b'\r\n' in originals[PREFIX + 'fighters.json']:
            payload = payload.replace(b'\n', b'\r\n')
        output(PREFIX + 'fighters.json', payload, dict(format='Existing fighter catalog fields and renderer projections; only installed NPC selections, current aliases and transforms'))
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
    for name in ('refresh_current_npc_fighter_resources.py', 'repack_battle_spine.mjs', 'official_spine_binary_reader.py',
                 'official_manifest.py', 'current_native_apk.py', 'official_apk.py', 'current_component_schemas.py', 'official_unity_schema.py'):
        path = 'scripts/' + name
        inputs[path] = sha((ROOT / path).read_bytes())
    module = ROOT / '.tools/character-art-node/node_modules/@esotericsoftware/spine-core/dist'
    for path in module.glob('*.js'):
        if path.name != 'BattleBinaryProbe.js':
            inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        if row['previous_sha256'] is None:
            assert not (ROOT / row['path']).exists() and not (ROOT / (row['path'] + '.meta')).exists()
        else:
            assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
            assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        native_objects=native, schemas=schemas.records, fighters=fighters, reassembly=results,
        operation='Stage only the existing 51 NPC fighter selections from current official component, controller, skeleton, split-animation, atlas and texture pointers. Retain current selected skin/timeline bytes, 4.2.28 serialization, matching PNG formats and existing paths/GUIDs. Derived Unity loaders/catalog entries must be synchronized before installation; no unused NPC or atlas page is converted.')
    (work / 'npc-fighter-plan.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf8')
    print('Staged current NPC fighter resources:', len(outputs), 'changed:', sum(r['sha256'] != r['previous_sha256'] for r in outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    stage(parser.parse_args().work.resolve())
