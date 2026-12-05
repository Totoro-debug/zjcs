"""Stage the complete fixed-source appearance detail and try-on hierarchies."""
import argparse
import json
import hashlib
import re
import uuid
from pathlib import Path
from UnityPy.classes import PPtr

from official_apk import ROOT, Apk
from official_source import OfficialSource
from official_tables import Constructors
from prepare_current_battle_hud import identity
from prepare_partner_card_native import guid
from home_native_assets import write_staged_assets
from home_native_prefab import register_script
from prepare_current_partner_native import identity as original_identity
from prepare_home_appearance_item_native import FOLDER
from prepare_pet_item_detail_native import PetItemDetailBinding
import prepare_home_airship_rebate_confirmation as shared

STAGED = 'native-appearance-detail'
RESOURCE = 'unity/Assets/Game/Resources/HomeAirship/Rebate'
RECEIPT = ROOT / 'assets/reference/home-appearance-detail-native-source-manifest.json'


class AppearanceDetailResources(shared.RebateConfirmationResources):
    output_folder = STAGED
    extra_text_keys = ('ui_appearance_gift_not_try',)

    def register_scripts(self):
        super().register_scripts()
        self.builtin_sprites = {}
        self.borrowed_prefabs = {}
        for name, path in PetItemDetailBinding.supplementary_scripts.items():
            register_script(self, name, ROOT / 'unity/Assets/Game/Runtime/Official' / path)
        for name, path in {
            'AppearanceItemDetailDialog': 'AppearanceDetailUI/AppearanceItemDetailDialog.cs',
            'ItemDetailDialogSexGo': 'AppearanceDetailUI/ItemDetailDialogSexGo.cs',
            'TMPColorGradient': 'World/NativeLabelUI/TMPColorGradient.cs',
        }.items():
            register_script(self, name, ROOT / 'unity/Assets/Game/Runtime/Official' / path)

    def learn(self, source, native, owner):
        # The Unity built-in file contains distinct sprites under one GUID.
        # Verify its original render-data fileID rather than conflating them.
        if (isinstance(source, dict) and source.get('m_PathID') and isinstance(native, dict)
                and native.get('guid') == '0000000000000000f000000000000000'):
            obj = PPtr(**source, assetsfile=owner.assets_file).deref()
            if obj.type.name != 'Sprite':
                raise ValueError('Review original appearance built-in dependency')
            fields = self.recovery.fields(obj)
            key, file_id = fields['m_RenderDataKey']
            if file_id != native['fileID'] or key != {'data[0]': 0, 'data[1]': 0, 'data[2]': 15, 'data[3]': 0}:
                raise ValueError('Original appearance built-in sprite identity differs')
            self.builtin_sprites[obj.assets_file.name + ':' + str(obj.path_id)] = dict(
                source=self.recovery.apk.provenance(obj), name=fields['m_Name'],
                original_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest(), pointer=dict(native))
            return
        return super().learn(source, native, owner)

    def replace(self, value):
        if value == {'class': 'StateUIColorConfig', 'ns': '', 'asm': 'Framework'}:
            return {'class': 'WorldStateUIColorConfig', 'ns': 'Zjcs.Official.WorldUI', 'asm': 'Zjcs.Official.WorldUI'}
        if value == {'class': 'WorldStateUIColorConfig', 'ns': 'Zjcs.Official.WorldUI', 'asm': 'Zjcs.Official.WorldUI'}:
            return value
        return super().replace(value)

    def load(self, source_guid):
        if source_guid in self.redirects:
            return self.redirects[source_guid]
        obj = self.objects.get(source_guid)
        if obj is not None and obj.type.name == 'GameObject':
            receipt_path = ROOT / 'assets/reference/pet-item-detail-native-source-manifest.json'
            receipt = json.loads(receipt_path.read_bytes())
            selected, = [row for row in receipt['native_recovery']['prefabs']
                         if row['originalRoot'] == original_identity(obj)]
            current = self.recovery.apk.provenance(obj)
            if (receipt['manifest'] != self.recovery.apk.version or
                    current['bundle_sha256'] != selected['originalSource']['bundle_sha256']):
                raise ValueError('The shared original appearance child prefab changed')
            name = selected['name']
            path = ROOT / 'unity/Assets/Official/Home/PetGacha/ItemDetails' / (name + '.prefab')
            for item in (path, Path(str(path) + '.meta')):
                key = item.relative_to(ROOT).as_posix()
                if hashlib.sha256(item.read_bytes()).hexdigest() != receipt['outputs'][key]:
                    raise ValueError('The shared native appearance child changed: ' + key)
                self.inputs[key] = receipt['outputs'][key]
            result = receipt['roots'][name]
            self.redirects[source_guid] = result
            self.script_guids.add(result['guid'])
            self.borrowed_prefabs[name] = dict(original=original_identity(obj), source=current, pointer=result)
            self.inputs[receipt_path.relative_to(ROOT).as_posix()] = hashlib.sha256(receipt_path.read_bytes()).hexdigest()
            (self.work / STAGED / 'shared-originals.json').write_text(json.dumps(dict(
                builtin_sprites=self.builtin_sprites, borrowed_prefabs=self.borrowed_prefabs), indent=2) + '\n', 'utf8', newline='\n')
            return result
        try:
            return super().load(source_guid)
        except ValueError as error:
            obj = self.objects.get(source_guid)
            if obj is not None:
                raise ValueError('Appearance dependency ' + source_guid + ': ' + obj.type.name + ' '
                                 + str(self.recovery.fields(obj).get('m_Name')) + ': ' + str(error)) from error
            raise

    def prepare_documents(self, docs, data):
        # Literal format keys are native text, not language-table entries. Keep
        # their authored fields while reusing the shared text/audio recovery.
        literals = {}
        for row in data['scripts']:
            if row['type'] == 'MultiLanguageText':
                fields = docs[str(row['nativeFileID'])]['MonoBehaviour']
                if fields.get('myKey') in PetItemDetailBinding.literal_keys:
                    literals[str(row['nativeFileID'])] = fields['myKey']
                    fields['myKey'] = '{0}'
        super().prepare_documents(docs, data)
        for key, value in literals.items():
            docs[key]['MonoBehaviour']['myKey'] = value
            self.language_texts[value] = value
        (self.work / STAGED / 'language.json').write_text(json.dumps(self.language_texts, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
        (self.work / STAGED / 'shared-originals.json').write_text(json.dumps(dict(
            builtin_sprites=self.builtin_sprites, borrowed_prefabs=self.borrowed_prefabs), indent=2) + '\n', 'utf8', newline='\n')


def bind_data(work):
    source = OfficialSource()
    constructors = Constructors(source.prepared_path / 'official-code')
    mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in re.findall(
        r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
    shared_path = ROOT / 'assets/reference/pet-item-detail-native-source-manifest.json'
    prior = json.loads(shared_path.read_bytes())
    if prior['manifest'] != source.version:
        raise ValueError('Use the fixed-source formal detail dependencies')
    materials, inputs = {}, {shared_path.relative_to(ROOT).as_posix(): identity(shared_path)['sha256']}
    with Apk.current() as apk:
        obj = apk.asset('config_luban', '/fashion_exp_group.g.bytes')
        raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
        groups = constructors.table(raw, mapping['fashion_exp_group'])
        table = dict(source=apk.provenance(obj), sha256=hashlib.sha256(raw).hexdigest(), constructor=mapping['fashion_exp_group'])
        # Keep the actual shared material payloads and prove each exact current
        # object; do not substitute one gray shader for both text and images.
        for field, pointer in prior['gray'].items():
            key, row = next((key, value) for key, value in prior['objects'].items() if value['guid'] == pointer['guid'])
            original, = [value for value in apk.objects(row['source']['bundle']) if str(value.path_id) == row['source']['path_id']]
            if hashlib.sha256(original.get_raw_data()).hexdigest() != row['original_sha256']:
                raise ValueError('The shared original gray material changed')
            path = ROOT / 'unity/Assets/Official/Home/PetGacha/ItemDetails' / row['output']
            for item in (path, Path(str(path) + '.meta')):
                relative = item.relative_to(ROOT).as_posix()
                if identity(item)['sha256'] != prior['outputs'][relative]:
                    raise ValueError('The formal original gray material changed: ' + relative)
                inputs[relative] = prior['outputs'][relative]
            materials[field] = dict(original=key, original_sha256=row['original_sha256'], source=apk.provenance(original), pointer=pointer)
    groups = [row for row in groups if 319 in row['FashionItemTypeList']]
    if len(groups) != 1:
        raise ValueError('Recover the original rebate costume fashion group')
    code = source.prepared_path / 'official-code'
    originals = source.verify_code_files([code / 'common-source/Common' / (name + '.cs') for name in
        ('FashionExpGroupInfoParser', 'FashionExpUtil', 'ActivityAppearanceGiftInfoParser')])
    folder = work / STAGED
    proof_path = folder / 'source-manifest.json'
    proof = json.loads(proof_path.read_bytes())
    staged = folder / 'staged'
    recovery = json.loads((work / FOLDER / 'AppearanceItemDetailDialog.json').read_bytes())
    prefab = RESOURCE + '/AppearanceItemDetailDialog.prefab'
    text = RESOURCE + '/appearance-item-detail-texts.json'
    data = RESOURCE + '/appearance-detail-data.json'
    script = ROOT / 'unity/Assets/Game/Runtime/Official/AppearanceDetailUI/OfficialAppearanceDetailAssets.cs'
    def token(path): return uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:' + path).hex
    fields = dict(m_ObjectHideFlags=0, m_CorrespondingSourceObject=dict(fileID=0), m_PrefabInstance=dict(fileID=0),
        m_PrefabAsset=dict(fileID=0), m_GameObject=dict(fileID=0), m_Enabled=1, m_EditorHideFlags=0,
        m_Script=dict(fileID=11500000, guid=guid(Path(str(script) + '.meta')), type=3),
        m_Name='OfficialAppearanceDetailAssets', m_EditorClassIdentifier='', manifest=source.version,
        prefab=dict(fileID=recovery['root'], guid=guid(staged / (prefab + '.meta')), type=3),
        data=dict(fileID=4900000, guid=token(data), type=3),
        texts=dict(fileID=4900000, guid=guid(staged / (text + '.meta')), type=3),
        imageGray=prior['gray']['GrayMat'], textGray=prior['gray']['GrayFontMat'])
    assets = write_staged_assets([(Path('OfficialAppearanceDetailAssets.asset'), token(RESOURCE + '/OfficialAppearanceDetailAssets.asset'),
                                  {11400000: dict(MonoBehaviour=fields)})], staged / RESOURCE)
    payloads = {data: (json.dumps(dict(manifest=source.version, FashionGroups=groups), indent=2) + '\n').encode(),
                data + '.meta': ('fileFormatVersion: 2\nguid: ' + token(data) + '\nTextScriptImporter:\n  externalObjects: {}\n').encode()}
    for path, raw in payloads.items():
        (staged / path).write_bytes(raw)
    rows = {row['path']: row for row in proof['outputs']}
    for relative in [*(RESOURCE + '/' + path for path in assets), *payloads]:
        rows[relative] = dict(path=relative, previous=identity(ROOT / relative)['sha256'] if (ROOT / relative).is_file() else None,
                              staged=identity(staged / relative))
    proof.update(outputs=list(rows.values()), fashion_table=table, fashion_original_code=originals,
                 gray_materials=materials, shared_detail_inputs=inputs,
                 shared_originals=json.loads((folder / 'shared-originals.json').read_bytes()))
    proof_path.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('CURRENT_APPEARANCE_DETAIL_DATA_BOUND')


def stage(work):
    old_open = shared.open_selected_recovery
    old_stage = shared.controls.stage
    shared.open_selected_recovery = lambda directory: old_open(directory, recovered_folder=FOLDER)

    def selected_stage(directory, font_source_bytes=None, **kwargs):
        kwargs['names'] = ('AppearanceItemDetailDialog',)
        kwargs['recovered_folder'] = FOLDER
        return old_stage(directory, font_source_bytes=font_source_bytes, **kwargs)

    shared.controls.stage = selected_stage
    try:
        shared.stage(work, name='AppearanceItemDetailDialog', folder_name=STAGED,
                     resources=AppearanceDetailResources, text_asset='appearance-item-detail-texts.json',
                     native_adaptations=[dict(
                         operation='Bind the original shared ordinary-detail children and focused appearance detail services before activation.',
                         retained='Complete original hierarchy, sex indicators/conflict state, fashion value, try-dress button, native layout, close behavior and original sounds.')])
    finally:
        shared.controls.stage = old_stage
        shared.open_selected_recovery = old_open


def record(work):
    folder = work / STAGED
    proof = json.loads((folder / 'source-manifest.json').read_bytes())
    result = json.loads((work / 'rebate-appearancedetail-result.json').read_bytes())
    if not result['passed']:
        raise ValueError('Complete the native appearance detail runtime before recording completion')
    tested = json.loads((work / 'rebate-appearancedetail-fixture-inputs.json').read_bytes())['inputs']
    outputs = json.loads((folder / 'installed-outputs.json').read_bytes())
    sources = [Path(__file__), ROOT / 'scripts/prepare_rebate_appearancedetail_native_validation.py',
               ROOT / 'scripts/fixtures/rebate_appearancedetail_native_validation.cs',
               ROOT / 'scripts/prepare_rebate_confirmation_native_validation.py', ROOT / 'scripts/test_rebate_confirmation_native.ps1']
    for path, digest in {**tested, **outputs, **proof['shared_detail_inputs']}.items():
        if identity(ROOT / path)['sha256'] != digest:
            raise ValueError('The tested appearance detail source changed: ' + path)
    for row in proof['outputs']:
        if identity(ROOT / row['staged']['path']) != row['staged']:
            raise ValueError('The original staged appearance detail changed')
    selection = dict(proof['prefabs'][0]['selection'])
    for key in ('output', 'subtree'): selection.pop(key, None)
    result = dict(manifest=proof['manifest'], apk_sha256=proof['apk_sha256'], original_prefab=selection,
        native_dependencies=proof['dependencies'], original_code=proof['confirmation_source'],
        runtime=identity(ROOT / 'assets/reference/home-appearance-detail-runtime-source-manifest.json'),
        shared_icons=identity(ROOT / 'assets/reference/home-appearance-item-native-source-manifest.json'),
        shared_details=identity(ROOT / 'assets/reference/pet-item-detail-native-source-manifest.json'),
        module_sources={**tested, **{row['path']: row['sha256'] for row in map(identity, sources)}},
        installed_outputs=outputs, shared_detail_inputs=proof['shared_detail_inputs'],
        fashion_table=proof['fashion_table'], fashion_original_code=proof['fashion_original_code'],
        gray_materials=proof['gray_materials'], native_shared_inputs=proof['native_inputs'],
        runtime_scripts=proof['runtime_scripts'],
        shared_originals=json.loads((folder / 'shared-originals.json').read_bytes()),
        language=proof['language'], original_audio=proof['audio'], adaptations=proof['native_adaptations'],
        scope='Complete current original appearance detail and reusable window/services. Full independent Unity project verifies actual male/female saved profiles, exact costume descriptions and sprites, original fashion value and sex indicators, pointer dispatch to preview/rejection boundaries, original animations, repeated close/disposal and unchanged cold saves. Actual preview/model, reward factory navigation, full take/confirmation, airship entries and Windows Player remain pending.')
    RECEIPT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('CURRENT_APPEARANCE_DETAIL_SOURCE_RECORDED')


def verify():
    from prepare_home_appearance_detail_runtime import verify as runtime_verify
    runtime_verify()
    proof = json.loads(RECEIPT.read_bytes())
    source = OfficialSource()
    if proof['manifest'] != source.version or proof['apk_sha256'] != source.apk_sha256:
        raise ValueError('Use the fixed original appearance detail source')
    for field in ('module_sources', 'installed_outputs', 'shared_detail_inputs', 'original_code', 'fashion_original_code'):
        for path, digest in proof[field].items():
            if identity(ROOT / path)['sha256'] != digest:
                raise ValueError('The original appearance detail source changed: ' + path)
    for field in ('runtime', 'shared_icons', 'shared_details'):
        row = proof[field]
        if identity(ROOT / row['path']) != row:
            raise ValueError('The shared appearance detail receipt changed: ' + row['path'])
    print('CURRENT_APPEARANCE_DETAIL_SOURCE_VERIFIED')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path)
    parser.add_argument('--bind-data', action='store_true')
    parser.add_argument('--project', type=Path)
    parser.add_argument('--install', action='store_true')
    parser.add_argument('--record', action='store_true')
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    if args.verify:
        verify()
        raise SystemExit(0)
    if not args.work: parser.error('--work is required')
    args.work = args.work.resolve()
    if args.install:
        shared.install(args.work, folder_name=STAGED, result_name='rebate-appearancedetail-result.json')
    elif args.record:
        record(args.work)
    elif args.project:
        shared.transfer(args.work, args.project, folder_name=STAGED)
    elif args.bind_data:
        bind_data(args.work)
    else:
        stage(args.work)
