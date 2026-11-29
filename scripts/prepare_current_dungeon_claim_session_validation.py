"""Stage the real local transaction host against current native claim controls."""
import argparse
import json
from pathlib import Path
import shutil
from official_apk import ROOT
from prepare_current_battle_hud import identity,work_directory


def prepare(work):
    work=work_directory(work);project=work/'movement-effects-unity';folder=work/'current-dungeon-claim-session';folder.mkdir(exist_ok=True);runtime=[]
    sources=[ROOT/'unity/Assets/Game/Runtime/Offline/World/OfflineDailyDungeonSession.cs',ROOT/'unity/Assets/Game/Runtime/Offline/Progression/OfflineRefreshClock.cs']
    sources.extend(path for path in (ROOT/'unity/Assets/Game/Runtime/Offline/DungeonSettlementUI').rglob('*')if path.is_file())
    for source in sources:
        target=project/source.relative_to(ROOT/'unity');target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
        runtime.append(dict(source=identity(source),compiled=identity(target)))
    for directory in ('Assets/CurrentDungeonImageConsumers','Assets/Editor'):
        for assembly in (project/directory).glob('*.asmdef'):
            data=json.loads(assembly.read_bytes());data['references']=sorted(set(data['references'])|{'Zjcs.Offline.DungeonSettlementUI','Zjcs.Offline.World','Zjcs.Offline.Progression','Zjcs.Offline.State','Zjcs.Offline.Equipment'})
            assembly.write_bytes((json.dumps(data,indent=2)+'\n').encode())
    source=ROOT/'scripts/fixtures/current_dungeon_claim_session_validation.cs';target=project/'Assets/CurrentDungeonImageConsumers/CurrentDungeonClaimSessionRunner.cs';shutil.copyfile(source,target)
    editor=ROOT/'scripts/fixtures/current_dungeon_shared_confirm_editor.cs';text=editor.read_text('utf-8-sig')
    text=text.replace('CurrentDungeonSharedConfirm','CurrentDungeonClaimSession').replace('dungeon-shared-confirm','dungeon-claim-session')
    text=text.replace('CurrentDungeonClaimSessionAssetsValidation.Check();','CurrentDungeonSharedConfirmAssetsValidation.Check();')
    compiled_editor=project/'Assets/Editor/CurrentDungeonClaimSessionValidation.cs';compiled_editor.write_bytes(text.encode())
    result=work/'dungeon-claim-session-result.json';result.write_bytes(b'{"passed":false,"pending":true}\n')
    proof=dict(generator=identity(Path(__file__).resolve()),runtime=runtime,runner=identity(source),compiled_runner=identity(target),editor_template=identity(editor),compiled_editor=identity(compiled_editor),
        native_claim=identity(work/'current-dungeon-claim/source-manifest.json'),shared_confirm=identity(ROOT/'assets/reference/shared-confirm-source-manifest.json'))
    (folder/'validation-inputs.json').write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
    print('Prepared actual local claim session, native controls and existing shared confirmation.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);prepare(parser.parse_args().work.resolve())
