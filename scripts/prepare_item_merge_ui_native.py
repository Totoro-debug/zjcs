"""Bind original merge UI prefabs and their complete native resource dependencies."""
import argparse
import hashlib
import json
import re
import uuid
from pathlib import Path

from home_native_assets import install_staged_assets, write_staged_assets, verify_staged_asset_references
from home_native_prefab import bind_prefab, register_script
from npc_travel_language import language
from native_spine_assets import guid
from official_source import OfficialSource, ROOT
from prepare_current_partner_native import PartnerNativeRecovery, documents, identity
from prepare_item_merge_ui_controls import NAMES, prepare as prepare_controls
from prepare_treasure_detail_native import DetailBinding, detail_component

BUNDLE = 'defaultpackage_assets_prefabs_ui_bagualupanel.bundle'
SCOPE = 'zjcs:item-merge-ui-native'
DEST = ROOT / 'unity/Assets/Game/Resources/ItemMerge/Native'
RECEIPT = ROOT / 'assets/reference/item-merge-ui-native-source-manifest.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class MergeBinding(DetailBinding):
    def register_scripts(self):
        super().register_scripts()
        runtime = ROOT / 'unity/Assets/Game/Runtime/Official'
        for name in NAMES:
            register_script(self, name, runtime / 'ItemMergeUI' / (name + '.cs'))
        for name, relative in {
            'SetCountSlider': 'HomeCountControlsUI/SetCountSlider.cs',
            'LongTouch': 'HomeCountControlsUI/LongTouch.cs',
            'ItemListTypeMultiText': 'ItemFilterListUI/ItemListTypeMultiText.cs',
            'SlicedFilledImage': 'WorldUI/SlicedFilledImage.cs',
            'ItemIconEmpty': 'NpcAdventureUI/ItemIconEmpty.cs',
            'UnityEngine.UI.Ext.TabGroup': 'WorldUI/WorldTabGroup.cs',
            'UnityEngine.UI.Ext.TabItem': 'WorldUI/WorldTabItem.cs',
            'UnityEngine.UI.Ext.TabAnimatorTransition': 'WorldUI/WorldTabAnimatorTransition.cs',
            'UnityEngine.UI.LoopVerticalScrollRectMulti': 'WorldUI/LoopScroll/LoopVerticalScrollRectMulti.cs',
        }.items():
            register_script(self, name, runtime / relative)

    def original_asset(self, obj):
        if obj.type.name == 'GameObject' and not any(identity(value) == identity(obj) for value in self.objects.values()):
            bundle = self.recovery.apk.provenance(obj)['bundle']
            paths = {name for name, reference in self.recovery.apk.container(bundle)
                     if reference.deref().type.name == 'GameObject' and identity(reference.deref()) == identity(obj)}
            if len(paths) != 1:
                raise ValueError('Resolve the exact original merge prefab address: ' + identity(obj))
            original, = paths
            path = self.native / original.removeprefix('Assets/')
            token = guid(Path(str(path) + '.meta'))
            self.objects[token] = obj
            return self.load(token)
        return super().original_asset(obj)

    def load(self, source_guid):
        if source_guid in self.redirects:
            return self.redirects[source_guid]
        obj = self.objects.get(source_guid)
        if obj is None or obj.type.name != 'GameObject':
            return super().load(source_guid)
        path = self.native_path(source_guid, obj)
        relative = path.relative_to(self.native).as_posix()
        native = documents(path.read_text('utf8'))
        root, = [key for key, value in native.items() if 'GameObject' in value and
                 (native[value['GameObject']['m_Component'][0]['component']['fileID']].get('Transform') or
                  native[value['GameObject']['m_Component'][0]['component']['fileID']].get('RectTransform'))['m_Father']['fileID'] == 0]
        token = hashlib.md5((SCOPE + ':prefab:' + identity(obj)).encode()).hexdigest()
        result = dict(fileID=root, guid=token, type=3)
        self.redirects[source_guid] = result
        self.script_guids.add(token)
        name = 'MergePrefab_' + hashlib.sha256(identity(obj).encode()).hexdigest()[:16]
        bundle = self.recovery.apk.provenance(obj)['bundle']
        _, _, actual, selection = bind_prefab(self, bundle, relative, name, SCOPE,
            source_root=obj, native_root_id=root, prepare_component=detail_component,
            external_asset_types=('Sprite', 'AnimationClip', 'GameObject', 'RectTransform'))
        if actual != result:
            raise ValueError('Original merge dependency identity changed')
        self.prefab_selections[identity(obj)] = dict(path=relative, output=name + '.prefab', pointer=result, selection=selection)
        return result


