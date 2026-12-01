"""Stage the actual shared model carrier and only its native runtime closure."""
import argparse
import json
from pathlib import Path
import re
import shutil

from bind_current_materials import sha
from official_apk import ROOT
from prepare_current_hud_images_validation import copy_asset_closure
from replace_current_shader_supplements import encode


def prepare(work,project,scripts_only=False):
    work=work.resolve();project=project.resolve()
    if not work.is_relative_to((ROOT/'output/validation').resolve())or not project.is_relative_to((ROOT/'output/validation').resolve()):raise ValueError('Use owned validation directories')
    marker=json.loads((project.parent/'.zjcs-validation.json').read_bytes())
    if marker['format']!=1 or Path(marker['repository']).resolve()!=ROOT:raise ValueError('Unity project belongs to another repository')
    proof=json.loads((work/'shared-model-plan.json').read_bytes())
    previous_state=work/'shared-model-validation-inputs.json'
    previous=json.loads(previous_state.read_bytes())if previous_state.is_file()else{}
    base=ROOT/'unity/Assets/Game/Runtime/Offline/ProfessionUI';sources=list(base.glob('*.cs'))
    sources.extend((ROOT/'unity/Assets/Game/Runtime/Official/ProfessionUI').glob('*.cs'))
    sources.append(ROOT/'unity/Assets/Game/Runtime/Offline/Equipment/OfficialEquipmentJson.cs')
    sources.append(ROOT/'unity/Assets/Game/Runtime/Official/CombatAppearance/ISkeletonClipSet.cs')
    declarations={};texts={}
    for file in sources:
        text=file.read_text(encoding='utf-8-sig');texts[file]=text
        for name in re.findall(r'\b(?:class|struct|enum|interface)\s+(I?Profession\w+|Appearance\w+|PlayerSkin\w+|AppendSkin\w+|SkinType|PartAnimConfig|Sex|DyeType|OfficialEquipmentJson|ISkeletonClipSet)\b',text):declarations.setdefault(name,set()).add(file)
    common={'Slot','Bone','Entry','Page','Data','Settings','Key','Pose','Clip','Track','Value','Request','Result','Item','State','Context','Frame','Batch','Source'}
    pending=['ProfessionNativeSkeletonAsset','ProfessionNativeSkeletonData','ProfessionNativeWeaponCatalog','ProfessionNativeAppearanceSkeleton','ProfessionNativeMeshBatches','OfficialEquipmentJson'];copied=set()
    while pending:
        name=pending.pop()
        if name not in declarations:raise ValueError('Recover actual native runtime type: '+name)
        for file in declarations[name]-copied:
            copied.add(file)
            pending.extend(k for k in set(re.findall(r'\b\w+\b',texts[file]))if k not in common and k in declarations and not declarations[k].issubset(copied))
            target=project/'Assets/Editor/WeaponRuntime'/file.name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(file,target)
            shutil.copyfile(Path(str(file)+'.meta'),Path(str(target)+'.meta'))
    if len({p.name for p in copied})!=len(copied):raise ValueError('Runtime closure has conflicting file names')
    active={p.name for p in copied}
    for row in previous.get('runtime_files',[]):
        name=Path(row['path']).name
        if name in active:continue
        target=project/'Assets/Editor/WeaponRuntime'/name
        if target.parent.resolve()!=(project/'Assets/Editor/WeaponRuntime').resolve():raise ValueError('Unowned stale runtime path')
        if target.is_file():
            if sha(target.read_bytes())!=row['sha256']:raise ValueError('Stale validation source was independently changed')
            target.unlink()
            meta=Path(str(target)+'.meta')
            if meta.is_file():meta.unlink()
    staged={r['path']:work/'staged'/r['path']for r in proof['outputs']}
    if scripts_only:
        if not previous.get('assets'):raise ValueError('Stage the actual asset closure first')
        assets={ROOT/r['path']for r in previous['assets']}
        for row in previous['assets']:
            source=staged.get(row['path'],ROOT/row['path'])
            if sha(source.read_bytes())!=row['sha256']or sha((project/row['path'].removeprefix('unity/')).read_bytes())!=row['sha256']:raise ValueError('Actual staged asset closure changed')
    else:assets=copy_asset_closure(project,[ROOT/'unity/Assets/Game/Resources/ProfessionUI/weapon-resources.asset'],staged)
    fixture=ROOT/'scripts/fixtures/current_weapon_shared_model_validation.cs';shutil.copyfile(fixture,project/'Assets/Editor/CurrentWeaponSharedModelValidation.cs')
    counts=proof['decoded']['counts']
    expected=dict(manifest=proof['manifest'],skeleton_sha256=proof['decoded']['skeleton_sha256'],atlas_sha256=proof['decoded']['atlas_sha256'],
        previous_payload=str(ROOT/'unity/Assets/Official/ProfessionUI/WeaponResources/primary-weapon.bytes'),regions=proof['decoded']['atlas_regions'],**{k:counts[k]for k in ('bones','slots','skins','animations')})
    (work/'shared-model-expected.json').write_bytes(encode(expected))
    state=dict(project=project.relative_to(ROOT).as_posix(),runtime_files=[dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(p.read_bytes()))for p in sorted(copied)],
        assets=[dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(staged.get(p.relative_to(ROOT).as_posix(),p).read_bytes()))for p in sorted(assets)],
        fixture=dict(path=fixture.relative_to(ROOT).as_posix(),sha256=sha(fixture.read_bytes())))
    (work/'shared-model-validation-inputs.json').write_bytes(encode(state))
    print('Prepared actual native runtime files:',len(copied),'asset dependencies:',len(assets),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True);parser.add_argument('--project',type=Path,required=True)
    parser.add_argument('--scripts-only',action='store_true')
    args=parser.parse_args();prepare(args.work,args.project,args.scripts_only)
