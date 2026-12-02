"""Overlay staged partner packets on an owned committed source snapshot."""
import argparse
import hashlib
import json
from pathlib import Path

from official_apk import ROOT
from refresh_current_battle_bgm_assets import encode, sha


def prepare(work, workspace, refresh=False):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert workspace.parent.resolve() == (ROOT / 'output/validation').resolve()
    marker = json.loads((workspace / '.zjcs-validation.json').read_text('utf-8-sig'))
    assert marker['ownerThreadId'] == '01a2310b-1688-7a31-a516-b738124c7d53'
    snapshot = json.loads((workspace / 'committed-source-snapshot.json').read_bytes())
    assert all(r['size'] >= 0 for r in snapshot['files'].values())
    source = workspace / 'source'
    assert all((source / path).is_file() for path in snapshot['files'])
    plan_path = work / 'current-partner-detail-format-change-plan.json'
    plan_raw = plan_path.read_bytes()
    plan = json.loads(plan_raw)
    assert plan['validation_required'] and not plan['installed'] and plan['outputs']
    for path, digest in plan['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    overlay_path = workspace / 'partner-packet-validation-overlay.json'
    previous_overlay = None
    if refresh:
        previous_overlay = json.loads(overlay_path.read_bytes())
        exit_record = json.loads((workspace / 'partner-packet-unity-exit.json').read_text('utf-8-sig'))
        assert exit_record['exit_code'] == 1
        assert Path(exit_record['project']).resolve() == (source / 'unity').resolve()
        selection_path = 'assets/reference/current-partner-detail-selected-packets-source-manifest.json'
        selection_raw = (ROOT / selection_path).read_bytes()
        assert sha(selection_raw) == plan['inputs'][selection_path]
        selected = {row['path']: row for row in json.loads(selection_raw)['outputs']}
        restored = {}
        for path, record in previous_overlay['originals'].items():
            assert sha((source / path).read_bytes()) in (record['sha256'], record['previous_sha256']), path
            raw, meta = (ROOT / path).read_bytes(), (ROOT / (path + '.meta')).read_bytes()
            expected = selected[path]['sha256'] if path in selected else record['previous_sha256']
            assert sha(raw) == expected and sha(meta) == record['meta_sha256'], path
            restored[path] = (raw, meta)
        for path, (raw, meta) in restored.items():
            (source / path).write_bytes(raw)
            (source / (path + '.meta')).write_bytes(meta)
        attempt = 1
        while (workspace / ('partner-packet-attempt' + str(attempt))).exists():
            attempt += 1
        evidence = workspace / ('partner-packet-attempt' + str(attempt))
        evidence.mkdir()
        for filename in ['partner-packet-unity.log', 'partner-packet-unity-result.json', 'partner-packet-unity-exit.json',
                'partner-packet-input.json', 'partner-packet-validation-overlay.json']:
            path = workspace / filename
            if path.exists():
                path.rename(evidence / filename)
        for path in workspace.glob('partner-all-model-*.png'):
            path.rename(evidence / path.name)
    else:
        assert not overlay_path.exists()
    # Git stores LF for some inputs whose runtime hash catalogs were generated
    # from CRLF working bytes. Preserve only demonstrably identical text content.
    text_suffixes = {'.json', '.txt', '.yaml', '.meta', '.cs', '.asmdef', '.asmref', '.prefab', '.unity',
        '.asset', '.mat', '.anim', '.controller', '.overrideController', '.shader', '.hlsl', '.cginc'}
    newline_inputs = dict(previous_overlay['newline_inputs']) if previous_overlay else {}
    for ordinal, path in enumerate(snapshot['files'] if previous_overlay is None else []):
        if Path(path).suffix not in text_suffixes:
            continue
        main, target = ROOT / path, source / path
        if not main.is_file():
            continue
        a, b = target.read_bytes(), main.read_bytes()
        if a != b and b'\0' not in a[:4096] and a.replace(b'\r\n', b'\n') == b.replace(b'\r\n', b'\n'):
            target.write_bytes(b)
            newline_inputs[path] = sha(b)
        if ordinal % 30000 == 0:
            print('Preserved verified working newline conventions:', ordinal, len(newline_inputs), flush=True)
    runtime_inputs = {}
    runtime_path = 'unity/Assets/Game/Runtime/Offline/ProfessionUI/ProfessionNativePhysicsAnimation.cs'
    runtime_raw = (ROOT / runtime_path).read_bytes()
    before = (source / runtime_path).read_bytes()
    previous_runtime = previous_overlay.get('runtime_inputs', {}) if previous_overlay else {}
    old_oid = snapshot['files'][runtime_path]['oid']
    if runtime_path in previous_runtime:
        assert sha(before) == previous_runtime[runtime_path]['sha256']
    else:
        def original_blob(payload):
            return hashlib.sha1(b'blob ' + str(len(payload)).encode() + b'\0' + payload).hexdigest()
        assert old_oid in (original_blob(before), original_blob(before.replace(b'\r\n', b'\n')))
    if runtime_raw != before or runtime_path in previous_runtime:
        runtime_inputs[runtime_path] = dict(sha256=sha(runtime_raw), original_oid=old_oid)
        (source / runtime_path).write_bytes(runtime_raw)
    rows = []
    originals = {}
    for row in plan['outputs']:
        path = row['path']
        raw, meta = (ROOT / path).read_bytes(), (ROOT / (path + '.meta')).read_bytes()
        assert sha(raw) == row['previous_sha256'] and sha(meta) == row['meta_sha256']
        assert (source / path).read_bytes() == raw
        payload = (ROOT / row['staged']).read_bytes()
        assert sha(payload) == row['sha256']
        originals[path] = dict(previous_sha256=sha(raw), sha256=sha(payload), meta_sha256=sha(meta))
        (source / path).write_bytes(payload)
        (source / (path + '.meta')).write_bytes(meta)
        wrapper = row['wrapper_path']
        for relative in (wrapper, wrapper + '.meta'):
            before, after = (source / relative).read_bytes(), (ROOT / relative).read_bytes()
            assert before.replace(b'\r\n', b'\n') == after.replace(b'\r\n', b'\n'), relative
            (source / relative).write_bytes(after)
        rows.append(dict(wrapper_asset_path=wrapper.removeprefix('unity/'), path=path,
            sha256=row['sha256'], npc_id=row['npc_id']))
    history = json.loads((ROOT / 'assets/reference/partner-detail-actor-native-source-manifest.json').read_bytes())
    npc_ids = {npc for row in plan['outputs'] for npc in row['actor']['npcIds']}
    selected_ids = sorted(row['npcId'] for row in history['actor_data']['model_templates'] if row['npcId'] in npc_ids)
    assert len(selected_ids) == len(set(selected_ids)) and selected_ids
    original = ROOT / 'scripts/fixtures/partner_all_detail_actor_render_validation.cs'
    code = original.read_text('utf-8').replace('\r\n', '\n')
    code = code.replace('PartnerAllDetailActorRenderValidation', 'CurrentPartnerDetailPacketFormatValidation')
    code = code.replace('PartnerAllDetailActorRenderRunner', 'CurrentPartnerDetailPacketFormatRunner')
    old = ('        typeof(PartnerPanelHostValidation).GetMethod("SetGameViewSize", BindingFlags.Static | BindingFlags.NonPublic)\n'
        '            .Invoke(null, new object[] { 450, 800 });\n')
    assert code.count(old) == 1
    code = code.replace(old, '')
    old = ('        float deadline = Time.realtimeSinceStartup + 10;\n'
        '        while ((Screen.width != 450 || Screen.height != 800) && Time.realtimeSinceStartup < deadline) yield return null;\n'
        '        Require(Screen.width == 450 && Screen.height == 800, "Original portrait viewport");\n')
    assert code.count(old) == 1
    code = code.replace(old, '')
    old = '        SessionState.SetBool(Key, false);\n'
    assert code.count(old) == 1
    code = code.replace(old, old + '        error = CurrentPartnerDetailPacketFormatEvidence.Finish(error);\n')
    old = '                    CheckSeparatorParents(native.Graphic);\n'
    assert code.count(old) == 1
    code = code.replace(old, old + '                    CurrentPartnerDetailPacketFormatEvidence.CheckModel(model, id);\n')
    assert 'SetGameViewSize' not in code and '.Show(' not in code and '.Focus(' not in code
    targets = {
        'unity/Assets/Editor/CurrentPartnerDetailPacketFormatValidation.cs': code.encode(),
        'unity/Assets/Editor/CurrentPartnerDetailPacketFormatEvidence.cs': (ROOT / 'scripts/fixtures/current_partner_detail_packet_format_evidence.cs').read_bytes(),
    }
    overlays = {}
    for path, raw in targets.items():
        target = source / path
        if target.exists():
            assert previous_overlay is not None and sha(target.read_bytes()) == previous_overlay['overlays'][path]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        overlays[path] = sha(raw)
    additional = list(previous_overlay['additional_inputs']) if previous_overlay else []
    # A committed equipment window currently references this existing shared
    # working class. Preserve its actual implementation, never a test stub.
    for path in ('unity/Assets/Game/Runtime/Official/EquipmentUI/EquipmentIconAssets.cs',
            'unity/Assets/Game/Runtime/Official/EquipmentUI/EquipmentIconAssets.cs.meta'):
        if not (source / path).exists():
            raw = (ROOT / path).read_bytes()
            (source / path).parent.mkdir(parents=True, exist_ok=True)
            (source / path).write_bytes(raw)
            additional.append(dict(path=path, sha256=sha(raw), origin='Existing shared working implementation needed by committed equipment window'))
    (workspace / 'partner-packet-input.json').write_bytes(encode(dict(plan_sha256=sha(plan_raw), rows=rows, model_ids=selected_ids)))
    result = dict(plan_path=plan_path.relative_to(ROOT).as_posix(), plan_sha256=sha(plan_raw),
        snapshot_commit=snapshot['commit'], originals=originals, newline_inputs=newline_inputs,
        fixture_inputs={original.relative_to(ROOT).as_posix(): sha(original.read_bytes()),
            'scripts/fixtures/current_partner_detail_packet_format_evidence.cs': sha((ROOT / 'scripts/fixtures/current_partner_detail_packet_format_evidence.cs').read_bytes()),
            'scripts/prepare_current_partner_detail_format_validation.py': sha(Path(__file__).read_bytes())},
        overlays=overlays, additional_inputs=additional, runtime_inputs=runtime_inputs,
        adaptations='Reuse the real original-prefab/High-texture renderer; remove GameView creation/activation and physical Screen-size checks, retain the real 450x800 camera render target. Add exact staged-payload coverage and animation/constraint/geometry checks. No real input or saves used.')
    (workspace / 'partner-packet-validation-overlay.json').write_bytes(encode(result))
    print('Prepared staged packets:', len(rows), 'affected original models:', len(selected_ids), flush=True)


def finish(work, workspace):
    overlay = json.loads((workspace / 'partner-packet-validation-overlay.json').read_bytes())
    plan_raw = (ROOT / overlay['plan_path']).read_bytes()
    assert sha(plan_raw) == overlay['plan_sha256']
    plan = json.loads(plan_raw)
    result = json.loads((workspace / 'partner-packet-unity-result.json').read_bytes())
    exit_record = json.loads((workspace / 'partner-packet-unity-exit.json').read_bytes())
    expected_project = (workspace / 'source/unity').resolve()
    assert exit_record['exit_code'] == 0 and Path(exit_record['project']).resolve() == expected_project
    assert result['completed'] and result['plan_sha256'] == sha(plan_raw)
    expected_wrappers = {r['wrapper_path'].removeprefix('unity/') for r in plan['outputs']}
    assert set(result['packets']) == expected_wrappers
    fixture_input = json.loads((workspace / 'partner-packet-input.json').read_bytes())
    assert set(result['models']) == set(fixture_input['model_ids'])
    source = workspace / 'source'
    for path, digest in overlay['overlays'].items():
        assert sha((source / path).read_bytes()) == digest, path
    for row in overlay['additional_inputs']:
        assert sha((source / row['path']).read_bytes()) == row['sha256'], row['path']
    for path, record in overlay.get('runtime_inputs', {}).items():
        assert sha((source / path).read_bytes()) == sha((ROOT / path).read_bytes()) == record['sha256'], path
    for path, digest in overlay['fixture_inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    snapshot = json.loads((workspace / 'committed-source-snapshot.json').read_bytes())
    assert all((source / path).is_file() for path in snapshot['files'])
    checked = 0
    for path, record in snapshot['files'].items():
        if path.startswith(('unity/Assets/Game/', 'unity/Assets/Spine/')) and Path(path).suffix in ('.cs', '.asmdef', '.asmref'):
            raw = (source / path).read_bytes()
            def blob(payload):
                return hashlib.sha1(b'blob ' + str(len(payload)).encode() + b'\0' + payload).hexdigest()
            if path in overlay.get('runtime_inputs', {}):
                assert record['oid'] == overlay['runtime_inputs'][path]['original_oid'], path
            else:
                assert record['oid'] in (blob(raw), blob(raw.replace(b'\r\n', b'\n'))), path
            checked += 1
    for row in plan['outputs']:
        assert sha((source / row['path']).read_bytes()) == row['sha256']
        assert sha((source / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    screenshots = []
    for npc in result['models']:
        path = workspace / ('partner-all-model-' + str(npc) + '.png')
        raw = path.read_bytes()
        assert raw.startswith(b'\x89PNG\r\n\x1a\n') and len(raw) > 100
        screenshots.append(dict(path=path.relative_to(ROOT).as_posix(), sha256=sha(raw)))
    receipt = dict(completed=True, plan_sha256=sha(plan_raw), workspace=workspace.relative_to(ROOT).as_posix(),
        snapshot_commit=snapshot['commit'], checked_game_source_files=checked,
        result=result, exit=exit_record, screenshots=screenshots, overlay=overlay,
        operation='Actual original prefab/High-texture Play Mode validation of every staged packet and affected model, animation parsing/sampling, finite constraints and meshes, actual camera captures, close and texture release. Source snapshot and owned overlays authenticated. Visual review of actual captures is required separately before installation.')
    (work / 'current-partner-detail-format-unity-validation.json').write_bytes(encode(receipt))
    print('Authenticated changed-format runtime validation:', len(result['packets']), 'packets,', len(result['models']), 'models', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--workspace', required=True, type=Path)
    parser.add_argument('--finish', action='store_true')
    parser.add_argument('--refresh', action='store_true')
    args = parser.parse_args()
    if args.finish:
        finish(args.work.resolve(), args.workspace.resolve())
    else:
        prepare(args.work.resolve(), args.workspace.resolve(), args.refresh)
