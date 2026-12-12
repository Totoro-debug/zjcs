"""Overlay the current shared data on a committed, isolated formal map project."""
from official_source import current_version
import argparse
import json
from pathlib import Path

from official_apk import ROOT
from refresh_current_battle_bgm_assets import sha, encode


def prepare(work, workspace):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert workspace.parent.resolve() == (ROOT / 'output/validation').resolve()
    marker = json.loads((workspace / '.zjcs-validation.json').read_text('utf-8-sig'))
    assert Path(marker['repository']).resolve() == ROOT.resolve()
    snapshot = json.loads((workspace / 'committed-source-snapshot.json').read_bytes())
    assert all(row['size'] >= 0 for row in snapshot['files'].values()), 'Committed snapshot export is still running'
    source = workspace / 'source'
    plan_path = work / 'complete-shared-resource-plan.json'
    plan = json.loads(plan_path.read_bytes())
    assert not plan['pending'] and plan['manifest'] == current_version()
    assert not (workspace / 'shared-render-overlay.json').exists()
    for row in plan['outputs']:
        target = source / row['path']
        raw = (work / 'staged' / row['path']).read_bytes()
        assert sha(raw) == row['sha256']
        if row['previous_sha256'] is None:
            assert not target.exists(), row['path']
        else:
            assert sha(target.read_bytes().replace(b'\r\n', b'\n')) == sha((ROOT / row['path']).read_bytes().replace(b'\r\n', b'\n')), row['path']
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    original = 'unity/Assets/Game/Editor/Map14/EntityAssets/OfficialMap14EntityPrefabPlayAcceptance.cs'
    text = (source / original).read_text('utf-8').replace('\r\n', '\n')
    previous = sha(text.encode())

    def replace(old, new):
        nonlocal text
        assert text.count(old) == 1, old
        text = text.replace(old, new)

    replace('EditorApplication.Exit(SessionState.GetInt(Key + ".result", 1));',
            'CurrentSharedMapRenderValidation.End(SessionState.GetInt(Key + ".result", 1));')
    replace('string slot = slots.CreateSlot();', 'string slot = CurrentSharedMapRenderValidation.Slot(slots);')
    replace('if (sample == null || sample.GetComponentsInChildren<Transform>(true).Length < 2)',
            'if (sample == null)')
    replace('throw new InvalidDataException("Map14 original entity prefab was not instantiated at placement 101.");',
            'throw new InvalidDataException("Map14 entry placement 101 was not instantiated.");')
    replace('OfficialMap10EntityInfo entry = view.EntityInfos.Single(value => value.PlacementId == 101);',
            'OfficialMap10EntityInfo entry = view.EntityInfos.Single(value => value.PlacementId == 101);\n'
            '                CurrentSharedMapRenderValidation.VerifyEntryDisplay(entry, (Component)nativeWorld);')
    first = text.index('                var save = new OfflineMainlineSave')
    last = text.index('                var progression = OfflineMainlineProgressSession.OpenCharacter', first)
    body = text[first:last]
    declaration = '                var assets = OfficialCharacterAssetCatalog.LoadDefault().Load();\n'
    assert body.count(declaration) == 1
    text = text[:first] + declaration + '                if (!CurrentSharedMapRenderValidation.Restoring)\n                {\n' + body.replace(declaration, '') + '                }\n' + text[last:]
    first = text.index('                if (entry.Grid == null')
    last = text.index('                typeof(OfficialMainlineMapRuntime).GetMethod("CloseMap"', first)
    old = text[first:last]
    assert 'ScreenCapture.CaptureScreenshot' in old and 'WaitForEndOfFrame' in old
    text = text[:first] + ('                CurrentSharedMapRenderValidation.VerifyPosition(localSave, entry);\n'
        '                yield return CurrentSharedMapRenderValidation.MoveAndCapture(runtime, canvas);\n') + text[last:]
    (source / original).write_bytes(text.encode())
    fixture = 'scripts/fixtures/current_shared_map_render_validation.cs'
    target = source / 'unity/Assets/Game/Editor/Map14/EntityAssets/CurrentSharedMapRenderValidation.cs'
    assert not target.exists()
    target.write_bytes((ROOT / fixture).read_bytes())
    overlay = dict(manifest=plan['manifest'], plan_sha256=sha(plan_path.read_bytes()), snapshot_commit=snapshot['commit'],
        outputs={row['path']: row['sha256'] for row in plan['outputs']},
        fixture=dict(path=fixture, sha256=sha(target.read_bytes())),
        reused_validation=dict(path=original, previous_sha256=previous, sha256=sha(text.encode()),
            adaptation='Reuse formal entry twice with the same isolated save slot. Simulate movement through the process-local runtime API and capture the actual camera/UI in a render texture for batch mode.'),
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())))
    (workspace / 'shared-render-overlay.json').write_bytes(encode(overlay))
    print('Prepared formal current shared-map entry/movement/cold-save restoration:', source / 'unity', flush=True)