def prepare(work, install=False):
    prepare_controls(True)
    source = OfficialSource()
    cache = source.prepared_path / 'home-furnace-ui-native'
    recovered = json.loads((ROOT / 'assets/reference/home-furnace-ui-recovery-source-manifest.json').read_bytes())
    proof = recovered['component_cache']
    export_receipt = cache / 'native-export-source-manifest.json'
    if recovered['manifest'] != source.version or ROOT / proof['path'] != export_receipt or sha(export_receipt) != proof['sha256']:
        raise ValueError('Use the previously verified original furnace export')
    recovery = PartnerNativeRecovery(native_cache=cache, export_name='native-export', bundle=BUNDLE)
    try:
        binding = MergeBinding(work, recovery=recovery, guid_prefix=SCOPE + ':')
        prefabs = {}
        for name in ('MergePanel', 'ComposeTargetDialog'):
            _, staged, pointer, selection = bind_prefab(binding, BUNDLE, 'Prefabs/UI/BagualuPanel/' + name + '.prefab',
                name, SCOPE, prepare_component=detail_component,
                external_asset_types=('Sprite', 'AnimationClip', 'GameObject', 'RectTransform'))
            prefabs[name] = dict(pointer=pointer, selection=selection)
        keys = set()
        def collect(value):
            if isinstance(value, dict):
                for key, child in value.items():
                    if key == 'myKey' and isinstance(child, str) and child:
                        keys.add(child)
                    collect(child)
            elif isinstance(value, list):
                for child in value:
                    collect(child)
        for _, _, value in binding.queue:
            collect(value)
        # Group headings are assigned by GetTitleKey at runtime rather than
        # serialized as language keys on the recycled title template.
        type_names = {int(value): name for name, value in re.findall(r'^\s*(\w+)\s*=\s*(-?\d+)',
            (source.prepared_path / 'official-code/common-source/Common/ItemType.cs').read_text('utf-8-sig'), re.M)}
        for script in prefabs['ComposeTargetDialog']['selection']['scripts']:
            fields = recovery.fields(binding.original(script['original']))
            types = fields.get('SupportItemTypes', []) if script['type'] == 'ComposeTargetDialog' else (
                fields.get('myTypes', []) if script['type'] == 'ItemTypesToggle' else [])
            keys.update('ui_compose_target_panel_title_' + type_names[value] for value in types)
        keys.update(('EquipPanel.MergeMoneyNotEnough', 'EquipPanel.CannotMerge', 'MergePanel.AwardTitle'))
        texts, proofs = language(keys, source)
        binding.inputs.update(proofs)
        missing = keys - texts.keys()
        literals = {key for key in missing if re.fullmatch(r'[+-]\d*|\{0\}|\{0\}/\{1\}', key)}
        if missing - literals:
            raise ValueError('Resolve original merge labels: ' + repr(missing - literals))
        texts.update({key: key for key in literals})
        binding.queue.append((Path('merge-texts.json'), hashlib.md5((SCOPE + ':texts').encode()).hexdigest(),
            (json.dumps(dict(Texts=[dict(Key=key, Value=value) for key, value in sorted(texts.items())]),
                        ensure_ascii=False, indent=2) + '\n').encode()))
        outputs = write_staged_assets(binding.queue, staged)
        outputs.update(binding.stage_dynamic_sprites(staged))
        references = verify_staged_asset_references(staged, outputs, binding.script_sources)
        for path in (Path(__file__), ROOT / 'assets/reference/item-merge-ui-controls-source-manifest.json',
                     ROOT / 'assets/reference/home-furnace-ui-recovery-source-manifest.json'):
            binding.inputs[path.relative_to(ROOT).as_posix()] = sha(path)
        record = dict(manifest=source.version, inputs=binding.inputs, prefabs=prefabs, references=references,
                      recovery=recovery.proof, resources=binding.proof, native_scripts=binding.script_sources,
                      audio=binding.audio_proof, extra_prefabs=binding.prefab_selections,
                      builtin_sprites=binding.builtin_sprites, staged=staged.relative_to(ROOT).as_posix(),
                      staged_outputs=outputs)
        if install:
            previous = json.loads(RECEIPT.read_bytes()).get('outputs') if RECEIPT.exists() else None
            record['outputs'] = install_staged_assets(work, staged, outputs, DEST, 'item-merge-ui-native', previous_outputs=previous)
            record.pop('staged')
            record.pop('staged_outputs')
            RECEIPT.write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
        (work / 'source-manifest.json').write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
        print('Bound original merge native UI:', len(outputs), 'files;', references, flush=True)
    finally:
        recovery.apk.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    work = (args.work or ROOT / 'output/validation' / ('item-merge-ui-native-' + uuid.uuid4().hex)).resolve()
    if not work.is_relative_to((ROOT / 'output/validation').resolve()) or work == ROOT / 'output/validation':
        raise ValueError('Use an isolated validation directory')
    work.mkdir(parents=True, exist_ok=True)
    marker = work / '.zjcs-validation.json'
    if marker.exists() and Path(json.loads(marker.read_text('utf-8-sig'))['repository']).resolve() != ROOT:
        raise ValueError('Validation directory belongs to another repository')
    if not marker.exists():
        marker.write_text(json.dumps(dict(format=1, repository=str(ROOT))) + '\n', 'utf8')
    print('Original merge native UI:', work, flush=True)
    prepare(work, args.install)
