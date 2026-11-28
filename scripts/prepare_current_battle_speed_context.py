"""Decode the selected complete stage/mode lookups and speed-view context."""
import argparse
import hashlib
import json
from pathlib import Path
import uuid
from official_apk import ROOT
from official_source import OfficialSource
from official_tables import Constructors
from npc_travel_language import language
from prepare_current_battle_hud import identity, work_directory

RUNTIME=ROOT/'unity/Assets/Game/Runtime/Offline/BattleSpeedUI'
RESOURCE=ROOT/'unity/Assets/Official/Combat/Speed/Resources/Combat/Speed/current-context.json'
RECEIPT=ROOT/'assets/reference/battle-hud/current-speed-context-source-manifest.json'
TEXTS=('function_limit_level','ui_game_speed_change_tip_in_match_text','ui_game_speed_ui_tip_text',
    'ui_game_speed_tip_join_cause_text','ui_common_count_plus')


def sha(raw):return hashlib.sha256(raw).hexdigest()


def source_method(text,signature):
    start=text.index(signature);opening=text.index('{',start);depth=1;end=opening+1
    while depth:
        depth+=(text[end]=='{')-(text[end]=='}');end+=1
    return text[start:end]


def stage(work):
    work=work_directory(work);source=OfficialSource();cache=source.prepared_path;code=cache/'official-code'
    manifest_path=cache/'all-tables-source-manifest.json';manifest=json.loads(manifest_path.read_bytes())
    if (manifest['manifest']!=source.version or manifest['apk_sha256']!=source.apk_sha256 or not manifest['completed']
            or identity(cache/'code-manifest.json')['sha256']!=manifest['code_manifest_sha256']
            or identity(code/'global-metadata.dat')['sha256']!=manifest['metadata_sha256']):
        raise ValueError('Verify current speed context inputs first')
    decoder=Constructors(code_root=code);inputs=[identity(manifest_path),identity(cache/'code-manifest.json'),identity(code/'global-metadata.dat')];tables={}
    for name,typ in (('stage','TbStageInfo'),('game_play_mode','TbGamePlayModeInfo'),('function_limit','TbFunctionLimitInfo'),('game_settings','TbGameSettings')):
        path=cache/'official-data'/(name+'.g.bytes');row,=[r for r in manifest['inputs']if r['path']==path.relative_to(ROOT).as_posix()]
        if identity(path)['sha256']!=row['sha256']:raise ValueError('Changed current speed context table: '+name)
        tables[name]=decoder.table(path.read_bytes(),typ);inputs.append(identity(path))
    gate,=[r for r in tables['function_limit']if r['Type']==3 and r['Key0']==0 and r['Key1']==0]
    if gate['Condition']['_type']!='LevelCondition':raise ValueError('Port the changed accelerate restriction condition')
    settings=tables['game_settings'];texts,sources=language(TEXTS,source=source)
    if set(texts)!=set(TEXTS):raise ValueError('Recover all current speed restriction messages')
    data=dict(Battle={key:settings['Battle'][key]for key in ('Speeds','SpeedUIs','PlayModeSpeeds','RecordPlaybackSpeedDefaultIndex')},
        RealTeamGameSpeed=settings['RealTeamGameSpeed'],FunctionLimit=gate,
        Stages=[{key:r[key]for key in ('Id','Type','JoinInMiddle')}for r in tables['stage']],
        Modes=[{key:r[key]for key in ('GamePlayMode','StageTypes')}for r in tables['game_play_mode']],
        Texts=[dict(Key=key,Value=texts[key])for key in TEXTS])
    if len({r['Id']for r in data['Stages']})!=len(data['Stages']):raise ValueError('Duplicate original stage identities')
    stage_types=[t for mode in data['Modes']for t in mode['StageTypes']]
    if len(set(stage_types))!=len(stage_types):raise ValueError('Duplicate current stage-mode mapping')
    template=ROOT/'scripts/templates/OfflineBattleSpeedCatalog.cs';inputs.append(identity(template))
    for name in ('GameSpeedExtensions','GamePlayModeInfoParser','StageInfoParser','PlayerUtils','FunctionLimitInfoParser','LevelCondition','Formula','LanguageUtils'):
        inputs.append(identity(code/'common-source/Common'/(name+'.cs')))
    outputs={RESOURCE:json.dumps(data,ensure_ascii=False,separators=(',',':'))+'\n',
        RUNTIME/'OfflineBattleSpeedCatalog.cs':template.read_text('utf-8-sig'),
        RUNTIME/'Zjcs.Offline.BattleSpeedUI.asmdef':json.dumps(dict(name='Zjcs.Offline.BattleSpeedUI',rootNamespace='Zjcs.Offline.BattleSpeedUI',references=['Zjcs.Official.BattleSpeedUI']),indent=2)+'\n'}
    raw={p:t.replace('\r\n','\n').replace('\n','\r\n').encode()for p,t in outputs.items()}
    for path in list(raw):
        guid=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-battle-speed-context:'+path.relative_to(ROOT).as_posix()).hex
        meta='fileFormatVersion: 2\r\nguid: '+guid+'\r\n'
        if path.suffix=='.cs':meta+='MonoImporter:\r\n  externalObjects: {}\r\n  serializedVersion: 2\r\n  defaultReferences: []\r\n  executionOrder: 0\r\n  icon: {instanceID: 0}\r\n'
        elif path.suffix=='.asmdef':meta+='AssemblyDefinitionImporter:\r\n  externalObjects: {}\r\n'
        else:meta+='TextScriptImporter:\r\n  externalObjects: {}\r\n'
        raw[Path(str(path)+'.meta')]=(meta+'  userData:\r\n  assetBundleName:\r\n  assetBundleVariant:\r\n').encode()
    guid=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-battle-speed-context:folder').hex
    raw[Path(str(RUNTIME)+'.meta')]=('fileFormatVersion: 2\r\nguid: '+guid+'\r\nfolderAsset: yes\r\nDefaultImporter:\r\n  externalObjects: {}\r\n  userData:\r\n  assetBundleName:\r\n  assetBundleVariant:\r\n').encode()
    rows=[]
    for path,value in raw.items():
        target=work/'battle-speed-context-staged'/path.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(value)
        rows.append(dict(path=path.relative_to(ROOT).as_posix(),staged=target.relative_to(ROOT).as_posix(),sha256=sha(value)))
    schema=[]
    for name,body in decoder.sources.items():
        if not body:continue
        path=code/'common-source/Common'/(name+'.cs')
        if not path.exists():path=code/'common-source/Common.LubanGen'/(name+'.cs')
        schema.append(identity(path))
    proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,inputs=inputs,schema=schema,languages=sources,
        outputs=rows,generator=identity(Path(__file__).resolve()),decoder=identity(ROOT/'scripts/official_tables.py'),
        scope='Complete current stage identity/type/join lookups, stage-mode mapping, speed settings and accelerate gate/localized messages; unrelated stage and gameplay rules are outside this projection.')
    common=code/'common-source/Common'
    parser=(common/'GamePlayModeInfoParser.cs').read_text('utf-8-sig');stages=(common/'StageInfoParser.cs').read_text('utf-8-sig');formula=(common/'Formula.cs').read_text('utf-8-sig')
    oracle='''using System;\nusing System.Collections.Generic;\nusing Zjcs.Official.BattleSpeedUI;\nnamespace OriginalSpeedContextReference {\npublic sealed class GamePlayModeInfo {public GamePlayModeType GamePlayMode;}\npublic sealed class Parser {\nreadonly Dictionary<StageType,GamePlayModeInfo> mStageType2GamePlayModeLookup=new Dictionary<StageType,GamePlayModeInfo>();\npublic Parser(Zjcs.Offline.BattleSpeedUI.OfflineBattleSpeedCatalog.Mode[] modes) {foreach(var mode in modes) foreach(int stage in mode.StageTypes) mStageType2GamePlayModeLookup.Add((StageType)stage,new GamePlayModeInfo{GamePlayMode=(GamePlayModeType)mode.GamePlayMode});}\n'''
    oracle+=source_method(parser,'public GamePlayModeType GetGamePlayModeByStageType(')+'\n'
    oracle+=source_method(stages,'public bool IsTeamChallengeStage(')+'\n'+source_method(stages,'public bool IsDomainTeamChallengeStage(')+'\n}\npublic static class Formula {\n'
    oracle+=source_method(formula,'public static bool Compare<T>(T lhs, string op, T rhs)')+'\n}\n}\n'
    oracle_path=work/'OriginalSpeedContextReference.cs';oracle_path.write_text(oracle,encoding='utf-8');proof['reference']=identity(oracle_path)
    (work/'current-speed-context-source-manifest.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Staged current speed context:',len(data['Stages']),'stages;',len(data['Modes']),'modes; accelerate gate:',gate['Condition'],';',len(rows),'outputs.',flush=True)
    return proof