def equipment_dependencies(workspace):
    """Supply the working-tree type/assets referenced by a partial concurrent commit."""
    assert workspace.parent.resolve() == (ROOT / 'output/validation').resolve()
    marker = json.loads((workspace / '.zjcs-validation.json').read_text('utf-8-sig'))
    assert Path(marker['repository']).resolve() == ROOT.resolve()
    assert json.loads((workspace / 'shared-render-exit.json').read_bytes())['exit_code'] == 1
    overlay_path = workspace / 'shared-render-overlay.json'
    overlay = json.loads(overlay_path.read_bytes())
    paths = []
    for path in (
        'unity/Assets/Game/Runtime/Official/EquipmentUI/EquipmentIconAssets.cs',
        'unity/Assets/Game/Resources/Equipment/EquipmentIconAssets.asset',
        'unity/Assets/Game/Resources/Equipment/Icons',
        'unity/Assets/Official/Equipment/NativeIcons',
    ):
        candidate = ROOT / path
        if candidate.is_dir():
            paths.extend(p for p in candidate.rglob('*') if p.is_file())
        else:
            assert candidate.is_file(), path
            paths.append(candidate)
        meta = ROOT / (path + '.meta')
        if meta.is_file():
            paths.append(meta)
    records = []
    for candidate in sorted(set(paths)):
        path = candidate.relative_to(ROOT).as_posix()
        raw = candidate.read_bytes()
        target = workspace / 'source' / path
        if target.exists():
            assert target.read_bytes() == raw, ('Preserve an already committed dependency', path)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        records.append(dict(path=path, sha256=sha(raw)))
    for row in records:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256'], ('Dependency changed during copy', row['path'])
    fixture_target = workspace / 'source/unity/Assets/Game/Editor/Map14/EntityAssets/CurrentSharedMapRenderValidation.cs'
    assert sha(fixture_target.read_bytes()) == overlay['fixture']['sha256']
    fixture_raw = (ROOT / overlay['fixture']['path']).read_bytes()
    fixture_target.write_bytes(fixture_raw)
    overlay['fixture']['sha256'] = sha(fixture_raw)
    overlay.setdefault('original_generator', overlay['generator'])
    overlay['generator'] = dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes()))
    overlay.update(additional_inputs=records,
        dependency_scope='Existing working-tree equipment icon type/assets needed by the already committed equipment window. Copied to this isolated snapshot only; no repository or other session changes.',
        dependency_generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())))
    overlay_path.write_bytes(encode(overlay))
    print('Pinned current working-tree equipment dependencies in isolated snapshot:', len(records), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--equipment-dependencies', action='store_true')
    args = parser.parse_args()
    if args.equipment_dependencies:
        equipment_dependencies(args.workspace)
    else:
        assert args.work is not None
        prepare(args.work, args.workspace)
