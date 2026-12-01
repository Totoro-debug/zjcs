"""Stage the current native equipment list and its real loop-row dependency."""
import argparse
import hashlib
import json
from pathlib import Path
import uuid

from official_apk import ROOT
from official_manifest import read_asset_manifest
from prepare_current_partner_native import PartnerNativeRecovery, documents
from prepare_current_dungeon_controls import ControlResources
from prepare_current_dungeon_window import native_bytes
from prepare_current_battle_hud import identity, work_directory
from prepare_partner_card_native import guid
from home_native_prefab import register_script, restore_original_empty_values
from UnityPy.classes.PPtr import PPtr

NAMES = ('CharacterPanelEquipListPanel', 'CharacterPanelEquipListItem')


def token(name):
    return uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-equipment-ui:' + name).hex


class EquipmentResources(ControlResources):
    def asset_guid(self, source_guid):
        return token(source_guid)

    def load(self, source_guid):
        pointer = super().load(source_guid)
        if pointer.get('guid'):
            self.script_guids.add(pointer['guid'])
        return pointer

    def register_scripts(self):
        super().register_scripts()
        runtime = ROOT / 'unity/Assets/Game/Runtime'
        for name in ('CharacterPanelEquipListPanel', 'CharacterPanelEquipListPanelItem', 'LoopScrollRecyclable'):
            register_script(self, name, runtime / 'Official/EquipmentUI' / (name + '.cs'))
        register_script(self, 'StoryNodeRegister', runtime / 'Official/StoryNodes/StoryNodeRegister.cs')
        register_script(self, 'PopupWindowSound', runtime / 'Official/WorldUI/WorldPopupWindowSound.cs')

    def replace(self, value):
        if isinstance(value, dict) and value.get('guid') in getattr(self, 'audio_guid_remap', {}):
            return dict(value, guid=self.audio_guid_remap[value['guid']])
        return super().replace(value)


