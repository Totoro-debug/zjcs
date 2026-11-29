"""Stage the production opening and combat modules with their actual native dependencies."""
import argparse
import gzip
import json
from pathlib import Path
import shutil

from official_apk import ROOT
from prepare_current_hud_images_validation import copy_asset_closure
from validation_assemblies import stage_runtime_modules
from validation_workspace import validation_root


def prepare(work, resume=False):
    work = work.resolve()
    if work.parent != validation_root() or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    project = work / 'opening-unity'
    if project.exists() and not resume:
        raise FileExistsError(project)
    if resume and (project / "Temp/UnityLockfile").exists():
        raise ValueError("Stop the owned validation Editor before restaging")
    source = ROOT / 'unity'
    selected = stage_runtime_modules(project, source / 'Assets/Game/Runtime', ['Zjcs.Presentation.Opening'])
    for relative in ('Packages', 'ProjectSettings', 'Assets/Spine', 'Assets/TextMesh Pro'):
        shutil.copytree(source / relative, project / relative, dirs_exist_ok=resume)
    shutil.copytree(source / 'Assets/StreamingAssets', project / 'Assets/StreamingAssets', dirs_exist_ok=resume)
    roots = [p for p in (source / 'Assets/Game/Resources/Combat').rglob('*')
             if p.is_file() and p.suffix != '.meta']
    # Models, sound banks and status catalogs use implicit runtime resource addresses.
    for name in ('NativeMonsters', 'NativeMonsterAppearance', 'NativePartnerAssets', 'NativePartnerAnimators',
                 'NativePartnerAppearance', 'NativePartners', 'NativeSound', 'PartnerHpBars', 'CharacterShadows',
                 'FirstPromotionStatuses', 'SceneCharacterAppearance', 'HudMaterials', 'DamageUI',
                 'EmbeddedMonsterMecanim', 'EmbeddedMonsterSkeletons', 'EmbeddedSourcePortraits', 'GroundEffects', 'RoundUI', 'Boss',
                 'MonsterBodyEffects', 'SummonRoleViews', 'NpcPortraits', 'Status', 'NpcMecanim', 'StageActors'):
        folder = source / 'Assets/Official/Combat' / name
        roots.extend(p for p in folder.rglob('*') if p.is_file() and p.suffix != '.meta')
    roots.append(source / 'Assets/Game/Runtime/Official/ProfessionUI/WeaponLoaderUniversalRenderPipelineUnlit_7e660c82.shader')
    opening = source / 'Assets/Official/Opening'
    roots.extend(p for p in opening.rglob('*') if p.is_file() and p.suffix != '.meta')
    record = json.loads(gzip.decompress((source / 'Assets/StreamingAssets/Opening/opening-record.bytes').read_bytes()))
    classes = {step['Data']['Entity']['ClassId'] for row in record['RoundMsgList'] for step in row['StepList']
               if step['MsgType'] == 'GAME_ENTITY_ADD'}
    index = json.loads((source / 'Assets/Game/Resources/Combat/skill-native-graph-sources.json').read_bytes())
    print('Production modules and implicit inputs staged', flush=True)
    import subprocess
    prefabs = {}
    for value in subprocess.check_output(['rg', '--files', 'unity/Assets/Official/Combat', '-g', '*.prefab'], cwd=ROOT, text=True, encoding='utf-8').splitlines():
        path = ROOT / value
        parts = path.as_posix().split('/Resources/', 1)
        if len(parts) == 2: prefabs.setdefault(parts[1], []).append(path)
    for resource in index['resources']:
        catalog = source / 'Assets/Game/Resources' / (resource + '.json')
        data = json.loads(catalog.read_bytes())
        for key, field in (('skills', 'skill_entity_id'), ('hits', 'hit_entity_id'),
                           ('moves', 'action_entity_id'), ('damages', 'damage_entity_id')):
            for row in data[key]:
                if row[field] in classes:
                    address = row['entity_resource'] + '.prefab'
                    matches = prefabs.get(address, [])
                    if len(matches) != 1:
                        raise ValueError('Resolve the actual native prefab: ' + address)
                    roots.append(matches[0])
    print('Copying native asset closure from', len(roots), 'roots', flush=True)
    copied = copy_asset_closure(project, roots)
    editor = project / 'Assets/Editor'
    editor.mkdir(parents=True, exist_ok=True)
    for name in ('OpeningSharedRuntimeAcceptance.cs',):
        shutil.copy2(ROOT / 'scripts/fixtures' / name, editor / name)
    (editor / 'OpeningSharedValidation.asmdef').write_text(json.dumps(dict(
        name='OpeningSharedValidation', includePlatforms=['Editor'], references=sorted(selected | {
            'Unity.TextMeshPro', 'Unity.ugui', 'spine-unity', 'spine-csharp'}))), encoding='utf-8')
    print('Staged', len(selected), 'production modules and', len(copied), 'native assets:', project, flush=True)
    return project


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    prepare(args.work, args.resume)
