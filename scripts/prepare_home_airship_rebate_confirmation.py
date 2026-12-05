"""Stage the selected native rebate confirmation with its original hierarchy."""
import argparse
import hashlib
import inspect
import json
import subprocess
import shutil
import uuid
from pathlib import Path

from official_apk import Apk, ROOT
from official_source import OfficialSource
from home_native_prefab import register_script
from home_native_assets import install_staged_assets
from npc_travel_language import language
from prepare_current_battle_hud import identity
from prepare_current_partner_native import PartnerNativeRecovery
import prepare_current_dungeon_controls as controls

RECEIPT = ROOT/'assets/reference/home-airship-rebate-confirmation-source-manifest.json'


class RebateConfirmationResources(controls.ControlResources):
    output_folder = 'native-rebate-confirmation'
    extra_text_keys = ()
    def register_scripts(self):
        super().register_scripts()
        for name, path in {
            'PayRebateConfirmTakeDialog': 'PayRebateUI/PayRebateConfirmTakeDialog.cs',
            'UGUIJszx.VerticalLayoutGroupJSZX': 'WorldUI/VerticalLayoutGroupJSZX.cs',
            'ButtonSound': 'WorldUI/WorldButtonSound.cs',
            'PopupWindowSound': 'WorldUI/WorldPopupWindowSound.cs',
        }.items():
            register_script(self, name, ROOT/'unity/Assets/Game/Runtime/Official'/path)

    def new_prefab_metadata(self, name, data):
        token = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:native-rebate-confirmation:'+name).hex
        return ('fileFormatVersion: 2\nguid: '+token+'\nPrefabImporter:\n  externalObjects: {}\n').encode()

    def prepare_documents(self, docs, data):
        # The exported field is still an AK.Wwise.Event structure. The native
        # desktop button component takes the decoded original AudioClip.
        for row in data['scripts']:
            sound_fields = {'ButtonSound': ('ClickEvent',),
                            'PopupWindowSound': ('ShowSound', 'HideSound')}.get(row['type'])
            if sound_fields is None:
                continue
            original = self.original(row['original'])
            for field in sound_fields:
                docs[str(row['nativeFileID'])]['MonoBehaviour'][field] = self.sound(
                    self.recovery.fields(original)[field], original)
        keys = ({docs[str(row['nativeFileID'])]['MonoBehaviour']['myKey']
                 for row in data['scripts'] if row['type'] == 'MultiLanguageText'}
                | set(self.extra_text_keys)) - {'', None, '{0}'}
        texts, inputs = language(keys, self.recovery.apk.source)
        if keys != texts.keys():
            raise ValueError('Recover the original rebate confirmation text: '+str(keys-texts.keys()))
        self.language_texts, self.language_inputs = texts, inputs
        folder = self.work/self.output_folder
        (folder/'language.json').write_text(json.dumps(texts, ensure_ascii=False, indent=2)+'\n', 'utf8', newline='\n')
        (folder/'language-source.json').write_text(json.dumps(inputs, ensure_ascii=False, indent=2)+'\n', 'utf8', newline='\n')


def open_selected_recovery(work, recovered_folder='native-rebate-windows'):
    work = controls.work_directory(work)
    source = OfficialSource()
    cache = source.prepared_path/'native-conversion'
    selected = json.loads((work/recovered_folder/'component-index.json').read_bytes())
    if selected['source'] != identity(cache/'component-fields-all/source-manifest.json'):
        raise ValueError('Use the selected component-field recovery')
    recovery = object.__new__(PartnerNativeRecovery)
    recovery.apk = Apk.current()
    recovery.cache = cache
    recovery.native = cache/'native-export/ExportedProject/Assets'
    recovery.export_name = 'native-export'
    recovery.field_cache = cache/'component-fields-all'
    recovery.schema_managed = cache/'inputs/Managed'
    recovery.cached = {row['cab'].lower()+':'+row['path_id']: row for row in selected['records']}
    recovery.typed, recovery.schemas = {}, None
    recovered = json.loads((work/recovered_folder/'source-manifest.json').read_bytes())
    return recovery, recovered


