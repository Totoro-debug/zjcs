"""Overlay staged existing status hierarchies and reuse the production-view fixture."""
import argparse
import hashlib
import json
from pathlib import Path
import uuid

from current_battle_entity_views import CurrentBattleEntityViews
from official_apk import ROOT
from refresh_current_battle_bgm_assets import encode, sha
from validation_assemblies import resolve_runtime_modules

PLAN = 'current-first-promotion-status-view-plan.json'


def prepare(work, workspace, previous_work=None):
    assert workspace.parent.resolve() == (ROOT / 'output/validation').resolve()
    marker = json.loads((workspace / '.zjcs-validation.json').read_text('utf-8-sig'))
    assert marker['ownerThreadId'] == '01a2310b-1688-7a31-a516-b738124c7d53'
    source = workspace / 'source'
    import psutil
    project = (source / 'unity').as_posix().lower()
    for process in psutil.process_iter(['name', 'cmdline']):
        if process.info['name'] == 'Unity.exe':
            assert project not in ' '.join(process.info['cmdline'] or []).replace('\\', '/').lower(), 'Owned Unity project is running'
    previous = None
    pointer_path = work / 'first-promotion-status-validation-workspace.json'
    if not pointer_path.exists() and previous_work is not None:
        assert previous_work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
        pointer_path = previous_work / pointer_path.name
    if pointer_path.exists():
        pointer = json.loads(pointer_path.read_bytes())
        assert Path(pointer['workspace']).resolve() == workspace
        previous_check = Path(pointer['check']).resolve()
        assert previous_check.parent == workspace
        previous = json.loads((previous_check / 'overlay.json').read_bytes())
        if (previous_check / 'exit.json').exists():
            actual_exit = json.loads((previous_check / 'exit.json').read_text('utf-8-sig'))
            assert actual_exit['exit_code'] in (0, 1)
    snapshot = json.loads((workspace / 'committed-source-snapshot.json').read_bytes())
    assert all((source / p).is_file() for p in snapshot['files'])
    plan_raw = (work / PLAN).read_bytes()
    plan = json.loads(plan_raw)
    assert plan['validation_required'] and not plan['installed']
    if previous and previous_work is None:
        assert previous['plan_sha256'] == sha(plan_raw)
    for path, digest in plan['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    check = workspace / ('first-promotion-status-check-' + uuid.uuid4().hex)
    check.mkdir()
    catalog_path = 'unity/Assets/Game/Resources/Combat/first-promotion-statuses.json'
    catalog_raw = (ROOT / catalog_path).read_bytes()
    source_catalog = json.loads((source / catalog_path).read_bytes())
    main_catalog = json.loads(catalog_raw)
    def runtime_catalog(catalog):
        return dict(manifest=catalog['manifest'], graphs=[dict(id=r['id'], resource=r['resource']) for r in catalog['graphs']])
    assert runtime_catalog(source_catalog) == runtime_catalog(main_catalog)
    assert all(set(r) <= {'id', 'resource', 'viewManifest'} for r in main_catalog['graphs'])
    (source / catalog_path).write_bytes(catalog_raw)
    catalog = {row['id']: row for row in json.loads(catalog_raw)['graphs']}
    original_path = 'scripts/fixtures/current_conqueror_graph_validation.cs'
    original = (ROOT / original_path).read_text('utf-8-sig')
    editor = source / 'unity/Assets/Editor/CurrentFirstPromotionStatuses'
    editor.mkdir(parents=True, exist_ok=True)
    if previous:
        for name, digest in previous['overlays'].items():
            target = source / name
            if target.parent == editor:
                continue
            assert target.resolve().is_relative_to((source / 'unity/Assets/Editor').resolve())
            assert target.name.startswith('CurrentFirstPromotionStatus') and sha(target.read_bytes()) == digest
            target.unlink()
            Path(str(target) + '.meta').unlink(missing_ok=True)
    if (editor / 'CurrentFirstPromotionStatusBatch.cs').exists():
        assert previous is not None
    cases, overlays, originals = [], {}, {}
    dependency_overlays = {}
    shared_dependency_overlays = {}
    for dependency in plan.get('dependencies', []):
        path = dependency['path']
        assert dependency['previous_sha256'] is None and path not in snapshot['files']
        assert not (ROOT / path).exists() and not (ROOT / (path + '.meta')).exists()
        for suffix, digest in (('', dependency['sha256']), ('.meta', dependency['meta_sha256'])):
            target = source / (path + suffix)
            staged = ROOT / (dependency['staged'] + suffix)
            raw = staged.read_bytes()
            assert sha(raw) == digest
            if target.exists():
                assert sha(target.read_bytes()) == digest or (previous is not None and
                    sha(target.read_bytes()) == previous.get('dependency_overlays', {}).get(path + suffix))
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            dependency_overlays[path + suffix] = digest
        for binding in dependency.get('bindings', []):
            for suffix, digest in (('', binding['sha256']), ('.meta', binding['meta_sha256'])):
                path = binding['path'] + suffix
                raw = (ROOT / path).read_bytes()
                assert sha(raw) == digest == plan['inputs'][path]
                target = source / path
                assert target.exists() and path in snapshot['files']
                before = target.read_bytes()
                target.write_bytes(raw)
                shared_dependency_overlays[path] = dict(previous_sha256=sha(before), sha256=digest)
    runtime_overlays = {}
    for path, digest in plan['inputs'].items():
        if path.startswith('unity/Assets/Game/Runtime/') and path.endswith(('.cs', '.cs.meta')):
            target = source / path
            raw = (ROOT / path).read_bytes()
            assert sha(raw) == digest
            if target.exists():
                before_runtime = target.read_bytes()
                if before_runtime.replace(b'\r\n', b'\n') != raw.replace(b'\r\n', b'\n'):
                    assert path == 'unity/Assets/Game/Runtime/Official/BattleGridItemEntities/MyFightStatusShieldPersistent.cs'
                    def blob(data):
                        return hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()
                    assert snapshot['files'][path]['oid'] in (blob(before_runtime), blob(before_runtime.replace(b'\r\n', b'\n')))
                    target.write_bytes(raw)
            else:
                assert path not in snapshot['files']
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(raw)
            runtime_overlays[path] = sha(target.read_bytes())
    retained_runtime_receipts = []
    retained_input_hashes = {}
    for receipt_path in ('assets/reference/battle-animation/current-first-promotion-shield-status-views-source-manifest.json',):
        receipt_file = ROOT / receipt_path
        if not receipt_file.exists():
            continue
        receipt_raw = receipt_file.read_bytes()
        retained = json.loads(receipt_raw)
        assert retained['manifest'] == plan['manifest'] and retained['validation']['completed']
        assert retained['validation']['exit']['exit_code'] == 0
        retained_paths = []
        for path, digest in retained['validation']['overlay'].get('runtime_overlays', {}).items():
            if path in runtime_overlays:
                continue
            target = source / path
            assert target.exists() and sha(target.read_bytes()) == digest, path
            expected_main = retained['inputs'][path]
            assert sha((ROOT / path).read_bytes()) == expected_main, path
            runtime_overlays[path] = digest
            retained_input_hashes[path] = expected_main
            retained_paths.append(path)
        retained_runtime_receipts.append(dict(path=receipt_path, sha256=sha(receipt_raw), runtime_inputs=retained_paths))
        retained_input_hashes[receipt_path] = sha(receipt_raw)
    for ordinal, row in enumerate(plan['outputs']):
        path = row['path']
        raw, before = (ROOT / path).read_bytes(), (source / path).read_bytes()
        assert sha(raw) == row['previous_sha256']
        assert sha(before) == row['sha256'] or before.replace(b'\r\n', b'\n') == raw.replace(b'\r\n', b'\n'), path
        meta = (ROOT / (path + '.meta')).read_bytes()
        assert sha(meta) == row['meta_sha256']
        assert (source / (path + '.meta')).read_bytes().replace(b'\r\n', b'\n') == meta.replace(b'\r\n', b'\n')
        staged = (ROOT / row['staged']).read_bytes()
        assert sha(staged) == row['sha256']
        originals[path] = dict(source_before_sha256=sha(before), main_previous_sha256=row['previous_sha256'],
            sha256=sha(staged), meta_sha256=sha(meta))
        (source / path).write_bytes(staged)
        (source / (path + '.meta')).write_bytes(meta)
        records = row['native_driver']['fields']['references']['RefIds']

        def references(value):
            if isinstance(value, dict):
                if set(value) == {'m_FileID', 'm_PathID'}:
                    return bool(value['m_PathID'])
                return any(references(v) for v in value.values())
            return isinstance(value, list) and any(references(v) for v in value)

        visuals = references(row['native_driver']['fields']['references'])
        class_name = 'CurrentFirstPromotionStatusCase_' + str(ordinal)
        fixture = original.replace('CurrentConquerorGraphValidation', class_name)
        replacements = {
            'Combat/ConquerorGraphs/Prefabs/EcEntity/Fight/FightSkill/24235/24235': catalog[row['id']]['resource'],
            'ClassId => 24235;': 'ClassId => ' + str(row['id']) + ';',
            'string work=Path.GetFullPath(Path.Combine(Application.dataPath,"../.."));':
                'string work=Environment.GetEnvironmentVariable("ZJCS_STATUS_VIEW_VALIDATION_DIR");',
            'conqueror-result.json': str(row['id']) + '-result.json',
            'current-conqueror.png': str(row['id']) + '.png',
            'EditorApplication.Exit(0);': 'CurrentFirstPromotionStatusBatch.Next();',
            'Debug.LogException(exception);EditorApplication.Exit(1);': 'CurrentFirstPromotionStatusBatch.Fail(exception);',
            'if (!prefab) throw new Exception("Current status resource is missing");':
                'if (!prefab) throw new Exception("Current status resource is missing");\n'
                '            CurrentFirstPromotionStatusBatch.CheckPrefab(prefab, ' + str(row['id']) + ');',
            'var unit=new GameObject("Status owner");unit.transform.SetParent(host.transform);':
                'var unit=new GameObject("Status owner");',
        }
        if not visuals:
            replacements['private const bool ExpectVisuals=true;'] = 'private const bool ExpectVisuals=false;'
        for old, new in replacements.items():
            assert fixture.count(old) == (2 if old == 'conqueror-result.json' else 1), old
            fixture = fixture.replace(old, new)
        if row['id'] in (24269, 24299):
            fixture = fixture.replace('var unit=new GameObject("Status owner");',
                'using var animationOwner = new CurrentFirstPromotionStatusAnimationOwner(work);\n'
                '            var unit=animationOwner.Root;\n'
                '            for(int warm=0;warm<10;warm++)yield return null;')
        if row['id'] in (24175, 24435):
            fixture = fixture.replace('public readonly State State = new State();',
                'public readonly State State = new State();\n'
                '        public readonly CurrentFirstPromotionShieldProbe.ShieldData Shield = new CurrentFirstPromotionShieldProbe.ShieldData();')
            fixture = fixture.replace('State is T value ? value : default;',
                'State is T value ? value : Shield is T shield ? shield : default;')
            fixture = fixture.replace('public IServiceProvider ServiceProvider => null;',
                'public IServiceProvider Services;\n        public IServiceProvider ServiceProvider => Services;')
            fixture = fixture.replace('if(ExpectVisuals&&declared.Count==0)throw new Exception("Current status lost its playable references");',
                'if(declared.Count!=0)throw new Exception("Original shield primary view should be empty");')
            # The primary view is intentionally empty. These playables belong
            # to the actual shield event source, not its primary view.
            fixture = fixture.replace('shell.OnStart(true);((IECView)view).Load(data,false);',
                'shell.OnStart(true);((IECView)view).Load(data,false);\n'
                '                using var shieldProbe=new CurrentFirstPromotionShieldProbe(driver,data.Shield,unit,scope);\n'
                '                shieldProbe.Load(new Bridge{GameObject=driver.gameObject,Driver=driver,Services=shieldProbe},data,ref declared);\n'
                '                if(declared.Count==0)throw new Exception("Current shield lost its event playable");\n'
                '                shieldProbe.StartAndCheck();')
            fixture = fixture.replace('if(ExpectVisuals&&started<=before)throw new Exception("Unforbid did not restart the current view");',
                'if(started!=before)throw new Exception("Empty primary shield view gained a restart playable");\n'
                '                shieldProbe.UnloadAndCheck();')
        old = 'for(int i=0;i<30;i++){scope.Tick(0.02f);scope.LateTick();yield return null;}'
        assert fixture.count(old) == 1
        fixture = fixture.replace(old,
            'using var samples = new CurrentFirstPromotionStatusRenderSamples(work, ' + str(row['id']) + ');\n'
            '                int frames=CurrentFirstPromotionStatusRenderSamples.RequiredFrames(declared);\n'
            '                for(int i=0;i<frames;i++){int actualFrame=Time.frameCount;scope.Tick(.02f);scope.LateTick();\n'
            '                    while(Time.frameCount==actualFrame)yield return null;\n'
            '                    if(ExpectVisuals && (i<4 || i%4==0 || i==frames-1)) samples.Sample(scope.PlayableSlot,unit.transform);}')
        if row['id'] == 24269:
            fixture = fixture.replace('int frames=CurrentFirstPromotionStatusRenderSamples.RequiredFrames(declared);',
                'int frames=Math.Max(80,CurrentFirstPromotionStatusRenderSamples.RequiredFrames(declared));')
            fixture = fixture.replace('if(ExpectVisuals && (i<4', 'animationOwner.Observe();\n                    if(ExpectVisuals && (i<4')
        if row['id'] == 24299:
            fixture = fixture.replace('int frames=CurrentFirstPromotionStatusRenderSamples.RequiredFrames(declared);',
                'foreach(var renderer in animationOwner.OriginalRenderers)samples.ExcludedRenderers.Add(renderer);\n'
                '                int frames=CurrentFirstPromotionStatusRenderSamples.RequiredFrames(declared);')
        begin = fixture.index('                int visible=0;')
        end = fixture.index('                data.State.SetForbidden(true);', begin)
        fixture = fixture[:begin] + '''                int visible=samples.VisiblePixels;
                if(ExpectVisuals)
                {
                    if(started==0)throw new Exception("Current status did not start its original playable");
                    if(samples.RendererSamples==0)throw new Exception("No active native status renderers within the authored schedule");
                    if(visible<10)throw new Exception("Current status render remained empty across "+samples.Samples+" actual captures");
                }
''' + fixture[end:]
        if row['id'] == 24269:
            fixture = fixture.replace('int visible=samples.VisiblePixels;',
                'animationOwner.RequireAnimation();\n                int visible=samples.VisiblePixels;')
        if row['id'] in (24269, 24299):
            fixture = fixture.replace('UnityEngine.Object.DestroyImmediate(unit);', '')
        fixture_path = editor / (class_name + '.cs')
        if fixture_path.exists():
            if previous:
                assert sha(fixture_path.read_bytes()) == previous['overlays'][fixture_path.relative_to(source).as_posix()]
            else:
                assert fixture_path.read_bytes() == fixture.encode()
        fixture_path.write_bytes(fixture.encode())
        overlays[fixture_path.relative_to(source).as_posix()] = sha(fixture_path.read_bytes())
        cases.append(dict(id=row['id'], path=path.removeprefix('unity/'), sha256=row['sha256'],
            meta_sha256=row['meta_sha256'], expect_visuals=visuals, class_name=class_name,
            types=[CurrentBattleEntityViews.namespace_for(r['type']['class']) + ' '
                + CurrentBattleEntityViews.namespace_for(r['type']['class']) + '.' + r['type']['class'] for r in records]))
    coordinator_path = 'scripts/fixtures/current_first_promotion_status_batch.cs'
    coordinator = (ROOT / coordinator_path).read_text('utf-8-sig')
    assert coordinator.count('/* CASES */') == 1
    coordinator = coordinator.replace('/* CASES */', ', '.join(r['class_name'] + '.Run' for r in cases))
    coordinator_target = editor / 'CurrentFirstPromotionStatusBatch.cs'
    if coordinator_target.exists():
        assert previous and sha(coordinator_target.read_bytes()) == previous['overlays'][coordinator_target.relative_to(source).as_posix()]
    coordinator_target.write_bytes(coordinator.encode())
    overlays[coordinator_target.relative_to(source).as_posix()] = sha(coordinator_target.read_bytes())
    sampler_path = 'scripts/fixtures/current_first_promotion_status_render_samples.cs'
    sampler_target = editor / 'CurrentFirstPromotionStatusRenderSamples.cs'
    if sampler_target.exists():
        assert previous and sha(sampler_target.read_bytes()) == previous['overlays'][sampler_target.relative_to(source).as_posix()]
    sampler_target.write_bytes((ROOT / sampler_path).read_bytes())
    overlays[sampler_target.relative_to(source).as_posix()] = sha(sampler_target.read_bytes())
    animation_path = 'scripts/fixtures/current_first_promotion_status_animation_owner.cs'
    animation_target = editor / 'CurrentFirstPromotionStatusAnimationOwner.cs'
    if animation_target.exists():
        assert previous and sha(animation_target.read_bytes()) == previous['overlays'][animation_target.relative_to(source).as_posix()]
    animation_target.write_bytes((ROOT / animation_path).read_bytes())
    overlays[animation_target.relative_to(source).as_posix()] = sha(animation_target.read_bytes())
    shield_path = 'scripts/fixtures/current_first_promotion_shield_probe.cs'
    shield_target = editor / 'CurrentFirstPromotionShieldProbe.cs'
    if shield_target.exists():
        assert previous and sha(shield_target.read_bytes()) == previous['overlays'][shield_target.relative_to(source).as_posix()]
    shield_target.write_bytes((ROOT / shield_path).read_bytes())
    overlays[shield_target.relative_to(source).as_posix()] = sha(shield_target.read_bytes())
    modules, selected, external = resolve_runtime_modules(source / 'unity/Assets/Game/Runtime', (
        'Zjcs.Official.BattleStatusPlayables', 'Zjcs.Official.BattleGridItemEntities',
        'Zjcs.Official.EntityViews', 'Zjcs.Offline.BattleNativePlayables',
        'Zjcs.Official.StorySounds', 'Zjcs.Official.StoryAttachment',
        'Zjcs.Offline.ProfessionUI', 'Zjcs.Offline.CharacterCreation', 'Zjcs.Presentation.Character'))
    definition = editor / 'CurrentFirstPromotionStatusCheck.asmdef'
    definition.write_bytes(encode(dict(name='CurrentFirstPromotionStatusCheck', includePlatforms=['Editor'],
        references=sorted(selected | external | {'Unity.RenderPipelines.Universal.Runtime',
            'Unity.RenderPipelines.Core.Runtime', 'Unity.RenderPipelines.Core.Editor'}))))
    overlays[definition.relative_to(source).as_posix()] = sha(definition.read_bytes())
    (check / 'input.json').write_bytes(encode(dict(plan_sha256=sha(plan_raw), cases=cases,
        dependencies=[dict(path=r['path'].removeprefix('unity/'), sha256=r['sha256'],
            meta_sha256=r['meta_sha256'], complete_objects=r['complete_objects'],
            activation=r['activation'], renderer_enabled=r['renderer_enabled']) for r in plan.get('dependencies', [])])))
    receipt = dict(workspace=workspace.relative_to(ROOT).as_posix(), check=check.relative_to(ROOT).as_posix(),
        plan_sha256=sha(plan_raw), snapshot_commit=snapshot['commit'], originals=originals, overlays=overlays,
        runtime_overlays=runtime_overlays,
        dependency_overlays=dependency_overlays,
        shared_dependency_overlays=shared_dependency_overlays,
        retained_runtime_receipts=retained_runtime_receipts,
        input_sha256=sha((check / 'input.json').read_bytes()),
        runtime_assembly_inputs={modules[name].relative_to(source).as_posix(): sha(modules[name].read_bytes()) for name in selected},
        inputs={p: sha((ROOT / p).read_bytes()) for p in (original_path, coordinator_path, sampler_path, animation_path, shield_path,
            'scripts/prepare_current_first_promotion_status_validation.py', 'scripts/validation_assemblies.py', catalog_path)},
        adaptations='Reuse the existing original status view/real playable-manager fixture with each staged prefab and class ID. Retain missing-component, declared-playable, nonempty rendering, forbid/restart and unload assertions. Keep the supplied owner active, matching normal gameplay; original attach-to-owner code can move effects outside the manager slot, so inspect both roots. Sample actual particle/sprite/mesh rendering across authored nested sequence delays, without restarting emitters. Use owned output paths and the supported URP camera render request; check exact staged asset and complete deserialized managed-reference types. Shared source snapshot and previous authenticated runtime overlays remain in use.')
    receipt['inputs'].update(retained_input_hashes)
    if previous:
        receipt['previous_attempt'] = previous_check.relative_to(ROOT).as_posix()
    (check / 'overlay.json').write_bytes(encode(receipt))
    (work / 'first-promotion-status-validation-workspace.json').write_bytes(encode(dict(workspace=str(workspace), check=str(check))))
    print('Prepared actual status cases:', len(cases), 'visual:', sum(r['expect_visuals'] for r in cases), check, flush=True)


def finish(work, check):
    overlay = json.loads((check / 'overlay.json').read_bytes())
    workspace, source = ROOT / overlay['workspace'], ROOT / overlay['workspace'] / 'source'
    plan_raw = (work / PLAN).read_bytes()
    assert sha(plan_raw) == overlay['plan_sha256']
    plan = json.loads(plan_raw)
    assert sha((check / 'input.json').read_bytes()) == overlay['input_sha256']
    inputs = json.loads((check / 'input.json').read_bytes())
    result = json.loads((check / 'result.json').read_bytes())
    exit_record = json.loads((check / 'exit.json').read_text('utf-8-sig'))
    assert result['completed'] and result['plan_sha256'] == sha(plan_raw) and result['errors'] == 0
    assert exit_record['exit_code'] == 0 and Path(exit_record['project']).resolve() == (source / 'unity').resolve()
    assert result['ids'] == [r['id'] for r in inputs['cases']]
    for path, digest in overlay['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest
    for path, digest in overlay['overlays'].items():
        assert sha((source / path).read_bytes()) == digest
    for path, digest in overlay['runtime_assembly_inputs'].items():
        assert sha((source / path).read_bytes()) == digest
    for path, digest in overlay.get('runtime_overlays', {}).items():
        assert sha((source / path).read_bytes()) == digest
    for path, digest in overlay.get('dependency_overlays', {}).items():
        assert sha((source / path).read_bytes()) == digest
    for path, row in overlay.get('shared_dependency_overlays', {}).items():
        assert sha((source / path).read_bytes()) == row['sha256']
    snapshot = json.loads((workspace / 'committed-source-snapshot.json').read_bytes())
    prior = json.loads((workspace / 'partner-packet-validation-overlay.json').read_bytes())
    checked = 0
    for path, row in snapshot['files'].items():
        if not path.startswith(('unity/Assets/Game/', 'unity/Assets/Spine/')) or not path.endswith('.cs'):
            continue
        raw = (source / path).read_bytes()
        if path in overlay.get('runtime_overlays', {}):
            assert sha(raw) == overlay['runtime_overlays'][path]
        elif path in prior['runtime_inputs']:
            assert sha(raw) == prior['runtime_inputs'][path]['sha256']
        else:
            def blob(data):
                return hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()
            assert row['oid'] in (blob(raw), blob(raw.replace(b'\r\n', b'\n'))), path
        checked += 1
    for row in prior['additional_inputs']:
        assert sha((source / row['path']).read_bytes()) == row['sha256']
    screenshots, results = [], []
    for row in plan['outputs']:
        assert sha((source / row['path']).read_bytes()) == row['sha256']
        assert sha((source / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
        case, = [r for r in inputs['cases'] if r['id'] == row['id']]
        evidence = json.loads((check / (str(row['id']) + '-result.json')).read_bytes())
        assert evidence['passed']
        results.append(dict(id=row['id'], evidence=evidence))
        if case['expect_visuals']:
            image = check / (str(row['id']) + '.png')
            raw = image.read_bytes()
            assert raw.startswith(b'\x89PNG\r\n\x1a\n') and evidence['visiblePixels'] >= 10
            screenshots.append(dict(id=row['id'], path=image.relative_to(ROOT).as_posix(), sha256=sha(raw)))
    receipt = dict(completed=True, plan_sha256=sha(plan_raw), overlay=overlay, result=result,
        exit=exit_record, cases=results, screenshots=screenshots, checked_game_source_files=checked,
        operation='Actual staged-prefab managed-reference deserialization, production status view and real native playable-manager execution, native renderer captures, forbid/restart and unload; shared source snapshot and owned fixture inputs authenticated. Visual review required before installation.')
    (work / 'current-first-promotion-status-view-unity-validation.json').write_bytes(encode(receipt))
    print('Authenticated actual status validation:', len(results), 'cases', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--workspace', type=Path)
    parser.add_argument('--previous-work', type=Path, help='Authenticate and reuse a previous terminal status validation in the same owned workspace.')
    parser.add_argument('--check', type=Path)
    args = parser.parse_args()
    if args.check:
        finish(args.work.resolve(), args.check.resolve())
    else:
        prepare(args.work.resolve(), args.workspace.resolve(), args.previous_work.resolve() if args.previous_work else None)
