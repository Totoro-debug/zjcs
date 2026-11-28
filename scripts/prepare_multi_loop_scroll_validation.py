"""Prepare actual play-mode scroll verification in an explicit independent source project."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from official_source import ROOT
from prepare_pet_score_chest_preview import original_method
from validation_workspace import require_temporary_unity_project


def prepare(project,work):
    project=require_temporary_unity_project(project);work=work.resolve()
    if work.parent!=ROOT/'output/validation' or not (work/'.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    receipt_path=ROOT/'assets/reference/multi-loop-scroll-source-manifest.json'
    receipt=json.loads(receipt_path.read_bytes());wanted=dict(receipt['outputs']);wanted.update(receipt['shared_core'])
    assets=[ROOT/'unity/Assets/Game/Runtime/Official/WorldUI/Zjcs.Official.WorldUI.asmdef',
        ROOT/'unity/Assets/Game/Runtime/Offline/TreasureUI/OfflineTreasureSlotsAssets.cs',
        ROOT/'unity/Assets/Game/Resources/Treasure/NativePanelRows/OfflineTreasurePanelAssets.asset',
        ROOT/'unity/Assets/Official/ProfessionUI/Native/TextMesh Pro/Assets/Fonts & Materials/FZY4K SDF - dynamic.asset',
        ROOT/'unity/Assets/Official/ProfessionUI/Fonts/FZY4K.TTF']
    assets += [ROOT/'unity/Assets/Official/ProfessionUI/Native/Prefabs/UI/Item/Attachments'/(name+'.prefab') for name in ('CenterHintContent','NotGotTip')]
    for path in assets:
        for source in (path,Path(str(path)+'.meta')):
            wanted[source.relative_to(ROOT).as_posix()]=hashlib.sha256(source.read_bytes()).hexdigest()
    for name,expected in wanted.items():
        source=ROOT/name;target=project/name.removeprefix('unity/')
        raw=source.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError('Source changed: '+name)
        target.parent.mkdir(parents=True,exist_ok=True)
        if not target.exists() or target.read_bytes()!=raw:shutil.copyfile(source,target)
        if hashlib.sha256(target.read_bytes()).hexdigest()!=expected:raise ValueError('Staged source changed: '+name)
    base=ROOT/'scripts/fixtures/treasure_promote_native_validation.cs'
    fixture=ROOT/'scripts/fixtures/multi_loop_scroll_validation.cs'
    shared=base.read_text('utf8')
    helpers=original_method(shared,'private static void DockGameViewWithoutFocus()')
    text=fixture.read_text('utf8').replace('// NATIVE_VALIDATION_HELPERS',helpers)
    directory=project/'Assets/Editor/MultiLoopScrollValidation';directory.mkdir(parents=True,exist_ok=True)
    (directory/'MultiLoopScrollValidation.cs').write_text(text,'utf8',newline='\n')
    (directory/'MultiLoopScrollValidation.asmdef').write_text(json.dumps(dict(name='MultiLoopScrollValidation',includePlatforms=['Editor'],
        references=['Zjcs.Editor','Zjcs.Official.WorldUI','Zjcs.Official.ProfessionUI','Zjcs.Offline.TreasureUI','Unity.ugui','Unity.TextMeshPro']),indent=2)+'\n','utf8',newline='\n')
    inputs={path.relative_to(ROOT).as_posix():hashlib.sha256(path.read_bytes()).hexdigest() for path in (Path(__file__),base,fixture,receipt_path)}
    (work/'source-inputs.json').write_text(json.dumps(dict(source=wanted,fixture=inputs,generated_sha256=hashlib.sha256(text.encode()).hexdigest()),indent=2)+'\n','utf8',newline='\n')
    print('Prepared original mixed-scroll source validation:',work,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--project',type=Path,required=True);parser.add_argument('--work',type=Path,required=True)
    args=parser.parse_args();prepare(args.project,args.work)
