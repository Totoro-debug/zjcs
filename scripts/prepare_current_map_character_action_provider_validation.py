"""Stage full source action-provider checks in the owned real-world fixture."""
import argparse,json,shutil
from pathlib import Path
from official_apk import ROOT
from validation_assemblies import stage_runtime_modules

def prepare(work):
    work=work.resolve()
    if work.parent!=ROOT/'output/validation' or not (work/'.zjcs-validation.json').is_file():raise ValueError('Owned validation workspace required')
    project=work/'world-unity';modules=stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',{'Zjcs.Offline.World.NativeMapCharacterActions','Zjcs.Official.World.Map13MiniMapWindows','Zjcs.Offline.World.NativeMapCharacterPresentation','Zjcs.Offline.World.NativeMap14ClientComponents','Zjcs.Offline.World.MainlinePlayerState'})
    folder=project/'Assets/MapCharacterActionProviderValidation';folder.mkdir(exist_ok=True)
    (folder/'Zjcs.Validation.MapCharacterActionProviders.asmdef').write_text(json.dumps(dict(name='Zjcs.Validation.MapCharacterActionProviders',references=sorted(modules),autoReferenced=False),indent=2)+'\n','utf8',newline='\n')
    shutil.copy2(ROOT/'scripts/fixtures/map_character_action_provider_checks.cs',folder/'MapCharacterActionProviderChecks.cs')
    editor=folder/'Editor';editor.mkdir(exist_ok=True)
    (editor/'Zjcs.Validation.MapCharacterActionProviders.Editor.asmdef').write_text(json.dumps(dict(name='Zjcs.Validation.MapCharacterActionProviders.Editor',references=sorted(modules|{'Zjcs.Validation.MapCharacterActionProviders'}),includePlatforms=['Editor'],autoReferenced=False),indent=2)+'\n','utf8',newline='\n')
    text=(ROOT/'scripts/fixtures/native_map_character_validation.cs').read_text('utf8').replace('NativeMapCharacterValidation','NativeMapCharacterActionProvidersValidation').replace('NATIVE_MAP_CHARACTER_PASSED','NATIVE_MAP_CHARACTER_ACTION_PROVIDERS_PASSED')
    needle='        bindings.Bind(viewData); bindings.Bind(viewData);'
    if text.count(needle)!=1:raise ValueError('Original character fixture anchor changed')
    text=text.replace(needle,needle+'\n        MapCharacterActionProviderChecks.Verify(world,viewData);')
    needle='{ if (error == null &&'
    if text.count(needle)!=1:raise ValueError('Original error boundary changed')
    text=text.replace(needle,'{ if (MapCharacterActionProviderChecks.IgnoreExpectedLog(message,type))return; if (error == null &&')
    (editor/'NativeMapCharacterActionProvidersValidation.cs').write_text(text,'utf8',newline='\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True);prepare(p.parse_args().workspace)
