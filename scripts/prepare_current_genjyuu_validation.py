"""Stage the installed changed-container font in an existing owned isolated Unity project."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re

from official_apk import ROOT
from refresh_current_genjyuu_font import FONT, MATERIAL, ATLAS, RECEIPT
from prepare_current_hud_images_validation import copy_asset_closure


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def prepare(work, project):
    work, project = work.resolve(), project.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert project.name == 'unity-project' and project.parent.parent == work.parent
    assert (work / '.zjcs-validation.json').is_file() and (project.parent / '.zjcs-validation.json').is_file()
    proof = json.loads((ROOT / RECEIPT).read_bytes())
    materials = json.loads((ROOT / 'assets/reference/current-genjyuu-font-material-source-manifest.json').read_bytes())
    inputs = {}

    def copy(path, destination=None):
        raw = path.read_bytes()
        inputs[path.relative_to(ROOT).as_posix()] = sha(raw)
        target = destination or project / path.relative_to(ROOT / 'unity')
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        return target

    required = {FONT, MATERIAL, ATLAS}
    for row in materials['outputs']:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
        for source in row['sources']:
            required.update(r['path'] for r in source['references'])
    for path in required:
        copy(ROOT / path)
        copy(ROOT / (path + '.meta'))
    settings = ROOT / 'unity/Assets/TextMesh Pro/Resources/TMP Settings.asset'
    copied = copy_asset_closure(project, [settings], package_roots=[project / 'Library/PackageCache'])
    for path in copied:
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        meta = Path(str(path) + '.meta')
        if meta.is_file():
            inputs[meta.relative_to(ROOT).as_posix()] = sha(meta.read_bytes())
    for name in ('FontAssetFontService', 'IFontAssetFontService', 'ProfessionImageResourceBridge', 'FontAssetFontConfig'):
        source = ROOT / ('unity/Assets/Game/Runtime/Official/ProfessionUI/' + name + '.cs')
        copy(source, project / 'Assets/Editor/GenJyuuServices' / source.name)
    ttf = work / 'GenJyuuGothic-P-Medium.ttf'
    assert sha(ttf.read_bytes()) == proof['validation_font']['sha256']
    target_font = copy(ttf, project / 'Assets/GenJyuuValidation/GenJyuuGothic-P-Medium.ttf')
    copy(ROOT / 'scripts/fixtures/current_genjyuu_font_validation.cs', project / 'Assets/Editor/CurrentGenJyuuFontValidation.cs')
    config = proof['validation_font']['config']
    fixture = dict(font_path=FONT.removeprefix('unity/'), material_path=MATERIAL.removeprefix('unity/'),
        atlas_path=ATLAS.removeprefix('unity/'), source_font_path=target_font.relative_to(project).as_posix(),
        source_font_sha256=proof['validation_font']['sha256'], font_name='GenJyuuGothic-P-Medium SDF',
        config=config, config_path='Assets/TextMesh Pro/RawFonts/FontAssetFontConfig.json')
    # Use the actual selected official config in the common font service.
    from current_native_apk import CurrentNativeApk
    from official_source import OfficialSource
    selected = OfficialSource()
    with CurrentNativeApk(selected.prepared_path / 'native-conversion', selected.version) as apk:
        obj = apk.asset('textmesh_pro_rawfonts_fontassetfontconfig', '/FontAssetFontConfig.json')
        raw = obj.read().m_Script.encode('utf-8', 'surrogateescape')
        assert sha(obj.get_raw_data()) == proof['validation_font']['config_object_sha256']
        assert json.loads(raw)['FontAssetInfoDict'][fixture['font_name']] == config
        (work / 'FontAssetFontConfig.json').write_bytes(raw)
        fixture['config_sha256'] = sha(raw)
    (work / 'genjyuu-fixture.json').write_text(json.dumps(fixture, ensure_ascii=False, indent=2), encoding='utf-8')
    for path in (RECEIPT, 'assets/reference/current-genjyuu-font-material-source-manifest.json', 'scripts/prepare_current_genjyuu_validation.py', 'scripts/prepare_current_hud_images_validation.py'):
        inputs[path] = sha((ROOT / path).read_bytes())
    for row in proof['outputs'] + materials['outputs']:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
    (work / 'genjyuu-validation-inputs.json').write_text(json.dumps(dict(inputs=inputs, project=str(project),
        adaptation='Existing owned isolated project/cache reused; only installed GenJyuu resources, actual common font service and validation-only current configured TTF are added. No user save or foreground input.'), ensure_ascii=False, indent=2), encoding='utf-8')
    print('Prepared actual GenJyuu font/Material/empty atlas and common font service:', project, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--project', type=Path, required=True)
    args = parser.parse_args()
    prepare(args.work, args.project)
