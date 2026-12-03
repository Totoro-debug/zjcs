"""Validate staged official partner prefab removals in an owned isolated project."""
import argparse
import hashlib
import json
from pathlib import Path
import uuid

from official_apk import ROOT
from refresh_current_battle_bgm_assets import encode, sha

PLAN = 'current-partner-detail-prefab-format-change-plan.json'


def prepare(work, workspace, retry=False):
    assert workspace.parent.resolve() == (ROOT / 'output/validation').resolve()
    marker = json.loads((workspace / '.zjcs-validation.json').read_text('utf-8-sig'))
    assert marker['ownerThreadId'] == '01a2310b-1688-7a31-a516-b738124c7d53'
    source = workspace / 'source'
    prior_attempt = None
    if retry:
        pointer = json.loads((work / 'partner-prefab-validation-workspace.json').read_bytes())
        assert Path(pointer['workspace']).resolve() == workspace
        previous_check = Path(pointer['check']).resolve()
        assert previous_check.parent == workspace
        prior_attempt = json.loads((previous_check / 'overlay.json').read_bytes())
        failed = json.loads((previous_check / 'exit.json').read_text('utf-8-sig'))
        assert Path(failed['project']).resolve() == (source / 'unity').resolve()
        previous_result = json.loads((previous_check / 'result.json').read_bytes())
        if failed['exit_code'] == 1:
            assert not previous_result['completed']
        else:
            assert failed['exit_code'] == 0 and previous_result['completed']
            review = json.loads((work / 'current-partner-detail-prefab-unity-validation.json').read_bytes())
            assert review['completed'] and not review['visual_review']['completed']
            assert review['plan_sha256'] == prior_attempt['plan_sha256']
    previous_exit = json.loads((workspace / 'partner-packet-unity-exit.json').read_text('utf-8-sig'))
    assert previous_exit['exit_code'] == 0 and Path(previous_exit['project']).resolve() == (source / 'unity').resolve()
    assert json.loads((workspace / 'partner-packet-unity-result.json').read_bytes())['completed']
    snapshot = json.loads((workspace / 'committed-source-snapshot.json').read_bytes())
    assert all((source / p).is_file() for p in snapshot['files'])
    prior_raw = (workspace / 'partner-packet-validation-overlay.json').read_bytes()
    prior = json.loads(prior_raw)
    for path, row in prior['runtime_inputs'].items():
        assert sha((source / path).read_bytes()) == row['sha256']
    for row in prior['additional_inputs']:
        assert sha((source / row['path']).read_bytes()) == row['sha256']
    plan_raw = (work / PLAN).read_bytes()
    plan = json.loads(plan_raw)
    assert plan['validation_required'] and not plan['installed']
    if prior_attempt:
        assert prior_attempt['plan_sha256'] == sha(plan_raw)
    for path, digest in plan['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    check = workspace / ('partner-prefab-check-' + uuid.uuid4().hex)
    check.mkdir()
    originals, prefabs, selection = {}, [], []
    history = json.loads((ROOT / 'assets/reference/partner-detail-actor-native-source-manifest.json').read_bytes())
    model_ids = {r['name']: r['npcId'] for r in history['actor_data']['model_templates']}
    for row in plan['outputs']:
        path = row['path']
        raw, old = (ROOT / path).read_bytes(), (source / path).read_bytes()
        assert sha(raw) == row['previous_sha256'], path
        if prior_attempt:
            assert sha(old) == row['sha256'], path
        else:
            assert old.replace(b'\r\n', b'\n') == raw.replace(b'\r\n', b'\n'), path
        meta = (ROOT / (path + '.meta')).read_bytes()
        assert sha(meta) == row['meta_sha256']
        assert (source / (path + '.meta')).read_bytes().replace(b'\r\n', b'\n') == meta.replace(b'\r\n', b'\n')
        payload = (ROOT / row['staged']).read_bytes()
        assert sha(payload) == row['sha256']
        originals[path] = prior_attempt['originals'][path] if prior_attempt else dict(
            previous_sha256=sha(old), sha256=sha(payload), meta_sha256=sha(meta))
        (source / path).write_bytes(payload)
        (source / (path + '.meta')).write_bytes(meta)
        prefabs.append(dict(path=path.removeprefix('unity/'), sha256=sha(payload), removed_type=row['removed']['type']))
        mode = 'live' if row['name'].startswith('NpcDetailLiveItem_') else 'model'
        npc = model_ids[row['name']] if mode == 'model' else int(row['name'].rsplit('_', 1)[-1])
        selection.append(mode + ':' + str(npc))
    fixture_path = 'scripts/fixtures/partner_all_detail_actor_render_validation.cs'
    fixture = (ROOT / fixture_path).read_text('utf-8-sig')
    fixture = fixture.replace('PartnerAllDetailActorRender', 'CurrentPartnerDetailPrefabFormat')
    remove = '        typeof(PartnerPanelHostValidation).GetMethod("SetGameViewSize", BindingFlags.Static | BindingFlags.NonPublic)\n            .Invoke(null, new object[] { 450, 800 });\n'
    assert remove in fixture
    fixture = fixture.replace(remove, '')
    remove = '        float deadline = Time.realtimeSinceStartup + 10;\n        while ((Screen.width != 450 || Screen.height != 800) && Time.realtimeSinceStartup < deadline) yield return null;\n        Require(Screen.width == 450 && Screen.height == 800, "Original portrait viewport");\n'
    assert remove in fixture
    fixture = fixture.replace(remove, '')
    fixture = fixture.replace('        SessionState.SetBool(Key, false);', '        SessionState.SetBool(Key, false);\n        error = CurrentPartnerDetailPrefabFormatEvidence.Finish(error);')
    fixture = fixture.replace('var model = InstantiateInactive(assets.LoadPrefab(path), canvas.transform);', 'var modelPrefab = assets.LoadPrefab(path);\n                var model = InstantiateInactive(modelPrefab, canvas.transform);')
    fixture = fixture.replace('                Capture("partner-all-model-"', '                CurrentPartnerDetailPrefabFormatEvidence.Check(model, modelPrefab, "model", id);\n                Capture("partner-all-model-"')
    fixture = fixture.replace('                Capture("partner-all-live-"', '                CurrentPartnerDetailPrefabFormatEvidence.Check(live, prefab, "live", id);\n                Capture("partner-all-live-"')
    # Frame the original full-height live prefab in the synthetic test canvas.
    # Its own RectTransforms and all internal geometry remain original.
    original_live = '                var live = InstantiateInactive(prefab, canvas.transform);'
    assert fixture.count(original_live) == 1
    fixture = fixture.replace(original_live,
        '                var liveStage = new GameObject("Full live preview stage", typeof(RectTransform)).GetComponent<RectTransform>();\n'
        '                liveStage.SetParent(canvas.transform, false);\n'
        '                liveStage.anchorMin = Vector2.zero; liveStage.anchorMax = Vector2.one;\n'
        '                liveStage.offsetMin = liveStage.offsetMax = Vector2.zero;\n'
        '                liveStage.anchoredPosition = Vector2.zero;\n'
        '                var live = InstantiateInactive(prefab, liveStage);')
    fixture = fixture.replace('                live.SetActive(false); Destroy(live); yield return null;',
        '                live.SetActive(false); Destroy(live); Destroy(liveStage.gameObject); yield return null;')
    for capture in ('partner-all-live-', 'partner-all-live-click-'):
        line = '                Capture("' + capture + '" + id + ".png");'
        assert fixture.count(line) == 1
        fixture = fixture.replace(line,
            '                liveStage.anchoredPosition = new Vector2(0, -480);\n' + line + '\n'
            '                liveStage.anchoredPosition = Vector2.zero;\n'
            '                Canvas.ForceUpdateCanvases();')
    fixture = fixture.replace('Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), name)', 'Path.Combine(Environment.GetEnvironmentVariable("ZJCS_PREFAB_VALIDATION_DIR"), name)')
    overlays = {}
    editor = source / 'unity/Assets/Editor'
    editor.mkdir(exist_ok=True)
    for name, payload in [('CurrentPartnerDetailPrefabFormatValidation.cs', fixture.encode()),
            ('CurrentPartnerDetailPrefabFormatEvidence.cs', (ROOT / 'scripts/fixtures/current_partner_detail_prefab_format_evidence.cs').read_bytes())]:
        target = editor / name
        if target.exists():
            assert prior_attempt and sha(target.read_bytes()) == prior_attempt['overlays'][target.relative_to(source).as_posix()]
        else:
            assert prior_attempt is None
        target.write_bytes(payload)
        overlays[target.relative_to(source).as_posix()] = sha(payload)
    input_record = dict(plan_sha256=sha(plan_raw), prefabs=prefabs, selection=selection)
    (check / 'input.json').write_bytes(encode(input_record))
    receipt = dict(workspace=workspace.relative_to(ROOT).as_posix(), check=check.relative_to(ROOT).as_posix(),
        plan_sha256=sha(plan_raw), snapshot_commit=snapshot['commit'], originals=originals, overlays=overlays,
        previous_overlay_sha256=sha(prior_raw), input_sha256=sha((check / 'input.json').read_bytes()),
        fixture_inputs={p: sha((ROOT / p).read_bytes()) for p in [fixture_path,
            'scripts/fixtures/current_partner_detail_prefab_format_evidence.cs', 'scripts/prepare_current_partner_detail_prefab_validation.py']},
        adaptations='Remove foreground GameView sizing and physical-screen assertion; retain fixed camera render target, original mesh/animation/loader/release/live-click assertions; add exact staged prefab and removed component coverage; frame live screenshots using only a temporary synthetic parent offset and restore the original host position before actual pointer hit-testing; no original prefab transform edits; write captures to separate owned directory.')
    if prior_attempt:
        receipt['previous_attempt'] = dict(path=previous_check.relative_to(ROOT).as_posix(), exit_code=failed['exit_code'])
    (check / 'overlay.json').write_bytes(encode(receipt))
    (work / 'partner-prefab-validation-workspace.json').write_bytes(encode(dict(workspace=str(workspace), check=str(check))))
    print('Prepared', len(prefabs), 'staged prefabs:', check, flush=True)


def finish(work, check):
    overlay = json.loads((check / 'overlay.json').read_bytes())
    workspace = ROOT / overlay['workspace']
    source = workspace / 'source'
    plan_raw = (work / PLAN).read_bytes()
    assert sha(plan_raw) == overlay['plan_sha256']
    plan = json.loads(plan_raw)
    prior_raw = (workspace / 'partner-packet-validation-overlay.json').read_bytes()
    assert sha(prior_raw) == overlay['previous_overlay_sha256']
    prior = json.loads(prior_raw)
    snapshot = json.loads((workspace / 'committed-source-snapshot.json').read_bytes())
    def blob(raw):
        return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
    checked = 0
    for path, row in snapshot['files'].items():
        if path.startswith(('unity/Assets/Game/', 'unity/Assets/Spine/')) and path.endswith('.cs'):
            raw = (source / path).read_bytes()
            if path in prior['runtime_inputs']:
                assert sha(raw) == prior['runtime_inputs'][path]['sha256'], path
            else:
                assert row['oid'] in (blob(raw), blob(raw.replace(b'\r\n', b'\n'))), path
            checked += 1
    for row in prior['additional_inputs']:
        assert sha((source / row['path']).read_bytes()) == row['sha256']
    for path, digest in overlay['fixture_inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest
    for path, digest in overlay['overlays'].items():
        assert sha((source / path).read_bytes()) == digest
    for row in plan['outputs']:
        assert sha((source / row['path']).read_bytes()) == row['sha256']
        assert sha((source / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    assert sha((check / 'input.json').read_bytes()) == overlay['input_sha256']
    inputs = json.loads((check / 'input.json').read_bytes())
    result = json.loads((check / 'result.json').read_bytes())
    exit_record = json.loads((check / 'exit.json').read_text('utf-8-sig'))
    assert exit_record['exit_code'] == 0 and Path(exit_record['project']).resolve() == (source / 'unity').resolve()
    assert result['completed'] and result['plan_sha256'] == sha(plan_raw)
    assert set(result['prefabs']) == {r['path'] for r in inputs['prefabs']}
    assert len(result['cases']) == len(set(result['cases'])) == len(plan['outputs'])
    assert set(result['cases']) == set(inputs['selection'])
    screenshots = []
    for case in result['cases']:
        mode, npc = case.split(':')
        names = [f'partner-all-{mode}-{npc}.png']
        if mode == 'live':
            names.append(f'partner-all-live-click-{npc}.png')
        for name in names:
            path = check / name
            raw = path.read_bytes()
            assert raw.startswith(b'\x89PNG\r\n\x1a\n') and len(raw) > 100
            screenshots.append(dict(path=path.relative_to(ROOT).as_posix(), sha256=sha(raw)))
    (work / 'current-partner-detail-prefab-unity-validation.json').write_bytes(encode(dict(
        completed=True, plan_sha256=sha(plan_raw), overlay=overlay, result=result, exit=exit_record,
        checked_game_source_files=checked, screenshots=screenshots,
        operation='Actual complete staged-prefab rendering, animation, live idle/click and texture release; original fixture assertions retained; visual review required separately.')))
    print('Authenticated actual Unity verification:', len(result['prefabs']), 'prefabs', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--workspace', type=Path)
    parser.add_argument('--check', type=Path)
    parser.add_argument('--retry', action='store_true')
    args = parser.parse_args()
    if args.check:
        finish(args.work.resolve(), args.check.resolve())
    else:
        prepare(args.work.resolve(), args.workspace.resolve(), args.retry)
