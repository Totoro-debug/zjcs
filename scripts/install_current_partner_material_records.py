"""Install the staged current partner material records and validated image bindings."""
from official_source import current_version
import argparse
import copy
import json
from pathlib import Path
import re
import subprocess

from official_apk import ROOT
from refresh_current_battle_bgm_assets import sha, encode


RECEIPT = 'assets/reference/battle-animation/current-partner-material-records-source-manifest.json'
PREFIX = 'unity/Assets/Official/Combat/NativePartners/'


def install(work, workspace):
    work, workspace = work.resolve(), workspace.resolve()
    assert work.is_relative_to(ROOT / 'output/validation') and workspace.parent == ROOT / 'output/validation'
    assert not (ROOT / RECEIPT).exists()
    plan_path = work / 'current-partner-material-records-plan.json'
    plan = json.loads(plan_path.read_bytes())
    assert plan['manifest'] == current_version() and not plan['pending']
    result_path = workspace / 'texture-result.json'
    result = json.loads(result_path.read_bytes())
    terminal_path = workspace / 'texture-exit.json'
    terminal = json.loads(terminal_path.read_bytes())
    assert result['completed'] and result['native_pixel_hashes'] and result['gpu_rendered'] and terminal['exit_code'] == 0
    assert result['plan_sha256'] == sha(plan_path.read_bytes())
    project = workspace / 'texture-unity'
    assert Path(terminal['project']).resolve() == project
    fixture = 'scripts/fixtures/current_partner_material_texture_validation.cs'
    assert (ROOT / fixture).read_bytes() == (project / 'Assets/Editor/CurrentPartnerMaterialTextureValidation.cs').read_bytes()
    image = workspace / 'current-partner-textures.png'
    assert image.stat().st_size > 1000
    outputs = copy.deepcopy(plan['outputs'])
    by_path = {row['path']: row for row in outputs}
    metadata = {}
    assert result['textures'] == len(plan['required_dependencies']) == 8
    for dependency in plan['required_dependencies']:
        path = dependency['path']
        target = project / Path(path).relative_to('unity')
        assert sha(target.read_bytes()) == by_path[path]['sha256']
        raw = target.with_name(target.name + '.meta').read_bytes()
        original = (work / 'staged' / (path + '.meta')).read_bytes()
        assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', raw)[1] == re.search(rb'(?m)^guid: ([a-f0-9]{32})', original)[1]
        metadata[path + '.meta'] = raw
        by_path[path + '.meta']['sha256'] = by_path[path]['meta_sha256'] = sha(raw)
        for consumer in dependency['consumers']:
            rows = json.loads((work / 'staged' / consumer).read_bytes())
            assert any(texture['file'] == path.removeprefix(PREFIX)
                for row in rows for texture in row['textures'] + row['runtimeTextures']), ('Current image binding absent', consumer, path)
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    for path, digest in plan['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, ('Partner material input changed', path)
    for row in outputs:
        path = row['path']
        assert path not in dirty, ('Concurrent partner material edit', path)
        if row['previous_sha256'] is None:
            assert not (ROOT / path).exists(), path
        else:
            assert sha((ROOT / path).read_bytes()) == row['previous_sha256'], path
            assert sha((ROOT / (path + '.meta')).read_bytes()) == row['meta_sha256'], path
        payload = metadata[path] if path in metadata else (work / 'staged' / path).read_bytes()
        assert sha(payload) == row['sha256'], path
    changed = [row for row in outputs if row['sha256'] != row['previous_sha256']]
    backup = work / 'installed-preimages'
    assert not (backup / 'completed.json').exists()
    for row in changed:
        if row['previous_sha256'] is None:
            continue
        target = backup / row['path']
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / row['path']).read_bytes())
        assert sha(target.read_bytes()) == row['previous_sha256']
    (backup / 'completed.json').write_bytes(encode(dict(resources=changed)))
    for row in changed:
        path = row['path']
        target = ROOT / path
        if row['previous_sha256'] is None:
            assert not target.exists()
        else:
            assert sha(target.read_bytes()) == row['previous_sha256']
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(metadata[path] if path in metadata else (work / 'staged' / path).read_bytes())
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256'], row['path']
    proof = dict(plan, outputs=outputs, validation=dict(completed=True, textures=result['textures'],
        native_pixel_hashes=True, gpu_rendered=True,
        files=[dict(path=p.relative_to(ROOT).as_posix(), sha256=sha(p.read_bytes())) for p in (result_path, terminal_path, image)],
        fixture=dict(path=fixture, sha256=sha((ROOT / fixture).read_bytes())),
        imported_metadata='Use the actual validated Unity TextureImporter output with the same required dependency GUID and current native sampling settings.'))
    proof['inputs'] = dict(plan['inputs'], **{'scripts/install_current_partner_material_records.py': sha(Path(__file__).read_bytes())})
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Installed current partner material records/dependencies:', len(outputs), 'changed:', len(changed), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--workspace', type=Path, required=True)
    args = parser.parse_args()
    install(args.work, args.workspace)
