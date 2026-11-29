"""Record the actual local claim transaction host and native UI validation."""
import argparse
import json
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity,work_directory
from conversion_provenance import verify_recorded_source


def record(work):
    work=work_directory(work);folder=work/'current-dungeon-claim-session';path=folder/'validation-inputs.json';data=json.loads(path.read_bytes());result=work/'dungeon-claim-session-result.json'
    if json.loads(result.read_bytes()).get('passed')is not True:raise ValueError('Pass the native controls with the actual local transaction first')
    for row in data['runtime']:
        if identity(ROOT/row['source']['path'])!=row['source']or identity(ROOT/row['compiled']['path'])!=row['compiled']or row['source']['sha256']!=row['compiled']['sha256']:raise ValueError('Validated actual local claim source changed')
    for row in (data['generator'],data['runner'],data['editor_template']):verify_recorded_source(row)
    if identity(ROOT/data['compiled_runner']['path'])!=data['compiled_runner']or data['compiled_runner']['sha256']!=data['runner']['sha256']:raise ValueError('Compile the actual local transaction runner')
    template=(ROOT/data['editor_template']['path']).read_text('utf-8-sig')
    expected=template.replace('CurrentDungeonSharedConfirm','CurrentDungeonClaimSession').replace('dungeon-shared-confirm','dungeon-claim-session').replace('CurrentDungeonClaimSessionAssetsValidation.Check();','CurrentDungeonSharedConfirmAssetsValidation.Check();')
    if identity(ROOT/data['compiled_editor']['path'])!=data['compiled_editor']or(ROOT/data['compiled_editor']['path']).read_text('utf-8-sig')!=expected:raise ValueError('The rendered editor driver differs')
    compile_log=work/'current-claim-session-main-compile.log';text=compile_log.read_text('utf-8-sig')
    if 'Exiting batchmode successfully now!'not in text or 'error CS'in text:raise ValueError('Compile the actual main project with the local claim factory')
    rules=work/'current-claim-session-module-rules.log';rule_text=rules.read_text('utf-8-sig')
    if 'Daily dungeon module rules passed; project presentation assets were not checked by this entry.'not in rule_text or 'error CS'in rule_text:raise ValueError('Run the complete local dungeon rule suite')
    base=ROOT/'unity/Assets/Game/Runtime/Offline/DungeonSettlementUI';paths=[path for path in base.rglob('*')if path.is_file()]+[Path(str(base)+'.meta')]
    paths.extend(ROOT/name for name in ('unity/Assets/Game/Runtime/Offline/World/OfflineDailyDungeonSession.cs','unity/Assets/Game/Runtime/Presentation/Home/HomeFeatureRuntime.DailyDungeons.cs','unity/Assets/Game/Runtime/Presentation/Home/Zjcs.Presentation.Home.asmdef','unity/Assets/Game/Editor/DailyDungeonModuleRuleAcceptance.cs'))
    config=OfficialSource();proof=dict(manifest=config.version,apk_sha256=config.apk_sha256,generator=identity(Path(__file__).resolve()),validation=identity(path),validation_result=identity(result),main_compile=identity(compile_log),module_rules=identity(rules),
        native_claim=data['native_claim'],shared_confirm=data['shared_confirm'],installed_outputs=[identity(path)for path in paths],
        scope='Local public-result claim session and activation binding use the original current claim controller and shared confirmation with the existing persistent settlement transaction. Actual configured route, inventory/count commit, live confirm-time benefit cap, durable duplicate receipt, failed inventory write, cold reopen/retry, reserved quantity, common 06:00 day boundary and rollback protection passed. Main project compiled with the existing and new claim APIs sharing one commit method. Complete native result-window activation, report/music services and full result presentation remain pending; no private-route settlement rule is changed.')
    target=ROOT/'assets/reference/dungeon-ui/current-local-claim-source-manifest.json';target.write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
    assembly=ROOT/'unity/Assets/Game/Runtime/Presentation/Home/Zjcs.Presentation.Home.asmdef';shared=[]
    for name in ('current-purchase-source-manifest.json','current-result-window-controller-source-manifest.json'):
        consumer=target.parent/name;document=json.loads(consumer.read_bytes());changed=False
        for row in document.get('installed_outputs',[]):
            if row['path']==assembly.relative_to(ROOT).as_posix()and row!=identity(assembly):
                row.update(identity(assembly));document.setdefault('shared_runtime_consumers',{})[row['path']]=target.relative_to(ROOT).as_posix();changed=True
        if changed:consumer.write_bytes((json.dumps(document,ensure_ascii=False,indent=2)+'\n').encode());shared.append(consumer)
    images=target.parent/'current-images-source-manifest.json';document=json.loads(images.read_bytes());changed=False
    for row in document.get('outputs',[]):
        if row['path']==assembly.relative_to(ROOT).as_posix():row.update(identity(assembly));changed=True
        if any(row['path']==path.relative_to(ROOT).as_posix()for path in shared):row.update(identity(ROOT/row['path']));changed=True
    if changed:images.write_bytes((json.dumps(document,ensure_ascii=False,indent=2)+'\n').encode());shared.append(images)
    (folder/'refreshed-consumers.json').write_bytes((json.dumps([path.relative_to(ROOT).as_posix()for path in shared])+'\n').encode())
    print('Recorded actual local public claim session and native transaction validation.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);record(parser.parse_args().work.resolve())
