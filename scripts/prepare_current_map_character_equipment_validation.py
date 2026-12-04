"""Stage original equipment regression checks in an owned character project."""
import argparse
import json
import shutil
from pathlib import Path
from official_apk import ROOT
from prepare_current_map_character_validation import prepare as prepare_character
from validation_assemblies import stage_runtime_modules

def prepare(work):
    prepare_character(work)
    project = work.resolve() / 'world-unity'
    # Remove only retired copies of this module's former files from this owned
    # fixture, so reused Unity caches cannot keep the old approximation alive.
    for name in ('MapCharacterEquipmentParts','PlayerIconBoundaries','PreviewTool','FollowPlayerWeapon','SkeletonRendererFade'):
        for suffix in ('.cs','.cs.meta'):
            path = project / 'Assets/Game/Runtime/Official/MapCharacterEquipment' / (name+suffix)
            if path.is_file(): path.unlink()
    selected=stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',{'Zjcs.Official.MapCharacterEquipment'})
    folder=project/'Assets/Editor/IslandNpcViewsValidation'; path=folder/'Zjcs.Validation.IslandNpcViews.asmdef'
    data=json.loads(path.read_bytes());data['references']=sorted(set(data['references'])|selected)
    path.write_text(json.dumps(data,indent=2)+'\n','utf8',newline='\n')
    shutil.copy2(ROOT/'scripts/fixtures/map_character_equipment_checks.cs',folder/'MapCharacterEquipmentChecks.cs')
    path=folder/'NativeMapCharacterValidation.cs';text=path.read_text('utf8')
    anchor='Application.runInBackground = true; AudioListener.volume = 0;'
    if text.count(anchor)!=1:raise ValueError('Review character validation entry')
    path.write_text(text.replace(anchor,anchor+'\n        yield return MapCharacterEquipmentChecks.Verify();'),'utf8',newline='\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True);prepare(p.parse_args().workspace)