def stage(work, *, name='PayRebateConfirmTakeDialog', folder_name='native-rebate-confirmation',
          resources=RebateConfirmationResources, text_asset='pay-rebate-confirmation-texts.json',
          native_adaptations=None):
    work = controls.work_directory(work)
    source = OfficialSource()
    recovery, recovered = open_selected_recovery(work)
    controls.open_current_recovery = lambda _: (recovery, recovered)
    font_proof = json.loads((ROOT/'assets/reference/dungeon-ui/current-leave-source-manifest.json').read_bytes())
    row, = [row for row in font_proof['installed_outputs'] if row['path'].endswith('/Confirmation/LanguageFont.asset')]
    font = (ROOT/row['path']).read_bytes()
    args = dict(names=(name,), folder_name=folder_name,
                resources=resources, recovered_folder='native-rebate-windows',
                resource_folder='HomeAirship/Rebate', dependency_root='unity/Assets/Official/Home/Airship/Rebate')
    if hashlib.sha256(font).hexdigest() != row['sha256']:
        if 'font_source_bytes' not in inspect.signature(controls.stage).parameters:
            raise ValueError('Preserve the live font and use a verified staging font')
        git_dir = Path(subprocess.check_output(['git', 'rev-parse', '--absolute-git-dir'], cwd=ROOT, text=True).strip())
        digest = row['sha256']
        args['font_source_bytes'] = (git_dir/'lfs/objects'/digest[:2]/digest[2:4]/digest).read_bytes()
    controls.stage(work, **args)
    folder = work/folder_name
    path = folder/'source-manifest.json'
    proof = json.loads(path.read_bytes())
    proof['confirmation_source'] = source.verify_code_files([
        source.prepared_path/'official-code/client-source'/(name+'.cs')])
    proof['language'] = json.loads((folder/'language-source.json').read_bytes())
    proof['language_texts_sha256'] = hashlib.sha256((folder/'language.json').read_bytes()).hexdigest()
    relative = 'unity/Assets/Game/Resources/HomeAirship/Rebate/'+text_asset
    payloads = {relative: (folder/'language.json').read_bytes(), relative+'.meta': (
        'fileFormatVersion: 2\nguid: '+uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:'+relative).hex+
        '\nTextScriptImporter:\n  externalObjects: {}\n').encode()}
    for asset_path, raw in payloads.items():
        target = folder/'staged'/asset_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        proof['outputs'].append(dict(path=asset_path, previous=None, staged=identity(target)))
    defaults = [dict(
        operation='Bind real local destination and player names and the durable incremental rebate transaction through IPayRebateConfirmServices; cancel the native scaled countdown on close and reject early/reentrant clicks.',
        retained='Original three-second value, compact number arguments, player-loop phase, state-switcher branches and successful close-before-data-refresh order. Local completion is deferred past button event dispatch, matching the original asynchronous RPC boundary so native click feedback runs before destruction.'), dict(
        operation='The confirmation host replaces the account-once warning with the user-confirmed cumulative difference rule and labels the actual local save destination. Original source strings remain preserved.',
        retained='Original native text nodes, styles, layouts and all other original strings.')]
    proof['native_adaptations'].extend(defaults if native_adaptations is None else native_adaptations)
    proof['scope'] = 'Original '+name+' subtree staged only; installation and complete building interaction require separate native runtime verification.'
    path.write_text(json.dumps(proof, ensure_ascii=False, indent=2)+'\n', 'utf8', newline='\n')


