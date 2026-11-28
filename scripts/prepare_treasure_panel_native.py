"""Bind the original summary row and piece row, sharing native icon and scroll controls."""
import argparse
import hashlib
import json
import re
from pathlib import Path
import uuid

from home_native_assets import install_staged_assets, write_staged_assets
from home_native_prefab import bind_prefab, register_script
from native_spine_assets import guid
from npc_travel_language import language
from official_manifest import read_asset_manifest
from official_source import ROOT
from prepare_current_partner_native import PartnerNativeRecovery
from prepare_treasure_icon_native import component
from prepare_treasure_panel_controls import prepare as prepare_controls, NAMES, sha
from prepare_treasure_slots_native import SlotBinding
from prepare_treasure_suit_native import asset_header
from prepare_treasure_ui_native import prepare as prepare_cache, BUNDLE

DEST = ROOT / 'unity/Assets/Game/Resources/Treasure/NativePanelRows'
RECEIPT = ROOT / 'assets/reference/treasure-panel-native-source-manifest.json'
SCOPE = 'zjcs:treasure-native-panel-rows'
PREFABS = ('TreasurePanelSuitItem', 'TreasurePanelTreasurePiece', 'TreasurePanelTreasureSet')


class PanelBinding(SlotBinding):
    def register_scripts(self):
        super().register_scripts()
        runtime = ROOT / 'unity/Assets/Game/Runtime/Official'
        for name in NAMES:
            register_script(self, name, runtime / 'TreasurePanelUI' / (name + '.cs'))
        for name in ('ItemIconTreasurePiece', 'TreasureCanMergeRedDotItem'):
            register_script(self, name, runtime / 'TreasurePromoteUI' / (name + '.cs'))
        register_script(self, 'TMPColorGradient', runtime / 'World/NativeLabelUI/TMPColorGradient.cs')


