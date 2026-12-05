"""Exercise staged changed-format repair windows in an existing owned Unity cache."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

from official_source import ROOT
from prepare_current_partner_native import documents
from validation_workspace import require_temporary_unity_project


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def prepare(work, project):
    assert work.parent == ROOT / 'output/validation'
    for owner in (work, project.parent):
        marker = json.loads((owner / '.zjcs-validation.json').read_bytes())
        assert Path(marker['repository']).resolve() == ROOT
        os.utime(owner, None)
    project = require_temporary_unity_project(project)
    assert not (project / 'Temp/UnityLockfile').exists(), 'Stop the owned Unity editor before changing its validation inputs'
    plan_path = work / 'home-repair-window-plan.json'
    plan = json.loads(plan_path.read_bytes())
    roots = plan['outputs'] + plan['pending']
    assert plan['windows'] and len(roots) == 3 and all(row.get('sha256') for row in roots)
    assert sum(row['format_change'] for row in roots) == 2
    staged = {row['path']: work / 'staged' / row['path'] for row in roots + plan['required_outputs']}
    expected = {row['path']: row['sha256'] for row in roots + plan['required_outputs']}
    for path, target in staged.items(): assert sha(target.read_bytes()) == expected[path]
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, copied = {}, {}

    def source(path):
        if path in staged: return staged[path].read_bytes()
        if path in dirty:
            assert path == 'unity/Assets/Game/Runtime/Official/HomeUI/OfficialHomeRepairAssetCatalog.cs', ('Concurrent validation dependency edit', path)
            baseline = subprocess.check_output(['git', 'show', 'HEAD:' + path], cwd=ROOT)
            assert baseline.count(b'884_156692') == 1
            expected = baseline.replace(b'884_156692', b'911_156995')
            assert (ROOT / path).read_bytes().replace(b'\r\n', b'\n') == expected.replace(b'\r\n', b'\n')
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    def copy(path, raw):
        relative = Path(path).relative_to('unity')
        target = project / relative
        if target.exists() and target.read_bytes() != raw:
            backup = work / 'validation-preimages' / relative
            if not backup.exists():
                backup.parent.mkdir(parents=True, exist_ok=True)
                backup.write_bytes(target.read_bytes())
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        copied[path] = sha(raw)

    tracked = subprocess.check_output(['git', 'ls-files', '-z', '--', 'unity/Assets'], cwd=ROOT).decode().split('\0')
    metas = [path for path in tracked if path.endswith('.meta') and (ROOT / path).exists()]

    def metadata(path):
        raw = (ROOT / path).read_bytes()
        match = re.search(rb'(?m)^guid: ([a-f0-9]{32})', raw)
        return (match[1].decode(), path[:-5]) if match else None

    by_guid = {}
    with ThreadPoolExecutor(max_workers=16) as pool:
        for row in pool.map(metadata, metas):
            if row: by_guid.setdefault(row[0], []).append(row[1])
    for path in staged:
        if not path.endswith('.meta'): continue
        match = re.search(rb'(?m)^guid: ([a-f0-9]{32})', staged[path].read_bytes())
        if match: by_guid.setdefault(match[1].decode(), []).append(path[:-5])
    # Package script/shader GUIDs are supplied by the already imported packages.
    package_guids = set()
    for parent in (project / 'Packages', project / 'Library/PackageCache'):
        for meta in parent.rglob('*.meta'):
            match = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta.read_bytes())
            if match: package_guids.add(match[1].decode())
    mask_catalog_path = 'unity/Assets/Game/Resources/Partners/OfficialPartnerFriendshipWindowAssetCatalog.asset'
    mask_catalog = next(iter(documents(source(mask_catalog_path).decode('utf-8-sig')).values()))['MonoBehaviour']
    mask_paths = {}
    for field in ('blurMaskPrefab', 'blurMaterial'):
        candidates = by_guid[mask_catalog[field]['guid']]
        assert len(candidates) == 1, (field, candidates)
        mask_paths[field] = candidates[0]
    pending = [row['path'] for row in roots] + list(mask_paths.values()) + [
        'unity/Assets/Game/Resources/Home/OfficialHomeRepairAssetCatalog.asset',
        # TMP's temporary dynamic font selects this shader by name rather
        # than a serialized GUID; its textual includes belong in the closure.
        'unity/Assets/TextMesh Pro/Shaders/TMP_SDF-Mobile.shader',
        'unity/Assets/Official/World/Map/13/NativePipeline/UniversalRenderPipeline.asset']
    visited = set()
    while pending:
        path = pending.pop()
        if path in visited: continue
        visited.add(path)
        raw = source(path)
        copy(path, raw)
        copy(path + '.meta', source(path + '.meta'))
        if Path(path).suffix in ('.shader', '.cginc', '.hlsl'):
            for include in re.findall(rb'(?m)^\s*#\s*(?:include|include_with_pragmas)\s*["<]([^">]+)[">]', raw):
                name = include.decode()
                candidate = ROOT / 'unity' / name if name.startswith(('Assets/', 'Packages/')) else (ROOT / path).parent / name
                candidate = candidate.resolve()
                if candidate.is_file() and candidate.is_relative_to(ROOT / 'unity/Assets'):
                    pending.append(candidate.relative_to(ROOT).as_posix())
        if raw.lstrip(b'\xef\xbb\xbf').startswith(b'%YAML'):
            for guid in set(re.findall(rb'guid: ([a-f0-9]{32})', raw)):
                value = guid.decode()
                if value.startswith('0000000000000000'): continue
                candidates = by_guid.get(value, [])
                if not candidates:
                    assert value in package_guids, ('Missing actual validation dependency', path, value)
                    continue
                preferred = [p for p in candidates if p in staged or p in plan['inputs']]
                if len(candidates) > 1 and not preferred:
                    assert len({sha(source(p)) for p in candidates}) == 1, ('Ambiguous validation GUID', value, candidates)
                pending.append(sorted(preferred or candidates)[0])
    for row in plan['required_outputs']:
        copy(row['path'], source(row['path']))
    # Refresh the exact serialized component ports and the actual window host.
    code_paths = [p for p in plan['inputs'] if p.startswith('unity/Assets/') and p.endswith('.cs')]
    code_paths += [
        'unity/Assets/Game/Runtime/Offline/HomeUI/OfflineHomeRepairWindows.cs',
        'unity/Assets/Game/Runtime/Official/HomeUI/OfficialHomeRepairAssetCatalog.cs']
    for path in sorted(set(code_paths)):
        copy(path, source(path))
        copy(path + '.meta', source(path + '.meta'))
    font_path = 'unity/Assets/Official/World/Map/12/UI/Team/FZY4K.ttf'
    raw = source(font_path)
    font = project / 'Assets/Resources/HomeValidationFont.ttf'
    font.parent.mkdir(parents=True, exist_ok=True)
    font.write_bytes(raw)
    path = 'unity/Assets/Official/Partners/partner-property-ui.json'
    copy(path, source(path))
    copy(path + '.meta', source(path + '.meta'))
    fixture_path = 'scripts/fixtures/home_repair_native_validation.cs'
    text = source(fixture_path).decode('utf-8-sig')
    text = text.replace('HomeRepairNativeValidation', 'CurrentHomeRepairWindowValidation')
    text = text.replace('HomeRepairNativeRunner', 'CurrentHomeRepairWindowRunner')
    text = text.replace('"HomeRepairNative"', '"CurrentHomeRepairWindow"')
    text = text.replace('"HomeRepairDeadline"', '"CurrentHomeRepairWindowDeadline"')
    finish = '        SessionState.SetBool("CurrentHomeRepairWindow", false);'
    assert text.count(finish) == 1
    text = text.replace(finish, finish + '''
        File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_HOME_REPAIR_RESULT_DIR"),
            "current-home-repair-window-result.json"), error == null ? "{\\"passed\\":true}" : "{\\"passed\\":false}");''')
    text = text.replace('Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), name)',
        'Path.Combine(Environment.GetEnvironmentVariable("ZJCS_HOME_REPAIR_RESULT_DIR"), name)')
    # Bootstrap only the actual shared mask and blur material used by this
    # fixture; the friendship window and its unrelated font cache are unused.
    old_mask = '        var masks = OfficialPartnerFriendshipWindowAssetCatalog.LoadDefault();\n        blurMaterial = new Material(masks.BlurMaterial);'
    assert text.count(old_mask) == 1
    text = text.replace(old_mask,
        '        var maskPrefab = AssetDatabase.LoadAssetAtPath<GameObject>("' + mask_paths['blurMaskPrefab'].removeprefix('unity/') + '");\n'
        '        blurMaterial = new Material(AssetDatabase.LoadAssetAtPath<Material>("' + mask_paths['blurMaterial'].removeprefix('unity/') + '"));')
    text = text.replace('            masks.BlurMaskPrefab, this, this,', '            maskPrefab, this, this,')
    text = text.replace('yield return new WaitForSeconds(0.6f);', 'yield return WaitForPopupReady();')
    check = '    private IEnumerator Check()'
    assert text.count(check) == 1
    text = text.replace(check, '''    private IEnumerator WaitForPopupReady()
    {
        float deadline = Time.realtimeSinceStartup + 20f;
        var popup = active.GetComponent<WorldPopupWindow>();
        while (popup.State != WorldPopupWindow.EState.Show && Time.realtimeSinceStartup < deadline)
            yield return null;
        Debug.Log("CURRENT_REPAIR_POPUP: active=" + active.activeInHierarchy + " state=" + popup.State
            + " show=" + popup.mShowClip + " hide=" + popup.mHideClip + " time=" + Time.time);
        Require(popup.State == WorldPopupWindow.EState.Show, "current native popup reaches its show state");
        // The original mask only closes after half a second of visible time.
        yield return new WaitForSeconds(0.55f);
    }
''' + check)
    capture = '    private void Capture(string name)\n    {\n        Canvas.ForceUpdateCanvases();\n        cameraUi.Render();'
    assert text.count(capture) == 1
    text = text.replace(capture, '''    private void Capture(string name)
    {
        Canvas.ForceUpdateCanvases();
        foreach (var label in active.GetComponentsInChildren<TMP_Text>())
        {
            label.ForceMeshUpdate();
            Debug.Log("CURRENT_REPAIR_TEXT: " + label.text + " vertices=" + label.mesh.vertexCount
                + " alpha=" + label.color.a + " shader=" + label.fontSharedMaterial.shader.name);
        }
        cameraUi.Render();''')
    folder = project / 'Assets/CurrentHomeRepairWindowValidation'
    folder.mkdir(exist_ok=True)
    fixture = folder / 'CurrentHomeRepairWindowValidation.cs'
    fixture.write_text(text, encoding='utf8')
    references = ['Unity.ugui', 'Unity.TextMeshPro', 'Zjcs.Official.HomeUI', 'Zjcs.Offline.HomeUI',
        'Zjcs.Offline.ProfessionUI', 'Zjcs.Official.ProfessionUI', 'Zjcs.Official.TeamUI',
        'Zjcs.Official.WorldUI', 'Zjcs.Official.World.NativeText', 'Zjcs.Official.World.NativeLabelUI',
        'Zjcs.Offline.PartnersUI', 'Zjcs.Presentation.World', 'Coffee.UIParticle',
        'Unity.RenderPipelines.Core.Runtime', 'Unity.RenderPipelines.Universal.Runtime', 'spine-unity', 'spine-csharp']
    (folder / 'Zjcs.CurrentHomeRepairWindowValidation.asmdef').write_text(json.dumps(dict(
        name='Zjcs.CurrentHomeRepairWindowValidation', references=references, includePlatforms=['Editor']), indent=2) + '\n', encoding='utf8')
    inputs[Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__).read_bytes())
    proof = dict(manifest=plan['manifest'], plan_sha256=sha(plan_path.read_bytes()), inputs=inputs,
        copied=copied, fixture_sha256=sha(fixture.read_bytes()), project=project.relative_to(ROOT).as_posix(),
        scope='Actual changed-format original repair and repaired notification windows: complete native fields, removed bloom components, retained event-to-clip adaptation, simulated pointer, cost failure/success order, build/mask/close variants, airship skeleton and income rows. Current same-format data is consumed only as this flow requires. No user saves or real input.')
    (work / 'current-home-repair-window-validation-inputs.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Prepared current home repair window validation; assets:', len(visited), 'project:', project, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--project', required=True, type=Path)
    args = parser.parse_args()
    prepare(args.work.resolve(), args.project.resolve())
