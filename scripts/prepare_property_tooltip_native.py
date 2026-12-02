"""Bind the current original entry/blessing windows, their rows and property images."""
import argparse
import hashlib
import json
from pathlib import Path

from home_native_assets import install_staged_assets, write_staged_assets
from official_apk import Apk
from official_manifest import read_asset_manifest
from official_source import ROOT, OfficialSource
from official_tables import Constructors
from prepare_current_creation_ui_sprites import CurrentUiSprites
from prepare_current_partner_native import PartnerNativeRecovery, identity
from prepare_map16_story_source import decode_localization
from prepare_partner_card_native import PartnerCardBinding, guid, script_id, sha
from prepare_property_tooltip_controls import NAMES
from prepare_treasure_item_sources import enum_names
from validation_workspace import validation_directory

DEST = ROOT / 'unity/Assets/Official/UI/PropertyTooltips'
CATALOG = ROOT / 'unity/Assets/Game/Resources/UI/PropertyTooltips/OfficialPropertyTooltipAssets.asset'
RECEIPT = ROOT / 'assets/reference/property-tooltip-native-source-manifest.json'
PREFABS = (('PopTipEntry', 'Tips/PopTip', 'tips'), ('PopTipBlessProp', 'Tips/PopTip', 'tips'),
           ('EntryDetailItem', 'Item', 'item'),
           ('EntryDetailItemAdditionEndTime', 'Item/EntryDetailItemAddition', 'item'))


def token(value):
    return hashlib.md5(('zjcs:property-tooltip:' + value).encode()).hexdigest()


