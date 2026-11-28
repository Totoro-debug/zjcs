"""Stage the complete native system-message import and Play Mode flow."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
from official_apk import ROOT
from prepare_current_battle_hud import work_directory


def fingerprint(proof):
    data=dict(outputs=sorted([dict(path=r['path'],sha256=r['sha256'])for r in proof['outputs']],key=lambda r:r['path']),shared=proof['binding']['shared_resources'],
        fixture=hashlib.sha256((ROOT/'scripts/fixtures/current_system_message_validation.cs').read_bytes()).hexdigest())
    return hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()


def prepare(work):
    work=work_directory(work);project=work/'movement-effects-unity';proof=json.loads((work/'current-system-message-source-manifest.json').read_bytes())
    for name,value in proof['binding']['shared_resources'].items():
        source=ROOT/name
        if hashlib.sha256(source.read_bytes()).hexdigest()!=value:raise ValueError('Shared current message dependency changed: '+name)
        if name.startswith('unity/Assets/'):
            target=project/Path(name).relative_to('unity');target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
    for row in proof['outputs']:
        target=project/Path(row['path']).relative_to('unity');target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/row['staged'],target)
    target=project/'Assets/Game/Validation/CurrentSystemMessages';target.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(ROOT/'scripts/fixtures/current_system_message_validation.cs',target/'CurrentSystemMessageValidationRunner.cs')
    (target/'CurrentSystemMessageValidation.asmdef').write_text(json.dumps(dict(name='CurrentSystemMessageValidation',references=[
        'Zjcs.Official.SystemMessages','Zjcs.Official.WorldUI','Unity.ugui','Unity.TextMeshPro']),indent=2)+'\n',encoding='utf-8')
    text=(ROOT/'scripts/fixtures/current_battle_speed_unity_validation_editor.cs').read_text('utf-8-sig')
    text=text.replace('CurrentBattleSpeedUnityValidation','CurrentSystemMessageValidation').replace('speed-ui-','system-message-ui-')
    text=text.replace('new Result{passed=failure==null,error=failure}',
        'new Result{passed=failure==null,error=failure,inputs=File.ReadAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"system-message-ui-input-sha256.txt")).Trim()}')
    text=text.replace('public bool passed;public string error;','public bool passed;public string error;public string inputs;')
    editor=project/'Assets/Editor';(editor/'CurrentSystemMessageValidation.cs').write_text(text,encoding='utf-8')
    definition=editor/'RoundUiValidation.asmdef';data=json.loads(definition.read_bytes());data['references']=sorted(set(data['references'])|{'CurrentSystemMessageValidation'})
    definition.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
    (work/'system-message-ui-input-sha256.txt').write_text(fingerprint(proof),encoding='utf-8')
    (work/'system-message-ui-result.json').write_text(json.dumps(dict(passed=False,error='Awaiting current native system-message validation.'))+'\n',encoding='utf-8')
    print('Prepared complete current system-message native flow:',project,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True);prepare(parser.parse_args().work.resolve())