def record(work):
    proof = json.loads((work/'native-rebate-confirmation/source-manifest.json').read_bytes())
    outputs = {}
    for row in proof['outputs']:
        staged = ROOT/row['staged']['path']
        if identity(staged) != row['staged']:
            raise ValueError('The staged native confirmation changed: '+row['path'])
        outputs[row['path']] = row['staged']['sha256']
    runtime = ROOT/'unity/Assets/Game/Runtime/Official/PayRebateUI'
    sources = [Path(__file__), ROOT/'scripts/test_rebate_confirmation.ps1',
               ROOT/'scripts/fixtures/rebate_confirmation_validation.cs',
               ROOT/'scripts/test_rebate_confirmation_native.ps1',
               ROOT/'scripts/prepare_rebate_confirmation_native_validation.py',
               ROOT/'scripts/fixtures/rebate_confirmation_native_validation.cs',
               *[ROOT/'unity/Assets/Game/Runtime/Presentation/Commerce'/name for name in
                 ('CommercePayRebateConfirmationServices.cs', 'CommercePayRebateConfirmationServices.cs.meta',
                  'Zjcs.Presentation.Commerce.asmdef')],
               Path(str(runtime)+'.meta'), *sorted(runtime.iterdir())]
    selection = dict(proof['prefabs'][0]['selection'])
    for field in ('output', 'subtree'): selection.pop(field, None)
    result = dict(manifest=proof['manifest'], apk_sha256=proof['apk_sha256'],
                  original_hierarchy=identity(ROOT/'assets/reference/home-airship-rebate-native-source-manifest.json'),
                  original_prefab=selection, original_code=proof['confirmation_source'],
                  module_sources={row['path']: row['sha256'] for row in map(identity, sources)},
                  staged_native_outputs=outputs, shared_images=proof['images'],
                  language_font=proof['language_font'], language=proof['language'],
                  language_texts_sha256=proof['language_texts_sha256'],
                  original_audio=proof['audio'],
                  adaptations=proof['native_adaptations'],
                  scope='Native confirmation controller port and complete staged original subtree. Resources are not installed; native UI, saved transaction host and building flow require separate runtime acceptance.')
    installed = work/'native-rebate-confirmation/installed-outputs.json'
    if installed.is_file():
        result['installed_outputs'] = json.loads(installed.read_bytes())
        for path, digest in result['installed_outputs'].items():
            if identity(ROOT/path)['sha256'] != digest:
                raise ValueError('An installed native confirmation resource changed: '+path)
        result['scope'] = 'Original confirmation subtree and local save transaction adapter installed. Independent complete Unity source project verifies native rendering, pointer input, countdown, real cash/difference claims, profile ownership, disk failure retry and cold restoration. Parent rebate pages, airship entry and Player remain pending.'
    RECEIPT.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', 'utf8', newline='\n')


def verify():
    proof = json.loads(RECEIPT.read_bytes())
    source = OfficialSource()
    if proof['manifest'] != source.version or proof['apk_sha256'] != source.apk_sha256:
        raise ValueError('The native confirmation uses another official source')
    for path, digest in proof['module_sources'].items():
        if identity(ROOT/path)['sha256'] != digest:
            raise ValueError('The native confirmation module changed: '+path)
    for path, digest in proof.get('installed_outputs', {}).items():
        if identity(ROOT/path)['sha256'] != digest:
            raise ValueError('The installed native confirmation changed: '+path)
    row = proof['original_hierarchy']
    if identity(ROOT/row['path']) != row:
        raise ValueError('Recheck the selected native rebate hierarchy')
    print('NATIVE_REBATE_CONFIRMATION_SOURCE_VERIFIED', flush=True)


