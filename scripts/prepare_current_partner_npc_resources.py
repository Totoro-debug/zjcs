"""Stage current inputs for the already installed isolated NPC runtime."""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from official_tables import Constructors
from prepare_partner_npc_runtime import TABLES
from refresh_current_battle_bgm_assets import sha, encode
from refresh_current_dungeon_source_assemblies import managed_format


PREFIX = 'unity/Assets/Official/Partners/NpcRuntime/'
CATALOG = 'unity/Assets/Game/Resources/Partners/OfficialPartnerNpcRuntimeCatalog.asset'
GUARD = 'unity/Assets/Game/Runtime/Offline/PartnersNpc/OfficialPartnerNpcRuntimeCatalog.cs'
HISTORY = 'assets/reference/partner-npc-runtime-source-manifest.json'


def prepare(work, shared_work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    source = OfficialSource()
    shared_plan = json.loads((shared_work / 'complete-shared-resource-plan.json').read_bytes())
    assert source.version == shared_plan['manifest'] == '911_156995'
    code_manifest = json.loads((source.prepared_path / 'code-manifest.json').read_bytes())
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, outputs = {}, []

    def read(path):
        assert path not in dirty, ('Concurrent NPC resource edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    historical = json.loads(read(HISTORY))
    known = historical['installed_sha256']

    def write(path, raw, **details):
        previous = read(path)
        assert known[path] in (sha(previous), sha(previous.replace(b'\r\n', b'\n'))), ('Historical NPC preimage changed', path)
        meta = read(path + '.meta')
        row = dict(path=path, previous_sha256=sha(previous), sha256=sha(raw), meta_sha256=sha(meta), **details)
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        outputs.append(row)
        inputs.pop(path, None)
        return row

    identities = json.loads((work / 'managed/identities.json').read_text('utf-8-sig'))
    assert len(identities['modules']) == 3
    modules = {}
    for row in identities['modules']:
        name = row['name']
        raw = (work / 'managed' / (name + '.bytes')).read_bytes()
        assert sha(raw) == row['sha256']
        path = PREFIX + name + '.bytes'
        assert managed_format(read(path)) == managed_format(raw)
        if row['source'] in ('Console', 'Framework.FirstPass.Runtime'):
            original = source.prepared_path / 'native-conversion/inputs/Managed' / (row['source'] + '.dll')
            assert sha(original.read_bytes()) == code_manifest['assemblies'][original.name]['decoded_sha256']
            inputs[original.relative_to(ROOT).as_posix()] = sha(original.read_bytes())
        else:
            assert row['source'] == 'publisher LiteDB 5.0.20 netstandard2.0'
            assert sha(raw) == historical['litedb']['payload_sha256']
        modules[name] = row
        write(path, raw, native_identity=row, format='Existing managed PE/CLI envelope and installed assembly identity; all original IL retained except the existing local raw-file path binding')
    tables, decoded = {}, {}
    constructors = Constructors(source.prepared_path / 'official-code')
    beans = ('GameSettings', 'NpcDialogueInfo', 'NpcInfo', 'NpcProfessionDetailInfo', 'NpcLevelDetailInfo',
        'PropCfgInfo', 'LevelPropDefaultValue', 'RolePropGroupInfo', 'LevelNumber', 'ItemInfo', 'SkillInfo',
        'ProfessionBaseInfo', 'EntityPropGroupLevelInfo', 'ScoreLevelGroupInfo')
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        for name, bean in zip(TABLES, beans, strict=True):
            original = 'Config/Luban/' + name + '.g.bytes'
            obj = apk.asset('config_luban', '/' + name + '.g.bytes')
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            decoded[name] = constructors.table(raw, 'Tb' + bean)
            row = write(PREFIX + 'Tables/' + name + '.g.bytes', raw, original_path=original,
                source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()), bean=bean,
                format='Existing complete native Luban table; current generated constructors consumed the complete payload')
            tables['Config/Luban/' + name + '.g.bytes'] = row
    # The coupled map migration updates this shared binary and its old NPC hash
    # first. Stage this catalog against that exact expected preimage.
    shared_catalog = next(row for row in shared_plan['outputs'] if row['path'] == CATALOG)
    raw = (shared_work / 'staged' / CATALOG).read_bytes()
    assert sha(raw) == shared_catalog['sha256']
    catalog = raw.decode('utf-8')
    assert catalog.count('  manifest: 884_156692') == 1
    catalog = catalog.replace('  manifest: 884_156692', '  manifest: 911_156995')
    for name, row in modules.items():
        pattern = r'(  - Name: ' + re.escape(name) + r'\r?\n    Sha256: )[^\r\n]+(\r?\n    ModuleId: )[^\r\n]+'
        catalog, count = re.subn(pattern, lambda m: m[1] + row['sha256'] + m[2] + row['moduleId'], catalog)
        assert count == 1
    for location, row in tables.items():
        pattern = r'(  - Location: ' + re.escape(location) + r'\r?\n    Sha256: )[^\r\n]+'
        catalog, count = re.subn(pattern, lambda m: m[1] + row['sha256'], catalog)
        assert count == 1
    target = work / 'staged' / CATALOG
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(catalog.encode())
    outputs.append(dict(path=CATALOG, previous_sha256=sha(raw), sha256=sha(catalog.encode()),
        meta_sha256=shared_catalog['meta_sha256'], format='Existing NPC catalog fields and original resource GUIDs; current table/module hashes and source identity'))
    guard = read(GUARD)
    assert guard.count(b'result.manifest != "884_156692"') == 1
    write(GUARD, guard.replace(b'result.manifest != "884_156692"', b'result.manifest != "911_156995"'),
        scope='Current NPC catalog source identity guard only')
    code_files = []
    for name, text in constructors.sources.items():
        if not text:
            continue
        path = constructors.source_root / (name + '.cs')
        if not path.exists() or name in ('Pos2d', 'Vector2', 'Vector3'):
            path = constructors.source_root.parent / 'Common.LubanGen' / (name + '.cs')
        code_files.append(path)
    inputs.update(source.verify_code_files(code_files))
    inputs['scripts/prepare_partner_shared_identity.ps1'] = sha((ROOT / 'scripts/prepare_partner_shared_identity.ps1').read_bytes())
    inputs['scripts/prepare_current_partner_npc_resources.py'] = sha(Path(__file__).read_bytes())
    settings = decoded['game_settings']
    expected = dict(npc_classes=sorted(row['Id'] for row in decoded['npc']),
        combat_npc_classes=sorted({row['ClassId'] for row in decoded['npc_level_detail']}),
        reference_ranks=sorted({row['SubRank'] for row in decoded['role_prop_group'] if row['ID'] == settings['CalcCombatPropGroupId']}))
    (work / 'npc-runtime-expected.json').write_bytes(encode(expected))
    plan = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        shared_resource_plan_sha256=sha((shared_work / 'complete-shared-resource-plan.json').read_bytes()),
        prerequisite='Install the validated coupled shared map resources before applying the NPC catalog preimage.',
        source_identity_adaptation=identities, pending=['Run the current original NPC parsers/formulas, original map coexistence and owner reload in an isolated Unity process before installation.'])
    (work / 'current-npc-resource-plan.json').write_bytes(encode(plan))
    print('Staged current existing NPC runtime resources:', len(outputs), 'tables:', len(tables), flush=True)


