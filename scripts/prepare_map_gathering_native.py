"""Restore current native gathering displays, including animation and view fields."""
import argparse
import json
import copy
import hashlib
import uuid
import shutil
import re
from pathlib import Path

from official_apk import ROOT, Apk
from official_manifest import read_asset_manifest
from current_native_ui_recovery import recover_roots
from prepare_current_battle_hud import work_directory
from prepare_current_battle_hud import identity as file_identity
from prepare_current_partner_native import PartnerNativeRecovery, documents
from prepare_current_partner_native import identity as object_identity
from prepare_current_dungeon_route_resources import DungeonResources
from prepare_current_dungeon_window import native_bytes
from home_native_prefab import register_script, restore_original_empty_values
from home_native_prefab import load_controller
from official_source import OfficialSource

BASE = ROOT / 'unity/Assets/Official/World/Shared/GatheringNativeCurrent'
RECEIPT = ROOT / 'assets/reference/official-map/map-gathering-native-source-manifest.json'
TYPES = {
    'ECAttachAgentView': 'Zjcs.Official.EntityTransformViews',
    'ECGridTransformView': 'Zjcs.Official.EntityTransformViews',
    'ECAwardDialogInfoView': 'Zjcs.Official.EntityWorldInput',
    'ECClientVisibilityView': 'Zjcs.Official.World.Map13EntityVisibilityViews',
    'ECEntityInteractionShowView': 'Zjcs.Official.World.Map13EntityVisibilityViews',
    'ECMapControllerEntityRadarSupportView': 'Zjcs.Official.EntityRadar',
    'ECPlayableSupporterView': 'Zjcs.Official.EntityViewPlayables',
    'ECPlayableWorldStageHandler': 'Zjcs.Official.EntityWorldStages',
    'ECWorldStageCfgNormalProvider': 'Zjcs.Official.EntityWorldStages',
    'ECWorldStageView': 'Zjcs.Official.EntityWorldStages',
}


class GatheringResources(DungeonResources):
    def load(self, source_guid):
        result = super().load(source_guid)
        obj = self.objects.get(source_guid)
        if obj is not None and obj.type.name in ('Mesh', 'Sprite', 'AnimationClip'):
            for _, token, value in self.queue:
                if token == result['guid'] and isinstance(value, dict):
                    root, = value.values()
                    restore_native_empty(self.recovery.fields(obj), next(iter(root.values())))
        return result

    def controller(self, source_guid, obj):
        result = load_controller(self, source_guid, obj)
        previous = result['guid']
        token = self.asset_guid(source_guid)
        result['guid'] = token
        self.queue = [(path, token if key == previous else key, value) for path, key, value in self.queue]
        self.proof[object_identity(obj)].update(type='AnimatorController', guid=token)
        return result
    def original_asset(self, obj):
        pointer = getattr(self, 'prefab_objects', {}).get(object_identity(obj))
        return pointer if pointer is not None else super().original_asset(obj)

    def asset_guid(self, token):
        return uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-map-gathering:' + token).hex

    def register_scripts(self):
        super().register_scripts()
        root = ROOT / 'unity/Assets/Game/Runtime/Official'
        for name, path in {
            'ECViewDriver': root / 'EntityViews/ECViewDriver.cs',
            'SpriteRendererList': root / 'StorySourceFade/SpriteRendererList.cs',
            'SlicedFilledRender': root / 'World/Map13EntityRendering/SlicedFilledRender.cs',
            'MapControllerEntityRadarTipStageCost': root / 'EntityRadarCost/MapControllerEntityRadarTipStageCost.cs',
            'GameFramework.MyPlayableSequence': root / 'StoryPlayables/MyPlayableSequence.cs',
            'MyPlayableAttachToBone': root / 'StoryAttachment/MyPlayableAttachToBone.cs',
            'ApplyEffectByEntityRank': root / 'EntityWorldInput/ApplyEffectByEntityRank.cs',
        }.items():
            register_script(self, name, path)

    def replace(self, value):
        if isinstance(value, dict) and set(value) == {'class', 'ns', 'asm'} and value['class'] in TYPES:
            return dict(value, ns=TYPES[value['class']], asm=TYPES[value['class']])
        return super().replace(value)


