"""Overlay only staged lock-prefab replacements on an owned committed Unity snapshot."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from official_apk import ROOT
from refresh_current_battle_bgm_assets import encode, sha


ADAPTATIONS = ('Reuse formal map entry for two passes and the same isolated save slot. '
    'Route completion to the format validator and capture the actual formal camera/UI into a render texture '
    'because Editor batch mode does not support WaitForEndOfFrame.')


def adapt_acceptance(code):
    old = 'EditorApplication.Exit(SessionState.GetInt(Key + ".result", 1));'
    assert code.count(old) == 1
    code = code.replace(old, 'CurrentMap14LockFormatValidation.End(SessionState.GetInt(Key + ".result", 1));')
    old = 'string slot = slots.CreateSlot();'
    assert code.count(old) == 1
    code = code.replace(old, 'string slot = CurrentMap14LockFormatValidation.CreateOrRestoreSlot(slots);')
    first = code.index('                var save = new OfflineMainlineSave')
    last = code.index('                var progression = OfflineMainlineProgressSession.OpenCharacter', first)
    body = code[first:last]
    declaration = '                var assets = OfficialCharacterAssetCatalog.LoadDefault().Load();\n'
    assert body.count(declaration) == 1
    body = body.replace(declaration, '')
    code = code[:first] + declaration + '                if (!CurrentMap14LockFormatValidation.IsRestorePass)\n                {\n' + body + '                }\n' + code[last:]
    old = ('                yield return new WaitForEndOfFrame();\n'
        '                ScreenCapture.CaptureScreenshot(Path.Combine(output, "map14-entity-prefab-entry.png"));')
    assert code.count(old) == 1
    return code.replace(old, '                yield return CurrentMap14LockFormatValidation.CaptureFrame(canvas);')


def prepare(work, workspace):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert workspace.parent.resolve() == (ROOT / 'output/validation').resolve()
    marker = json.loads((workspace / '.zjcs-validation.json').read_bytes())
    assert Path(marker['repository']).resolve() == ROOT.resolve()
    snapshot = json.loads((workspace / 'committed-source-snapshot.json').read_bytes())
    assert all(r['size'] >= 0 for r in snapshot['files'].values()), 'Committed snapshot is still being extracted'
    source = workspace / 'source'
    assert all((source / path).is_file() for path in snapshot['files']), 'Restore all missing committed snapshot inputs before validation'
    plan_path = work / 'current-map14-lock-fields-plan.json'
    plan_raw = plan_path.read_bytes()
    plan = json.loads(plan_raw)
    assert plan['lock_layout'] and plan['validation_required'] and plan['outputs'] and not plan['pending']
    rows, overlay = [], {}
    for row in plan['outputs']:
        path = row['path']
        assert path.startswith('unity/Assets/Official/World/Map/14/NativeEntityPrefabs/') and path.endswith('.prefab')
        raw, meta = (ROOT / path).read_bytes(), (ROOT / (path + '.meta')).read_bytes()
        assert sha(raw) == row['previous_sha256'] and sha(meta) == row['meta_sha256']
        committed = (source / path).read_bytes()
        assert committed.replace(b'\r\n', b'\n') == raw.replace(b'\r\n', b'\n')
        (source / path).write_bytes(raw)
        (source / (path + '.meta')).write_bytes(meta)
        staged = work / 'map14-fields-staged' / path
        assert sha(staged.read_bytes()) == row['sha256']
        binding = row['historical']['record']
        rows.append(dict(path=path, asset_path=path.removeprefix('unity/'), staged_path=str(staged),
            previous_sha256=row['previous_sha256'], sha256=row['sha256'],
            guid=re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode(),
            file_id=int(binding['fileID']), game_objects=sum(o['type'] == 'GameObject' for o in row['objects'].values())))
        overlay[path] = dict(before_sha256=sha(raw), after_sha256=row['sha256'], meta_sha256=sha(meta))

    original = 'unity/Assets/Game/Editor/Map14/EntityAssets/OfficialMap14EntityPrefabPlayAcceptance.cs'
    code = (source / original).read_text(encoding='utf-8').replace('\r\n', '\n')
    before = sha(code.encode())
    code = adapt_acceptance(code)
    (source / original).write_bytes(code.encode())
    fixture = ROOT / 'scripts/fixtures/current_map14_lock_format_validation.cs'
    fixture_target = source / 'unity/Assets/Game/Editor/Map14/EntityAssets/CurrentMap14LockFormatValidation.cs'
    assert not fixture_target.exists()
    fixture_target.write_bytes(fixture.read_bytes())
    (workspace / 'input.json').write_bytes(encode(dict(manifest=plan['manifest'], plan_sha256=sha(plan_raw), rows=rows)))
    (workspace / 'validation-overlay.json').write_bytes(encode(dict(format=1, snapshot_commit=snapshot['commit'],
        prefabs=overlay, fixture=dict(path=fixture.relative_to(ROOT).as_posix(), sha256=sha(fixture.read_bytes())),
        reused_validation=dict(path=original, before_sha256=before, after_sha256=sha(code.encode()),
            adaptations=ADAPTATIONS))))
    print('Prepared real-project lock format validation:', len(rows), 'prefabs; project', source / 'unity', flush=True)


def refresh_overlay(workspace):
    marker = json.loads((workspace / '.zjcs-validation.json').read_bytes())
    assert Path(marker['repository']).resolve() == ROOT.resolve()
    assert json.loads((workspace / 'unity-exit.json').read_bytes())['exit_code'] == 1
    overlay_path = workspace / 'validation-overlay.json'
    overlay = json.loads(overlay_path.read_bytes())
    source = workspace / 'source'
    original = overlay['reused_validation']['path']
    assert sha((source / original).read_bytes()) == overlay['reused_validation']['after_sha256']
    fixture_target = source / 'unity/Assets/Game/Editor/Map14/EntityAssets/CurrentMap14LockFormatValidation.cs'
    assert sha(fixture_target.read_bytes()) == overlay['fixture']['sha256']
    snapshot = json.loads((workspace / 'committed-source-snapshot.json').read_bytes())
    raw = subprocess.check_output(['git', 'cat-file', 'blob', snapshot['files'][original]['oid']], cwd=ROOT)
    code = raw.decode('utf-8').replace('\r\n', '\n')
    assert sha(code.encode()) == overlay['reused_validation']['before_sha256']
    code = adapt_acceptance(code)
    (source / original).write_bytes(code.encode())
    fixture = ROOT / overlay['fixture']['path']
    fixture_target.write_bytes(fixture.read_bytes())
    overlay['fixture']['sha256'] = sha(fixture.read_bytes())
    overlay['reused_validation'].update(after_sha256=sha(code.encode()), adaptations=ADAPTATIONS)
    overlay_path.write_bytes(encode(overlay))
    print('Refreshed owned format-validation overlay.', flush=True)


def finish(work, workspace, exit_code):
    assert exit_code == 0, 'Unity did not exit successfully'
    process_result = json.loads((workspace / 'unity-exit.json').read_bytes())
    assert process_result['exit_code'] == exit_code
    assert Path(process_result['project']).resolve() == (workspace / 'source/unity').resolve()
    result_path = workspace / 'unity-result.json'
    result = json.loads(result_path.read_bytes())
    plan_path = work / 'current-map14-lock-fields-plan.json'
    plan = json.loads(plan_path.read_bytes())
    assert result['completed'] and result['map_entry_passed'] and result['map_restore_passed']
    assert result['plan_sha256'] == sha(plan_path.read_bytes()) and result['manifest'] == plan['manifest']
    assert result['imported_prefabs'] == result['runtime_instantiated_prefabs'] == len(plan['outputs'])
    outputs = {r['path']: r['sha256'] for r in plan['outputs']}
    assert {r['path']: r['sha256'] for r in result.pop('outputs')} == outputs
    for path, digest in outputs.items():
        assert sha((workspace / 'source' / path).read_bytes()) == digest
    overlay = json.loads((workspace / 'validation-overlay.json').read_bytes())
    fixture = ROOT / overlay['fixture']['path']
    assert sha(fixture.read_bytes()) == overlay['fixture']['sha256']
    for row in overlay.get('additional_inputs', []):
        assert sha((workspace / 'source' / row['path']).read_bytes()) == row['sha256']
    snapshot = json.loads((workspace / 'committed-source-snapshot.json').read_bytes())
    assert all((workspace / 'source' / path).is_file() for path in snapshot['files']), 'Validation source snapshot lost committed inputs'
    from committed_unity_snapshot import blob_hash
    checked_sources = 0
    for path, record in snapshot['files'].items():
        if not path.startswith('unity/Assets/Game/') or not path.endswith(('.cs', '.asmdef')):
            continue
        current = workspace / 'source' / path
        if path == overlay['reused_validation']['path']:
            assert sha(current.read_bytes()) == overlay['reused_validation']['after_sha256']
        else:
            assert current.is_file() and blob_hash(current) == record['oid'], ('Snapshot source changed', path)
        checked_sources += 1
    images = []
    for name in ('map14-lock-entry.png', 'map14-lock-restored.png'):
        image = workspace / name
        assert image.is_file() and image.stat().st_size > 1000
        images.append(dict(path=image.relative_to(ROOT).as_posix(), sha256=sha(image.read_bytes())))
    result.update(outputs=outputs, unity_result=dict(path=result_path.relative_to(ROOT).as_posix(), sha256=sha(result_path.read_bytes())),
        fixture=overlay['fixture'], reused_validation=overlay['reused_validation'], snapshot_commit=overlay['snapshot_commit'],
        additional_inputs=overlay.get('additional_inputs', []), process_result=process_result,
        checked_snapshot_source_files=checked_sources, source_directory_protection=overlay.get('source_directory_protection'),
        screenshots=images, generator=dict(path=Path(__file__).resolve().relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())))
    destination = work / 'current-map14-lock-unity-validation.json'
    destination.write_bytes(encode(result))
    print('Verified real-project changed-format validation:', len(outputs), 'prefabs;', result['engine'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--finish', type=int)
    parser.add_argument('--refresh-overlay', action='store_true')
    args = parser.parse_args()
    if args.refresh_overlay:
        refresh_overlay(args.workspace.resolve())
    elif args.finish is None:
        prepare(args.work.resolve(), args.workspace.resolve())
    else:
        finish(args.work.resolve(), args.workspace.resolve(), args.finish)
