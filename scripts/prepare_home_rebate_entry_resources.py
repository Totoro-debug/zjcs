"""Recover and stage the original activity list and the two rebate entry widgets."""
import argparse
import copy
import hashlib
import json
import re
import subprocess
import uuid
from pathlib import Path

from official_apk import ROOT, Apk
from official_tables import Constructors
from official_source import OfficialSource
from official_manifest import read_asset_manifest
from current_native_ui_recovery import recover_roots
from home_native_prefab import register_script
from home_native_assets import install_staged_assets
from prepare_current_partner_native import identity as object_identity
from prepare_current_battle_hud import identity
from prepare_home_airship_rebate_confirmation import RebateConfirmationResources, open_selected_recovery
import prepare_current_dungeon_controls as controls

FOLDER = 'native-rebate-entries'
RECOVERED = 'native-rebate-entry-roots'
NAMES = ('ActivityEntryPanel', 'ActivityEntryItemWrapper', 'ActivityEntryTopUpRebateItem', 'ActivityEntryPayRebateItem')
RECEIPT = ROOT / 'assets/reference/home-rebate-entries-native-source-manifest.json'


class RebateEntryResources(RebateConfirmationResources):
    output_folder = FOLDER
    extra_text_keys = ('activity_entry_TopUpRebate_0_mainTitle', 'activity_entry_TopUpRebate_0_subTitle',
        'activity_entry_PayRebate_0_mainTitle', 'activity_entry_PayRebate_0_subTitle', 'pay_top_up_rebate_statistic_end')

    def __init__(self, work, **kwargs):
        super().__init__(work, **kwargs)
        proof = json.loads((work / RECOVERED / 'source-manifest.json').read_bytes())
        for row in proof['prefabs']:
            data = json.loads((work / RECOVERED / row['output']).read_bytes())
            original_meta = Path(str(ROOT / row['nativeSource']) + '.meta')
            original_guid, = re.findall(r'^guid: ([0-9a-f]{32})$', original_meta.read_text('utf8'), re.M)
            token = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:home-rebate-entries:' + row['name']).hex
            self.redirects[original_guid] = dict(fileID=int(data['root']), guid=token, type=3)
            self.script_guids.add(token)

    def load(self, source_guid):
        try:
            return super().load(source_guid)
        except Exception as error:
            obj = self.objects.get(source_guid)
            detail = object_identity(obj) + ' ' + obj.type.name if obj is not None else source_guid
            raise ValueError('Resolve activity entry dependency: ' + detail) from error

    def register_scripts(self):
        super().register_scripts()
        runtime = ROOT / 'unity/Assets/Game/Runtime'
        for name in ('ActivityEntryPanel', 'ActivityEntryOverview', 'ActivityEntryWrapper',
            'ActivityEntryTopUpRebateItem', 'ActivityEntryTopUpRebateClicker', 'ActivityEntryPayRebateClicker',
            'ActivitySingerEntryRedDot', 'RedDotMutexItem', 'TipDotActivityEntryBinderSO'):
            register_script(self, name, runtime / 'Official/HomeActivityEntryUI' / (name + '.cs'))
        for name, path in {
            'ShowRemainTimeInfo': 'Official/WorldUI/WorldShowRemainTimeInfo.cs',
            'PanelTitle': 'Official/ProfessionUI/PanelTitle.cs',
            'RuleBtn': 'Official/ActivityRankUI/RuleBtn.cs',
            'MaintainGlobalScaleUI': 'Official/WorldUI/WorldMaintainGlobalScaleUI.cs',
            'TMPEffect': 'Official/World/NativeText/TMPEffect.cs',
            'MultiLanguageTMPControler': 'Official/World/MainlineMiniMapHud/MultiLanguageTMPControler.cs',
        }.items():
            register_script(self, name, runtime / path)

    def prepare_documents(self, docs, data):
        previous_texts = getattr(self, 'language_texts', {})
        previous_inputs = getattr(self, 'language_inputs', {})
        super().prepare_documents(docs, data)
        self.language_texts = {**previous_texts, **self.language_texts}
        self.language_inputs = {**previous_inputs, **self.language_inputs}
        folder = self.work / self.output_folder
        (folder / 'language.json').write_text(json.dumps(self.language_texts, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
        (folder / 'language-source.json').write_text(json.dumps(self.language_inputs, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')

    def new_prefab_metadata(self, name, data):
        token = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:home-rebate-entries:' + name).hex
        return ('fileFormatVersion: 2\nguid: ' + token + '\nPrefabImporter:\n  externalObjects: {}\n').encode()

    def original_asset(self, obj):
        if obj.type.name != 'MonoBehaviour' or self.recovery.fields(obj).get('m_Name') != 'TipDotActivityEntryBinder':
            return super().original_asset(obj)
        key = object_identity(obj)
        existing = self.proof.get(key)
        if existing:
            return dict(fileID=11400000, guid=existing['guid'], type=2)
        source = copy.deepcopy(self.recovery.fields(obj))
        selected = [row for row in source['BinderDict']['mSerializeBuffer'] if row['Key'] in (7, 17)]
        if selected:
            raise ValueError('Recover newly configured rebate graph nodes before staging these entries')
        raw = json.dumps(source, ensure_ascii=False, indent=2).encode()
        # The selected entry types have no nodes in this shared binder. Project
        # that exact empty lookup, preserving the complete original source below.
        source['BinderDict']['mSerializeBuffer'] = selected
        source['m_GameObject'] = dict(fileID=0)
        source['m_Script'] = self.scripts['TipDotActivityEntryBinderSO']
        token = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:rebate-entry-binder:' + key).hex
        relative = Path('Data/RebateEntryTipBinder.asset')
        self.queue.append((relative, token, {11400000: dict(MonoBehaviour=source)}))
        self.proof[key] = dict(source=self.recovery.apk.provenance(obj), type='MonoBehaviour',
            original_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest(), guid=token,
            output=relative.as_posix(), selection=[7, 17], selected_nodes=0,
            original_fields_sha256=hashlib.sha256(raw).hexdigest())
        folder = self.work / self.output_folder
        (folder / 'entry-tip-binder-original.json').write_bytes(raw)
        return dict(fileID=11400000, guid=token, type=2)


def recover(work):
    source = OfficialSource(); rows = read_asset_manifest(source.manifest_bytes('DefaultPackage'))
    roots = []
    for name in NAMES:
        row, = [row for row in rows if row['path'].endswith('/' + name + '.prefab')]
        roots.append((name, row['bundle'], row['path'].removeprefix('Assets/')))
    return recover_roots(work, roots, folder_name=RECOVERED,
        code_paths=[source.prepared_path / 'official-code/client-source' / (name + '.cs')
            for name in ('ActivityEntryPanel', 'ActivityEntryWrapper', 'ActivityEntryCommonItem', 'ActivityEntryOverview',
                'ActivityEntryTopUpRebateItem', 'ActivityEntryTopUpRebateClicker', 'ActivityEntryPayRebateClicker',
                'ActivitySingerEntryRedDot', 'TipDotActivityEntryBinderSO', 'RedDotMutexItem')], generator=Path(__file__))


def stage(work):
    recovery, proof = open_selected_recovery(work, RECOVERED)
    controls.open_current_recovery = lambda _: (recovery, proof)
    font_receipt = json.loads((ROOT / 'assets/reference/dungeon-ui/current-leave-source-manifest.json').read_bytes())
    font, = [row for row in font_receipt['installed_outputs'] if row['path'].endswith('/Confirmation/LanguageFont.asset')]
    raw = (ROOT / font['path']).read_bytes()
    kwargs = {}
    if hashlib.sha256(raw).hexdigest() != font['sha256']:
        git_dir = Path(subprocess.check_output(['git', 'rev-parse', '--absolute-git-dir'], cwd=ROOT, text=True).strip())
        digest = font['sha256']; kwargs['font_source_bytes'] = (git_dir / 'lfs/objects' / digest[:2] / digest[2:4] / digest).read_bytes()
    controls.stage(work, names=NAMES, folder_name=FOLDER, resources=RebateEntryResources,
        recovered_folder=RECOVERED, resource_folder='HomeActivities/Rebate',
        dependency_root='unity/Assets/Official/Home/Activities/Rebate', **kwargs)
    folder = work / FOLDER
    record_path = folder / 'source-manifest.json'
    record = json.loads(record_path.read_bytes())
    source = OfficialSource(); constructors = Constructors(source.prepared_path / 'official-code')
    with Apk.current() as apk:
        table = apk.asset('config_luban', '/game_settings.g.bytes')
        raw_settings = table.read().m_Script.encode('utf8', 'surrogateescape')
        settings = constructors.table(raw_settings, 'TbGameSettings')
        value = settings['TopUpRebateShowTimeBeforeEndDays']
        record['entry_settings_source'] = dict(source=apk.provenance(table), constructor='TbGameSettings',
            sha256=hashlib.sha256(raw_settings).hexdigest())
    payloads = {
        'entry-texts.json': (folder / 'language.json').read_bytes(),
        'entry-settings.json': (json.dumps(dict(manifest=source.version, TopUpRebateShowTimeBeforeEndDays=value), indent=2) + '\n').encode(),
    }
    for name, raw in payloads.items():
        relative = 'unity/Assets/Game/Resources/HomeActivities/Rebate/' + name
        metadata = ('fileFormatVersion: 2\nguid: ' + uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:' + relative).hex + '\nTextScriptImporter:\n  externalObjects: {}\n').encode()
        for path, data in ((relative, raw), (relative + '.meta', metadata)):
            target = folder / 'staged' / path; target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(data)
            record['outputs'].append(dict(path=path, previous=identity(ROOT / path) if (ROOT / path).is_file() else None, staged=identity(target)))
    record['native_adaptations'].append(dict(
        operation='Bind only the original rebate entry types 7 and 17. Their shared original graph binder has no matching keys; retain an exact empty selected lookup and preserve the original complete binder identity. Pending claims use the original always-on red-dot agent and native mutex order.',
        retained='Original full panel, wrapper, both entry hierarchies, title/subtitle keys, prefab addresses, native loop and per-entry pools, clickers, red-dot objects, permanent-entry time visibility and original hide/show configuration.'))
    record_path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')


def transfer(work, project):
    if project != work / 'source/unity' or not (work / 'committed-source-snapshot.json').is_file():
        raise ValueError('Use this owned complete independent Unity source project')
    folder = work / FOLDER; proof = json.loads((folder / 'source-manifest.json').read_bytes())
    source = OfficialSource()
    if (proof['manifest'], proof['apk_sha256']) != (source.version, source.apk_sha256):
        raise ValueError('Use the fixed original entry source')
    for row in [*proof['images'], proof['language_font']]:
        original = ROOT / row['path']; raw = original.read_bytes()
        if hashlib.sha256(raw).hexdigest() != row['sha256']:
            git_dir = Path(subprocess.check_output(['git', 'rev-parse', '--absolute-git-dir'], cwd=ROOT, text=True).strip())
            digest = row['sha256']; raw = (git_dir / 'lfs/objects' / digest[:2] / digest[2:4] / digest).read_bytes()
        if hashlib.sha256(raw).hexdigest() != row['sha256']:
            raise ValueError('The selected shared entry input changed: ' + row['path'])
        target = project / Path(row['path']).relative_to('unity'); target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(raw)
        Path(str(target) + '.meta').write_bytes(Path(str(original) + '.meta').read_bytes())
    previous_path = folder / 'validation-transfer.json'
    previous = json.loads(previous_path.read_bytes()).get('transferred', {}) if previous_path.is_file() else {}
    previous_outputs = {(project / path).relative_to(ROOT).as_posix(): digest for path, digest in previous.items()}
    transferred, reused = {}, {}
    for prefix in ('unity/Assets/Official/Home/Activities/Rebate', 'unity/Assets/Game/Resources/HomeActivities/Rebate'):
        selected = {}
        for row in proof['outputs']:
            if not Path(row['path']).is_relative_to(prefix):
                continue
            staged = ROOT / row['staged']['path']
            if identity(staged) != row['staged']:
                raise ValueError('The staged original entry resource changed')
            selected[Path(row['path']).relative_to(prefix).as_posix()] = row['staged']['sha256']
        result = install_staged_assets(work, folder / 'staged' / prefix, selected,
            project / Path(prefix).relative_to('unity'), 'home-rebate-entries', previous_outputs=previous_outputs)
        for path, digest in result.items():
            actual = ROOT / path
            if actual.is_relative_to(project):
                transferred[actual.relative_to(project).as_posix()] = digest
            elif actual.is_relative_to(ROOT / 'unity'):
                counterpart = project / actual.relative_to(ROOT / 'unity')
                if hashlib.sha256(counterpart.read_bytes()).hexdigest() != digest:
                    raise ValueError('The reused native entry resource differs in the full snapshot: ' + path)
                reused[counterpart.relative_to(project).as_posix()] = digest
            else:
                raise ValueError('Unexpected entry resource destination')
    previous_path.write_text(json.dumps(dict(transferred=transferred, reused=reused), indent=2) + '\n', 'utf8', newline='\n')
    print('ORIGINAL_REBATE_ENTRIES_TRANSFERRED:', len(transferred), 'new,', len(reused), 'reused', flush=True)


def check_tested(work):
    result = json.loads((work / 'rebate-entries-result.json').read_bytes())
    if not result.get('passed'):
        raise ValueError('Complete the actual native entry/list/page interaction first')
    tested = json.loads((work / 'rebate-entries-fixture-inputs.json').read_bytes())['inputs']
    for path, digest in tested.items():
        if identity(ROOT / path)['sha256'] != digest:
            raise ValueError('The tested native entry input changed: ' + path)
    return tested


def include_parent_metadata(outputs):
    # The shared installer also creates the two missing parent directories.
    # Their metadata belongs to this installed closure, outside its leaf roots.
    for path in ('unity/Assets/Official/Home/Activities.meta',
                 'unity/Assets/Game/Resources/HomeActivities.meta'):
        outputs[path] = identity(ROOT / path)['sha256']


def install(work):
    check_tested(work)
    folder = work / FOLDER; proof = json.loads((folder / 'source-manifest.json').read_bytes())
    installed = {}
    for prefix in ('unity/Assets/Official/Home/Activities/Rebate', 'unity/Assets/Game/Resources/HomeActivities/Rebate'):
        selected = {}
        for row in proof['outputs']:
            if not Path(row['path']).is_relative_to(prefix):
                continue
            if identity(ROOT / row['staged']['path']) != row['staged']:
                raise ValueError('The staged native entry resource changed')
            selected[Path(row['path']).relative_to(prefix).as_posix()] = row['staged']['sha256']
        installed.update(install_staged_assets(work, folder / 'staged' / prefix, selected, ROOT / prefix, 'home-rebate-entries'))
    include_parent_metadata(installed)
    (folder / 'installed-outputs.json').write_text(json.dumps(installed, indent=2) + '\n', 'utf8', newline='\n')
    print('ORIGINAL_REBATE_ENTRIES_INSTALLED:', len(installed), 'outputs', flush=True)


def record(work):
    tested = check_tested(work)
    folder = work / FOLDER; proof = json.loads((folder / 'source-manifest.json').read_bytes())
    outputs = json.loads((folder / 'installed-outputs.json').read_bytes())
    include_parent_metadata(outputs)
    for path, digest in outputs.items():
        if identity(ROOT / path)['sha256'] != digest:
            raise ValueError('The installed original entry resource changed: ' + path)
    source = OfficialSource(); code = source.prepared_path / 'official-code'
    originals = source.verify_code_files([code / 'client-source' / (name + '.cs') for name in (
        'ActivityEntryBaseClicker', 'ActivityEntryBaseHandler', 'ActivityEntryCommonItem', 'ActivityEntryTopUpRebateItem',
        'ActivityEntryTopUpRebateClicker', 'ActivityEntryPayRebateClicker', 'ActivitySingerEntryRedDot',
        'ActivityEntryPayRebateRedDotAgent', 'IActivityEntryRedDotBaseAgent', 'RedDotMutexItem',
        'TipDotActivityEntryBinderSO', 'ActivityEntryOverview', 'ActivityEntryWrapper', 'IActivityEntryItemPool', 'ActivityEntryPanel', 'ActivityEntryBtn')]
        + [code / 'common-source/Common/LanguageUtils.cs'])
    tools = [identity(ROOT / path) for path in ('scripts/prepare_home_activity_entry_controllers.py',
        'scripts/prepare_home_rebate_entry_resources.py', 'scripts/prepare_rebate_entries_native_validation.py',
        'scripts/fixtures/rebate_entries_native_validation.cs', 'scripts/test_rebate_confirmation_native.ps1')]
    selection = []
    for row in proof['prefabs']:
        item = dict(row['selection'])
        for field in ('output', 'subtree'): item.pop(field, None)
        selection.append(item)
    data = dict(manifest=source.version, apk_sha256=source.apk_sha256, original_code=originals,
        original_prefabs=selection, original_entry_settings=proof['entry_settings_source'],
        module_sources={**tested, **{row['path']: row['sha256'] for row in tools}}, installed_outputs=outputs,
        runtime_scripts=proof['runtime_scripts'], native_dependencies=proof['dependencies'],
        native_adaptations=proof['native_adaptations'], audio=proof['audio'], language_font=proof['language_font'],
        shared_sources=[identity(ROOT / ('assets/reference/' + name + '-source-manifest.json')) for name in (
            'home-rebate-entry-state', 'home-airship-rebate-introduction', 'home-airship-rebate-takeflow',
            'home-activity-entry-native', 'current-home-activity-entry-images')],
        scope='Original activity list, wrapper and rebate entry widgets installed and verified in the full independent Unity source project. Real personal unlock records, cash/pending state, native title/countdown visibility, red-dot priority/global visibility, original two-tier pools, actual intro/take/confirmation/award opening and return, and subscription disposal. The original HUD activity button shares these records and runs the complete original Activity graph, including its exact type-2 priority, clear/rebuild and delegate lifetime. Formal home host/menu/billboard wiring and Windows Player remain pending.')
    RECEIPT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    (folder / 'installed-outputs.json').write_text(json.dumps(outputs, indent=2) + '\n', 'utf8', newline='\n')
    print('ORIGINAL_REBATE_ENTRIES_RECORDED', flush=True)


def verify():
    proof = json.loads(RECEIPT.read_bytes()); source = OfficialSource()
    if (proof['manifest'], proof['apk_sha256']) != (source.version, source.apk_sha256):
        raise ValueError('Use the fixed native rebate entry source')
    for field in ('module_sources', 'original_code', 'installed_outputs'):
        for path, digest in proof[field].items():
            if identity(ROOT / path)['sha256'] != digest:
                raise ValueError('The native rebate entry source changed: ' + path)
    for row in proof['shared_sources']:
        if identity(ROOT / row['path']) != row:
            raise ValueError('A shared rebate entry source changed: ' + row['path'])
    print('ORIGINAL_REBATE_ENTRIES_VERIFIED', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path)
    parser.add_argument('--recover', action='store_true')
    parser.add_argument('--project', type=Path)
    parser.add_argument('--install', action='store_true')
    parser.add_argument('--record', action='store_true')
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    if args.verify:
        verify(); raise SystemExit(0)
    if args.work is None:
        parser.error('--work is required')
    work = args.work.resolve()
    if args.install:
        install(work)
    elif args.record:
        record(work)
    elif args.recover:
        recover(work)
    elif args.project:
        transfer(work, args.project.resolve())
    else:
        stage(work)
