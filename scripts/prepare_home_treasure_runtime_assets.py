"""Bind current native gift sprites and existing original treasure-window audio."""
import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path

from home_native_assets import install_staged_assets, verify_staged_asset_references, write_staged_assets
from install_home_task_window_native import asset_header
from home_native_prefab import register_script
from npc_travel_language import language
from official_source import ROOT
from official_tables import Constructors
from prepare_home_delegate_task_item_assets import TaskItemBinding
from prepare_partner_input_dialog import metadata

DEST = ROOT / 'unity/Assets/Game/Resources/Treasure/NativeHome'
CATALOG = ROOT / 'unity/Assets/Game/Runtime/Presentation/Home/OfflineHomeTreasureAssets.cs'
IMAGES = ROOT / 'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionImageCatalog.cs'
AUDIO = ROOT / 'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionAudioCatalog.cs'
RECEIPT = ROOT / 'assets/reference/home-treasure-runtime-assets-source-manifest.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def token(value):
    return hashlib.md5(('zjcs:home-treasure-runtime:' + value).encode()).hexdigest()


class Binding(TaskItemBinding):
    def asset_guid(self, source_guid):
        return token('native:' + source_guid)


def prepare(work):
    work = work.resolve()
    binding = Binding(work); source = binding.recovery.apk.source
    code = source.prepared_path / 'official-code'; constructors = Constructors(code)
    mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in
               re.findall(r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
    proof_path = ROOT / 'assets/reference/achievement-segments-source-manifest.json'
    proof = json.loads(proof_path.read_bytes())
    gifts = ROOT / 'unity/Assets/Game/Resources/Treasure/treasure-gifts.json'
    if proof['manifest'] != source.version or proof['outputs'].get(gifts.relative_to(ROOT).as_posix()) != sha(gifts):
        raise ValueError('Verify the current original treasure gift reward configuration')
    wanted = {int(item) for row in json.loads(gifts.read_bytes())['Rows'] for item in row['Reward']}
    table, = [row for row in binding.manifest_assets if row['path'].casefold().endswith('/item.g.bytes')]
    obj, = [ptr.deref() for path, ptr in binding.recovery.apk.container(table['bundle'])
            if path.casefold() == table['path'].casefold()]
    raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
    items = [row for row in constructors.table(raw, mapping['item']) if row['ClassId'] in wanted]
    if {row['ClassId'] for row in items} != wanted or any(not row['RawIcon'] or row['IconEffect'] or row['CanUse'] for row in items):
        raise ValueError('Review added gift item icons, effects or use handlers')
    original_catalog = ROOT / 'unity/Assets/Official/Home/UI/TaskItems/task-item-data.json'
    original_proof = ROOT / 'assets/reference/home-delegate-task-item-assets-source-manifest.json'
    original_receipt = json.loads(original_proof.read_bytes())
    if original_receipt['manifest'] != source.version or original_receipt['outputs'].get(original_catalog.relative_to(ROOT).as_posix()) != sha(original_catalog):
        raise ValueError('Verify the shared current native item catalog before extending its reward range')
    manager = json.loads(original_catalog.read_bytes())['iconManager']
    if manager['IdList'] or any(row['ItemType'] in manager['TypeList'] for row in items):
        raise ValueError('Bind gift-specific original native item template selection')
    image_paths = {}
    for item in items:
        icon = item['RawIcon']; candidates = {p.casefold() for p in (icon, icon + '.png', 'Assets/Image/' + icon, 'Assets/Image/' + icon + '.png')}
        entry, = [row for row in binding.manifest_assets if row['path'].casefold() in candidates or row.get('address', '').casefold() in candidates]
        binding.bind_dynamic_sprite(entry['guid']); image_paths[entry['guid']] = 'Assets/Image/' + icon
    keys = {f'item_{row["ClassId"]}_{part}' for row in items for part in ('name', 'desc', 'func_desc')}
    suit_obj = binding.recovery.apk.asset('defaultpackage_assets_config_luban.bundle', '/treasure_suit.g.bytes')
    suit_raw = suit_obj.read().m_Script.encode('utf8', 'surrogateescape')
    suits = constructors.table(suit_raw, mapping['treasure_suit'])
    keys.update(f'item_{row["ClassId"]}_name' for row in suits)
    keys.update(f'ui_achievement_{part}_{kind}' for kind in ('TreasureStarCount', 'TreasureTimeSandCostItem') for part in ('title', 'content'))
    texts, text_sources = language(keys, source)
    if any(f'item_{row["ClassId"]}_name' not in texts for row in items):
        raise ValueError('Original gift item names are missing')
    if any(key not in texts for key in keys if key.startswith('ui_achievement_') or key.endswith('_name')):
        raise ValueError('Original collection/gift page text is missing')
    binding.inputs.update(text_sources)
    data = dict(manifest=source.version, items=items, texts=texts)
    fields = asset_header(IMAGES, 'OriginalHomeTreasureGiftImages')
    fields['Entries'] = [dict(Path=image_paths[key], AssetGuid=key, Asset=value['pointer'])
                         for key, value in sorted(binding.dynamic_sprites_by_guid.items())]
    binding.queue.append((Path('OriginalHomeTreasureGiftImages.asset'), token('images'), {11400000: dict(MonoBehaviour=fields)}))
    audio = {}; audio_proofs = {}; existing_audio = {}
    for name in ('treasure-window-native', 'treasure-promote-native', 'treasure-detail-native', 'treasure-piece-native'):
        receipt_path = ROOT / f'assets/reference/{name}-source-manifest.json'; receipt = json.loads(receipt_path.read_bytes())
        if receipt['manifest'] != source.version: raise ValueError('Mixed original treasure audio source')
        binding.inputs[receipt_path.relative_to(ROOT).as_posix()] = sha(receipt_path)
        for value in receipt['audio'].values():
            event_id = value['event']['id']; relative, = [path for path in receipt['outputs'] if path.endswith('/' + value['output'])]
            path = ROOT / relative; meta = Path(str(path) + '.meta')
            if sha(path) != receipt['outputs'][relative] or sha(path) != value['output_sha256'] or sha(meta) != receipt['outputs'][relative + '.meta']:
                raise ValueError('Existing verified original treasure PCM changed: ' + relative)
            if re.search(r'(?m)^guid: (\w+)', meta.read_text())[1] != value['pointer']['guid']:
                raise ValueError('Original treasure audio GUID differs')
            binding.inputs[relative] = sha(path); binding.inputs[relative + '.meta'] = sha(meta)
            if event_id in audio and audio_proofs[event_id]['output_sha256'] != value['output_sha256']:
                raise ValueError('The same original treasure event resolves to different PCM')
            if event_id not in audio:
                audio[event_id] = dict(EventId=event_id, Clip=value['pointer']); audio_proofs[event_id] = value
                existing_audio[value['pointer']['guid']] = relative
    fields = asset_header(AUDIO, 'OriginalHomeTreasureAudio'); fields['Events'] = list(audio.values())
    binding.queue.append((Path('OriginalHomeTreasureAudio.asset'), token('audio'), {11400000: dict(MonoBehaviour=fields)}))
    binding.queue.append((Path('gift-item-data.json'), token('data'), (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode()))
    fields = asset_header(CATALOG, 'OfflineHomeTreasureAssets')
    fields.update(GiftItems=dict(fileID=4900000, guid=token('data'), type=3),
                  Images=dict(fileID=11400000, guid=token('images'), type=2), Audio=dict(fileID=11400000, guid=token('audio'), type=2))
    binding.queue.append((Path('OfflineHomeTreasureAssets.asset'), token('catalog'), {11400000: dict(MonoBehaviour=fields)}))
    consumed = []
    for name, text in constructors.sources.items():
        if not text: continue
        path = code / 'common-source/Common' / (name + '.cs')
        if not path.exists(): path = code / 'common-source/Common.LubanGen' / (name + '.cs')
        if path.read_text('utf-8-sig') != text: raise ValueError('Original constructor changed')
        consumed.append(path)
    binding.inputs.update(source.verify_code_files(consumed))
    for path in (Path(__file__), CATALOG, Path(str(CATALOG) + '.meta'), IMAGES, AUDIO, proof_path, gifts, original_catalog, original_proof,
                 ROOT / 'scripts/prepare_home_delegate_task_item_assets.py', ROOT / 'scripts/official_tables.py'):
        binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path)
    for path in (CATALOG, IMAGES, AUDIO):
        register_script(binding, path.stem, path)
    binding.script_guids.update(asset_guid for _, asset_guid, _ in binding.queue)
    binding.script_guids.update(existing_audio)
    index = 0
    while index < len(binding.queue):
        _, _, value = binding.queue[index]
        if isinstance(value, dict):
            converted = binding.replace(value); value.clear(); value.update(converted)
        index += 1
    staged = work / ('treasure-home-assets-' + token('stage')); outputs = write_staged_assets(binding.queue, staged)
    # Check cross-module clip references against byte-exact temporary copies.
    # Only the generated outputs below are installed; the game keeps one copy
    # of each existing original clip at its already verified runtime location.
    check_folder = work / ('treasure-home-reference-check-' + token('stage'))
    shutil.copytree(staged, check_folder, dirs_exist_ok=True); check_outputs = dict(outputs)
    for asset_guid, relative in existing_audio.items():
        for suffix in ('', '.meta'):
            path = ROOT / (relative + suffix); target = check_folder / '_ExistingAudio' / (asset_guid + '.wav' + suffix)
            target.parent.mkdir(parents=True, exist_ok=True); expected = sha(path); shutil.copyfile(path, target)
            if sha(target) != expected or sha(path) != expected: raise ValueError('Original audio changed during reference verification')
            check_outputs[target.relative_to(check_folder).as_posix()] = expected
    closure = verify_staged_asset_references(check_folder, check_outputs, binding.script_sources)
    previous = json.loads(RECEIPT.read_bytes()).get('outputs', {}) if RECEIPT.exists() else {}
    installed = install_staged_assets(work, staged, outputs, DEST, 'home-treasure-runtime', previous_outputs=previous)
    RECEIPT.write_text(json.dumps(dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=binding.inputs,
        outputs=installed, item_table=dict(source=binding.recovery.apk.provenance(obj), payload_sha256=hashlib.sha256(raw).hexdigest()),
        suit_table=dict(source=binding.recovery.apk.provenance(suit_obj), payload_sha256=hashlib.sha256(suit_raw).hexdigest()),
        sprites=binding.dynamic_sprites_by_guid, objects=binding.proof, audio=audio_proofs, existing_audio=existing_audio, reference_closure=closure,
        scope='Current treasure-gift item definitions and their actual native sprites; existing verified original audio events for the main, detail, fragment and cultivation windows. Item templates, quality and attachments remain the shared current city item owner.'), ensure_ascii=False, indent=2) + '\n', 'utf8')
    print('HOME_TREASURE_RUNTIME_ASSETS_INSTALLED', len(items), 'items;', len(audio), 'original audio events', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--work', type=Path, required=True); args = parser.parse_args()
    metadata(CATALOG); prepare(args.work)