def stage(work):
    work = work_directory(work)
    recovered = work / 'current-equipment-list-native'
    recovery = PartnerNativeRecovery()
    apk = recovery.apk
    assets = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))
    for name in NAMES:
        asset, = [row for row in assets if row['path'].endswith('/' + name + '.prefab')]
        recovery.recover(name, recovered, bundle=asset['bundle'], native_relative=asset['path'].removeprefix('Assets/'))
    recovery.finalize()
    binding = EquipmentResources(work, recovery=recovery, allow_checkpoint=True)
    root_guids = {}
    for source, output, data, record in recovery.outputs:
        key = guid(Path(str(source) + '.meta'))
        root_guids[key] = dict(fileID=data['root'], guid=token(record['name']), type=3)
        binding.redirects[key] = root_guids[key]
        binding.script_guids.add(root_guids[key]['guid'])
    font = ROOT / 'unity/Assets/Official/Dungeons/Confirmation/LanguageFont.asset'
    font_guid = guid(Path(str(font) + '.meta'))
    font_data, = [r['MonoBehaviour'] for r in documents(font.read_text('utf-8-sig')).values() if 'MonoBehaviour' in r]
    binding.script_guids.add(font_guid)
    converted, proofs = {}, []
    for source, output, data, record in recovery.outputs:
        docs = data['documents']
        text_materials = {docs[r['nativeFileID']]['MonoBehaviour']['m_sharedMaterial'].get('guid')
            for r in data['scripts'] if r['type'] == 'TextMeshProUGUI'}
        for key, pointer in data['external'].items():
            obj = binding.original(key)
            binding.objects[pointer['guid']] = obj
            if obj.type.name == 'MonoBehaviour' and PPtr(**recovery.fields(obj)['m_Script'], assetsfile=obj.assets_file).deref().read(check_read=False).m_ClassName == 'TMP_FontAsset':
                binding.redirects[pointer['guid']] = dict(fileID=11400000, guid=font_guid, type=2)
            elif obj.type.name == 'Material' and pointer['guid'] in text_materials:
                binding.redirects[pointer['guid']] = dict(font_data['material'], guid=font_guid, type=2)
        for key, file_id in data['objectMap'].items():
            obj = binding.original(key)
            binding.learn(recovery.fields(obj), next(iter(docs[file_id].values())), obj)
        missing = sorted({'.'.join(filter(None, (row['namespace'], row['type']))) for row in data['scripts']} - binding.scripts.keys())
        if missing:
            raise ValueError('Port original equipment components: ' + ', '.join(missing))
        restored = []
        for row in data['scripts']:
            fields = docs[row['nativeFileID']]['MonoBehaviour']
            changes = restore_original_empty_values(recovery.fields(binding.original(row['original'])), fields)
            if changes:
                restored.append(dict(original=row['original'], fields=changes))
            fields['m_Script'] = binding.scripts['.'.join(filter(None, (row['namespace'], row['type'])))]
            if row['type'] == 'PopupWindowSound':
                owner = binding.original(row['original'])
                original = recovery.fields(owner)
                for key in ('ShowSound', 'HideSound'):
                    fields[key] = binding.sound(original[key], owner)
                    if fields[key].get('guid'):
                        binding.script_guids.add(fields[key]['guid'])
        converted[record['name']] = binding.replace(docs)
        proofs.append(dict(record, restorations=restored))
    cursor = 0
    while cursor < len(binding.queue):
        item = binding.queue[cursor][2]
        cursor += 1
        if isinstance(item, dict):
            binding.replace(item)
    queued = {asset_guid for _, asset_guid, _ in binding.queue}
    for relative, (asset_guid, raw) in binding.audio_outputs.items():
        if asset_guid not in queued:
            binding.queue.append((relative, asset_guid, raw))
            queued.add(asset_guid)
    binding.audio_guid_remap = {asset_guid: token('audio:' + asset_guid)
        for asset_guid, _ in binding.audio_outputs.values()}
    binding.script_guids.update(binding.audio_guid_remap.values())
    folder = work / 'current-equipment-list'
    outputs = []

    def write(relative, raw):
        target = folder / 'staged' / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        outputs.append(dict(path=relative, staged=identity(target), previous=identity(ROOT / relative) if (ROOT / relative).is_file() else None))

    for name, docs in converted.items():
        relative = 'unity/Assets/Game/Resources/Equipment/UI/' + name + '.prefab'
        write(relative, native_bytes(binding.replace(docs)))
        write(relative + '.meta', ('fileFormatVersion: 2\nguid: ' + token(name) + '\nPrefabImporter:\n  externalObjects: {}\n').encode())
    for relative, asset_guid, item in binding.queue:
        raw = native_bytes(binding.replace(item)) if isinstance(item, dict) else item
        target = 'unity/Assets/Official/Equipment/NativeList/' + relative.as_posix()
        write(target, raw)
        importer = {'.shader': 'ShaderImporter', '.ttf': 'TrueTypeFontImporter', '.otf': 'TrueTypeFontImporter', '.wav': 'AudioImporter'}.get(relative.suffix, 'NativeFormatImporter')
        asset_guid = binding.audio_guid_remap.get(asset_guid, asset_guid)
        settings = '' if importer != 'AudioImporter' else ('  serializedVersion: 7\n  defaultSettings:\n'
            '    loadType: 0\n    sampleRateSetting: 0\n    compressionFormat: 0\n    quality: 1\n'
            '  forceToMono: 0\n  normalize: 0\n  preloadAudioData: 1\n  loadInBackground: 0\n  ambisonic: 0\n  3D: 0\n')
        write(target + '.meta', ('fileFormatVersion: 2\nguid: ' + asset_guid + '\n' + importer + ':\n  externalObjects: {}\n' + settings).encode())
    from prepare_map16_story_source import decode_localization
    keys = {fields['myKey'] for docs in converted.values() for value in docs.values()
        if (fields := value.get('MonoBehaviour', {})).get('myKey')}
    texts, language = decode_localization(apk, keys, keys)
    relative = 'unity/Assets/Game/Resources/Equipment/UI/list-texts.json'
    write(relative, (json.dumps(dict(texts=[dict(key=key, text=value) for key, value in texts.items()]),
        ensure_ascii=False, indent=2) + '\n').encode())
    write(relative + '.meta', ('fileFormatVersion: 2\nguid: ' + token('list-texts') + '\nTextScriptImporter:\n  externalObjects: {}\n').encode())
    original_code = apk.source.prepared_path / 'official-code'
    sources = apk.source.verify_code_files([original_code / 'client-source' / (name + '.cs')
        for name in ('CharacterPanelEquipListPanel', 'CharacterPanelEquipListPanelItem', 'LoopScrollRecyclable', 'ILoopScrollItemRecyclable')])
    sources[Path(__file__).resolve().relative_to(ROOT).as_posix()] = identity(Path(__file__).resolve())['sha256']
    for path in (ROOT / 'unity/Assets/Game/Runtime/Official/EquipmentUI').iterdir():
        if path.is_file():
            sources[path.relative_to(ROOT).as_posix()] = identity(path)['sha256']
    proof = dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256, prefabs=proofs,
        original_sources=sources, inputs=binding.inputs, runtime_scripts=binding.script_sources,
        dependencies=binding.proof, outputs=outputs, language_font=identity(font), language=language,
        audio=binding.audio_proof, audio_guid_remap=binding.audio_guid_remap,
        scope='Current native list/row staging. Production equipment icon and compare-window services must be bound before adoption by the character module.')
    (folder / 'source-manifest.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8')
    print('Staged original equipment list:', len(converted), 'prefabs,', len(binding.queue), 'dependencies', flush=True)


def install(work):
    work = work_directory(work)
    proof = json.loads((work / 'current-equipment-list/source-manifest.json').read_bytes())
    from official_source import OfficialSource
    if proof['manifest'] != OfficialSource().version:
        raise ValueError('Use the current equipment source')
    for path, expected in {**proof['original_sources'], **proof['inputs']}.items():
        if identity(ROOT / path)['sha256'] != expected:
            raise ValueError('Equipment list input changed: ' + path)
    plan = []
    for row in proof['outputs']:
        staged, target = ROOT / row['staged']['path'], ROOT / row['path']
        if identity(staged) != row['staged']:
            raise ValueError('Equipment list staging changed')
        if target.is_file() and identity(target)['sha256'] != row['staged']['sha256']:
            if row['previous'] is None or identity(target) != row['previous']:
                raise ValueError('Preserve changed equipment list asset: ' + row['path'])
        plan.append((staged, target))
    for staged, target in plan:
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.is_file() or target.read_bytes() != staged.read_bytes():
            target.write_bytes(staged.read_bytes())
    parents = {parent for _, target in plan for parent in target.parents
        if parent.is_relative_to(ROOT / 'unity/Assets') and parent != ROOT / 'unity/Assets'}
    for parent in sorted(parents):
        meta = Path(str(parent) + '.meta')
        if not meta.exists():
            meta.write_text('fileFormatVersion: 2\nguid: ' + token(parent.relative_to(ROOT).as_posix())
                + '\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n', 'utf8')
    proof['installed_outputs'] = [identity(target) for _, target in plan]
    receipt = ROOT / 'assets/reference/character-ui/equipment-list-native-source-manifest.json'
    receipt.parent.mkdir(parents=True, exist_ok=True)
    receipt.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8')
    print('Installed native equipment list staging for runtime validation', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    install(args.workspace) if args.install else stage(args.workspace)
