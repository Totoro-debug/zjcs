"""Stage original honor-title resources and full source runtime checks."""
import argparse,json,shutil
from pathlib import Path
from official_apk import ROOT
from native_spine_assets import sha
from validation_assemblies import stage_runtime_modules

def prepare(work):
    work=work.resolve()
    if work.parent!=ROOT/'output/validation' or not (work/'.zjcs-validation.json').is_file():raise ValueError('Owned validation workspace required')
    project=work/'world-unity';modules=stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',{'Zjcs.World.NativeChatEmoji','Zjcs.Offline.ProfessionUI','Zjcs.Offline.World.NativeCharacterHonorPlayables','Zjcs.Offline.World.NativeCharacterAppearPlayables','Zjcs.Offline.World.MainlineStoryPlayables','Zjcs.Official.StoryAnimation','Zjcs.Official.StorySounds','Zjcs.Official.StoryAttachment','Zjcs.Official.StoryFollowBone','Zjcs.Official.ActivityBattleUI','Zjcs.Official.World.Map13MiniMapWindows','Zjcs.Offline.World.NativeMapCharacterPresentation','Zjcs.Offline.World.NativeMap14ClientComponents','Zjcs.Offline.World.MainlinePlayerState'})
    proof=json.loads((work/'current-character-honor-assets-source-manifest.json').read_bytes())
    for relative,h in proof['staged_outputs'].items():
        p=work/'character-honor-assets'/relative
        if sha(p.read_bytes())!=h:raise ValueError('Changed native honor payload '+relative)
        target=project/'Assets/Official/World/Shared/NativeCharacterHonorsCurrent'/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,target)
    modules.update({'UniTask','Unity.TextMeshPro'})
    folder=project/'Assets/CharacterHonorValidation';folder.mkdir(exist_ok=True);(folder/'Zjcs.Validation.CharacterHonors.asmdef').write_text(json.dumps(dict(name='Zjcs.Validation.CharacterHonors',references=sorted(modules),autoReferenced=False),indent=2)+'\n','utf8',newline='\n');shutil.copy2(ROOT/'scripts/fixtures/character_honor_playable_checks.cs',folder/'CharacterHonorPlayableChecks.cs')
    editor=folder/'Editor';editor.mkdir(exist_ok=True);(editor/'Zjcs.Validation.CharacterHonors.Editor.asmdef').write_text(json.dumps(dict(name='Zjcs.Validation.CharacterHonors.Editor',references=sorted(modules|{'Zjcs.Validation.CharacterHonors'}),includePlatforms=['Editor'],autoReferenced=False),indent=2)+'\n','utf8',newline='\n')
    text=(ROOT/'scripts/fixtures/native_map_character_validation.cs').read_text('utf8').replace('NativeMapCharacterValidation','NativeCharacterHonorsValidation').replace('NATIVE_MAP_CHARACTER_PASSED','NATIVE_CHARACTER_HONORS_PASSED');needle='        bindings.Bind(viewData); bindings.Bind(viewData);'
    if text.count(needle)!=1:raise ValueError('Original character fixture anchor changed')
    text=text.replace(needle,needle+'\n        yield return CharacterHonorPlayableChecks.Verify(world,viewData);');(editor/'NativeCharacterHonorsValidation.cs').write_text(text,'utf8',newline='\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True);prepare(p.parse_args().workspace)
