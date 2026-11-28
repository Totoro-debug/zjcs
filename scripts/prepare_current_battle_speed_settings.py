"""Verify selected speed fields and compare the runtime selector with current official code."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from official_apk import ROOT
from official_source import OfficialSource
from official_tables import Constructors
from prepare_current_battle_hud import identity, work_directory


FIELDS=('Speeds','SpeedUIs','PlayModeSpeeds','RecordPlaybackSpeedDefaultIndex')
METHODS=('GetValidSpeedConfig','GetValidSpeedConfigImpl','TryGetBattleSpeedConfigByGamePlayModeType','IsLockSpeed')
RUNTIME=ROOT/'unity/Assets/Game/Runtime/Official/Combat/FightBattleSpeedSettings.cs'
RESOURCE=ROOT/'unity/Assets/Official/Combat/rules.json'
RECEIPT=ROOT/'assets/reference/battle-hud/current-speed-settings-source-manifest.json'


def sha(raw):return hashlib.sha256(raw).hexdigest()


def selected(value):return {key:value[key] for key in FIELDS}


def fingerprint(value):
    return sha(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode('utf-8'))


def method(source,name):
    match=re.search(r'(?m)^\t(?:public|private) static [^\n]+\b'+re.escape(name)+r'\(',source)
    if not match:raise ValueError('Review the selected official speed method: '+name)
    start=source.index('{',match.end());depth=1;end=start+1
    while depth:
        depth+=(source[end]=='{')-(source[end]=='}');end+=1
    return source[match.start():end]


def stage(work):
    work=work_directory(work);source=OfficialSource();cache=source.prepared_path;code=cache/'official-code'
    tables_path=cache/'all-tables-source-manifest.json';tables=json.loads(tables_path.read_bytes())
    table=code.parent/'official-data/game_settings.g.bytes'
    original,=[row for row in tables['inputs'] if ROOT/row['path']==table]
    code_manifest=identity(cache/'code-manifest.json');metadata=identity(code/'global-metadata.dat')
    if (tables['manifest']!=source.version or tables['apk_sha256']!=source.apk_sha256 or not tables['completed']
            or identity(table)['sha256']!=original['sha256'] or code_manifest['sha256']!=tables['code_manifest_sha256']
            or metadata['sha256']!=tables['metadata_sha256']):raise ValueError('Verify the selected speed table, code and metadata first')
    decoder=Constructors(code_root=code);settings=decoder.table(table.read_bytes(),'TbGameSettings');speed=selected(settings['Battle'])
    mode_source=(code/'common-source/Common/GamePlayModeType.cs').read_text('utf-8-sig')
    first_mode=mode_source[mode_source.index('{')+1:].split(',',1)[0].strip()
    if first_mode not in ('None','None = 0'):raise ValueError('Review the selected original None-mode numeric identity')
    consumer=selected(json.loads(RESOURCE.read_bytes())['game_settings']['Battle'])
    if consumer!=speed:raise ValueError('Migrate differing current speed fields before changing their runtime selector')
    path=code/'common-source/Common/GameSpeedExtensions.cs';text=path.read_text('utf-8-sig')
    methods={name:method(text,name) for name in METHODS}
    reference=(ROOT/'scripts/fixtures/current_battle_speed_reference_support.cs').read_text('utf-8-sig')
    reference+='\nnamespace CurrentSpeedReference\n{\nusing System.Collections.Generic;\npublic static class GameSpeedExtensions\n{\n'+'\n\n'.join(methods.values())+'\n}\n}\n'
    (work/'OfficialSpeedReference.cs').write_text(reference,encoding='utf-8')
    data='using System.Collections.Generic;\nusing CurrentSpeedReference;\npublic static class SourceCurrentSpeedData\n{\npublic static BattleSettings Create()\n{\nreturn new BattleSettings {\nSpeeds=new List<float>{'+','.join(repr(float(v))+'f' for v in speed['Speeds'])+'},\nSpeedUIs=new List<string>{'+','.join(json.dumps(v,ensure_ascii=True) for v in speed['SpeedUIs'])+'},\nPlayModeSpeeds=new List<GamePlayModeBattleSpeed>{\n'
    for mode in speed['PlayModeSpeeds']:
        data+='new GamePlayModeBattleSpeed{Type=(GamePlayModeType)'+str(mode['Type'])+',Speeds=new List<GamePlayModeSpeed>{'
        data+=','.join('new GamePlayModeSpeed{SpeedIndex='+str(entry['SpeedIndex'])+',Conditions=new List<int>{'+','.join(map(str,entry['Conditions']))+'}}' for entry in mode['Speeds'])+'}},\n'
    data+='}};\n}\n}\n';(work/'SourceCurrentSpeedData.cs').write_text(data,encoding='utf-8')
    schema=[]
    for name,body in decoder.sources.items():
        if not body:continue
        path=code/'common-source/Common'/(name+'.cs')
        if not path.exists():path=code/'common-source/Common.LubanGen'/(name+'.cs')
        schema.append(identity(path))
    proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,table_manifest=identity(tables_path),
        table=dict(identity(table),bundle=original['bundle'],path_id=original['path_id']),code_manifest=code_manifest,metadata=metadata,
        schema=schema,decoder=identity(ROOT/'scripts/official_tables.py'),
        official_code=[identity(code/'common-source/Common'/name) for name in ('GameSpeedExtensions.cs','BattleSettings.cs','GamePlayModeType.cs')],
        reference_methods={name:sha(body.encode('utf-8')) for name,body in methods.items()},
        resource=dict(path=RESOURCE.relative_to(ROOT).as_posix(),selector='game_settings.Battle',fields=speed,sha256_scope='canonical selected speed fields',sha256=fingerprint(speed)),
        outputs=[identity(RUNTIME)],generator=identity(Path(__file__).resolve()),
        validation_sources=[identity(ROOT/'scripts/fixtures'/name) for name in ('current_battle_speed_reference_support.cs','current_battle_speed_settings_checks.cs','current_battle_speed_unity_validation.cs','current_battle_speed_unity_validation_editor.cs')]+[identity(ROOT/'scripts/test_current_battle_speed_settings.ps1'),identity(ROOT/'scripts/prepare_current_battle_speed_unity_validation.py')],
        reference_outputs=[identity(work/name) for name in ('OfficialSpeedReference.cs','SourceCurrentSpeedData.cs')],
        scope='Only the four selected speed fields are verified against the current source; unrelated fields in the shared rules payload retain their actual sources.',
        operation='Exact mode, None-mode fallback, otherwise every configured speed. Preserve ordered duplicates, empty/locked results and condition evaluation before selected-index access. The desktop engine retains its index-based public API.')
    (work/'current-speed-settings-source-manifest.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Verified four current speed fields; staged unmodified official method bodies for differential checks.',flush=True)
    return proof


def verify():
    from conversion_provenance import verify_recorded_source
    proof=json.loads(RECEIPT.read_bytes());source=OfficialSource()
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:raise ValueError('Current speed source differs')
    for row in [proof['generator'],proof['decoder'],*proof['validation_sources']]:verify_recorded_source(row)
    for row in [proof['table_manifest'],proof['code_manifest'],proof['metadata'],*proof['schema'],*proof['official_code'],*proof['outputs']]:
        if identity(ROOT/row['path'])!=row:raise ValueError('A current speed input or runtime output changed: '+row['path'])
    if identity(ROOT/proof['table']['path'])['sha256']!=proof['table']['sha256']:raise ValueError('The current speed table changed')
    actual=selected(json.loads((ROOT/proof['resource']['path']).read_bytes())['game_settings']['Battle'])
    if actual!=proof['resource']['fields'] or fingerprint(actual)!=proof['resource']['sha256']:raise ValueError('Current speed consumer fields changed')
    print('Verified current official speed fields and runtime selection; unrelated rules fields are outside this receipt.',flush=True)


def record(work):
    work=work_directory(work);proof=json.loads((work/'current-speed-settings-source-manifest.json').read_bytes())
    result=json.loads((work/'speed-settings-result.json').read_bytes())
    if not result.get('passed'):raise ValueError('Complete the official-source differential speed checks first')
    result=json.loads((work/'speed-ui-result.json').read_bytes())
    if not result.get('passed'):raise ValueError('Complete the actual Unity speed widget/controller flow first')
    for row in [proof['generator'],proof['decoder'],*proof['validation_sources'],*proof['reference_outputs'],*proof['outputs']]:
        if identity(ROOT/row['path'])!=row:raise ValueError('A validated speed source or output changed: '+row['path'])
    project=work/'movement-effects-unity'
    for row in proof['outputs']:
        if sha((project/Path(row['path']).relative_to('unity')).read_bytes())!=row['sha256']:raise ValueError('The actual Unity speed selector differs from the installed source')
    for original,target in (
        (ROOT/'scripts/fixtures/current_battle_speed_unity_validation.cs',project/'Assets/Game/Validation/CurrentSpeed/CurrentBattleSpeedUnityValidationRunner.cs'),
        (ROOT/'scripts/fixtures/current_battle_speed_unity_validation_editor.cs',project/'Assets/Editor/CurrentBattleSpeedUnityValidation.cs'),
        *((ROOT/row['path'],project/'Assets/Game/Validation/CurrentSpeed'/Path(row['path']).name) for row in proof['reference_outputs'])):
        if original.read_bytes()!=target.read_bytes():raise ValueError('The actual Unity speed fixture changed: '+str(target))
    for name in ('Presentation/Combat/OfficialBattleRuntimeController.cs','Presentation/Combat/OfficialBattleHudView.cs',
                 'Presentation/Combat/OfficialBattleHudRenderer.cs','Official/Combat/FightBattlePhaseMachine.cs'):
        relative=Path('Assets/Game/Runtime')/name
        if (ROOT/'unity'/relative).read_bytes()!=(project/relative).read_bytes():raise ValueError('The actual speed controller/view dependency changed: '+name)
    proof.pop('reference_outputs');RECEIPT.write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode('utf-8'));verify()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path)
    phases=parser.add_mutually_exclusive_group();phases.add_argument('--record',action='store_true');phases.add_argument('--verify',action='store_true');args=parser.parse_args()
    if args.verify:verify()
    elif args.work:(record if args.record else stage)(args.work.resolve())
    else:parser.error('--work is required to stage or record')
