"""Stage current shared self/selector icon behavior and legacy icon regressions."""
import argparse,json,shutil
from pathlib import Path
from official_apk import ROOT
from prepare_current_player_icon_other_validation import prepare as prepare_other

def bind_marker(work):
    work=work.resolve();path=work/'.zjcs-validation.json'
    if work.parent!=ROOT/'output/validation' or not path.is_file():raise ValueError('Owned validation workspace required')
    marker=json.loads(path.read_text('utf8'))
    if marker.get('owner')!='initial-island-character':raise ValueError('Use this session character workspace')
    if marker.get('format',1)!=1 or Path(marker.get('repository',str(ROOT))).resolve()!=ROOT:
        raise ValueError('Character workspace marker differs')
    marker.update(format=1,repository=str(ROOT))
    path.write_text(json.dumps(marker,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')

def prepare(work):
    bind_marker(work)
    prepare_other(work)
    folder=work.resolve()/'world-unity/Assets/Editor/IslandNpcViewsValidation'
    shutil.copy2(ROOT/'scripts/fixtures/player_icon_self_checks.cs',folder/'PlayerIconSelfChecks.cs')
    path=folder/'NativeMapCharacterValidation.cs';text=path.read_text('utf8');anchor='yield return PlayerIconOtherChecks.Verify();'
    if text.count(anchor)!=1:raise ValueError('Review source other-player icon check entry')
    path.write_text(text.replace(anchor,anchor+'\n        yield return PlayerIconSelfChecks.Verify();'),'utf8',newline='\n')
    # Keep the existing guarded editor fixture within this owned project layout.
    path=folder/'ProfessionValidationWorkspace.cs';text=path.read_text('utf8')
    before='Path.Combine(isolated ? workspace : repository, "unity", "Assets")'
    if text.count(before)!=1:raise ValueError('Review guarded player-info fixture project path')
    path.write_text(text.replace(before,'Path.Combine(isolated ? workspace : repository, isolated ? "world-unity" : "unity", "Assets")'),'utf8',newline='\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True)
    prepare(p.parse_args().workspace)