class PropertyTooltipBinding(PartnerCardBinding):
    def asset_guid(self, source_guid):
        return token('asset:' + source_guid)

    def register_scripts(self):
        super().register_scripts()
        paths = {name: 'PropertyTooltipUI/' + name + '.cs' for name in NAMES}
        paths.update({
            'PopupWindow': 'WorldUI/WorldPopupWindow.cs',
            'LoopVerticalScrollWithMaxHeight': 'SkillsUI/LoopVerticalScrollWithMaxHeight.cs',
            'LayoutElementClamper': 'SkillsUI/LayoutElementClamper.cs',
            'UGUIJszx.VerticalLayoutGroupJSZX': 'WorldUI/VerticalLayoutGroupJSZX.cs',
            'MirrorImage': 'WorldUI/MirrorImage.cs',
            'ShowRemainTimeInfo': 'ProfessionUI/ShowRemainTimeInfo.cs',
        })
        for name, relative in paths.items():
            path = ROOT / 'unity/Assets/Game/Runtime/Official' / relative
            pointer = dict(fileID=11500000, guid=guid(Path(str(path) + '.meta')), type=3)
            namespace, _, short = name.rpartition('.')
            self.scripts[name] = pointer
            self.class_ids[script_id(namespace, short)] = pointer
            self.script_guids.add(pointer['guid'])
            self.script_sources[name] = dict(path=path.relative_to(ROOT).as_posix(), pointer=pointer,
                sha256=sha(path.read_bytes()), meta_sha256=sha(Path(str(path) + '.meta').read_bytes()))

    def original_asset(self, obj):
        if obj.type.name == 'Sprite':
            native = self.sprites.sprite(obj)
            result = dict(fileID=native['file_id'], guid=native['guid'], type=2)
            self.script_guids.add(result['guid'])
            return result
        return super().original_asset(obj)

    def build(self):
        recovery = self.recovery
        self.sprites = CurrentUiSprites(recovery.apk, self.work / 'dynamic-source')
        for name, area, bundle in PREFABS:
            recovery.recover(name, self.work / 'original',
                bundle='defaultpackage_assets_prefabs_ui_' + bundle + '.bundle',
                native_relative='Prefabs/UI/' + area + '/' + name + '.prefab')
        recovery.finalize()
        roots = {}
        for native, _, panel, proof in recovery.outputs:
            name = proof['name']
            roots[name] = dict(fileID=panel['root'], guid=token('root:' + name), type=3)
            self.redirects[guid(Path(str(native) + '.meta'))] = roots[name]
            self.script_guids.add(roots[name]['guid'])
            for key, file_id in panel['objectMap'].items():
                self.original_refs[key] = dict(fileID=file_id, guid=roots[name]['guid'], type=3)
            for key, pointer in panel['external'].items():
                self.objects[pointer['guid']] = self.original(key)
            for key, file_id in panel['objectMap'].items():
                owner = self.original(key)
                self.learn(recovery.fields(owner), next(iter(panel['documents'][file_id].values())), owner)
            for path in (native, Path(str(native) + '.meta')):
                self.inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        prefabs = []
        for _, _, panel, proof in recovery.outputs:
            for row in panel['scripts']:
                name = '.'.join(filter(None, (row['namespace'], row['type'])))
                if name not in self.scripts:
                    raise ValueError('Bind original property tooltip script: ' + name)
                panel['documents'][row['nativeFileID']]['MonoBehaviour']['m_Script'] = self.scripts[name]
            prefabs.append((Path(proof['name'] + '.prefab'), roots[proof['name']]['guid'], self.replace(panel['documents'])))
        for _, _, data in self.queue:
            if isinstance(data, dict):
                updated = self.replace(data)
                data.clear(); data.update(updated)
        self.queue.extend(prefabs)
        catalog_rows, tables = [], {}
        constructors = Constructors(OfficialSource().prepared_path / 'official-code')
        for name, parser in (('prop_cfg', 'TbPropCfgInfo'), ('entry', 'TbEntryInfo')):
            obj = recovery.apk.asset('config_luban', '/' + name + '.g.bytes')
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            tables[name] = constructors.table(raw, parser)
            self.inputs['table:' + name] = dict(source=recovery.apk.provenance(obj),
                object_sha256=sha(obj.get_raw_data()), payload_sha256=sha(raw))
        needed = {row['EntryId'] for row in tables['prop_cfg'] if row['EntryId'] > 0}
        entries = [row for row in tables['entry'] if row['Id'] in needed]
        if {row['Id'] for row in entries} != needed:
            raise ValueError('Original property entry definitions are incomplete')
        records = read_asset_manifest(recovery.apk.source.manifest_bytes('DefaultPackage', recovery.apk.archive))
        keys = {'{0}', 'ui_bless_prop_not_effect', 'ui_daily_equip_suit_extra_rank_desc',
                'ui_equip_attribuate_kNormalWithBlessKey', 'ui_equip_attribuate_kUnEffectKey',
                'ui_equip_attribuate_kUnEffectAllKey', 'common_delimiter',
                'DayCountdown', 'DayCountdown2', 'time_hour', 'time_minute', 'time_second', 'time_end'}
        prop_names = enum_names(OfficialSource().prepared_path / 'official-code/common-source/Common/PropType.cs')
        keys.update('PropType.' + prop_names[row['PropType']] for row in tables['prop_cfg'])
        keys.update(row['Unit'] for row in tables['prop_cfg'] if row['Unit'])
        keys.update(('ui_space_before_value', 'ui_common_prop_plus', 'ui_equip_attribuate_prop_ PropArg'))
        for entry in entries:
            keys.update(('entry_' + str(entry['Id']) + '_name', 'entry_' + str(entry['Id']) + '_desc'))
        icons = {row['Icon'] for row in entries if row['Icon']}
        icons.update(row['SmallIcon'] for row in tables['prop_cfg'] if row['SmallIcon'])
        for icon in sorted(icons):
            address = 'Assets/Image/' + icon
            matching = [row for row in records if row.get('address') == address or row['path'] == address + '.png']
            if len(matching) != 1:
                raise ValueError('Resolve the original property image identity: ' + address)
            row, = matching
            obj, = [ptr.deref() for path, ptr in recovery.apk.container(row['bundle'])
                    if path.casefold() == row['path'].casefold() and ptr.deref().type.name == 'Sprite']
            catalog_rows.append(dict(Path=address, AssetGuid=row['guid'], Asset=self.original_asset(obj)))
        for name, area, bundle in PREFABS:
            address = 'Assets/Prefabs/UI/' + area + '/' + name + '.prefab'
            record, = [row for row in records if row['path'] == address]
            catalog_rows.append(dict(Path=address, AssetGuid=record['guid'], Asset=roots[name]))
        for _, _, panel, _ in recovery.outputs:
            keys.update(doc['MonoBehaviour']['myKey'] for doc in panel['documents'].values()
                if doc.get('MonoBehaviour', {}).get('myKey'))
        texts, language = decode_localization(recovery.apk, keys - {'{0}'}, set())
        missing = sorted(keys - texts.keys() - {'{0}'})
        # The original language service returns absent keys verbatim. Retain that
        # fallback explicitly instead of resolving a historical global translation.
        for key in keys - texts.keys():
            texts[key] = key
        self.queue.append((Path('property-tooltip-configuration.json'), token('configuration'),
            (json.dumps(tables, ensure_ascii=False, indent=2) + '\n').encode('utf8')))
        self.queue.append((Path('property-tooltip-texts.json'), token('texts'),
            (json.dumps(dict(texts=[dict(key=k, text=v) for k, v in sorted(texts.items())]), ensure_ascii=False, indent=2) + '\n').encode()))
        image_script = ROOT / 'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionImageCatalog.cs'
        self.queue.append((Path('Images.asset'), token('images'), {11400000: {'MonoBehaviour': {
            'm_ObjectHideFlags': 0, 'm_CorrespondingSourceObject': {'fileID': 0}, 'm_PrefabInstance': {'fileID': 0},
            'm_PrefabAsset': {'fileID': 0}, 'm_GameObject': {'fileID': 0}, 'm_Enabled': 1, 'm_EditorHideFlags': 0,
            'm_Script': {'fileID': 11500000, 'guid': guid(Path(str(image_script) + '.meta')), 'type': 3},
            'm_Name': 'Original property tooltip images', 'm_EditorClassIdentifier': '', 'Entries': catalog_rows}}}))
        staged = self.work / 'assets'
        outputs = write_staged_assets(self.queue, staged)
        for family, values in (('DynamicTextures', self.sprites.textures), ('DynamicSprites', self.sprites.sprites)):
            for key, row in values.items():
                relative = Path(family) / (sha(key.encode())[:20] + '.asset')
                for suffix in ('', '.meta'):
                    original = Path(str(ROOT / row['path']) + suffix)
                    raw = original.read_bytes()
                    if sha(raw) != row['meta_sha256' if suffix else 'sha256']:
                        raise ValueError('Prepared original property image changed')
                    target = Path(str(staged / relative) + suffix)
                    target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(raw)
                    outputs[relative.as_posix() + suffix] = sha(raw)
        cache = recovery.proof['component_cache']
        self.inputs[cache['path']] = cache['sha256']
        for path in (Path(__file__), ROOT / 'scripts/prepare_property_tooltip_controls.py',
                     ROOT / 'scripts/home_native_assets.py', ROOT / 'scripts/prepare_current_creation_ui_sprites.py',
                     ROOT / 'scripts/prepare_current_creation_skin_icons.py', ROOT / 'scripts/prepare_unity_map12_team_panel_sprites.py',
                     ROOT / 'scripts/prepare_unity_profession_reward_sprites.py'):
            self.inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        used = set()
        import re
        for relative in outputs:
            raw = (staged / relative).read_bytes()
            if raw.startswith(b'%YAML'):
                used.update(match.decode() for match in re.findall(rb'm_Script: \{[^\n}]*guid: ([0-9a-f]{32})', raw))
        self.script_sources = {name: row for name, row in self.script_sources.items() if row['pointer']['guid'] in used}
        proof = dict(manifest=recovery.apk.version, inputs=self.inputs, outputs=outputs, roots=roots,
                     native_recovery=recovery.proof, objects=self.proof, script_bindings=self.script_sources,
                     language=language, absent_text_keys=missing, images=catalog_rows,
                     dynamic_sprites=list(self.sprites.sprites.values()), dynamic_textures=list(self.sprites.textures.values()))
        (self.work / RECEIPT.name).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
        print('PROPERTY_TOOLTIP_NATIVE_STAGED:', len(outputs), 'files;', len(entries), 'property entries', flush=True)
        return staged, proof


