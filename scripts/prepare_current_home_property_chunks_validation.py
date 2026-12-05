"""Prepare actual current property consumers in the existing owned Unity cache."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import zipfile

from official_source import ROOT
from prepare_current_partner_native import documents
from validation_workspace import require_temporary_unity_project


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def prepare(work, project, reuse_runtime=False):
    assert work.parent == ROOT / 'output/validation'
    for owner in (work, project.parent):
        assert Path(json.loads((owner / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
        os.utime(owner, None)
    project = require_temporary_unity_project(project)
    assert not (project / 'Temp/UnityLockfile').exists()
    plan_path = work / 'home-property-chunks-plan.json'
    plan = json.loads(plan_path.read_bytes())
    assert plan['format_change'] and len(plan['outputs']) == 2
    staged = {row['path']: row for row in plan['outputs']}
    inputs, copied = {}, {}
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))

    def read(path):
        assert path not in dirty, ('Concurrent property validation data', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    def copy(path):
        raw = (work / 'property-chunks-staged' / path).read_bytes() if path in staged else read(path)
        if path in staged:
            assert sha(raw) == staged[path]['sha256']
        target = project / Path(path).relative_to('unity')
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() and target.read_bytes() != raw:
            backup = work / 'property-validation-preimages' / Path(path).relative_to('unity')
            if not backup.exists():
                backup.parent.mkdir(parents=True, exist_ok=True)
                backup.write_bytes(target.read_bytes())
        target.write_bytes(raw)
        copied[path] = sha(raw)
        return target

    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip()
    if reuse_runtime:
        previous_inputs = json.loads((work / 'home-property-chunks-validation-inputs.json').read_bytes())
        changed = subprocess.check_output(['git', 'diff', '--name-only', previous_inputs['runtime_head'], head, '--',
            'unity/Assets/Game/Runtime/Offline/Progression', 'unity/Assets/Game/Runtime/Offline/State',
            'unity/Assets/Game/Runtime/Offline/HomePlayerHealthUI', 'unity/Assets/Game/Runtime/Offline/Equipment',
            'unity/Assets/Game/Runtime/Official/HomeNoBlessRules', 'unity/Assets/Game/Runtime/Official/HomeExperienceRules',
            'unity/Assets/Game/Runtime/Offline/CharacterCreation'], cwd=ROOT).decode().strip()
        assert not changed, ('Relevant committed property consumer changed', changed)
        head = previous_inputs['runtime_head']
    archive = work / ('property-runtime-' + head + '.zip')
    if not archive.exists():
        subprocess.run(['git', 'archive', '-o', str(archive), head, 'unity/Assets/Game/Runtime'], cwd=ROOT, check=True)
    runtime = (project / 'Assets/Game/Runtime').resolve()
    assert runtime == project.resolve() / 'Assets/Game/Runtime' and runtime.is_relative_to(project.resolve())
    # This entire sparse project and its runtime copy were created by this chat.
    # Snapshot the stopped cache before replacing it with committed source.
    previous = work / 'property-runtime-preimage.zip'
    if runtime.exists() and not previous.exists() and not reuse_runtime:
        with zipfile.ZipFile(previous, 'w', zipfile.ZIP_DEFLATED) as backup:
            for path in runtime.rglob('*'):
                if path.is_file():
                    backup.write(path, path.relative_to(project).as_posix())
    if runtime.exists() and not reuse_runtime:
        shutil.rmtree(runtime)
    if reuse_runtime:
        previous_inputs = json.loads((work / 'home-property-chunks-validation-inputs.json').read_bytes())
        assert previous_inputs['runtime_head'] == head
    committed, metadata_normalizations = {}, {}
    with zipfile.ZipFile(archive) as snapshot:
        for info in snapshot.infolist():
            if info.is_dir():
                continue
            relative = Path(info.filename).relative_to('unity')
            target = (project / relative).resolve()
            assert target.is_relative_to(runtime)
            raw = snapshot.read(info)
            if reuse_runtime:
                actual = target.read_bytes()
                if actual != raw:
                    header = raw.replace(b'\r\n', b'\n').rstrip(b'\n')
                    assert info.filename.endswith('.cs.meta') and re.fullmatch(
                        rb'fileFormatVersion: 2\nguid: [a-f0-9]{32}', header), ('Owned committed runtime changed', info.filename)
                    expected = header + (b'\nMonoImporter:\n  externalObjects: {}\n  serializedVersion: 2\n'
                        b'  defaultReferences: []\n  executionOrder: 0\n  icon: {instanceID: 0}\n'
                        b'  userData: \n  assetBundleName: \n  assetBundleVariant: \n')
                    assert actual.replace(b'\r\n', b'\n') == expected, ('Nondefault imported metadata change', info.filename)
                    metadata_normalizations[info.filename] = dict(source_sha256=sha(raw), imported_sha256=sha(actual),
                        operation='Unity filled the default MonoImporter on a GUID-only C# metadata file; preserve the original GUID and default execution order/references.')
                    raw = actual
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(raw)
            committed[info.filename] = sha(raw)
    # HEAD's existing equipment window also references this actual workspace
    # type while the owning chat is preparing its asset migration.
    for suffix in ('.cs', '.cs.meta'):
        copy('unity/Assets/Game/Runtime/Official/EquipmentUI/EquipmentIconAssets' + suffix)
    catalog_path = 'unity/Assets/Game/Resources/Character/OfficialCharacterAssetCatalog.asset'
    character = next(iter(documents(read(catalog_path).decode('utf8')).values()))['MonoBehaviour']
    equipment_path = 'unity/Assets/Game/Resources/Equipment/OfficialEquipmentAssetCatalog.asset'
    equipment = next(iter(documents(read(equipment_path).decode('utf8')).values()))['MonoBehaviour']
    fields = ('progressionRules', 'timedAppearanceItems', 'wardrobeItems', 'wardrobeRules', 'characterOverview')
    wanted = {character[field]['guid'] for field in fields} | {equipment[field]['guid'] for field in ('runtimeRules', 'runtimeSourceManifest')}
    command = ['rg', '-l', '-F', '-g', '*.meta']
    for guid in sorted(wanted):
        command += ['-e', 'guid: ' + guid]
    command += ['unity/Assets']
    matches = [path for path in previous_inputs['inputs'] if path.endswith('.meta')] if reuse_runtime else subprocess.check_output(command, cwd=ROOT).decode().splitlines()
    by_guid = {}
    for name in matches:
        path = Path(name).as_posix()
        guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', read(path))[1].decode()
        if guid not in wanted:
            continue
        assert guid not in by_guid
        by_guid[guid] = path[:-5]
    assert wanted == set(by_guid)
    data_paths = set(by_guid.values()) | set(staged) | {
        equipment_path, 'unity/Assets/Game/Resources/Home/no-bless-properties.json',
        'unity/Assets/Game/Resources/Map14/world-alone-preparation.json',
        'unity/Assets/Game/Resources/Map16/world-alone-configuration.json'}
    for path in sorted(data_paths):
        copy(path)
        copy(path + '.meta')
    paths = {field: Path(by_guid[character[field]['guid']]).relative_to('unity').as_posix() for field in fields}
    (work / 'property-validation-paths.json').write_text(json.dumps(paths, indent=2) + '\n', encoding='utf8')
    folder = project / 'Assets/CurrentHomePropertyChunksValidation'
    folder.mkdir(exist_ok=True)
    source_path = 'scripts/fixtures/home_no_bless_profile_checks.cs'
    fixture = read(source_path).decode('utf-8-sig')
    old = 'var previous=OfficialCharacterAssetCatalog.LoadDefault().Load();'
    assert fixture.count(old) == 1
    fixture = fixture.replace(old, 'var previous=CurrentHomePropertyChunksValidation.Baseline;')
    (folder / 'HomeNoBlessProfileChecks.cs').write_text(fixture, encoding='utf8')
    fixture_path = 'scripts/fixtures/current_home_property_chunks_validation.cs'
    raw = read(fixture_path)
    (folder / 'CurrentHomePropertyChunksValidation.cs').write_bytes(raw)
    references = ['Zjcs.Offline.Progression', 'Zjcs.Offline.State', 'Zjcs.Offline.HomePlayerHealthUI',
        'Zjcs.Official.HomeExperienceRules', 'Zjcs.Official.HomeNoBlessRules', 'Zjcs.Offline.Equipment',
        'Zjcs.Offline.Skills', 'Zjcs.Offline.CharacterCreation', 'Unity.Newtonsoft.Json']
    (folder / 'Zjcs.CurrentHomePropertyChunksValidation.asmdef').write_text(json.dumps(dict(
        name='Zjcs.CurrentHomePropertyChunksValidation', references=references, includePlatforms=['Editor']), indent=2) + '\n', encoding='utf8')
    inputs[Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__).read_bytes())
    proof = dict(plan_sha256=sha(plan_path.read_bytes()), inputs=inputs, copied=copied, committed_runtime=committed,
        runtime_metadata_normalizations=metadata_normalizations,
        runtime_head=head, project=project.relative_to(ROOT).as_posix(),
        scope='Actual existing no-blessing property consumers, complete selected native property row ingestion, equipment/treasure/pet calculations, every selected level limit and cumulative resonance, detached profile mutation rules and isolated disk reopen. The isolated property scenario uses the production initial character rank; this is not complete character-creation validation. Baseline character data and equipment remain independently versioned. No UI or rendering change in this data-only validation.')
    (work / 'home-property-chunks-validation-inputs.json').write_text(json.dumps(proof, indent=2) + '\n', encoding='utf8')
    print('Prepared property consumer validation from committed runtime:', head, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--project', required=True, type=Path)
    parser.add_argument('--reuse-runtime', action='store_true')
    args = parser.parse_args()
    prepare(args.work.resolve(), args.project.resolve(), args.reuse_runtime)