def transfer(work, project, *, folder_name='native-rebate-confirmation'):
    work = controls.work_directory(work)
    project = project.resolve()
    if project != work/'source/unity' or not (work/'committed-source-snapshot.json').is_file():
        raise ValueError('Use this workspace\'s complete independent source project')
    if not (project/'ProjectSettings/ProjectVersion.txt').is_file():
        raise ValueError('The independent Unity source project is incomplete')
    folder = work/folder_name
    proof = json.loads((folder/'source-manifest.json').read_bytes())
    source = OfficialSource()
    if proof['manifest'] != source.version or proof['apk_sha256'] != source.apk_sha256:
        raise ValueError('Use the selected original rebate confirmation')
    # Shared images/font retain their original identities. Restore only verified
    # inputs inside the owned test project; keep the working game's assets intact.
    for row in [*proof['images'], proof['language_font']]:
        original = ROOT/row['path']
        raw = original.read_bytes()
        if hashlib.sha256(raw).hexdigest() != row['sha256']:
            git_dir = Path(subprocess.check_output(['git', 'rev-parse', '--absolute-git-dir'], cwd=ROOT, text=True).strip())
            digest = row['sha256']
            raw = (git_dir/'lfs/objects'/digest[:2]/digest[2:4]/digest).read_bytes()
        if hashlib.sha256(raw).hexdigest() != row['sha256']:
            raise ValueError('The selected shared rebate input changed: '+row['path'])
        target = project/Path(row['path']).relative_to('unity')
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        metadata = Path(str(original)+'.meta')
        shutil.copyfile(metadata, Path(str(target)+'.meta'))
    transferred, reused = {}, {}
    previous_path = folder/'validation-transfer.json'
    previous = json.loads(previous_path.read_bytes())['transferred'] if previous_path.is_file() else {}
    previous_outputs = {(project/path).relative_to(ROOT).as_posix(): digest for path, digest in previous.items()}
    for relative in ('unity/Assets/Official/Home/Airship/Rebate',
                     'unity/Assets/Game/Resources/HomeAirship/Rebate'):
        selected = {}
        for row in proof['outputs']:
            if not Path(row['path']).is_relative_to(relative): continue
            staged = ROOT/row['staged']['path']
            if not staged.resolve().is_relative_to(folder.resolve()) or identity(staged) != row['staged']:
                raise ValueError('The staged native confirmation changed: '+row['path'])
            selected[Path(row['path']).relative_to(relative).as_posix()] = row['staged']['sha256']
        installed = install_staged_assets(work, folder/'staged'/relative, selected,
            project/Path(relative).relative_to('unity'), 'home-airship-'+folder_name.removeprefix('native-'),
            previous_outputs=previous_outputs)
        for path, digest in installed.items():
            actual = ROOT/path
            if actual.is_relative_to(project):
                transferred[actual.relative_to(project).as_posix()] = digest
            elif actual.is_relative_to(ROOT/'unity'):
                counterpart = project/actual.relative_to(ROOT/'unity')
                if hashlib.sha256(counterpart.read_bytes()).hexdigest() != digest:
                    raise ValueError('The complete project differs from a reused native resource: '+path)
                reused[counterpart.relative_to(project).as_posix()] = digest
            else:
                raise ValueError('Unexpected native resource destination: '+path)
    result = dict(manifest=proof['manifest'], transferred=transferred, reused=reused,
                  scope='Original confirmation transferred to the complete independent source project; runtime acceptance remains required.')
    (folder/'validation-transfer.json').write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', 'utf8', newline='\n')
    print('NATIVE_REBATE_CONFIRMATION_TRANSFERRED:', len(transferred), 'new files;', len(reused), 'reused files', flush=True)


def install(work, *, folder_name='native-rebate-confirmation', result_name='rebate-native-result.json'):
    work = controls.work_directory(work)
    folder = work/folder_name
    proof = json.loads((folder/'source-manifest.json').read_bytes())
    source = OfficialSource()
    if proof['manifest'] != source.version or proof['apk_sha256'] != source.apk_sha256:
        raise ValueError('Install the selected original confirmation')
    runtime = json.loads((work/result_name).read_bytes())
    if not runtime['passed']:
        raise ValueError('Complete original native runtime verification before installation')
    outputs = {}
    for relative in ('unity/Assets/Official/Home/Airship/Rebate',
                     'unity/Assets/Game/Resources/HomeAirship/Rebate'):
        selected = {}
        for row in proof['outputs']:
            if not Path(row['path']).is_relative_to(relative): continue
            if identity(ROOT/row['staged']['path']) != row['staged']:
                raise ValueError('Staged confirmation changed: '+row['path'])
            selected[Path(row['path']).relative_to(relative).as_posix()] = row['staged']['sha256']
        outputs.update(install_staged_assets(work, folder/'staged'/relative, selected,
            ROOT/relative, 'home-airship-'+folder_name.removeprefix('native-')))
    (folder/'installed-outputs.json').write_text(json.dumps(outputs, indent=2)+'\n', 'utf8', newline='\n')
    print('NATIVE_REBATE_CONFIRMATION_INSTALLED:', len(outputs), 'installed/reused payloads', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path)
    parser.add_argument('--project', type=Path)
    parser.add_argument('--record', action='store_true')
    parser.add_argument('--install', action='store_true')
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    if args.verify:
        verify()
    elif args.work is None:
        parser.error('--work is required to stage or record')
    elif args.record:
        record(args.work.resolve())
    elif args.install:
        install(args.work.resolve())
    elif args.project is not None:
        transfer(args.work.resolve(), args.project)
    else:
        stage(args.work.resolve())
