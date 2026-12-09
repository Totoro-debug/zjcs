"""Restore the current rescue NPC's full root/view with original animation closure."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from UnityPy.classes.PPtr import PPtr
from home_native_assets import install_staged_assets, verify_staged_asset_references, write_staged_assets
from home_native_prefab import register_script
from native_spine_assets import guid, sha
from official_apk import ROOT
from official_manifest import read_asset_manifest
from prepare_current_island_npc_views import IslandNpcRecovery, IslandNpcViewBinding, appearance_catalog
from prepare_current_partner_native import documents, identity
from prepare_unity_story_playable_requests import method
from prepare_unity_story_playable_runtime import logging_adapter

DEST = ROOT / 'unity/Assets/Official/World/Map/10/NativeChickViewsCurrent'
RECEIPT = ROOT / 'assets/reference/official-map/current-island-chick-views-source-manifest.json'


class ChickBinding(IslandNpcViewBinding):
    def register_scripts(self):
        super().register_scripts()
        runtime = ROOT / 'unity/Assets/Game/Runtime'
        for name, relative in {
            'WorldWillBeFollowerEntityInput': 'Official/EntityWorldInput/WorldWillBeFollowerEntityInput.cs',
            'SpineShallowEffectStatic': 'Official/EntityMapViews/SpineShallowEffectStatic.cs',
            'SpriteRendererList': 'Official/StorySourceFade/SpriteRendererList.cs',
            'Zjcs.Offline.NativeSpine.NativeSpineActorFadeRenderer': 'Offline/NativeSpine/NativeSpineActorFadeRenderer.cs',
        }.items():
            register_script(self, name, runtime / relative)
        for name, folder in {'ECEntityFoucsControllerView': 'EntityMapViews',
            'ECWorldStageCfgNormalProvider': 'EntityWorldStages'}.items():
            path = runtime / 'Official' / folder / (name + '.cs')
            assembly, = path.parent.glob('*.asmdef')
            self.managed_types[name] = dict(target={'class': name, 'ns': 'Zjcs.Official.' + folder,
                'asm': json.loads(assembly.read_bytes())['name']}, source=path)
            for file in (path, assembly):
                self.inputs[file.relative_to(ROOT).as_posix()] = sha(file.read_bytes())


def prepare(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    recovery = IslandNpcRecovery(bundle='defaultpackage_assets_prefabs_ecentity_mapworld_worldnpc_commonnpc.bundle')
    binding = ChickBinding(work, recovery=recovery, allow_checkpoint=True)
    apk = recovery.apk
    code = apk.source.prepared_path / 'official-code/client-source'
    binding.inputs.update(apk.source.verify_code_files([code / (name + '.cs') for name in (
        'WorldWillBeFollowerEntityInput', 'SpineShallowEffectStatic', 'ECEntityFoucsControllerView', 'SpriteRendererList')]))
    # Reuse the existing full original fade state machine only after checking
    # its selected-current body through the established native color boundary.
    fade_source = (code / 'SpriteRendererList.cs').read_text('utf8')
    fade_source, _ = logging_adapter(fade_source)
    fade_source = re.sub(r'\bSkeletonRenderer\b', 'NativeActorFadeRenderer', fade_source)
    fade_source = fade_source.replace('public NativeActorFadeRenderer NativeActorFadeRenderer', 'public NativeActorFadeRenderer SkeletonRenderer')
    fade_source = fade_source.replace('SkeletonExtensions.SetColor', 'NativeActorFadeColorExtensions.SetColor')
    fade_path = ROOT / 'unity/Assets/Game/Runtime/Official/StorySourceFade/SpriteRendererList.cs'

    def tokens(text):
        return re.sub(r'\s+', '', re.sub(r'//[^\n]*', '', method(text, 'public class SpriteRendererList')))

    if tokens(fade_source) != tokens(fade_path.read_text('utf8')):
        raise ValueError('Migrate changed current original fading before binding this NPC')
    stories = ROOT / 'unity/Assets/Official/World/Map/10/Source/island-stories.json'
    actor = json.loads(stories.read_bytes())['graphs']['SavingChick']['nodes']['67']['EntityClassId']
    if actor != 8417:
        raise ValueError('Review the original rescue actor')
    rows = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))
    index = apk.asset('config_ec', '/index.g.txt')
    directory, = [name for name, classes in json.loads(index.read().m_Script).items() if actor in classes]
    root_path = 'Assets/Prefabs/EcEntity/' + directory + '/' + str(actor) + '.prefab'
    root_row, = [row for row in rows if row['path'] == root_path]
    root_obj = apk.asset(root_row['bundle'], '/' + Path(root_path).name)
    print('Original chick root:', root_row, flush=True)
    root_scripts = []
    for item in root_obj.read_typetree()['m_Component']:
        obj = PPtr(**item['component'], assetsfile=root_obj.assets_file).deref()
        if obj.type.name == 'MonoBehaviour':
            root_scripts.append(obj.read(check_read=False).m_Script.read().m_ClassName)
    print('Original chick root components:', root_scripts, flush=True)
    # Unlike FeiLe, the selected chick prefab owns its display directly. Its
    # root has no MyMapDisplay, so looking up a separate display-table row would
    # select a historical unused prefab instead of this current hierarchy.
    if 'MyMapDisplay' in root_scripts:
        raise ValueError('Review a changed original chick display ownership')
    display_path, display_row, display_root = root_path, root_row, root_obj
    native_path = display_path.removeprefix('Assets/')
    native_docs = documents((recovery.native / native_path).read_text('utf8'))
    native_root, = [key for key, doc in native_docs.items() if doc.get('GameObject', {}).get('m_Name') == display_root.read().m_Name]
    recovery.recover(display_root.read().m_Name, work / 'chick-recovered', bundle=display_row['bundle'],
        native_relative=native_path, source_root=display_root, native_root_id=native_root)
    preflight = recovery.outputs.pop()[2]
    recovery.proof['prefabs'].pop()
    (work / 'chick-view-preflight.json').write_text(json.dumps(preflight, ensure_ascii=False, indent=2), 'utf8')
    print('Recovered chick view source:', sorted({row['type'] for row in preflight['scripts']}), flush=True)

    def component(name):
        row, = [row for row in preflight['scripts'] if row['type'] == name]
        return binding.original(row['original'])

    def pointer(owner, field):
        return PPtr(**recovery.fields(owner)[field], assetsfile=owner.assets_file).deref()

    if any(row['type'] == 'SpineLazyAnimLoad' for row in preflight['scripts']):
        raise ValueError('Recover changed split chick animations before installing')
    skeleton = pointer(component('SkeletonMecanim'), 'skeletonDataAsset')
    binary = pointer(skeleton, 'skeletonJSON')
    sources = {identity(binary): dict(source=apk.provenance(binary), object_sha256=sha(binary.get_raw_data()))}

    dependencies = []
    for key, item in preflight['unresolved'].items():
        if item['type'] != 'GameObject':
            raise ValueError('Recover additional original chick reference: ' + repr(item))
        matches = []
        for row in rows:
            if row['path'].endswith('/' + item['name'] + '.prefab'):
                obj = apk.asset(row['bundle'], '/' + item['name'] + '.prefab')
                if identity(obj) == key:
                    matches.append(row)
        row, = matches
        dependencies.append((item['name'], row))
    selected = []
    for kind, row in (*dependencies, ('root', root_row)):
        item = binding.bind_prefab(row)
        i, = [i for i, (_, token, _) in enumerate(binding.queue) if token == item['pointer']['guid']]
        _, token, data = binding.queue[i]
        fade_bindings = []
        for doc in list(data.values()):
            fade = doc.get('MonoBehaviour', {})
            if fade.get('m_Script') != binding.scripts['SpriteRendererList'] or not fade.get('mSkeletonRenderer', {}).get('fileID'):
                continue
            source = fade['mSkeletonRenderer']['fileID']
            native = data[source]['MonoBehaviour']
            bridge = max(map(int, data)) + 1
            fields = {key: native[key] for key in ('m_ObjectHideFlags', 'm_CorrespondingSourceObject', 'm_PrefabInstance',
                'm_PrefabAsset', 'm_GameObject', 'm_Enabled', 'm_EditorHideFlags', 'm_Name', 'm_EditorClassIdentifier')}
            fields.update(m_Script=binding.scripts['Zjcs.Offline.NativeSpine.NativeSpineActorFadeRenderer'], source=dict(fileID=source))
            data[bridge] = dict(MonoBehaviour=fields)
            data[native['m_GameObject']['fileID']]['GameObject']['m_Component'].append(dict(component=dict(fileID=bridge)))
            fade['mSkeletonRenderer'] = dict(fileID=bridge)
            fade_bindings.append(dict(source=source, adapter=bridge, field='SpriteRendererList.mSkeletonRenderer'))
        item['native_actor_fade_bindings'] = fade_bindings
        if kind == 'root':
            owner, = [key for key, doc in data.items() if doc.get('MonoBehaviour', {}).get('m_Script') == binding.scripts['MyEntity']]
            bridge = max(map(int, data)) + 1
            native = data[owner]['MonoBehaviour']
            fields = {key: native[key] for key in ('m_ObjectHideFlags', 'm_CorrespondingSourceObject', 'm_PrefabInstance',
                'm_PrefabAsset', 'm_GameObject', 'm_Enabled', 'm_EditorHideFlags', 'm_Name', 'm_EditorClassIdentifier')}
            fields.update(m_Script=binding.scripts['Zjcs.Offline.World.NativeMap14EntityLifecycle.NativeMyEntityBinding'], owner=dict(fileID=owner))
            data[bridge] = dict(MonoBehaviour=fields)
            data[native['m_GameObject']['fileID']]['GameObject']['m_Component'].append(dict(component=dict(fileID=bridge)))
            item['lifecycle_bridge'] = dict(source=owner, adapter=bridge, rewritten_fields=[])
        relative = Path('Resources/Map10/Native/Chick') / ('8417-' + kind + '.prefab')
        binding.queue[i] = relative, token, data
        item.update(kind=kind, resource=relative.with_suffix('').relative_to('Resources').as_posix())
        selected.append(item)
        recovery.prefab_bindings[item['original']] = item['pointer']
        print('Bound original chick', kind, len(item['objects']), 'objects', flush=True)
    binding.resolve_all()
    catalog = appearance_catalog(binding, rows, [item for item in selected if item['kind'] == 'root'], preflight,
        catalog_name='ChickAppearanceCatalog', resource_folder='Map10/Native/Chick/Textures', seed='zjcs:current-island-chick:appearance')
    remap = {token: hashlib.md5(('zjcs:current-island-chick:' + apk.version + ':' + token).encode()).hexdigest()
        for _, token, _ in binding.queue}

    def rewrite(value):
        if isinstance(value, dict):
            return {key: remap.get(item, item) if key == 'guid' and isinstance(item, str) else rewrite(item) for key, item in value.items()}
        if isinstance(value, list):
            return [rewrite(item) for item in value]
        return value

    binding.queue = [(path, remap[token], rewrite(data)) for path, token, data in binding.queue]
    selected, binding.proof, catalog = rewrite(selected), rewrite(binding.proof), rewrite(catalog)
    staged = work / 'chick-view-assets'
    outputs = write_staged_assets(binding.queue, staged)
    references = verify_staged_asset_references(staged, outputs, binding.script_sources)
    binding.inputs[stories.relative_to(ROOT).as_posix()] = sha(stories.read_bytes())
    for name in ('prepare_current_island_chick_views.py', 'prepare_current_island_npc_views.py',
        'prepare_current_island_npc_playables.py', 'prepare_current_partner_native.py', 'native_spine_assets.py',
        'home_native_assets.py', 'home_native_prefab.py', 'prepare_unity_story_playable_requests.py', 'prepare_unity_story_playable_runtime.py'):
        path = ROOT / 'scripts' / name
        binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    proof = dict(manifest=apk.version, inputs=binding.inputs, native_scripts=binding.script_sources,
        selections=selected, managed_bindings=binding.managed_bindings, resources=binding.proof, catalog=catalog,
        recovery=recovery.proof, references=references, staged_outputs=outputs,
        shared_fade_body=dict(path=fade_path.relative_to(ROOT).as_posix(), body_tokens_sha256=sha(tokens(fade_source).encode())),
        skeleton=dict(sources=sources, original_full_binary=True),
        index=dict(source=apk.provenance(index), object_sha256=sha(index.get_raw_data())),
        display=dict(embedded=True, root=apk.provenance(root_obj)),
        scope='Complete current rescue NPC root/view, original component fields and native animation closure. Runtime integration is separate.')
    (work / RECEIPT.name).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8')
    apk.close()
    print('Staged complete original chick view:', len(outputs), 'files', flush=True)


def install(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    proof = json.loads((work / RECEIPT.name).read_bytes())
    if proof['manifest'] != '911_156995':
        raise ValueError('Use the selected original source')
    for path, digest in proof['inputs'].items():
        if sha((ROOT / path).read_bytes()) != digest:
            raise ValueError('Chick view input changed: ' + path)
    previous = json.loads(RECEIPT.read_bytes())['outputs'] if RECEIPT.exists() else {}
    proof['outputs'] = install_staged_assets(work, work / 'chick-view-assets', proof.pop('staged_outputs'),
        DEST, 'island-native-chick-views', previous_outputs=previous)
    RECEIPT.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    (install if args.install else prepare)(args.workspace)