def prepare_validation(work, shared_work, workspace):
    assert workspace.parent.resolve() == (ROOT / 'output/validation').resolve()
    marker = json.loads((workspace / '.zjcs-validation.json').read_text('utf-8-sig'))
    assert Path(marker['repository']).resolve() == ROOT.resolve()
    project = workspace / 'npc-unity'
    assert not project.exists()
    from validation_assemblies import stage_runtime_modules
    selected = stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', ['Zjcs.Offline.PartnersNpc'])
    source = ROOT / 'unity'
    for relative in ('Assets/Official/World/Map/14/SharedRuntime', 'Assets/Official/Partners/NpcRuntime'):
        shutil.copytree(source / relative, project / relative)
    for relative in (
        'Assets/Official/World/Map/14/SharedSerialization/MessagePack.dll',
        'Assets/Game/Resources/Map14/Native/shared-assembly-catalog.asset',
        'Assets/Game/Resources/Partners/OfficialPartnerNpcRuntimeCatalog.asset',
    ):
        for suffix in ('', '.meta'):
            target = project / (relative + suffix)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source / (relative + suffix), target)
    shared = json.loads((shared_work / 'complete-shared-resource-plan.json').read_bytes())
    for row in shared['outputs']:
        path = row['path']
        if path.endswith('.meta') or not (
            '/SharedRuntime/' in path or path.endswith('/shared-assembly-catalog.asset') or
            path.endswith('/OfficialPartnerNpcRuntimeCatalog.asset') or
            path.endswith('/PartnerNpcShared/Config/Binary/level_prop.g.bytes')):
            continue
        relative = Path(path).relative_to('unity')
        target = project / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((shared_work / 'staged' / path).read_bytes())
        meta = source / (relative.as_posix() + '.meta')
        if meta.is_file():
            shutil.copy2(meta, target.with_name(target.name + '.meta'))
    plan = json.loads((work / 'current-npc-resource-plan.json').read_bytes())
    for row in plan['outputs']:
        relative = Path(row['path']).relative_to('unity')
        target = project / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((work / 'staged' / row['path']).read_bytes())
        shutil.copy2(ROOT / (row['path'] + '.meta'), target.with_name(target.name + '.meta'))
    editor = project / 'Assets/Editor/CurrentNpcResources'
    editor.mkdir(parents=True)
    fixture = ROOT / 'scripts/fixtures/partner_npc_shared_validation.cs'
    (editor / 'PartnerNpcSharedValidation.cs').write_bytes(fixture.read_bytes())
    (editor / 'Zjcs.Editor.CurrentNpcResources.asmdef').write_bytes(encode(dict(name='Zjcs.Editor.CurrentNpcResources',
        references=['Zjcs.Offline.PartnersNpc', 'Zjcs.Offline.World.NativeMap14SharedEntities', 'Config'], includePlatforms=['Editor'], autoReferenced=False)))
    shutil.copytree(source / 'Packages', project / 'Packages')
    settings = project / 'ProjectSettings'
    settings.mkdir()
    for name in ('ProjectVersion.txt', 'ProjectSettings.asset', 'TagManager.asset'):
        shutil.copy2(source / 'ProjectSettings' / name, settings / name)
    shutil.copy2(work / 'npc-runtime-expected.json', workspace / 'npc-runtime-expected.json')
    files = {path.relative_to(project).as_posix(): sha(path.read_bytes())
        for path in (project / 'Assets').rglob('*') if path.is_file()}
    (workspace / 'npc-validation-inputs.json').write_bytes(encode(dict(manifest=plan['manifest'],
        plan_sha256=sha((work / 'current-npc-resource-plan.json').read_bytes()), files=files, selected_modules=sorted(selected),
        fixture=dict(path=fixture.relative_to(ROOT).as_posix(), sha256=sha(fixture.read_bytes())))))
    (work / 'runtime-workspace.txt').write_text(str(workspace), encoding='utf-8')
    print('Prepared current NPC original parser/formula/coexistence validation:', len(selected), 'modules;', project, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--shared-work', type=Path, required=True)
    parser.add_argument('--validation-workspace', type=Path)
    args = parser.parse_args()
    if args.validation_workspace:
        prepare_validation(args.work, args.shared_work, args.validation_workspace)
    else:
        prepare(args.work, args.shared_work)