def prepare():
    prepare_controls(check=True)
    cache = prepare_cache()
    work = ROOT / 'output/validation' / ('treasure-panel-native-' + uuid.uuid4().hex)
    work.mkdir(parents=True)
    (work / '.zjcs-validation.json').write_text(json.dumps(dict(format=1, repository=str(ROOT))), 'utf8')
    recovery = PartnerNativeRecovery(native_cache=cache, export_name='native-export', bundle=BUNDLE)
    try:
        binding = PanelBinding(work, recovery=recovery, guid_prefix=SCOPE + ':')
        prefabs, selections = {}, {}
        for name in PREFABS:
            _, _, pointer, selection = bind_prefab(binding, BUNDLE, 'Prefabs/UI/Treasure/' + name + '.prefab',
                name, SCOPE, prepare_component=component, external_asset_types=('Sprite', 'AnimationClip', 'GameObject'))
            prefabs[name], selections[name] = pointer, selection
        requested, keys = set(), set()
        controller_paths = [recovery.apk.source.prepared_path / 'official-code/client-source' / (name + '.cs')
            for name in ('ItemIcon', 'ItemIconTreasure', 'ItemIconTreasurePanel', 'ItemIconTreasurePiece')]
        binding.inputs.update(recovery.apk.source.verify_code_files(controller_paths))
        for path in controller_paths:
            keys.update(re.findall(r'"((?:treasure|ui_ItemIcon)_[\w .]+)"', path.read_text('utf-8-sig')))

        def collect(value):
            if isinstance(value, dict):
                if 'ContainerSource' in value and value.get('mAssetGuid'):
                    requested.add(value['mAssetGuid'])
                if value.get('myKey'):
                    keys.add(value['myKey'])
                for item in value.values():
                    collect(item)
            elif isinstance(value, list):
                for item in value:
                    collect(item)

        for _, _, value in binding.queue:
            if isinstance(value, dict):
                collect(value)
        records = read_asset_manifest(recovery.apk.source.manifest_bytes('DefaultPackage', recovery.apk.archive))
        config_row, = [row for row in records if row['path'].casefold() ==
            'assets/scriptableconfig/modules/itemicon/itemiconattachmentconfig.asset']
        config_obj, = [pointer.deref() for address, pointer in recovery.apk.container(config_row['bundle'])
            if address.casefold() == config_row['path'].casefold()]
        templates = recovery.fields(config_obj)['Templates']
        piece_template, = [row for row in templates if row['Type'] == 6]
        piece_row, = [row for row in records if row['guid'] == piece_template['GuidProxy']['mAssetGuid']]
        piece_obj, = [pointer.deref() for address, pointer in recovery.apk.container(piece_row['bundle'])
            if address.casefold() == piece_row['path'].casefold()]
        piece_pointer = binding.original_asset(piece_obj)
        configuration = ROOT / 'unity/Assets/Game/Runtime/Official/ProfessionUI/ItemIconAttachmentConfig.cs'
        images = ROOT / 'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionImageCatalog.cs'
        for path in (configuration, Path(str(configuration) + '.meta'), images, Path(str(images) + '.meta')):
            binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        catalogs = []
        fields = asset_header(configuration, 'OriginalPanelAttachmentConfig')
        fields['Templates'] = templates
        catalogs.append((Path('OriginalPanelAttachmentConfig.asset'), hashlib.md5((SCOPE + ':attachments').encode()).hexdigest(),
            {11400000: dict(MonoBehaviour=fields)}))
        fields = asset_header(images, 'OriginalPanelAttachmentImages')
        fields['Entries'] = [dict(Path=piece_row['path'], AssetGuid=piece_row['guid'], Asset=piece_pointer)]
        catalogs.append((Path('OriginalPanelAttachmentImages.asset'), hashlib.md5((SCOPE + ':attachment-images').encode()).hexdigest(),
            {11400000: dict(MonoBehaviour=fields)}))
        for _, _, value in binding.queue:
            if isinstance(value, dict):
                collect(value)
        sprites = []
        for token in sorted(requested):
            row, = [row for row in records if row['guid'] == token]
            obj, = [pointer.deref() for address, pointer in recovery.apk.container(row['bundle'])
                if address.casefold() == row['path'].casefold() and pointer.deref().type.name == 'Sprite']
            sprites.append(dict(guid=token, pointer=binding.original_asset(obj),
                source=recovery.apk.provenance(obj), manifest_asset=row))
        index = 0
        while index < len(binding.queue):
            _, _, value = binding.queue[index]
            if isinstance(value, dict):
                updated = binding.replace(value)
                value.clear()
                value.update(updated)
            index += 1
        binding.queue.extend(catalogs)
        texts, text_sources = language(keys, recovery.apk.source)
        catalog = ROOT / 'unity/Assets/Game/Runtime/Offline/TreasureUI/OfflineTreasureSlotsAssets.cs'
        catalog_meta = Path(str(catalog) + '.meta')
        for path in (catalog, catalog_meta):
            binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        fields = asset_header(catalog, 'OfflineTreasurePanelAssets')
        fields.update(Sprites=[dict(Guid=row['guid'], Sprite=row['pointer']) for row in sprites],
            Texts=[dict(Key=key, Value=value) for key, value in sorted(texts.items())])
        binding.queue.append((Path('OfflineTreasurePanelAssets.asset'), hashlib.md5((SCOPE + ':catalog').encode()).hexdigest(),
            {11400000: dict(MonoBehaviour=fields)}))
        staged = work / 'assets'
        outputs = write_staged_assets(binding.queue, staged)
        prior = json.loads(RECEIPT.read_bytes()) if RECEIPT.exists() else {}
        installed = install_staged_assets(work, staged, outputs, DEST, 'treasure-panel-native', previous_outputs=prior.get('outputs'))
        for path in (Path(__file__), ROOT / 'scripts/prepare_treasure_panel_controls.py',
                ROOT / 'assets/reference/treasure-panel-controls-source-manifest.json',
                ROOT / 'scripts/home_native_prefab.py', ROOT / 'scripts/prepare_treasure_slots_native.py'):
            binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        result = dict(manifest=recovery.apk.version, inputs=binding.inputs, selections=selections,
            recovery=recovery.proof, native_scripts=binding.script_sources, resources=binding.proof,
            prefabs=prefabs, audio=getattr(binding, 'audio_proof', {}), outputs=installed,
            dynamic_sprites=sprites, language=text_sources,
            attachment_configuration=dict(manifest_asset=config_row, source=recovery.apk.provenance(config_obj),
                payload_sha256=sha(config_obj.get_raw_data()), templates=templates,
                piece_tip=dict(manifest_asset=piece_row, source=recovery.apk.provenance(piece_obj), pointer=piece_pointer)),
            scope='Complete original summary and piece rows; enclosing panel and player data services remain separate.')
        RECEIPT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
        print('Bound original summary and piece rows:', len(installed), 'files;', work, flush=True)
        return result
    finally:
        recovery.apk.close()


if __name__ == '__main__':
    argparse.ArgumentParser(description=__doc__).parse_args()
    prepare()
