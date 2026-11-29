"""Record the validated current claim controller for native result-window binding."""
import argparse
import json
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity,work_directory
from prepare_current_dungeon_claim_controller import DIRECTORY,verify
from conversion_provenance import verify_recorded_source


def record(work):
    work=work_directory(work);folder=work/'current-dungeon-claim';config=OfficialSource()
    source=folder/'source-manifest.json';proof=json.loads(source.read_bytes())
    validation_path=folder/'validation-inputs.json';validation=json.loads(validation_path.read_bytes());result=work/'dungeon-claim-result.json'
    if proof['manifest']!=config.version or proof['apk_sha256']!=config.apk_sha256:raise ValueError('Use the selected official source')
    if validation['source']!=identity(source)or json.loads(result.read_bytes()).get('passed')is not True:raise ValueError('Validate the exact current native claim subtree first')
    compatibility=verify()
    if validation['controller_compatibility']!=compatibility:raise ValueError('Current original claim controller changed')
    for row in (proof['generator'],proof['binding_generator'],validation['generator'],validation['editor'],validation['runner']):verify_recorded_source(row)
    for row in validation['runtime']:
        if identity(ROOT/row['source']['path'])!=row['source']or identity(ROOT/row['compiled']['path'])!=row['compiled']or row['source']['sha256']!=row['compiled']['sha256']:
            raise ValueError('Validated actual claim runtime changed')
    for row in [validation['compiled_runner'],*validation['outputs']]:
        if row['path'].endswith('/Assets/Official/Dungeons/Confirmation/LanguageFont.asset')and identity(ROOT/row['path'])!=row:
            from install_current_dungeon_leave import discard_isolated_font_cache
            leave=json.loads((ROOT/'assets/reference/dungeon-ui/current-leave-source-manifest.json').read_bytes())
            discard_isolated_font_cache(work,leave,row)
        if identity(ROOT/row['path'])!=row:raise ValueError('Native claim validation input changed: '+row['path'])
    if validation['compiled_runner']['sha256']!=validation['runner']['sha256']:raise ValueError('Compile the exact claim lifecycle runner')
    inputs=[]
    for name in ('DailyDungeonCostMoneyContent.cs','DailyDungeonDifficulty.cs','IDailyDungeonClaimHost.cs','Zjcs.Official.DungeonSettlementUI.asmdef'):
        inputs.extend((DIRECTORY/name,Path(str(DIRECTORY/name)+'.meta')))
    inputs.append(Path(str(DIRECTORY)+'.meta'))
    receipt=dict(manifest=config.version,apk_sha256=config.apk_sha256,generator=identity(Path(__file__).resolve()),
        compatibility=compatibility,validation=identity(validation_path),validation_result=identity(result),
        native_source=[row['source']for row in proof['prefabs']],native_adaptations=proof['native_adaptations'],
        installed_outputs=[identity(path)for path in inputs],
        scope='Complete current claim controller source adapted through explicit player/event/clock/dialog/request services. Exact native subtree import, original serialized fields and managed states, confirmation arguments and count recomputation, concurrent-request guard, failure/retry/success, purchase entry, day-decision delegation, benefit/day/count subscriptions, private route and native rendered states passed. Standalone subtree remains validation input; complete result-window and local inventory host integration remain pending.')
    target=ROOT/'assets/reference/dungeon-ui/current-claim-controller-source-manifest.json';target.write_bytes((json.dumps(receipt,ensure_ascii=False,indent=2)+'\n').encode())
    print('Recorded the current source claim controller and exact native subtree validation.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);record(parser.parse_args().work.resolve())