def install(work):
    proof = json.loads((work / RECEIPT.name).read_bytes())
    if proof['manifest'] != OfficialSource().version:
        raise ValueError('Keep the selected current property tooltip source')
    for name, value in proof['inputs'].items():
        if isinstance(value, str) and sha((ROOT / name).read_bytes()) != value:
            raise ValueError('Consumed original property tooltip input changed: ' + name)
    apk = Apk.current()
    try:
        for name, expected in proof['inputs'].items():
            if not name.startswith('table:'):
                continue
            obj = apk.asset('config_luban', '/' + name.removeprefix('table:') + '.g.bytes')
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            actual = dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()), payload_sha256=sha(raw))
            if actual != expected:
                raise ValueError('Consumed original property table changed: ' + name)
    finally:
        apk.close()
    for name, row in proof['script_bindings'].items():
        if sha((ROOT / row['path']).read_bytes()) != row['sha256'] or sha((ROOT / (row['path'] + '.meta')).read_bytes()) != row['meta_sha256']:
            raise ValueError('Consumed property tooltip control changed: ' + name)
    previous = json.loads(RECEIPT.read_bytes()).get('outputs', {}) if RECEIPT.exists() else {}
    installed = install_staged_assets(work, work / 'assets', proof['outputs'], DEST, 'property-tooltips', previous_outputs=previous)
    script = ROOT / 'unity/Assets/Game/Runtime/Offline/PropertyTooltipUI/OfficialPropertyTooltipAssets.cs'
    data = {11400000: {'MonoBehaviour': dict(m_ObjectHideFlags=0, m_CorrespondingSourceObject=dict(fileID=0),
        m_PrefabInstance=dict(fileID=0), m_PrefabAsset=dict(fileID=0), m_GameObject=dict(fileID=0), m_Enabled=1,
        m_EditorHideFlags=0, m_Script=dict(fileID=11500000, guid=guid(Path(str(script) + '.meta')), type=3),
        m_Name=CATALOG.stem, m_EditorClassIdentifier='', Entry=proof['roots']['PopTipEntry'],
        Blessing=proof['roots']['PopTipBlessProp'], Texts=dict(fileID=4900000, guid=token('texts'), type=3),
        Images=dict(fileID=11400000, guid=token('images'), type=2),
        Configuration=dict(fileID=4900000, guid=token('configuration'), type=3))}}
    folder = work / 'catalog'
    outputs = write_staged_assets([(Path(CATALOG.name), token('catalog'), data)], folder)
    installed.update(install_staged_assets(work, folder, outputs, CATALOG.parent, 'property-tooltip-catalog', previous_outputs=previous))
    proof['outputs'] = installed
    from prepare_treasure_item_sources import write_output
    write_output(RECEIPT, (json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode())
    print('PROPERTY_TOOLTIP_NATIVE_INSTALLED:', len(installed), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    work = validation_directory()
    if args.install:
        install(work)
    else:
        recovery = PartnerNativeRecovery(native_cache=OfficialSource().prepared_path / 'property-tooltips-native',
                                        export_name='native-export', bundle='defaultpackage_assets_prefabs_ui_tips.bundle')
        try:
            PropertyTooltipBinding(work, recovery=recovery).build()
        finally:
            recovery.apk.close()
