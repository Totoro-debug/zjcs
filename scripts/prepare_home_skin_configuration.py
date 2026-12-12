"""Port the complete selected home-skin configuration and its original asset."""
from official_source import current_version
import hashlib
import json
from pathlib import Path
import re
import uuid

from current_component_schemas import CurrentSchemas
from home_native_assets import write_staged_assets
from official_apk import ROOT, Apk
from official_source import OfficialSource


DEST = ROOT / 'unity/Assets/Game/Runtime/Official/HomeSkinConfiguration'
ASSET = ROOT / 'unity/Assets/Game/Resources/Home/SkinConfiguration/HomeSkinConfig.asset'
RECEIPT = ROOT / 'assets/reference/home-skin-configuration-source-manifest.json'
BUNDLE = 'defaultpackage_assets_scriptableconfig_modules_home.bundle'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def extract(source):
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    schemas = CurrentSchemas(managed_directory=managed)
    with Apk.current() as apk:
        selected = []
        for path, pointer in apk.container(BUNDLE):
            obj = pointer.deref()
            if obj.type.name == 'MonoBehaviour' and obj.read(check_read=False).m_Script.deref().read(check_read=False).m_ClassName == 'HomeSkinConfig':
                selected.append((path, obj))
        if len(selected) != 1:
            raise ValueError('Select the exact original HomeSkinConfig')
        path, obj = selected[0]
        fields = schemas.read(obj)
        provenance = dict(path=path, source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()))
    inputs = {path.relative_to(ROOT).as_posix(): sha(path.read_bytes()) for path in managed.glob('*.dll')}
    for path in (source.prepared_path / 'code-manifest.json', source.prepared_path / 'official-code/global-metadata.dat'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    return fields, provenance, schemas.records, inputs


def prepare():
    source = OfficialSource()
    if source.version != current_version():
        raise ValueError('Use the selected original skin configuration')
    code = source.prepared_path / 'official-code/client-source'
    originals = [code / (name + '.cs') for name in ('HomeSkinConfig', 'RandomRewardLeavePrefabConfig')]
    inputs = source.verify_code_files(originals + [code / 'HomeDayTime.cs'])
    fields, provenance, schemas, schema_inputs = extract(source)
    inputs.update(schema_inputs)
    previous = json.loads(RECEIPT.read_bytes())['outputs'] if RECEIPT.exists() else {}
    outputs = {}

    def write(path, raw):
        key = path.relative_to(ROOT).as_posix()
        if path.exists() and path.read_bytes() != raw and sha(path.read_bytes()) != previous.get(key):
            raise ValueError('Preserve another skin-configuration edit: ' + key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        outputs[key] = sha(raw)

    def identity(path):
        return hashlib.md5(('zjcs:home-skin-configuration:' + path.relative_to(ROOT).as_posix()).encode()).hexdigest()

    def meta(path, folder=False):
        kind = 'DefaultImporter' if folder else 'AssemblyDefinitionImporter' if path.suffix == '.asmdef' else 'MonoImporter'
        write(Path(str(path) + '.meta'), ('fileFormatVersion: 2\nguid: ' + identity(path) + '\n' +
            ('folderAsset: yes\n' if folder else '') + kind + ':\n  externalObjects: {}\n').encode())

    meta(DEST, True)
    for original in originals:
        text = re.sub(r'(?m)^using [^\n]+;\n|^\s*//IL_[^\n]*\n|^\[ScriptableObjectConfig\]\n', '', original.read_text('utf-8-sig'))
        text = text.replace('MonoDictionary<', 'Zjcs.Official.ProfessionUI.MonoDictionary<')
        target = DEST / original.name
        write(target, ('// Selected original home-skin configuration; see its source receipt.\n'
            'using System;\nusing System.Collections.Generic;\nusing System.Linq;\nusing UnityEngine;\n'
            'using Zjcs.Official.HomeEntityBindings;\nusing Zjcs.Official.HomeEnvironmentTime;\n'
            'namespace Zjcs.Official.HomeSkinConfiguration\n{\n' + text.strip() + '\n}\n').encode())
        meta(target)
    definition = DEST / 'Zjcs.Official.HomeSkinConfiguration.asmdef'
    write(definition, (json.dumps(dict(name='Zjcs.Official.HomeSkinConfiguration', references=[
        'Zjcs.Official.HomeEntityBindings', 'Zjcs.Official.HomeEnvironmentTime', 'Zjcs.Official.ProfessionUI']), indent=2) + '\n').encode())
    meta(definition)
    payload = {key: value for key, value in fields.items() if key not in ('m_GameObject', 'm_Enabled', 'm_Script', 'm_Name')}
    asset_fields = dict(m_ObjectHideFlags=0, m_CorrespondingSourceObject={'fileID': 0},
        m_PrefabInstance={'fileID': 0}, m_PrefabAsset={'fileID': 0}, m_GameObject={'fileID': 0},
        m_Enabled=1, m_EditorHideFlags=0, m_Script=dict(fileID=11500000, guid=identity(DEST / 'HomeSkinConfig.cs'), type=3),
        m_Name=fields['m_Name'], m_EditorClassIdentifier='', **payload)
    # Use the shared native writer, then apply the same per-file ownership guard.
    work = ROOT / 'output/validation' / ('home-skin-configuration-' + uuid.uuid4().hex)
    work.mkdir()
    (work / '.zjcs-validation.json').write_text(json.dumps(dict(format=1, repository=str(ROOT))) + '\n', encoding='utf8')
    folder = work / 'assets'
    staged = write_staged_assets([(Path(ASSET.name), identity(ASSET), {11400000: {'MonoBehaviour': asset_fields}})], folder)
    for name in staged:
        write(ASSET.parent / name, (folder / name).read_bytes())
    meta(ASSET.parent, True)
    for path in (Path(__file__), ROOT / 'scripts/current_component_schemas.py', ROOT / 'scripts/official_unity_schema.py',
        ROOT / 'scripts/home_native_assets.py', ROOT / 'unity/Assets/Game/Runtime/Official/HomeEntityBindings/AssetGuidProxy.cs',
        ROOT / 'unity/Assets/Game/Runtime/Official/HomeEnvironmentTime/HomeDayTime.cs',
        ROOT / 'unity/Assets/Game/Runtime/Official/ProfessionUI/MonoDictionary.cs'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    validations = [ROOT / name for name in ('scripts/fixtures/home_skin_configuration_validation.cs',
        'scripts/test_home_skin_configuration.ps1', 'scripts/unity_isolated_desktop.ps1', 'scripts/unity_internal_display.ps1',
        'scripts/validation_workspace.ps1', 'scripts/assert_home_validation_project.ps1')]
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        original=provenance, schemas=schemas, configuration=payload, asset=ASSET.relative_to(ROOT).as_posix(),
        validation_inputs={p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in validations if p.exists()},
        adaptations=['Original complete field payload, ordered leaf groups/weather dictionaries and fallback branches are retained.',
            'The shared original GUID proxy, serialized dictionary and home-day-time type are reused; only namespaces and the service-registration attribute are lowered.'],
        scope='Original complete home-skin configuration and asset. Native leaf-model resources and formal owner binding remain separate.')
    RECEIPT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print('Prepared original complete home-skin configuration:', len(outputs), 'outputs;', len(payload['mLeavePrefabConfigs']), 'leaf groups')


if __name__ == '__main__':
    prepare()
