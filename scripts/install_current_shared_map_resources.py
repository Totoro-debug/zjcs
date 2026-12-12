"""Install the coupled shared map replacements after their required format checks."""
from official_source import current_version
import argparse
import json
from pathlib import Path
import subprocess

from official_apk import ROOT
from refresh_current_battle_bgm_assets import sha, encode


RECEIPT = 'assets/reference/official-map/current-shared-map-resources-source-manifest.json'
PARTIAL = {
    'unity/Assets/Game/Resources/Map14/Native/shared-assembly-catalog.asset',
    'unity/Assets/Game/Resources/Partners/OfficialPartnerNpcRuntimeCatalog.asset',
}


def install(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    plan_path = work / 'complete-shared-resource-plan.json'
    plan = json.loads(plan_path.read_bytes())
    digest = sha(plan_path.read_bytes())
    assert plan['manifest'] == current_version() and not plan['pending']
    runtime = Path((work / 'runtime-workspace.txt').read_text('utf-8-sig').strip())
    rendering = Path((work / 'render-workspace.txt').read_text('utf-8-sig').strip())
    tests = []

    def result(path):
        raw = path.read_bytes()
        tests.append(dict(path=path.relative_to(ROOT).as_posix(), sha256=sha(raw)))
        return json.loads(raw)

    configuration = result(runtime / 'configuration.json')
    assert configuration['map_states'] == 14 and configuration['play_mode'] and configuration['movers'] > 0
    for name in ('changed-formats-final', 'client-maps', 'client-context'):
        terminal = result(runtime / (name + '-exit.json'))
        assert terminal['exit_code'] == 0
        assert Path(terminal['project']).resolve() == (runtime / 'startup-unity').resolve()
    formats = result(runtime / 'changed-format-result.json')
    assert formats['completed'] and formats['plan_sha256'] == digest
    assert formats['native_read_and_roundtrip'] and formats['source_field_comparison']
    assert set(formats['types']) == {row['type'] for row in plan['requires_validation']}
    clients = result(runtime / 'client-maps.json')
    assert clients['map_states'] == 14 and clients['original_start'] and clients['metadata_restored'] and clients['cancelled_reader_disposed'] and clients['play_mode']
    context = result(runtime / 'client-context.json')
    assert context['maps'] == 7 and context['original_start'] and context['context_restored'] and context['clock_restored'] and context['cancelled_dependencies_restored'] and context['play_mode']
    render = result(rendering / 'shared-render-result.json')
    assert render['completed'] and render['plan_sha256'] == digest
    assert render['process_local_movement'] and render['same_slot_cold_restore'] and render['actual_camera_frames'] == 2
    terminal = result(rendering / 'shared-render-exit.json')
    assert terminal['exit_code'] == 0 and Path(terminal['project']).resolve() == (rendering / 'source/unity').resolve()
    overlay = result(rendering / 'shared-render-overlay.json')
    assert overlay['plan_sha256'] == digest
    for row in (overlay['fixture'], overlay['generator']):
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
    if overlay.get('dependency_generator'):
        row = overlay['dependency_generator']
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
    for row in overlay.get('additional_inputs', []):
        assert sha((rendering / 'source' / row['path']).read_bytes()) == row['sha256'], ('Validated supplemental dependency changed', row['path'])
    assert sha((rendering / 'source/unity/Assets/Game/Editor/Map14/EntityAssets/CurrentSharedMapRenderValidation.cs').read_bytes()) == overlay['fixture']['sha256']
    inputs = dict(plan['inputs'])
    samples = result(work / 'changed-format-samples.json')
    assert samples['plan_sha256'] == digest
    inputs.update(samples['inputs'])
    for path, expected in inputs.items():
        candidate = Path(path) if Path(path).is_absolute() else ROOT / path
        assert sha(candidate.read_bytes()) == expected, ('Migration input changed', path)
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD']).decode().strip()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    for row in plan['outputs']:
        path = row['path']
        assert path not in dirty, ('Concurrent resource change', path)
        current = ROOT / path
        if row['previous_sha256'] is None:
            assert not current.exists(), path
        else:
            assert sha(current.read_bytes()) == row['previous_sha256'], ('Resource preimage changed', path)
        assert sha((work / 'staged' / path).read_bytes()) == row['sha256'], path
        if row.get('meta_sha256'):
            assert sha((ROOT / (path + '.meta')).read_bytes()) == row['meta_sha256'], path
        for project in (runtime / 'startup-unity', rendering / 'source/unity'):
            assert sha((project / Path(path).relative_to('unity')).read_bytes()) == row['sha256'], ('Validated project resource changed', path)
    screenshots = []
    for name in ('shared-map14-moved.png', 'shared-map14-restored.png'):
        image = rendering / name
        assert image.stat().st_size > 1000
        screenshots.append(dict(path=image.relative_to(ROOT).as_posix(), sha256=sha(image.read_bytes())))
    snapshot = result(rendering / 'committed-source-snapshot.json')
    from committed_unity_snapshot import blob_hash
    replaced = {row['path'] for row in plan['outputs']}
    for path, record in snapshot['files'].items():
        if not path.startswith('unity/Assets/Game/') or not path.endswith(('.cs', '.asmdef')) or path in replaced:
            continue
        candidate = rendering / 'source' / path
        if path == overlay['reused_validation']['path']:
            assert sha(candidate.read_bytes()) == overlay['reused_validation']['sha256']
        else:
            assert blob_hash(candidate) == record['oid'], ('Validated committed source changed', path)
    changed = [row for row in plan['outputs'] if row['sha256'] != row['previous_sha256']]
    backup = work / 'installed-preimages'
    assert not (backup / 'completed.json').exists()
    for row in changed:
        if row['previous_sha256'] is None:
            continue
        target = backup / row['path']
        target.parent.mkdir(parents=True, exist_ok=True)
        raw = (ROOT / row['path']).read_bytes()
        assert sha(raw) == row['previous_sha256']
        target.write_bytes(raw)
        assert sha(target.read_bytes()) == row['previous_sha256']
    (backup / 'completed.json').write_bytes(encode(dict(head=head, resources=changed)))
    for row in changed:
        target = ROOT / row['path']
        if row['previous_sha256'] is None:
            assert not target.exists()
        else:
            assert sha(target.read_bytes()) == row['previous_sha256']
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((work / 'staged' / row['path']).read_bytes())
    outputs, bindings = [], []
    for row in plan['outputs']:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
        if row['path'] in PARTIAL or row['path'].startswith('unity/Assets/Game/Runtime/Offline/'):
            bindings.append(dict(installed_path=row['path'], installed_sha256=row['sha256'],
                previous_sha256=row['previous_sha256'], meta_sha256=row['meta_sha256'], scope=row['scope']))
        else:
            outputs.append(row)
    receipt = dict(format=1, manifest=plan['manifest'], apk_sha256=plan['apk_sha256'], inputs=inputs,
        outputs=outputs, bindings=bindings, used_schema_comparisons=plan['used_schema_comparisons'],
        luban_constructor_comparisons=plan['luban_constructor_comparisons'], schemas=plan['schemas'],
        validation=dict(completed=True, required_messagepack_types=formats['types'], samples=formats['samples'],
            changed_luban_constructors=plan['changed_luban_constructors'], tests=tests, screenshots=screenshots,
            formal_map=render, reused_validation=overlay['reused_validation'], fixture=overlay['fixture'],
            snapshot_commit=snapshot['commit'], dependency_isolation=result(runtime / 'dependency-isolation.json'),
            additional_inputs=overlay.get('additional_inputs', []), additional_dependency_scope=overlay.get('dependency_scope')),
        operation='Replace only installed historical shared map/serialization/configuration resources and their current native assembly/reader inputs. Preserve existing resource identities and metadata. Add only two current EC part files required by existing table references. Rebind current per-map template dependencies, generated formatter lookup and payload/catalog hashes. Changed MessagePack data, native Luban constructor differences and the local reader bridge were validated in isolated Unity projects; shared identity catalogs and local version/hash guards are partial consumer bindings, not proof that all their other modules were replaced.')
    receipt['inputs']['scripts/install_current_shared_map_resources.py'] = sha(Path(__file__).read_bytes())
    (ROOT / RECEIPT).write_bytes(encode(receipt))
    print('Installed current shared map resources:', len(outputs), 'partial consumer bindings:', len(bindings), 'changed files:', len(changed), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    install(parser.parse_args().work.resolve())
