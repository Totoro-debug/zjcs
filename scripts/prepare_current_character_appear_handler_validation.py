"""Stage the current character entry handler in the owned isolated Player project."""
from official_source import current_version
import argparse,json,shutil
from pathlib import Path
from official_apk import ROOT
from native_spine_assets import sha
from validation_assemblies import stage_runtime_modules

def prepare(work):
    work=work.resolve()
    if work.parent!=ROOT/'output/validation' or not (work/'.zjcs-validation.json').is_file():raise ValueError('Owned validation workspace required')
    project=work/'world-unity';modules=stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',{'Zjcs.Offline.World.NativeCharacterAppearPlayables','Zjcs.Offline.World.MainlinePlayerState','Zjcs.Offline.World.MainlineStoryPlayables','Zjcs.Official.StoryAnimation','Zjcs.Official.StorySounds','Zjcs.Official.StoryAttachment','Zjcs.Official.StoryFollowBone','Zjcs.Official.MapPlayerTipDots'})
    proof=json.loads((ROOT/'assets/reference/official-map/current-island-player-playables-source-manifest.json').read_bytes())
    if proof['manifest']!=current_version():raise ValueError('Pinned current player playables required')
    for relative,digest in proof['installed_outputs'].items():
        source=ROOT/relative
        if sha(source.read_bytes())!=digest:raise ValueError('Changed original player playable input '+relative)
        target=project/'Assets'/source.relative_to(ROOT/'unity/Assets')
        target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)
    runtime=project/'Assets/CharacterAppearValidation';runtime.mkdir(parents=True,exist_ok=True)
    (runtime/'Zjcs.Validation.CharacterAppear.asmdef').write_text(json.dumps(dict(name='Zjcs.Validation.CharacterAppear',references=sorted(modules),autoReferenced=False),indent=2)+'\n','utf8',newline='\n')
    shutil.copy2(ROOT/'scripts/fixtures/character_appear_handler_checks.cs',runtime/'CharacterAppearHandlerChecks.cs')
    # Reuse the established isolated-world setup, timeout and Player build.
    runner=(ROOT/'scripts/fixtures/chat_tip_player_runner.cs').read_text('utf8').replace('ChatTipPlayerValidationRunner','CharacterAppearPlayerValidationRunner').replace('CHAT_TIP_PLAYER','CHARACTER_APPEAR_PLAYER').replace('using Zjcs.Offline.World.NativeChatEmoji;\n','')
    runner='\n'.join(line for line in runner.splitlines() if 'NativeChatEmojiConfiguration.Load' not in line)+'\n';runner=runner.replace('ChatTipChecks.Verify(world)','CharacterAppearHandlerChecks.Verify(world)')
    (runtime/'CharacterAppearPlayerValidationRunner.cs').write_text(runner,'utf8',newline='\n')
    old=project/'Assets/ChatTipValidation/ChatTipPlayerValidationRunner.cs'
    if old.exists():old.unlink()
    if Path(str(old)+'.meta').exists():Path(str(old)+'.meta').unlink()
    build=(ROOT/'scripts/fixtures/chat_tip_player_build.cs').read_text('utf8').replace('ChatTipPlayerBuildValidation','CharacterAppearPlayerBuildValidation').replace('ChatTipPlayer.unity','CharacterAppearPlayer.unity').replace('chat-tip-player','character-appear-player').replace('ChatTipValidation','CharacterAppearValidation').replace('CHAT_TIP_PLAYER_BUILD','CHARACTER_APPEAR_PLAYER_BUILD')
    build=build.replace('var scene=EditorSceneManager.NewScene', '''UnityEngine.Rendering.GraphicsSettings.defaultRenderPipeline=AssetDatabase.LoadAssetAtPath<UnityEngine.Rendering.RenderPipelineAsset>("Assets/Official/World/Map/13/NativePipeline/UniversalRenderPipeline.asset");
        if(!UnityEngine.Rendering.GraphicsSettings.defaultRenderPipeline)throw new InvalidOperationException("Original world rendering pipeline is absent.");
        QualitySettings.renderPipeline=null;PlayerSettings.colorSpace=ColorSpace.Linear;
        var scene=EditorSceneManager.NewScene''')
    (project/'Assets/Editor/IslandNpcViewsValidation/CharacterAppearPlayerBuildValidation.cs').write_text(build,'utf8',newline='\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True);prepare(p.parse_args().workspace)