def check_sources(proof):
    from conversion_provenance import verify_recorded_source
    source=OfficialSource()
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:raise ValueError('Current speed context source differs')
    for row in (proof['generator'],proof['decoder']):verify_recorded_source(row)
    for row in proof['inputs']+proof['schema']:
        if row['path'].startswith('scripts/'):verify_recorded_source(row)
        elif identity(ROOT/row['path'])!=row:raise ValueError('Current speed context input changed: '+row['path'])


def activate(work):
    work=work_directory(work);proof=json.loads((work/'current-speed-context-source-manifest.json').read_bytes());check_sources(proof)
    native=json.loads((work/'current-speed-ui-native-source-manifest.json').read_bytes());native['context']=proof
    from prepare_current_battle_speed_native_validation import fingerprint
    result=json.loads((work/'native-speed-ui-result.json').read_bytes())
    if not result.get('passed') or result.get('inputs')!=fingerprint(native):raise ValueError('Complete exact current context and native speed Play Mode checks first')
    project=work/'movement-effects-unity'
    for row in proof['outputs']:
        path=ROOT/row['path'];staged=ROOT/row['staged']
        if sha(staged.read_bytes())!=row['sha256'] or sha((project/Path(row['path']).relative_to('unity')).read_bytes())!=row['sha256']:raise ValueError('Validate the exact current speed context output: '+row['path'])
        if path.exists() and sha(path.read_bytes())!=row['sha256']:raise ValueError('Preserve an existing speed context output: '+row['path'])
    for name in ('current_battle_speed_context_checks.cs','current_battle_speed_native_validation.cs'):
        source=ROOT/'scripts/fixtures'/name;target=project/'Assets/Game/Validation/CurrentNativeSpeed'/('CurrentBattleSpeedContextChecks.cs'if 'context_checks'in name else 'CurrentBattleSpeedNativeValidationRunner.cs')
        if source.read_bytes()!=target.read_bytes():raise ValueError('Validate the exact current speed context fixture')
    for row in proof['outputs']:
        path=ROOT/row['path'];path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes((ROOT/row['staged']).read_bytes())
    proof['outputs']=[dict(path=r['path'],sha256=r['sha256'])for r in proof['outputs']];proof.pop('reference')
    proof['validation_sources']=[identity(ROOT/'scripts/fixtures'/name)for name in ('current_battle_speed_context_checks.cs','current_battle_speed_native_validation.cs')]
    RECEIPT.write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode());verify()


def verify():
    from conversion_provenance import verify_recorded_source
    proof=json.loads(RECEIPT.read_bytes());check_sources(proof)
    for row in proof['validation_sources']:verify_recorded_source(row)
    for row in proof['outputs']:
        if identity(ROOT/row['path'])!=row:raise ValueError('Current installed speed context differs: '+row['path'])
    print('Verified current native speed settings, complete stage/mode lookups, accelerate gate and localized restriction messages.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path)
    parser.add_argument('--activate',action='store_true');parser.add_argument('--verify',action='store_true');args=parser.parse_args()
    if args.verify:verify()
    elif args.work is None:parser.error('--work is required')
    elif args.activate:activate(args.work.resolve())
    else:stage(args.work.resolve())
