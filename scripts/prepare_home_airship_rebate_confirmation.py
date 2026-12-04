"""Stage the selected native rebate confirmation with its original hierarchy."""
import argparse
import hashlib
import inspect
import json
import subprocess
import uuid
from pathlib import Path

from official_apk import Apk, ROOT
from official_source import OfficialSource
from home_native_prefab import register_script
from npc_travel_language import language
from prepare_current_battle_hud import identity
from prepare_current_partner_native import PartnerNativeRecovery
import prepare_current_dungeon_controls as controls

RECEIPT = ROOT/'assets/reference/home-airship-rebate-confirmation-source-manifest.json'


class RebateConfirmationResources(controls.ControlResources):
    def register_scripts(self):
        super().register_scripts()
        for name, path in {
            'PayRebateConfirmTakeDialog': 'PayRebateUI/PayRebateConfirmTakeDialog.cs',
            'UGUIJszx.VerticalLayoutGroupJSZX': 'WorldUI/VerticalLayoutGroupJSZX.cs',
        }.items():
            register_script(self, name, ROOT/'unity/Assets/Game/Runtime/Official'/path)

    def new_prefab_metadata(self, name, data):
        token = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:native-rebate-confirmation:'+name).hex
        return ('fileFormatVersion: 2\nguid: '+token+'\nPrefabImporter:\n  externalObjects: {}\n').encode()

    def prepare_documents(self, docs, data):
        keys = {docs[str(row['nativeFileID'])]['MonoBehaviour']['myKey']
                for row in data['scripts'] if row['type'] == 'MultiLanguageText'} - {'', None, '{0}'}
        texts, inputs = language(keys, self.recovery.apk.source)
        if keys != texts.keys():
            raise ValueError('Recover the original rebate confirmation text: '+str(keys-texts.keys()))
        self.language_texts, self.language_inputs = texts, inputs
        folder = self.work/'native-rebate-confirmation'
        (folder/'language.json').write_text(json.dumps(texts, ensure_ascii=False, indent=2)+'\n', 'utf8', newline='\n')
        (folder/'language-source.json').write_text(json.dumps(inputs, ensure_ascii=False, indent=2)+'\n', 'utf8', newline='\n')


def stage(work):
    work = controls.work_directory(work)
    source = OfficialSource()
    cache = source.prepared_path/'native-conversion'
    selected = json.loads((work/'native-rebate-windows/component-index.json').read_bytes())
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
    recovered = json.loads((work/'native-rebate-windows/source-manifest.json').read_bytes())
    controls.open_current_recovery = lambda _: (recovery, recovered)
    font_proof = json.loads((ROOT/'assets/reference/dungeon-ui/current-leave-source-manifest.json').read_bytes())
    row, = [row for row in font_proof['installed_outputs'] if row['path'].endswith('/Confirmation/LanguageFont.asset')]
    font = (ROOT/row['path']).read_bytes()
    args = dict(names=('PayRebateConfirmTakeDialog',), folder_name='native-rebate-confirmation',
                resources=RebateConfirmationResources, recovered_folder='native-rebate-windows',
                resource_folder='HomeAirship/Rebate', dependency_root='unity/Assets/Official/Home/Airship/Rebate')
    if hashlib.sha256(font).hexdigest() != row['sha256']:
        if 'font_source_bytes' not in inspect.signature(controls.stage).parameters:
            raise ValueError('Preserve the live font and use a verified staging font')
        git_dir = Path(subprocess.check_output(['git', 'rev-parse', '--absolute-git-dir'], cwd=ROOT, text=True).strip())
        digest = row['sha256']
        args['font_source_bytes'] = (git_dir/'lfs/objects'/digest[:2]/digest[2:4]/digest).read_bytes()
    controls.stage(work, **args)
    folder = work/'native-rebate-confirmation'
    path = folder/'source-manifest.json'
    proof = json.loads(path.read_bytes())
    proof['confirmation_source'] = source.verify_code_files([
        source.prepared_path/'official-code/client-source/PayRebateConfirmTakeDialog.cs'])
    proof['language'] = json.loads((folder/'language-source.json').read_bytes())
    proof['language_texts_sha256'] = hashlib.sha256((folder/'language.json').read_bytes()).hexdigest()
    proof['native_adaptations'].append(dict(
        operation='Bind real local destination and player names and the durable incremental rebate transaction through IPayRebateConfirmServices; cancel the native scaled countdown on close and reject early/reentrant clicks.',
        retained='Original three-second value, compact number arguments, player-loop phase, state-switcher branches and successful close-before-data-refresh order.'))
    proof['scope'] = 'Original confirmation subtree staged only; installation and complete building interaction require separate native runtime verification.'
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
                  adaptations=proof['native_adaptations'],
                  scope='Native confirmation controller port and complete staged original subtree. Resources are not installed; native UI, saved transaction host and building flow require separate runtime acceptance.')
    RECEIPT.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', 'utf8', newline='\n')


def verify():
    proof = json.loads(RECEIPT.read_bytes())
    source = OfficialSource()
    if proof['manifest'] != source.version or proof['apk_sha256'] != source.apk_sha256:
        raise ValueError('The native confirmation uses another official source')
    for path, digest in proof['module_sources'].items():
        if identity(ROOT/path)['sha256'] != digest:
            raise ValueError('The native confirmation module changed: '+path)
    row = proof['original_hierarchy']
    if identity(ROOT/row['path']) != row:
        raise ValueError('Recheck the selected native rebate hierarchy')
    print('NATIVE_REBATE_CONFIRMATION_SOURCE_VERIFIED', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path)
    parser.add_argument('--record', action='store_true')
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    if args.verify:
        verify()
    elif args.work is None:
        parser.error('--work is required to stage or record')
    elif args.record:
        record(args.work.resolve())
    else:
        stage(args.work.resolve())
