"""Stage current player packets and production dependency closure for Unity."""
import argparse
import json
from pathlib import Path
import shutil

from install_current_map_scene_tiles import ROOT,sha,encode
from validation_assemblies import stage_runtime_modules


def prepare(work):
    assert work.resolve().parent==(ROOT/'output/validation').resolve()
    plan_raw=(work/'install-plan.json').read_bytes();plan=json.loads(plan_raw)
    project=work/'unity'
    assert not project.exists()
    project.mkdir()
    (work/'.zjcs-validation.json').write_bytes(encode(dict(format=1,repository=str(ROOT))))
    shutil.copytree(ROOT/'unity/Packages',project/'Packages')
    shutil.copytree(ROOT/'unity/ProjectSettings',project/'ProjectSettings')
    selected=stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',['Zjcs.Offline.ProfessionUI'])
    for path in plan['outputs']:
        if path.endswith(('.bytes','.bytes.meta')):
            target=project/path.removeprefix('unity/');target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(work/'staged'/path,target)
    pages={}
    for sex,letter in [('male','M'),('female','F')]:
        name='body_100_'+letter+'_01'
        path=ROOT/'unity/Assets/Official/ProfessionUI/CharacterTextures'/(name+'.main.texture2d.asset')
        for suffix in ('','.meta'):
            target=project/'Assets/PlayerSkeletonValidation/Textures'/(path.name+suffix)
            target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(Path(str(path)+suffix),target)
        pages[sex]=dict(skin=name,texture='Assets/PlayerSkeletonValidation/Textures/'+path.name)
    editor=project/'Assets/PlayerSkeletonValidation/Editor';editor.mkdir(parents=True)
    shutil.copy2(ROOT/'scripts/fixtures/current_player_skeleton_validation.cs',editor/'CurrentPlayerSkeletonValidation.cs')
    (editor/'Zjcs.CurrentPlayerSkeletonValidation.asmdef').write_bytes(encode(dict(name='Zjcs.CurrentPlayerSkeletonValidation',
        includePlatforms=['Editor'],references=['Zjcs.Offline.ProfessionUI','Zjcs.Official.ProfessionUI','Unity.Newtonsoft.Json'])))
    (work/'player-skeleton-validation-cases.json').write_bytes(encode(dict(plan_sha256=sha(plan_raw),pages=pages)))
    installed={p.relative_to(project).as_posix():sha(p.read_bytes()) for folder in ('Assets','Packages','ProjectSettings') for p in (project/folder).rglob('*') if p.is_file()}
    (work/'player-skeleton-validation-inputs.json').write_bytes(encode(dict(installed=installed,assemblies=sorted(selected))))
    print('Prepared focused Unity project:',project,'assemblies',len(selected),'files',len(installed))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    prepare(parser.parse_args().work.resolve())
