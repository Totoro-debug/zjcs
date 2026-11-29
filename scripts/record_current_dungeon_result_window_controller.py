"""Record verified current result-window staging and its installed source provider."""
import argparse
import json
from pathlib import Path
import re
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity,work_directory
from prepare_current_dungeon_award_content import verify
from conversion_provenance import verify_recorded_source


def record(work):
    work=work_directory(work);folder=work/'current-dungeon-result-window';project=work/'movement-effects-unity'
    source=folder/'source-manifest.json';proof=json.loads(source.read_bytes())
    inputs=folder/'validation-inputs.json';validation=json.loads(inputs.read_bytes());result=work/'dungeon-result-window-result.json'
    config=OfficialSource()
    if proof['manifest']!=config.version or proof['apk_sha256']!=config.apk_sha256:raise ValueError('Use the selected official source')
    if json.loads(result.read_bytes()).get('passed')is not True:raise ValueError('Pass current native import and award-content lifecycle checks')
    compatibility=verify();rows={row['path']:row for row in proof['outputs']}
    # Source receipts can be regenerated after a syntax-only port correction.
    # Rebind staging only by checking every actual compiled byte and metadata GUID.
    for row in proof['outputs']:
        staged=ROOT/row['staged']['path']
        if identity(staged)!=row['staged']:raise ValueError('Current staged native input changed')
        if row['path'].endswith('.meta'):continue
        target=project/validation['aliases'].get(row['path'],Path(row['path']).relative_to('unity').as_posix())
        if staged.read_bytes()!=target.read_bytes():raise ValueError('Compiled native input differs: '+row['path'])
        expected=ROOT/rows[row['path']+'.meta']['staged']['path']
        def token(path):
            value,=re.findall(r'^guid: ([a-f0-9]{32})$',path.read_text('utf-8-sig'),re.M)
            return value
        if token(expected)!=token(Path(str(target)+'.meta')):raise ValueError('Compiled native reference identity changed')
    for row in (proof['generator'],proof['binding_generator'],validation['generator'],validation['editor'],validation['runner']):verify_recorded_source(row)
    for row in validation['runtime']:
        if identity(ROOT/row['source']['path'])!=row['source']or identity(ROOT/row['compiled']['path'])!=row['compiled']:raise ValueError('Current compiled runtime changed')
        if not row.get('operation')and row['source']['sha256']!=row['compiled']['sha256']:raise ValueError('Compile the actual production runtime')
        if row.get('operation'):
            expected=(ROOT/row['source']['path']).read_text('utf-8-sig').replace('public sealed partial class DailyDungeonResultPanelAdapter\n','public sealed partial class DailyDungeonResultPanelAdapter : MonoBehaviour\n')
            if (ROOT/row['compiled']['path']).read_text('utf-8-sig')!=expected:raise ValueError('Isolated partial declaration differs')
    for row in (validation['runner'],validation['compiled_runner']):
        if identity(ROOT/row['path'])!=row:raise ValueError('Actual lifecycle runner changed')
    if validation['runner']['sha256']!=validation['compiled_runner']['sha256']:raise ValueError('Compile the exact lifecycle runner')
    paths=[]
    base=ROOT/'unity/Assets/Game/Runtime'
    for relative in ('Official/DungeonSettlementUI/DailyDungeonAwardContent.cs','Official/DungeonSettlementUI/IDailyDungeonAwardContentHost.cs',
        'Presentation/Home/DailyDungeonResultPanelAdapter.Native.cs'):
        paths.extend((base/relative,Path(str(base/relative)+'.meta')))
    paths.extend(base/relative for relative in ('Official/DungeonSettlementUI/Zjcs.Official.DungeonSettlementUI.asmdef',
        'Presentation/Home/DailyDungeonResultPanelAdapter.cs','Presentation/Home/Zjcs.Presentation.Home.asmdef'))
    receipt=dict(manifest=config.version,apk_sha256=config.apk_sha256,generator=identity(Path(__file__).resolve()),
        controller_compatibility=compatibility,staged_native_source=identity(source),validation=identity(inputs),validation_result=identity(result),
        native_adaptations=proof['native_adaptations'],installed_outputs=[identity(path)for path in paths],
        scope='Complete current native main-window graph staged in generic paths; imported hierarchy, typed native fields, current shared prefab references, exact BGM event identities and inactive instantiation passed. Full current AwardContent source port passed actual native scroll merge/filter/order/delay/state and clear/reuse checks through explicit item services. Only source provider and serialized fields installed; native main-window payload, local claim/close bindings, music-bank playback and complete rendered result flow remain pending. No legacy main-window asset retired by this step.')
    target=ROOT/'assets/reference/dungeon-ui/current-result-window-controller-source-manifest.json'
    target.write_bytes((json.dumps(receipt,ensure_ascii=False,indent=2)+'\n').encode())
    print('Recorded current native main-window import and complete award-content provider; full flow remains pending.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);record(parser.parse_args().work.resolve())
