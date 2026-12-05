"""Prepare a quiet Unity font import and real dungeon localization/render probe."""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import re

import yaml
from official_source import ROOT
from prepare_current_dungeon_sdf_font import FONT, PLAN
from prepare_current_partner_native import documents
from prepare_partner_card_native import Dumper
from refresh_current_home_tip_source_objects import sha, encode

PREFAB = 'unity/Assets/Game/Resources/Dungeons/UI/884_156692/DailyDungeonPersonalBestGrade.prefab'
REGIONAL = 'unity/Assets/Official/DailyChallenges/UI/Rank/TextMesh Pro/Assets/Fonts & Materials/FZY4K SDF - dynamic.asset'
FIXTURE = 'scripts/fixtures/current_dungeon_font_validation.cs'
RUNTIME = (
    'unity/Assets/Game/Runtime/Presentation/Home/DailyDungeonUiBindingModule.cs',
    'unity/Assets/Game/Runtime/Official/WorldUI/WorldMultiLanguageText.cs',
    'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineUiFontInstance.cs',
)


def prepare(work, project):
    assert work.parent == ROOT / 'output/validation' and project.resolve().is_relative_to(ROOT / 'output/validation')
    assert (project / 'Packages/manifest.json').exists()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    os.utime(work, None)
    plan_raw = (work / PLAN).read_bytes()
    plan = json.loads(plan_raw)
    inputs, project_files = {}, {}

    def copy(path, payload=None):
        raw = (ROOT / path).read_bytes() if payload is None else payload
        if payload is None:
            inputs[path] = sha(raw)
        target = project / path.removeprefix('unity/')
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        project_files[target.relative_to(ROOT).as_posix()] = sha(raw)

    copy(FONT, (work / 'staged.asset').read_bytes())
    copy(FONT + '.meta')
    row, = plan['outputs']
    copy(row['material_path']); copy(row['material_path'] + '.meta')
    copy(row['atlas_path']); copy(row['atlas_path'] + '.meta')
    material = documents((ROOT / row['material_path']).read_text().replace('\r\n', '\n'))[2100000]['Material']
    owners = json.loads((ROOT / 'output/validation/current-remaining-ui-actor-packets-6d42c0265b82467f8684761d1ec4ba58/existing-guid-index.json').read_bytes())
    shader = owners[material['m_Shader']['guid']]
    assert isinstance(shader, str)
    copy(shader); copy(shader + '.meta')
    # The existing isolated project already contains the real current zh_CN font closure.
    regional_target = project / REGIONAL.removeprefix('unity/')
    assert regional_target.read_bytes() == (ROOT / REGIONAL).read_bytes()
    inputs[REGIONAL] = sha(regional_target.read_bytes())
    for path in RUNTIME:
        copy(path); copy(path + '.meta')
    for name in ('launch-zh_CN.bytes', 'game-zh_CN.bytes'):
        path = 'unity/Assets/StreamingAssets/Localization/' + name
        copy(path); copy(path + '.meta')
    source_raw = (ROOT / PREFAB).read_bytes()
    inputs[PREFAB] = sha(source_raw)
    docs = documents(source_raw.decode('utf-8-sig').replace('\r\n', '\n'))
    expected, components = [], []
    for local_id, document in docs.items():
        text = document.get('MonoBehaviour', {})
        if text.get('m_fontAsset', {}).get('guid') != row['guid']:
            continue
        game_object = text['m_GameObject']['fileID']
        labels = [d['MonoBehaviour'] for d in docs.values() if d.get('MonoBehaviour', {}).get('m_GameObject', {}).get('fileID') == game_object
                  and d.get('MonoBehaviour', {}).get('myKey')]
        if not labels:
            continue
        label, = labels
        go = deepcopy(docs[game_object]['GameObject'])
        allowed = [game_object]
        rect_id = None
        for component in go['m_Component']:
            identity = component['component']['fileID']
            kind, = docs[identity]
            if kind in ('RectTransform', 'CanvasRenderer') or identity == local_id:
                allowed.append(identity)
            if kind == 'RectTransform':
                rect_id = identity
        go['m_Component'] = [c for c in go['m_Component'] if c['component']['fileID'] in allowed]
        go['m_IsActive'] = 0
        name = go['m_Name']
        parts = []
        classes = {'GameObject': 1, 'RectTransform': 224, 'CanvasRenderer': 222, 'MonoBehaviour': 114}
        for identity in allowed:
            data = {'GameObject': go} if identity == game_object else deepcopy(docs[identity])
            if identity == rect_id:
                data['RectTransform']['m_Father'] = dict(fileID=0)
                data['RectTransform']['m_Children'] = []
            kind, = data
            parts.append('--- !u!' + str(classes[kind]) + ' &' + str(identity) + '\n' +
                         yaml.dump(data, Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000))
        relative = 'Assets/CurrentDungeonFontValidation/Label-' + name + '.prefab'
        raw = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n' + ''.join(parts)).encode()
        target = project / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        project_files[target.relative_to(ROOT).as_posix()] = sha(raw)
        expected.append(dict(path=relative, key=label['myKey'], object_id=game_object, text_id=local_id))
    assert len(expected) == 2
    fixture = dict(font_path=FONT.removeprefix('unity/'), material_path=row['material_path'].removeprefix('unity/'),
                   atlas_path=row['atlas_path'].removeprefix('unity/'), regional_path=REGIONAL.removeprefix('unity/'),
                   glyphs=row['native_glyphs'], characters=row['native_characters'], labels=expected)
    (work / 'font-fixture.json').write_bytes(encode(fixture))
    copy('unity/Assets/CurrentDungeonFontValidation/Editor/CurrentDungeonFontValidation.cs', (ROOT / FIXTURE).read_bytes())
    inputs[FIXTURE] = sha((ROOT / FIXTURE).read_bytes())
    inputs['scripts/prepare_current_dungeon_font_validation.py'] = sha(Path(__file__).read_bytes())
    (work / 'font-plan-sha.txt').write_text(sha(plan_raw), encoding='utf-8')
    result = dict(project=project.relative_to(ROOT).as_posix(), plan_sha256=sha(plan_raw), inputs=inputs,
                  project_files=project_files, fixture_sha256=sha((work / 'font-fixture.json').read_bytes()))
    (work / 'font-validation-preparation.json').write_bytes(encode(result))
    print('Prepared actual font import and two original dungeon TMP label components', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--project', type=Path, required=True)
    args = parser.parse_args()
    prepare(args.work.resolve(), args.project.resolve())
