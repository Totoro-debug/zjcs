"""Recover original Home controllers for the shared native actor renderer."""
import argparse
import hashlib
import json
from pathlib import Path

from official_apk import Apk, ROOT
from official_manifest import read_asset_manifest
from prepare_battle_game_animators import documents, verify_graph, GUID
from prepare_unity_map13_sources import encode, meta


DEST = ROOT / 'unity/Assets/Official/Home/NativeAnimators/Resources/Home/NativeAnimators'
RECEIPT = ROOT / 'assets/reference/character-creation/home-animators-source-manifest.json'
NAMES = tuple(f'{sex}_Home_{profession}_Controller.overrideController'
              for sex in ('Male', 'Female') for profession in ('Zhanshi', 'Fashi'))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build(work):
    if not (work / '.zjcs-validation.json').is_file():
        raise ValueError('An owned validation workspace is required')
    tools = (Path(__file__).resolve(), ROOT / 'scripts/prepare_battle_game_animators.py')
    tool_hashes = {path: sha(path.read_bytes()) for path in tools}
    with Apk.current() as apk:
        cache = apk.source.prepared_path / 'native-conversion'
        receipt_path = next((cache / name for name in ('native-export-all-source-manifest.json',
            'native-export-source-manifest.json') if (cache / name).is_file()), None)
        if receipt_path is None:
            raise FileNotFoundError('Current native export has no source receipt')
        conversion_raw = receipt_path.read_bytes()
        conversion = json.loads(conversion_raw)
        if conversion['manifest'] != apk.version \
                or sha((cache / 'source-manifest.json').read_bytes()) != conversion['input_manifest_sha256'] \
                or sha((apk.source.prepared_path / 'code-manifest.json').read_bytes()) != conversion['code_manifest_sha256']:
            raise ValueError('Current original controller conversion inputs changed')
        export = cache / conversion['export_directory']
        checked = {row['path']: row['sha256'] for row in conversion['outputs']}
        source = export / 'ExportedProject/Assets/AppearanceAssets/Character/Model'
        by_guid = {}
        for path in source.rglob('*.meta'):
            match = GUID.search(path.read_text('utf8'))
            if match:
                if match[1] in by_guid:
                    raise ValueError('Converted Home controller dependency GUID collision')
                by_guid[match[1]] = path.with_suffix('')
        pending = [source / 'Anim/Home' / name for name in NAMES]
        action_clips = {}
        action_inputs = []
        for asset, proof in (
            ('unity/Assets/Game/Resources/Home/forced-story-actions.json',
             'assets/reference/character-creation/home-forced-story-actions-source-manifest.json'),
            ('unity/Assets/Game/Resources/Home/Decoration/actor-actions.json',
             'assets/reference/home-decoration-actor-actions-source-manifest.json')):
            action_path, action_receipt = ROOT / asset, ROOT / proof
            action_proof = json.loads(action_receipt.read_bytes())
            if action_proof['manifest'] != apk.version or sha(action_path.read_bytes()) != action_proof['output']['sha256']:
                raise ValueError('Current forced Home action input changed: ' + asset)
            action_inputs.extend((action_path, action_receipt))
            actions = json.loads(action_path.read_bytes())
            for binding in actions['behaviours']['Player'].values():
                for node in actions['graphs'][binding['graphGuid']]['nodes'].values():
                    if node['_type'] == 'ActionPlayOverrideClipNode':
                        name, path_id = node['_clipName'], node['AnimationClip']['m_PathID']
                        if name in action_clips and action_clips[name] != path_id:
                            raise ValueError('Conflicting original forced Home motion: ' + name)
                        action_clips[name] = path_id
                        pending.append(source / 'Male_1/Anim' / (name.replace('/', '_') + '.anim'))
        closure = set()
        while pending:
            path = pending.pop()
            if path in closure:
                continue
            closure.add(path)
            for digest in GUID.findall(path.read_text('utf8')):
                pending.append(by_guid[digest])
        for path in closure:
            for item in (path, Path(str(path) + '.meta')):
                if sha(item.read_bytes()) != checked[item.relative_to(export).as_posix()]:
                    raise ValueError('Converted Home controller dependency changed: ' + str(item))
        native_names = {GUID.search(Path(str(path) + '.meta').read_text('utf8'))[1]:
            next(iter(documents(path.read_bytes()).values()))['m_Name'] for path in closure}
        remap = {digest: sha(('zjcs:home-animators:' + path.relative_to(source).as_posix()).encode())[:32]
                 for digest, path in by_guid.items() if path in closure}
        originals = {}

        def register(obj):
            value = obj.read()
            key = obj.type.name, value.m_Name
            variants = originals.setdefault(key, {})
            identity = obj.assets_file.name + ':' + str(obj.path_id)
            if identity in variants:
                return
            variants[identity] = obj
            if obj.type.name == 'AnimatorController':
                for pointer in value.m_AnimationClips:
                    register(pointer.deref())
            elif obj.type.name == 'AnimatorOverrideController':
                register(value.m_Controller.deref())
                for pair in value.m_Clips:
                    for field in ('m_OriginalClip', 'm_OverrideClip'):
                        pointer = getattr(pair, field)
                        if pointer.m_PathID:
                            register(pointer.deref())

        assets = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage'))
        for name in NAMES:
            row, = [row for row in assets if row['path'].endswith('/Anim/Home/' + name)]
            obj, = [ptr.deref() for path, ptr in apk.container(row['bundle']) if path == row['path']
                    and ptr.deref().type.name == 'AnimatorOverrideController']
            register(obj)
        for name, path_id in action_clips.items():
            obj, = [obj for obj in apk.objects('defaultpackage_assets_appearanceassets_character_model_male_1_anim.bundle')
                if obj.type.name == 'AnimationClip' and obj.path_id == path_id and obj.read().m_Name == name]
            # The official forced-action graph supplies this exact clip object to
            # both sexes. The shared native renderer resolves its name against
            # the selected actor's own skeleton; no sex-specific substitute is made.
            register(obj)
        resolved = {}
        for path in closure:
            fields = next(iter(documents(path.read_bytes()).values()))
            kind = 'AnimationClip' if path.suffix == '.anim' else 'AnimatorController' if path.suffix == '.controller' else 'AnimatorOverrideController'
            candidates = list(originals[kind, fields['m_Name']].values())
            original_path = 'Assets/AppearanceAssets/Character/Model/' + path.relative_to(source).as_posix()
            rows = [row for row in assets if row['path'].lower() == original_path.lower()]
            if rows:
                located = [ptr.deref() for row in rows for asset_path, ptr in apk.container(row['bundle'])
                    if asset_path.lower() == row['path'].lower() and ptr.deref().type.name == kind
                    and ptr.deref().read().m_Name == fields['m_Name']]
                identities = {(obj.assets_file.name, obj.path_id) for obj in located}
                candidates = [obj for obj in candidates if (obj.assets_file.name, obj.path_id) in identities]
            elif len(candidates) > 1:
                sex = 'male' if 'Male_1' in path.parts else 'female' if 'Female_1' in path.parts else None
                if sex:
                    candidates = [obj for obj in candidates if 'character_model_' + sex + '_1' in apk.provenance(obj)['bundle']]
            if len(candidates) != 1:
                raise ValueError('Resolve exact original Home asset identity: ' + original_path + ': '
                    + repr([apk.provenance(obj) for obj in candidates]))
            resolved[GUID.search(Path(str(path) + '.meta').read_text('utf8'))[1]] = candidates[0]

        def same_object(first, second):
            return first.assets_file.name == second.assets_file.name and first.path_id == second.path_id

        def verify_motion(owner, state, target, native, names):
            trees = state['m_BlendTreeConstantArray']
            if len(trees) != 1 or len(trees[0]['data']['m_NodeArray']) != 1:
                raise ValueError('Recover the original Home blended state before binding it')
            node = trees[0]['data']['m_NodeArray'][0]['data']
            if node['m_ChildIndices']:
                raise ValueError('Recover the original Home blend children before binding them')
            expected = owner.read().m_AnimationClips[node['m_ClipID']].deref()
            if not same_object(resolved[target['m_Motion']['guid']], expected):
                raise ValueError('Original Home state clip object differs, including its sex-specific source')

        staged = work / 'home-native-animators'
        outputs, records, graphs, resources, motions = {}, [], {}, {}, {}
        for path in sorted(closure):
            native = documents(path.read_bytes())
            fields = next(iter(native.values()))
            kind = 'AnimationClip' if path.suffix == '.anim' else 'AnimatorController' if path.suffix == '.controller' else 'AnimatorOverrideController'
            original = resolved[GUID.search(Path(str(path) + '.meta').read_text('utf8'))[1]]
            if kind == 'AnimatorController':
                graphs[path.relative_to(source).as_posix()] = verify_graph(original, native, native_names, verify_motion)
            elif kind == 'AnimatorOverrideController':
                actual = original.read()
                if not same_object(resolved[fields['m_Controller']['guid']], actual.m_Controller.deref()) \
                        or len(fields['m_Clips']) != len(actual.m_Clips):
                    raise ValueError('Original Home controller override base or count differs')
                for first, second in zip(actual.m_Clips, fields['m_Clips']):
                    for field in ('m_OriginalClip', 'm_OverrideClip'):
                        pointer, reference = getattr(first, field), second[field]
                        if not pointer.m_PathID:
                            if reference['fileID'] != 0:
                                raise ValueError('Original Home null override differs')
                        elif not same_object(resolved[reference['guid']], pointer.deref()):
                            raise ValueError('Original Home ordered clip override differs')
            else:
                clip = original.read().m_MuscleClip
                settings = fields['m_AnimationClipSettings']
                if abs(settings['m_StopTime'] - clip.m_StopTime) > .000001 \
                        or bool(settings['m_LoopTime']) != bool(clip.m_LoopTime):
                    raise ValueError('Original Home animation duration or loop setting differs')
            target = DEST / path.relative_to(source)
            for first, last in ((path, target), (Path(str(path) + '.meta'), Path(str(target) + '.meta'))):
                raw = GUID.sub(lambda match: 'guid: ' + remap[match[1]], first.read_text('utf8'))
                raw = ('\n'.join(line.rstrip() for line in raw.splitlines()) + '\n').encode('utf8')
                relative = last.relative_to(ROOT).as_posix()
                staged_path = staged / relative
                staged_path.parent.mkdir(parents=True, exist_ok=True)
                staged_path.write_bytes(raw)
                outputs[relative] = sha(raw)
            records.append(dict(native=path.relative_to(ROOT).as_posix(), native_sha256=sha(path.read_bytes()),
                source=apk.provenance(original), object_sha256=sha(original.get_raw_data()), type=kind, name=fields['m_Name']))
            if kind != 'AnimationClip':
                resources[original.type.name + ':' + fields['m_Name']] = dict(
                    resource='Home/NativeAnimators/' + path.relative_to(source).with_suffix('').as_posix(),
                    path=target.relative_to(ROOT).as_posix(), guid=remap[GUID.search(Path(str(path) + '.meta').read_text('utf8'))[1]])
            elif fields['m_Name'] in action_clips:
                if original.path_id != action_clips[fields['m_Name']]:
                    raise ValueError('Forced Home motion object differs from its action graph')
                motions[fields['m_Name']] = dict(resource='Home/NativeAnimators/' + path.relative_to(source).with_suffix('').as_posix(),
                    path=target.relative_to(ROOT).as_posix(), guid=remap[GUID.search(Path(str(path) + '.meta').read_text('utf8'))[1]],
                    duration=original.read().m_MuscleClip.m_StopTime, loop=bool(original.read().m_MuscleClip.m_LoopTime))
        code = apk.source.prepared_path / 'official-code/client-source'
        sources = apk.source.verify_code_files([code / relative for relative in (
            'AppearanceSystem.Runtime/AppearanceAddressUtils.cs', 'AppearanceSystem.Runtime/AppearanceUtils.cs',
            'AppearanceSystem/PlayerAnimatorAppearance.cs', 'Home/HomePlayerBehaviour.cs')])
        for path in (Path(__file__), ROOT / 'scripts/prepare_battle_game_animators.py', *action_inputs):
            sources[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        if any(sha(path.read_bytes()) != digest for path, digest in tool_hashes.items()) \
                or receipt_path.read_bytes() != conversion_raw:
            raise RuntimeError('Home Animator recovery inputs changed during preparation')
        proof = dict(manifest=apk.version, sources=sources,
            native_receipt=dict(path=receipt_path.relative_to(ROOT).as_posix(), sha256=sha(conversion_raw)),
            native_export_completed=conversion['completed'], selected_files_verified=len(closure) * 2,
            graphs=graphs, objects=records, controllers=resources, forced_motions=motions, outputs=outputs)
        (work / RECEIPT.name).write_bytes(encode(proof))
        print('Recovered original Home controller closure:', len(closure), 'assets', flush=True)


def install(work):
    from official_source import OfficialSource
    if not (work / '.zjcs-validation.json').is_file():
        raise ValueError('An owned validation workspace is required')
    receipt = json.loads((work / RECEIPT.name).read_bytes())
    if receipt['manifest'] != OfficialSource().version:
        raise ValueError('Staged Home Animator source is no longer selected')
    native = receipt['native_receipt']
    if sha((ROOT / native['path']).read_bytes()) != native['sha256']:
        raise ValueError('Home Animator conversion receipt changed after preparation')
    for path, digest in receipt['sources'].items():
        if sha((ROOT / path).read_bytes()) != digest:
            raise ValueError('Home Animator recovery input changed: ' + path)
    for relative, digest in receipt['outputs'].items():
        raw = (work / 'home-native-animators' / relative).read_bytes()
        if sha(raw) != digest:
            raise ValueError('Staged Home Animator changed: ' + relative)
        path = ROOT / relative
        if path.exists() and sha(path.read_bytes()) != digest:
            raise ValueError('Refusing to overwrite a modified Home Animator: ' + relative)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    folders = {Path(relative).parent for relative in receipt['outputs']}
    for relative in folders:
        path = ROOT / relative
        while path.is_relative_to(DEST.parents[2]):
            meta(path, folder=True)
            path = path.parent
    RECEIPT.write_bytes(encode(receipt))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    install(args.workspace) if args.install else build(args.workspace)
