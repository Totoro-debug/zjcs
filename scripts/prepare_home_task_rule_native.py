"""Bind the original commission-rule window, ordered text and local refresh macros."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
import re

from home_native_assets import install_staged_assets, verify_staged_asset_references, write_staged_assets
from home_native_prefab import register_script
from install_home_task_window_native import asset_header
from npc_travel_language import language
from official_bundle_reader import OfficialBundleReader
from official_source import ROOT
from official_tables import Constructors
from prepare_home_task_window_native import HomeTaskWindowBinding
from prepare_partner_card_native import guid, sha
from prepare_partner_input_dialog import metadata

SCOPE = 'zjcs:home-task-rule'
DEST = ROOT / 'unity/Assets/Official/Home/UI/TaskRule'
RECEIPT = ROOT / 'assets/reference/home-task-rule-native-source-manifest.json'
RUNTIME = ROOT / 'unity/Assets/Game/Runtime/Offline/HomeTaskUI'


class TaskRuleBinding(HomeTaskWindowBinding):
    def register_scripts(self):
        super().register_scripts()
        official = ROOT / 'unity/Assets/Game/Runtime/Official'
        for name, relative in {
            'RuleDialog': 'ProfessionUI/RuleDialog.cs',
            'TipInfo': 'ProfessionUI/TipInfo.cs',
            'DynamicHeightPanelRuleDialog': 'ActivityRankUI/DynamicHeightPanelRuleDialog.cs',
        }.items():
            register_script(self, name, official / relative)

    def build(self):
        root = self.bind_root('defaultpackage_assets_prefabs_ui_ruledialog.bundle',
            'Prefabs/UI/RuleDialog/RuleDialog.prefab', 'TaskRuleDialog')
        if self.material_classes or self.dynamic_prefabs or self.tip_source_objects:
            raise ValueError('Bind the expanded original rule-window dynamic resources before installation')
        data_receipt_path = ROOT / 'assets/reference/home-delegate-task-data-source-manifest.json'
        data_receipt = json.loads(data_receipt_path.read_text('utf8'))
        data_path = ROOT / data_receipt['output']['path']
        if data_receipt['manifest'] != self.recovery.apk.version or sha(data_path.read_bytes()) != data_receipt['output']['sha256']:
            raise ValueError('Original commission-rule input changed')
        data = json.loads(data_path.read_text('utf8'))
        tips = data['ruleTips']
        if any(row['RuleKey'] != 'CommissionTaskRule' for row in tips) or [row['Order'] for row in tips] != list(range(len(tips))):
            raise ValueError('Original commission-rule title/body order changed')
        keys = {'rule_tip_CommissionTaskRule_' + str(row['Order']) for row in tips}
        keys.update(('time_format', 'time_zone_format'))
        def collect(value):
            if isinstance(value, dict):
                if value.get('myKey'): keys.add(value['myKey'])
                for child in value.values(): collect(child)
            elif isinstance(value, list):
                for child in value: collect(child)
        for _, _, value in self.queue:
            if isinstance(value, dict): collect(value)
        texts, text_sources = language(keys, self.recovery.apk.source)
        # The original reusable TipInfo prefab retains an obsolete editor key;
        # RuleDialog.SetRule replaces it before the row is rendered. Permit only
        # that proved mInfoText target, never a missing commission-rule string.
        missing = keys - texts.keys() - {'{0}', '{0}/{1}'}
        template_keys = set()
        for _, _, value in self.queue:
            if not isinstance(value, dict): continue
            for wrapped in value.values():
                fields = wrapped.get('MonoBehaviour', {})
                if 'mInfoText' in fields and 'mImage' in fields:
                    target = value.get(fields['mInfoText']['fileID'], {}).get('MonoBehaviour', {})
                    if target.get('myKey'): template_keys.add(target['myKey'])
        if missing - template_keys or missing - {'NormalMaterial.Info1'}:
            raise ValueError('Original rule-window language is missing: ' + repr(missing))
        for value in texts.values():
            unexpected = set(re.findall(r'\{([A-Za-z_]\w*)\}', value)) - {'DailyResetTime', 'TimeZone', 'c'}
            if unexpected: raise ValueError('Bind the expanded original rule text macros: ' + repr(unexpected))
        apk = self.recovery.apk
        row, = [row for row in self.manifest_assets if row['path'].casefold().endswith('/game_settings.g.bytes')]
        obj = self.asset_object(row, 'TextAsset')
        payload = obj.read().m_Script.encode('utf8', 'surrogateescape')
        constructors = Constructors(apk.source.prepared_path / 'official-code')
        settings = constructors.table(payload, 'TbGameSettings')
        region_source = apk.source.prepared_path / 'official-code/common-source/Common.LubanGen/RegionCodeEnum.cs'
        if not re.search(r'\{\s*CN\s*,', region_source.read_text('utf-8-sig')):
            raise ValueError('Review the original CN region enum value')
        self.inputs.update(apk.source.verify_code_files([region_source]))
        hidden = 0 in settings['IgnoreTimeZoneDisplayRegions']
        configuration = dict(ruleKey='CommissionTaskRule', titleKey='rule_tip_CommissionTaskRule_0',
            tipKeys=['rule_tip_CommissionTaskRule_' + str(row['Order']) for row in tips[1:]],
            hideTimeZone=hidden, texts=[dict(key=key, text=value) for key, value in sorted(texts.items())])
        configuration_guid = hashlib.md5((SCOPE + ':configuration').encode()).hexdigest()
        self.script_guids.add(configuration_guid)
        self.queue.append((Path('home-task-rule-texts.json'), configuration_guid,
            (json.dumps(configuration, ensure_ascii=False, indent=2) + '\n').encode('utf8')))
        catalog_script = RUNTIME / 'OfflineHomeTaskRuleAssets.cs'
        window_script = RUNTIME / 'OfflineHomeTaskRuleWindow.cs'
        for script in (catalog_script, window_script): metadata(script)
        fields = asset_header(catalog_script, 'OfflineHomeTaskRuleAssets')
        fields.update(Prefab=root, Configuration=dict(fileID=4900000, guid=configuration_guid, type=3))
        self.queue.append((Path('Resources/Home/OfflineHomeTaskRuleAssets.asset'),
            hashlib.md5((SCOPE + ':catalog').encode()).hexdigest(), {11400000: dict(MonoBehaviour=fields)}))
        register_script(self, 'OfflineHomeTaskRuleAssets', catalog_script)
        index = 0
        while index < len(self.queue):
            _, _, value = self.queue[index]
            if isinstance(value, dict):
                updated = self.replace(value); value.clear(); value.update(updated)
            index += 1
        sources = []
        for name, text in constructors.sources.items():
            if not text: continue
            path = constructors.source_root / (name + '.cs')
            if not path.is_file(): path = constructors.source_root.parent / 'Common.LubanGen' / (name + '.cs')
            sources.append(path)
        code = apk.source.prepared_path / 'official-code'
        sources.extend([code / 'client-source/RuleDialog.cs', code / 'client-source/TipInfo.cs',
            code / 'common-source/TextReplacer.cs', code / 'common-source/Common/RuleTipInfoParser.cs'])
        self.inputs.update(apk.source.verify_code_files(sources))
        self.inputs.update(text_sources)
        for record in self.recovery.proof['prefabs']:
            for name in (record['nativeSource'], record['nativeSource'] + '.meta'):
                self.inputs[name] = sha((ROOT / name).read_bytes())
        cache = self.recovery.proof['component_cache']; self.inputs[cache['path']] = cache['sha256']
        for path in (Path(__file__), ROOT / 'scripts/prepare_home_task_window_native.py', ROOT / 'scripts/home_native_assets.py',
                     ROOT / 'scripts/home_native_prefab.py', data_receipt_path, data_path, catalog_script, window_script,
                     Path(str(catalog_script) + '.meta'), Path(str(window_script) + '.meta'), ROOT / 'docs/common/refresh-time.md',
                     ROOT / 'scripts/fixtures/home_currency_windows_native_validation.cs',
                     ROOT / 'scripts/prepare_home_currency_windows_validation.py',
                     ROOT / 'scripts/fixtures/home_task_rule_native_validation.cs',
                     ROOT / 'scripts/prepare_home_task_rule_validation.py'):
            self.inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        folder = self.work / 'assets'
        outputs = write_staged_assets(self.queue, folder)
        closure = verify_staged_asset_references(folder, outputs, self.script_sources)
        prior = json.loads(RECEIPT.read_text('utf8')) if RECEIPT.exists() else {}
        installed = install_staged_assets(self.work, folder, outputs, DEST, 'home-task-rule-native', previous_outputs=prior.get('outputs'))
        receipt = dict(manifest=apk.version, inputs=self.inputs, root=root, prefabs=self.bound_prefabs,
            native_recovery=self.recovery.proof, objects=self.proof, script_bindings=self.script_sources,
            audio=self.audio_proof, original_empty_value_restorations=self.empty_values,
            configuration=configuration, overwritten_tip_template_keys=sorted(missing),
            time_zone_settings=dict(source=apk.provenance(obj), payload_sha256=sha(payload),
                region='CN', ignored_regions=settings['IgnoreTimeZoneDisplayRegions']),
            reference_closure=closure, outputs=installed,
            scope='Complete original RuleDialog and TipInfo resources for CommissionTaskRule, original ordered language, '
                  'and original named time macros with the shared local 06:00 schedule. Task data/reward transactions are separate.')
        RECEIPT.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
        print('HOME_TASK_RULE_NATIVE_INSTALLED', closure, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    if args.check:
        receipt = json.loads(RECEIPT.read_text('utf8'))
        if receipt['manifest'] != current_version(): raise ValueError('Unexpected original source')
        binary_inputs = {}
        for kind in ('inputs', 'outputs'):
            for relative, expected in receipt[kind].items():
                if isinstance(expected, dict):
                    binary_inputs[relative] = expected
                elif sha((ROOT / relative).read_bytes()) != expected:
                    raise ValueError('Commission-rule binding changed: ' + relative)
        with OfficialBundleReader() as reader:
            for name, expected in binary_inputs.items():
                bundle = reader.read('WwiseBnk', name)
                if dict(bundle.provenance, sha256=sha(bundle.data)) != expected:
                    raise ValueError('Commission-rule language input changed: ' + name)
        for row in receipt['script_bindings'].values():
            if sha((ROOT / row['path']).read_bytes()) != row['sha256'] or sha((ROOT / (row['path'] + '.meta')).read_bytes()) != row['meta_sha256']:
                raise ValueError('Original rule controller binding changed: ' + row['path'])
        print('HOME_TASK_RULE_SOURCE_VERIFIED')
    elif args.work:
        TaskRuleBinding(args.work.resolve()).build()
    else:
        parser.error('--work is required for binding')
