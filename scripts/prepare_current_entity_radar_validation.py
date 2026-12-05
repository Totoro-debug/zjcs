"""Stage native radar queries and the current shared managed implementation."""
import argparse,json
from pathlib import Path
from official_apk import ROOT
from validation_assemblies import stage_runtime_modules

def prepare(work):
    work=work.resolve()
    if work.parent!=ROOT/'output/validation' or not (work/'.zjcs-validation.json').is_file():raise ValueError('Owned validation workspace required')
    project=work/'world-unity';modules=stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',{'Zjcs.Offline.World.NativeMap14EntityRadar'})
    folder=project/'Assets/Editor/CurrentEntityRadarValidation';folder.mkdir(parents=True,exist_ok=True)
    (folder/'Zjcs.Validation.CurrentEntityRadar.asmdef').write_text(json.dumps(dict(name='Zjcs.Validation.CurrentEntityRadar',references=sorted(modules),includePlatforms=['Editor'],autoReferenced=False),indent=2)+'\n','utf8',newline='\n')
    source=ROOT/'unity/Assets/Game/Editor/Map14/EntityRadar/OfficialMap14EntityRadarAcceptance.cs'
    text=source.read_text('utf8').replace('OfficialMap14EntityRadarAcceptance','CurrentEntityRadarValidation').replace('Map14.EntityRadar','Current.EntityRadar')
    text=text.replace('            yield return (IEnumerator)typeof(OfficialMap14EntityAwardHookAcceptance).GetMethod("Steps", BindingFlags.NonPublic | BindingFlags.Static).Invoke(null, null);','')
    text=text.replace('Map14 original entity radar core Play Mode passed:', 'CURRENT_ENTITY_RADAR_PASSED:')
    start=text.index('Debug.Log("CURRENT_ENTITY_RADAR_PASSED:');end=text.index('\n',start)
    text=text[:start]+'Debug.Log("CURRENT_ENTITY_RADAR_PASSED: original grid/settings/body/removal queries, current managed scan and legacy adapter, main-controller changes, subscription teardown, unregister tip clearing, provider override, native anchor calculation and pooled tip lifecycle.");'+text[end:]
    (folder/'CurrentEntityRadarValidation.cs').write_text(text,'utf8',newline='\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True);prepare(p.parse_args().workspace)
