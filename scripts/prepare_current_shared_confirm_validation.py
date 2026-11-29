"""Prepare the shared current native confirmation dialog's lifecycle validation."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import wave
from official_apk import ROOT
from prepare_current_battle_hud import identity
from prepare_current_dungeon_controls_validation import prepare

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);args=parser.parse_args()
    prepare(args.work.resolve(),'shared-confirm',folder_name='current-shared-confirm')
    work=args.work.resolve();folder=work/'current-shared-confirm';proof=json.loads((folder/'source-manifest.json').read_bytes())
    fixture_path=work/'dungeon-shared-confirm-fixture.json';fixture=json.loads(fixture_path.read_bytes());fixture['audio']=[]
    for row in proof['audio'].values():
        name='unity/Assets/Official/UI/Confirmation/'+row['output']
        output,=[item for item in proof['outputs']if item['path']==name]
        with wave.open(str(ROOT/output['staged']['path']),'rb')as audio:
            if audio.getsampwidth()!=2:raise ValueError('Review the decoded confirmation PCM format')
            fixture['audio'].append(dict(name=Path(row['output']).stem,frames=audio.getnframes(),channels=audio.getnchannels(),rate=audio.getframerate(),pcm_sha256=hashlib.sha256(audio.readframes(audio.getnframes())).hexdigest()))
    fixture_path.write_bytes((json.dumps(fixture,indent=2)+'\n').encode())
    inputs_path=folder/'validation-inputs.json';inputs=json.loads(inputs_path.read_bytes());inputs['fixture']=identity(fixture_path)
    for relative in ('Assets/Game/Runtime/Offline/PartnersUI/OfficialPartnerConfirmAssetCatalog.cs',
        'Assets/Game/Runtime/Offline/PartnersUI/OfficialPartnerConfirmAssetCatalog.cs.meta',
        'Assets/Game/Resources/Partners/OfficialPartnerConfirmAssetCatalog.asset',
        'Assets/Game/Resources/Partners/OfficialPartnerConfirmAssetCatalog.asset.meta'):
        source=ROOT/'unity'/relative;target=work/'movement-effects-unity'/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
        inputs['runtime'].append(dict(source=identity(source),compiled=identity(target)))
    editor=ROOT/'scripts/fixtures/current_dungeon_shared_confirm_editor.cs';compiled=work/'movement-effects-unity/Assets/Editor/CurrentDungeonSharedConfirmValidation.cs';shutil.copyfile(editor,compiled)
    inputs['rendered_editor']=dict(source=identity(editor),compiled=identity(compiled))
    inputs['shared_generator']=identity(Path(__file__).resolve());inputs_path.write_bytes((json.dumps(inputs,indent=2)+'\n').encode())
