"""Stage changed Sprite texture containers in the existing native round UI fixture."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil

from official_apk import ROOT
from prepare_current_round_ui_validation import stage as prepare_round
from prepare_current_hud_images_validation import copy_asset_closure
from refresh_current_weapon_meshes import documents


def prepare(work, staged, reuse=False):
    work, staged = work.resolve(), staged.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert staged.is_relative_to((ROOT / 'output/validation').resolve())
    assert (work / '.zjcs-validation.json').is_file()
    project = work / 'movement-effects-unity' if reuse else prepare_round(work)
    plan = json.loads((staged / 'sprite-plan.json').read_bytes())
    assert plan['validation']['required']
    overlay = {r['path']: staged / 'staged' / r['path'] for r in plan['outputs']}
    copied = copy_asset_closure(project, [ROOT / r['path'] for r in plan['sprites']], overlay)
    template = ROOT / 'scripts/fixtures/current_npc_icons_validation.cs'
    text = template.read_text(encoding='utf-8-sig')
    text = text.replace('CurrentNpcIconsValidation', 'CurrentSpriteContainersValidation')
    text = text.replace('npc-icons-fixture.json', 'sprite-containers-fixture.json')
    start = text.index('        var partner=Resources.Load<OfflineProfessionImageCatalog>')
    end = text.index('        ContactSheet(sprites);', start)
    text = text[:start] + text[end:]
    text = text.replace('"current-npc-images.png"', '"current-sprite-containers.png"')
    text = text.replace('var renderer=item.AddComponent<SpriteRenderer>();',
        'float extent=Mathf.Max(sprites[i].bounds.size.x,sprites[i].bounds.size.y);'
        'if(extent>0)item.transform.localScale=Vector3.one*(1.8f/extent);\n'
        '            var renderer=item.AddComponent<SpriteRenderer>();')
    text = text.replace('real battle and partner catalogs.', 'retained Sprite bindings and actual native round UI flow.')
    editor = project / 'Assets/Editor'
    (editor / 'CurrentSpriteContainersValidation.cs').write_text(text, encoding='utf-8')
    main = editor / 'CurrentRoundUiValidation.cs'
    text = main.read_text(encoding='utf-8-sig')
    anchor = 'var assets = Resources.Load<BattleRoundPortraitAssets>("Combat/RoundUI/PortraitAssets");'
    assert text.count(anchor) == 1
    if 'CurrentSpriteContainersValidation.Check();' not in text:
        text = text.replace(anchor, 'CurrentSpriteContainersValidation.Check();\n        ' + anchor)
    main.write_text(text, encoding='utf-8')
    cache = ROOT / '.tools/source-packages/current/native-conversion/all-assets/windows-textures'
    bank = {(r['source']['cab'].lower(), str(r['source']['path_id'])): r
        for r in json.loads((cache / 'source-manifest.json').read_bytes())['textures']}
    expected = []
    for row in plan['textures']:
        cab, pid = row['identity'].rsplit(':', 1)
        original = bank[(cab.lower(), pid)]
        asset = overlay.get(row['path'], ROOT / row['path'])
        fields = next(iter(documents(asset.read_bytes()).values()))['Texture2D']
        expected.append(dict(path=row['path'].removeprefix('unity/'), pixels_sha256=original['pixels_sha256'],
            format=int(fields['m_TextureFormat']), width=int(fields['m_Width']), height=int(fields['m_Height']),
            readable=bool(int(fields['m_IsReadable'])), mips=[dict(level=mip['level'], width=mip['width'], height=mip['height'],
                rgba_size=mip['rgba_size'] if 'rgba_size' in mip else mip['native_size'],
                rgba_sha256=mip['rgba_sha256'] if 'rgba_sha256' in mip else mip['native_sha256']) for mip in original['mips']],
            settings={key: float(value) if key == 'm_MipBias' else int(value)
                for key, value in fields['m_TextureSettings'].items() if key != 'serializedVersion'}))
    fixture = dict(sprites=[r['expected'] for r in plan['sprites']], textures=expected)
    (work / 'sprite-containers-fixture.json').write_text(json.dumps(fixture, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    settings = project / 'ProjectSettings/ProjectSettings.asset'
    text = settings.read_text(encoding='utf-8-sig')
    text = re.sub(r'(?m)^  companyName:.*$', '  companyName: ZjcsValidation', text)
    text = re.sub(r'(?m)^  productName:.*$', '  productName: SpriteContainers_' + work.name.rsplit('-', 1)[-1], text)
    settings.write_text(text, encoding='utf-8')
    proof = dict(plan_sha256=hashlib.sha256((staged / 'sprite-plan.json').read_bytes()).hexdigest(),
        outputs=plan['outputs'], template=dict(path=template.relative_to(ROOT).as_posix(), sha256=hashlib.sha256(template.read_bytes()).hexdigest()),
        scope='Actual native Sprite geometry, UV and physics; every current GPU mip; native round UI lifecycle/rendering and checkpoint restoration. No real input or user profiles.')
    (work / 'sprite-container-inputs.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Prepared changed Sprite containers:', len(fixture['sprites']), 'Sprites,', len(expected), 'textures,', len(copied), 'copied assets;', project, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--staged', type=Path, required=True)
    parser.add_argument('--reuse-prepared', action='store_true')
    args = parser.parse_args()
    prepare(args.work, args.staged, args.reuse_prepared)