def restore_native_empty(source, native):
    if isinstance(source, dict) and isinstance(native, dict):
        for key in source.keys() & native.keys():
            value = source[key]
            if native[key] is None and isinstance(value, (bytes, bytearray, str, list)) and len(value) == 0:
                native[key] = [] if isinstance(value, list) else ''
            else:
                restore_native_empty(value, native[key])
    elif isinstance(source, list) and isinstance(native, list) and len(source) == len(native):
        for original, value in zip(source, native): restore_native_empty(original, value)


def bind(work, write):
    source = OfficialSource()
    recovered = json.loads((work / 'recovered/source-manifest.json').read_bytes())
    selected = json.loads((work / 'recovered/component-index.json').read_bytes())
    if recovered['manifest'] != source.version or selected['source'] != file_identity(source.prepared_path / 'native-conversion/component-fields-all/source-manifest.json'):
        raise ValueError('Gathering native input identity changed')
    recovery = object.__new__(PartnerNativeRecovery)
    recovery.apk = Apk.current()
    recovery.cache = source.prepared_path / 'native-conversion'
    recovery.native = recovery.cache / 'native-export/ExportedProject/Assets'
    recovery.export_name = 'native-export'
    recovery.field_cache = recovery.cache / 'component-fields-all'
    recovery.schema_managed = recovery.cache / 'inputs/Managed'
    recovery.cached = {r['cab'].lower() + ':' + r['path_id']: r for r in selected['records']}
    recovery.typed, recovery.schemas = {}, None
    outputs, roots = {}, []
    def emit(path, raw):
        outputs[path] = raw
    try:
        binding = GatheringResources(work, recovery=recovery, allow_checkpoint=True)
        binding.prefab_objects = {}
        for row in recovered['prefabs']:
            data = json.loads((work / 'recovered' / row['output']).read_bytes())
            token = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-map-gathering:prefab:' + row['name']).hex
            binding.script_guids.add(token)
            binding.prefab_objects.update({key: dict(fileID=int(value), guid=token, type=3) for key, value in data['objectMap'].items()})
        for row in recovered['prefabs']:
            path = work / 'recovered' / row['output']
            if file_identity(path)['sha256'] != row['output_sha256']:
                raise ValueError('Gathering native hierarchy changed')
            data = json.loads(path.read_bytes())
            docs = copy.deepcopy(data['documents'])
            for key, pointer in data['external'].items():
                binding.objects[pointer['guid']] = binding.original(key)
            for key, file_id in data['objectMap'].items():
                binding.learn(recovery.fields(binding.original(key)), next(iter(docs[str(file_id)].values())), binding.original(key))
            for script in data['scripts']:
                fields = docs[str(script['nativeFileID'])]['MonoBehaviour']
                restore_original_empty_values(recovery.fields(binding.original(script['original'])), fields)
                fields['m_Script'] = binding.scripts['.'.join(filter(None, (script['namespace'], script['type'])))]
            target = BASE / 'Resources/World/MapModules/GatheringModels' / (row['name'] + '.prefab')
            converted = binding.replace(docs)
            emit(target, native_bytes(converted))
            token = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-map-gathering:prefab:' + row['name']).hex
            emit(Path(str(target) + '.meta'), ('fileFormatVersion: 2\nguid: ' + token + '\nPrefabImporter:\n  externalObjects: {}\n').encode())
            roots.append(dict(name=row['name'], source=row, documents=len(docs)))
        cursor = 0
        while cursor < len(binding.queue):
            value = binding.queue[cursor][2]; cursor += 1
            if isinstance(value, dict): binding.replace(value)
        ids = dict(Material=2100000, Mesh=4300000, Shader=4800000, AnimationClip=7400000, MonoBehaviour=11400000,
                   Font=12800000, TextAsset=4900000, Texture2D=2800000, Sprite=21300000,
                   AnimatorController=9100000, AnimatorOverrideController=22100000)
        for relative, token, value in binding.queue:
            target = BASE / 'Dependencies' / relative
            kind, = {r['type'] for r in binding.proof.values() if r.get('guid') == token}
            raw = native_bytes(binding.replace(value)) if isinstance(value, dict) else value
            if kind in ('Mesh', 'Sprite', 'AnimationClip'):
                # Unity's typeless byte fields require an empty scalar for an
                # empty source buffer. YAML null/[] are not zero-byte buffers.
                raw = re.sub(rb"(?m)^(\s*(?:m_Data|m_BakedConvexCollisionMesh|m_BakedTriangleCollisionMesh|m_IndexBuffer|_typelessdata):) (?:''|\[\])\r?$", rb'\1\r', raw)
            emit(target, raw)
            importer = 'ShaderImporter:\n  externalObjects: {}\n' if kind == 'Shader' else f'NativeFormatImporter:\n  externalObjects: {{}}\n  mainObjectFileID: {ids[kind]}\n'
            emit(Path(str(target) + '.meta'), ('fileFormatVersion: 2\nguid: ' + token + '\n' + importer).encode())
        folders = {parent for path in outputs for parent in path.parents if parent == BASE or BASE in parent.parents}
        for folder in folders:
            meta = Path(str(folder) + '.meta')
            token = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-map-gathering:folder:' + folder.relative_to(ROOT).as_posix()).hex
            emit(meta, meta.read_bytes() if meta.exists() else
                 ('fileFormatVersion: 2\nguid: ' + token + '\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n').encode())
        used_scripts = {token.decode() for raw in outputs.values() if raw.startswith(b'%YAML')
                        for token in re.findall(rb'guid: ([a-f0-9]{32})', raw)}
        proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, generator=file_identity(Path(__file__)),
            source_prefabs=roots, native_objects=binding.proof,
            script_bindings={k: v for k, v in binding.script_sources.items() if v['pointer']['guid'] in used_scripts},
            original_code=source.verify_code_files([source.prepared_path / 'official-code/client-source' / (name + '.cs')
                for name in ('ECAwardDialogInfoView', 'IMyStageResultAward', 'ApplyEffectByKey', 'ApplyEffectByEntityRank')]),
            outputs=[dict(path=p.relative_to(ROOT).as_posix(), sha256=hashlib.sha256(raw).hexdigest()) for p, raw in sorted(outputs.items())])
        emit(RECEIPT, (json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode())
        for path, raw in outputs.items():
            if write:
                path.parent.mkdir(parents=True, exist_ok=True)
                if not path.exists() or path.read_bytes() != raw: path.write_bytes(raw)
            elif not path.exists() or path.read_bytes() != raw:
                raise ValueError('Gathering native output differs: ' + str(path))
        print('Verified native gathering prefabs:', len(roots), '; dependencies:', len(binding.queue), flush=True)
    finally:
        recovery.apk.close()


def recover(work):
    data = json.loads((ROOT / 'unity/Assets/Game/Resources/World/MapModules/gathering.json').read_bytes())
    with Apk.current() as apk:
        assets = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))
        roots = []
        for path in sorted({row['ModelPath'] for row in data['templates']} | {'Map/Common/EntityUI/RadarTip/StageCostTip'}):
            row, = [row for row in assets if row['path'] == 'Assets/Prefabs/' + path + '.prefab']
            roots.append((path.replace('/', '__'), row['bundle'], row['path'].removeprefix('Assets/')))
    recover_roots(work, roots, folder_name='recovered', generator=Path(__file__))
    recover_award_playable(work)
    recover_effects(work)
    types = set()
    for path in (work / 'recovered').glob('*.json'):
        if path.name in ('source-manifest.json', 'component-index.json'):
            continue
        for document in json.loads(path.read_bytes())['documents'].values():
            for value in document.values():
                for row in value.get('references', {}).get('RefIds', []):
                    if row['type']['class']:
                        types.add(tuple(row['type'][k] for k in ('class', 'ns', 'asm')))
    print('Gathering managed types:', sorted(types), flush=True)


