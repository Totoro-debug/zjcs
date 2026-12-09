"""Migrate the installed story dialog's current native layout with isolated validation."""
import argparse
from collections import deque
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import yaml

from bind_current_884_shifted_ui_prefabs import canonical
from bind_current_unchanged_map14_prefab_graphs import graph
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource
from prepare_current_partner_native import documents
from prepare_current_home_furniture_stories_validation import REFERENCES, SEEDS
from validation_assemblies import stage_runtime_modules

HISTORY = 'assets/reference/home-story-dialog-native-source-manifest.json'
TARGET = 'unity/Assets/Official/Home/StoryDialogUI/OptionTalkDialog.prefab'
RECEIPT = 'assets/reference/current-home-story-dialog-prefab-source-manifest.json'
PREFIX = 'story-dialog'
FIXTURES = ('scripts/fixtures/current_home_story_dialog_validation.cs',
            'scripts/fixtures/home_story_graph_validation.cs',
            'scripts/fixtures/home_income_formula_validation.cs')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', 'utf-8')


def load(work, name):
    return json.loads((work / name).read_text('utf-8-sig'))


def owned(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation'
    marker = load(work, '.zjcs-validation.json')
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    return work


def stage(work, historical_bundle):
    work = owned(work)
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}
    def read(name):
        assert name not in dirty, ('Concurrent edit', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw
    history = json.loads(read(HISTORY))
    assert history['manifest'] == '884_156692'
    before, meta = read(TARGET), read(TARGET + '.meta')
    for name, raw in ((TARGET, before), (TARGET + '.meta', meta)):
        assert history['installed_output_sha256'][name] in (sha(raw), sha(raw.replace(b'\r\n', b'\n')))
    selected, = [row for row in history['recovery']['prefabs'] if row['name'] == 'OptionTalkDialog']
    original = selected['originalSource']
    raw = historical_bundle.read_bytes()
    assert sha(raw) == original['raw_sha256'] and len(raw) == original['raw_size']
    assert hashlib.md5(raw).hexdigest() == original['bundle_hash']
    previous_env = UnityPy.load(Apk.decode(raw))
    previous_env.path = str(work)  # Never let a missing historical external scan the repository.
    previous, = [obj for obj in previous_env.objects if str(obj.path_id) == original['path_id']]
    assert selected['originalRoot'].lower() == previous.assets_file.name.lower() + ':' + str(previous.path_id)
    source = OfficialSource()
    cache = source.prepared_path / 'native-conversion'
    code = json.loads(read((source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = cache / 'inputs/Managed'
    for name, record in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT).as_posix())) == record['decoded_sha256']
    assert sha(read((source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix())) == code['metadata_sha256']
    schemas = CurrentSchemas(managed)
    with CurrentNativeApk(cache, source.version) as apk:
        union = apk.native_union_identity
        assert sha(read(union['path'])) == union['sha256']
        current, = [obj for obj in apk.objects(original['bundle']) if str(obj.path_id) == original['path_id']]
        old_graph, new_graph = graph(previous), graph(current)
        removed = set(old_graph) - set(new_graph)
        changed = {pid for pid in old_graph.keys() & new_graph.keys() if old_graph[pid] != new_graph[pid]}
        assert removed == {'3036419687390691047'} and not new_graph.keys() - old_graph.keys()
        assert changed == {str(previous.path_id)}
        removed_obj = previous.assets_file.objects[int(next(iter(removed)))]
        assert removed_obj.type.name == 'MonoBehaviour'
        # Read the stable MonoBehaviour header without following the obsolete script.
        removed_header = removed_obj.read_typetree(check_read=False)
        assert removed_header['m_GameObject']['m_PathID'] == previous.path_id
        old_go, new_go = previous.read_typetree(check_read=True), current.read_typetree(check_read=True)
        old_components, new_components = old_go.pop('m_Component'), new_go.pop('m_Component')
        assert old_go == new_go
        assert [row for row in old_components if row['component']['m_PathID'] != removed_obj.path_id] == new_components
        old_external = [row.path for row in previous.assets_file.externals]
        new_external = [row.path for row in current.assets_file.externals]
        for pid in new_graph:
            if pid == str(current.path_id):
                continue
            old_obj, new_obj = previous.assets_file.objects[int(pid)], current.assets_file.objects[int(pid)]
            assert old_obj.get_raw_data() == new_obj.get_raw_data()
            fields = schemas.read(new_obj) if new_obj.type.name == 'MonoBehaviour' else new_obj.read_typetree(check_read=True)
            assert canonical(fields, old_external) == canonical(fields, new_external), pid
        current_source = apk.provenance(current)
    data = documents(before.decode('utf-8-sig'))
    binding = history['script_bindings']['UIBloomGroup']['pointer']['guid']
    bloom_id, fields = next((pid, body['MonoBehaviour']) for pid, body in data.items()
        if body.get('MonoBehaviour', {}).get('m_Script', {}).get('guid') == binding)
    assert sum(body.get('MonoBehaviour', {}).get('m_Script', {}).get('guid') == binding for body in data.values()) == 1
    root_id = history['root']['fileID']
    assert fields['m_GameObject']['fileID'] == root_id and data[root_id]['GameObject']['m_Name'] == 'OptionTalkDialog'
    component = re.compile(rb'(?m)^  - component: \{fileID: ' + str(bloom_id).encode() + rb'\}\r?\n')
    assert len(component.findall(before)) == 1
    after_raw = component.sub(b'', before)
    section = re.compile(rb'(?ms)^--- !u!114 &' + str(bloom_id).encode() + rb'\r?\n.*?(?=^--- !u!|\Z)')
    assert len(section.findall(after_raw)) == 1
    after_raw = section.sub(b'', after_raw)
    after = documents(after_raw.decode('utf-8-sig'))
    assert data.keys() - after.keys() == {bloom_id} and not after.keys() - data.keys()
    for pid in after:
        if pid == root_id:
            expected = json.loads(json.dumps(data[pid]))
            expected['GameObject']['m_Component'] = [row for row in expected['GameObject']['m_Component'] if row['component']['fileID'] != bloom_id]
            assert after[pid] == expected
        else:
            assert data[pid] == after[pid]
    assert not re.search(rb'fileID: ' + str(bloom_id).encode() + rb'\b', after_raw)
    for name in (Path(__file__).relative_to(ROOT).as_posix(), 'scripts/current_component_schemas.py',
                 'scripts/current_native_apk.py', 'scripts/official_source.py', 'scripts/official_apk.py',
                 'scripts/prepare_current_partner_native.py', 'scripts/bind_current_884_shifted_ui_prefabs.py',
                 'scripts/bind_current_unchanged_map14_prefab_graphs.py'):
        read(name)
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest
    assert not (work / (PREFIX + '-candidate.prefab')).exists()
    (work / (PREFIX + '-candidate.prefab')).write_bytes(after_raw)
    write(work / (PREFIX + '-plan.json'), dict(manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, historical_source=original, current_source=current_source,
        historical_graph=old_graph, current_graph=new_graph,
        historical_external=old_external, current_external=new_external,
        removed_native=dict(path_id=str(removed_obj.path_id), type='UIBloomGroup', sha256=sha(removed_obj.get_raw_data())),
        removed_local_file_id=bloom_id, output=dict(path=TARGET, previous_sha256=sha(before),
            sha256=sha(after_raw), meta_sha256=sha(meta)), format_changed=True, installed=False))
    print('Staged current story dialog: one obsolete root bloom component removed.', flush=True)


def prepare(work):
    work = owned(work)
    plan = load(work, PREFIX + '-plan.json')
    project = work / 'focused-unity'
    assert not (project / 'Temp/UnityLockfile').exists()
    assert not (work / (PREFIX + '-validation-inputs.json')).exists()
    candidate = (work / (PREFIX + '-candidate.prefab')).read_bytes()
    assert sha(candidate) == plan['output']['sha256']
    for name, digest in plan['inputs'].items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    lookup = load(work, 'guid-paths.json')
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    def committed(name):
        return subprocess.check_output(['git', 'show', 'HEAD:' + name], cwd=ROOT) if name in dirty else (ROOT / name).read_bytes()
    copied = {}
    shutil.copytree(ROOT / 'unity/Packages', project / 'Packages', dirs_exist_ok=True)
    (project / 'ProjectSettings').mkdir(exist_ok=True)
    shutil.copy2(ROOT / 'unity/ProjectSettings/ProjectVersion.txt', project / 'ProjectSettings/ProjectVersion.txt')
    stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', REFERENCES)
    for path in (ROOT / 'unity/Assets/Spine').rglob('*'):
        if path.is_file() and path.suffix in ('.cs', '.meta', '.asmdef', '.asmref'):
            if path.suffix == '.meta' and path.with_suffix('').suffix not in ('.cs', '.asmdef', '.asmref'):
                continue  # Actual materials/shaders and their metadata follow the resource closure below.
            name = path.relative_to(ROOT).as_posix()
            target = project / Path(name).relative_to('unity')
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(committed(name))
            copied[name] = sha(target.read_bytes())
    queue = deque('unity/' + name for name in SEEDS)
    queue.extend([TARGET, 'unity/Assets/Game/Resources/Home/OfflineHomeHudAssets.asset'])
    queue.extend(p.relative_to(ROOT).as_posix() for p in (ROOT / 'unity/Assets/TextMesh Pro/Resources').rglob('*')
                 if p.is_file() and not p.name.endswith('.meta'))
    while queue:
        name = queue.popleft()
        if name in copied:
            continue
        target = project / Path(name).relative_to('unity')
        if name.endswith('.cs'):
            # Uninstantiated HUD prefabs can reference additional runtime modules.
            if not target.exists():
                directory = (ROOT / name).parent
                while not list(directory.glob('*.asmdef')) and directory != ROOT / 'unity/Assets/Game/Runtime':
                    directory = directory.parent
                definitions = list(directory.glob('*.asmdef'))
                assert definitions, ('Unresolved runtime source', name)
                stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', [json.loads(definitions[0].read_bytes())['name']])
            continue
        raw = candidate if name == TARGET else committed(name)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        copied[name] = sha(raw)
        meta = committed(name + '.meta')
        Path(str(target) + '.meta').write_bytes(meta)
        copied[name + '.meta'] = sha(meta)
        for key in set(re.findall(rb'guid:\s*([a-f0-9]{32})', raw)):
            options = lookup.get(key.decode(), [])
            assert len(options) <= 1, ('Ambiguous resource', key, options)
            if options:
                queue.append(options[0])
        if target.suffix in ('.shader', '.hlsl', '.cginc'):
            for include in re.findall(rb'(?m)^\s*#\s*(?:include|include_with_pragmas)\s*["<]([^">]+)[">]', raw):
                path = (ROOT / 'unity' / include.decode() if include.startswith(b'Assets/') else (ROOT / name).parent / include.decode()).resolve()
                if path.is_file() and path.is_relative_to(ROOT / 'unity/Assets'):
                    queue.append(path.relative_to(ROOT).as_posix())
    for path in (project / 'Assets/Game/Runtime').rglob('*'):
        if path.is_file() and not (path.suffix == '.meta' and path.with_suffix('').is_dir()):
            name = 'unity/' + path.relative_to(project).as_posix()
            raw = committed(name)
            path.write_bytes(raw)
            copied[name] = sha(raw)
    stories = json.loads(committed('unity/Assets/Official/Home/Source/furniture-unlock-stories.json'))
    audio = json.loads(committed('assets/reference/home-furniture-unlock-story-audio-source-manifest.json'))
    rules = json.loads(committed('unity/Assets/Official/Home/UI/CurrencyWindows/home-currency-windows-rules.json'))
    write(work / 'dialog-test-data.json', dict(dialogs=stories['dialogues']['SenSenHomeStore']['0'],
        roles=stories['dialogRoles'], options=stories['storyOptions'],
        texts=[dict(key=k, value=v) for k, v in stories['localization'].items()],
        voices=[dict(key=row['eventKey'], path=row['clip']) for row in audio['entries']],
        playerRoleId=rules['tables']['game_settings']['DialogSetting']['PlayerRoleId']))
    # Voice clips are Resources paths, not serialized GUID references.
    for row in audio['outputs']:
        name = row['path']
        for item in (name, name + '.meta'):
            target = project / Path(item).relative_to('unity')
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(committed(item))
            copied[item] = sha(target.read_bytes())
    history = json.loads(committed(HISTORY))
    editor = project / 'Assets/Editor/HomeStoryDialogValidation'
    editor.mkdir(parents=True, exist_ok=True)
    fixture = (ROOT / FIXTURES[0]).read_text('utf-8').replace('__PREFAB_GUID__', history['root']['guid'])
    (editor / 'HomeStoryDialogValidation.cs').write_text(fixture, 'utf-8')
    shutil.copy2(ROOT / FIXTURES[1], editor / 'HomeStoryGraphValidation.cs')
    frame = (ROOT / FIXTURES[2]).read_text('utf-8').split('public sealed partial class HomeIncomeFormulaHostRunner')[0]
    frame = frame[frame.index('public static partial class HomeIncomeFormulaValidation'):]
    frame = 'using System;\nusing System.Reflection;\nusing UnityEngine;\n' + frame.replace('HomeIncomeFormulaValidation', 'HomeStoryDialogValidation')
    (editor / 'NativeFrame.cs').write_text(frame, 'utf-8')
    write(editor / 'HomeStoryDialogValidation.asmdef', dict(name='HomeStoryDialogValidation',
        references=list(REFERENCES) + ['Unity.RenderPipelines.Core.Runtime', 'Unity.RenderPipelines.Universal.Runtime'], includePlatforms=['Editor']))
    write(work / (PREFIX + '-validation-inputs.json'), dict(project=str(project), copied=copied,
        plan_sha256=sha((work / (PREFIX + '-plan.json')).read_bytes()),
        fixture_inputs={name: sha((ROOT / name).read_bytes()) for name in FIXTURES}))
    print('Prepared current native story-dialog validation:', len(copied), 'files.', flush=True)


def install(work):
    work = owned(work)
    plan = load(work, PREFIX + '-plan.json')
    source = OfficialSource()
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert plan['format_changed'] and not plan['installed'] and not (ROOT / RECEIPT).exists()
    for name, digest in plan['inputs'].items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    raw = (work / (PREFIX + '-candidate.prefab')).read_bytes()
    assert sha(raw) == plan['output']['sha256']
    assert sha((ROOT / TARGET).read_bytes()) == plan['output']['previous_sha256']
    validation = load(work, PREFIX + '-validation-inputs.json')
    assert validation['plan_sha256'] == sha((work / (PREFIX + '-plan.json')).read_bytes())
    project = work / 'focused-unity'
    assert Path(validation['project']).resolve() == project
    result = load(work, PREFIX + '-unity-exit.json')
    assert result['exit_code'] == 0 and Path(result['project']).resolve() == project
    for name, digest in validation['fixture_inputs'].items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    history = json.loads((ROOT / HISTORY).read_bytes())
    assert (project / 'Assets/Editor/HomeStoryDialogValidation/HomeStoryDialogValidation.cs').read_text('utf-8') == (
        ROOT / FIXTURES[0]).read_text('utf-8').replace('__PREFAB_GUID__', history['root']['guid'])
    changed, imported_metadata = {}, {}
    for name, digest in validation['copied'].items():
        payload = (project / Path(name).relative_to('unity')).read_bytes()
        if sha(payload) == digest:
            continue
        if name.endswith('.cs.meta'):
            baseline = subprocess.check_output(['git', 'show', 'HEAD:' + name], cwd=ROOT)
            assert sha(baseline) == digest
            original_meta, imported_meta = yaml.safe_load(baseline), yaml.safe_load(payload)
            assert set(original_meta) == {'fileFormatVersion', 'guid'}
            expected = dict(original_meta, MonoImporter=dict(externalObjects={}, serializedVersion=2,
                defaultReferences=[], executionOrder=0, icon={'instanceID': 0}, userData=None,
                assetBundleName=None, assetBundleVariant=None))
            assert imported_meta == expected, ('Non-default script metadata change', name)
            imported_metadata[name] = dict(source_sha256=digest, imported_sha256=sha(payload),
                scope='Unity adds default MonoImporter fields to minimal metadata in the isolated project; GUID retained, never installed.')
            continue
        # TMP legitimately updates only its isolated glyph atlas during rendering.
        assert name.endswith('/ac573a40fda4c096.asset')
        assert b'FZY4K SDF - dynamic Atlas' in payload
        for field, value in {b'm_Width': b'2048', b'm_Height': b'2048', b'm_TextureFormat': b'1', b'm_CompleteImageSize': b'4194304'}.items():
            assert re.search(rb'(?m)^  ' + field + rb': (.*?)\r?$', payload)[1] == value
        changed[name] = dict(source_sha256=digest, generated_sha256=sha(payload), scope='Isolated TMP glyph cache; never installed.')
    log = (work / (PREFIX + '-unity.log')).read_text('utf-8', errors='replace')
    assert all(marker in log for marker in ('HOME_STORY_DIALOG_PASSED', 'HOME_STORY_GRAPH_PASSED'))
    assert 'error CS' not in log and 'Shader error' not in log
    visual = load(work, PREFIX + '-visual-inspection.json')
    assert visual['reviewed'] and set(visual['screenshots']) == {'story-dialog-first.png', 'story-dialog-options.png'}
    for name, digest in visual['screenshots'].items():
        assert sha((work / name).read_bytes()) == digest
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    assert TARGET not in dirty and TARGET + '.meta' not in dirty
    plan['installed'] = True
    plan['validation'] = dict(mode='Guarded isolated Unity Play Mode on non-input desktop',
        fixture_inputs=validation['fixture_inputs'], inputs=validation['copied'], screenshots=visual['screenshots'],
        generated_glyph_caches=changed, imported_default_metadata=imported_metadata, visual_inspected=True,
        tools={name: sha((ROOT / name).read_bytes()) for name in (Path(__file__).relative_to(ROOT).as_posix(),
            'scripts/test_current_home_story_dialog_unity.ps1', 'scripts/run_on_validation_desktop.py', 'scripts/validation_assemblies.py')},
        scope='Native import, actual dialogue/portrait/text/options rendering, typewriter and voice order, window mask, simulated pointers, selected branch, close/release and existing graph cancellation. No player save is opened.')
    (ROOT / TARGET).write_bytes(raw)
    write(ROOT / RECEIPT, plan)
    print('Installed validated current native story dialog.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('stage', 'prepare', 'install'))
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--historical-bundle', type=Path)
    args = parser.parse_args()
    if args.action == 'stage':
        assert args.historical_bundle
        stage(args.work, args.historical_bundle)
    else:
        globals()[args.action](args.work)