def recover_award_playable(work):
    # This referenced prefab is an embedded source object, not a standalone
    # package address. Its CAB/path ID comes from the recovered stage handler.
    proof_path = work / 'recovered/source-manifest.json'
    proof = json.loads(proof_path.read_bytes())
    source = OfficialSource()
    selected = json.loads((work / 'recovered/component-index.json').read_bytes())
    recovery = object.__new__(PartnerNativeRecovery)
    recovery.apk = Apk.current()
    recovery.cache = source.prepared_path / 'native-conversion'
    recovery.native = recovery.cache / 'native-export/ExportedProject/Assets'
    recovery.export_name = 'native-export'
    recovery.field_cache = recovery.cache / 'component-fields-all'
    recovery.schema_managed = recovery.cache / 'inputs/Managed'
    recovery.cached = {r['cab'].lower() + ':' + r['path_id']: r for r in selected['records']}
    recovery.typed, recovery.schemas = {}, None
    recovery.bundle, recovery.objects, recovery.outputs = '', [], []
    recovery.proof = dict(manifest=source.version, prefabs=[])
    checkpoint = json.loads((recovery.cache / 'native-export-source-manifest.json').read_bytes())
    relative = 'Prefabs/Playables/EC/ActionWorld/22012_playable.prefab'
    needed = {'ExportedProject/Assets/' + relative + suffix for suffix in ('', '.meta')}
    recovery.native_verified = {r['path']: r['sha256'] for r in checkpoint['outputs'] if r['path'] in needed}
    if recovery.native_verified.keys() != needed:
        raise ValueError('Current gathering award playable export is absent')
    try:
        recovery.apk.asset('prefabs_map_common_entitydisplaysworldbonustap', '/8015_view.prefab')
        data = json.loads((work / 'recovered/Map__Common__EntityDisplaysWorldBonusTap__8015_view.json').read_bytes())
        keys = [key for key, row in data['unresolved'].items() if row['type'] == 'GameObject' and row['name'] == '22012_playable']
        key, = keys
        cab, path_id = key.rsplit(':', 1)
        original = recovery.apk.env.find_file(cab).objects[int(path_id)]
        native = documents((recovery.native / relative).read_text('utf-8-sig'))
        root, = [key for key, value in native.items() if value.get('GameObject', {}).get('m_Name') == '22012_playable']
        recovery.recover('Playables__EC__ActionWorld__22012_playable', work / 'recovered',
            bundle=recovery.apk.provenance(original)['bundle'], native_relative=relative, source_root=original, native_root_id=root)
        recovery.finalize()
        names = {r['name'] for r in recovery.proof['prefabs']}
        proof['prefabs'] = [r for r in proof['prefabs'] if r['name'] not in names] + recovery.proof['prefabs']
        proof_path.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8')
    finally:
        recovery.apk.close()


def recover_effects(work):
    data = json.loads((ROOT / 'unity/Assets/Game/Resources/World/MapModules/gathering.json').read_bytes())
    with Apk.current() as apk:
        assets = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))
        roots = []
        for quality in sorted({r['Quality'] for r in data['templates']}):
            path = 'UI/Map/Collect/Eff_Map_Collect_' + quality
            row, = [row for row in assets if row['path'].casefold() == ('Assets/Prefabs/' + path + '.prefab').casefold()]
            roots.append((path.replace('/', '__'), row['bundle'], row['path'].removeprefix('Assets/')))
    folder = recover_roots(work, roots, folder_name='effects', generator=Path(__file__))
    extra = json.loads((folder / 'source-manifest.json').read_bytes())
    target = work / 'recovered/source-manifest.json'
    proof = json.loads(target.read_bytes())
    names = {r['name'] for r in extra['prefabs']}
    proof['prefabs'] = [r for r in proof['prefabs'] if r['name'] not in names] + extra['prefabs']
    for row in extra['prefabs']:
        shutil.copyfile(folder / row['output'], work / 'recovered' / row['output'])
    target.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--bind', action='store_true')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    work = work_directory(args.work)
    if args.bind: bind(work, args.write)
    else: recover(work)
