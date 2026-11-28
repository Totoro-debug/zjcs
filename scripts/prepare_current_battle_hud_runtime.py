"""Port the complete selected FightMainPanel module orchestration for native binding."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import uuid

from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity, work_directory


DEST=ROOT/'unity/Assets/Game/Runtime/Official/BattleHudUI'
RECEIPT=ROOT/'assets/reference/battle-hud/current-module-runtime-source-manifest.json'
NAMES=('FightMainPanel','GameUIBase','FightPanelModuleBase','FightPanelModuleSlotProxy',
    'IFightMainPanel','IFightMainPanelCommonContext','IFightPanelModule','IFightPanelModuleService',
    'IFightPanelBusinessModule','EVisibilityOwner','CommonMutexConfig','BulletScreenMutexConfigBase',
    'BulletScreenMutexSkillConfig','BulletScreenMutexChatConfig','IFightMainPanelSkillModule',
    'IFightMainPanelChatModule','IFightMainPanelBulletScreenModule','FightMainPanelSyncRotateAnimation',
    'ISyncRotateAnimationProvider','FightMainPanelExtBehaviour','EUIInstantiateFlag')


def sha(raw):return hashlib.sha256(raw).hexdigest()


def port(text,name):
    text=re.sub(r'^\s*//IL_[^\n]*\n','',text,flags=re.M)
    text=re.sub(r'^using (?:Framework(?:\.[\w.]+)?|R3|Common);\n','',text,flags=re.M)
    text=re.sub(r'^\s*\[Inject\]\n','\n',text,flags=re.M)
    text=re.sub(r'\bMyFight\b','BattleHudFight',text)
    text=re.sub(r'\bIFightRootProxy\b','IBattleHudFightRoot',text)
    text=text.replace('Disposable.AddTo<AssetOperationHandle<GameObject>>(',
        'BattleHudDisposable.AddTo<IBattleHudAssetHandle<GameObject>>(')
    text=text.replace('UIUtils.Instantiate','BattleHudUIUtils.Instantiate')
    text=text.replace('private IResourceLoader ResourceLoader { get; set; }',
        'public IBattleHudResourceLoader ResourceLoader { private get; set; }')
    text=text.replace('protected IBattleHudFightRoot mFightRoot { get; set; }',
        'public IBattleHudFightRoot mFightRoot { protected get; set; }')
    text=text.replace('FightSettings FightSettings { get; }','IBattleHudFightSettings FightSettings { get; }')
    text=text.replace('private IScriptableObjectConfig<FightSettings> mSettings { get; set; }',
        'public IBattleHudSettingsConfig mSettings { private get; set; }')
    text=text.replace('FightSettings IFightMainPanel.FightSettings','IBattleHudFightSettings IFightMainPanel.FightSettings')
    if name=='FightMainPanel':text=text.replace('private const int kMaxFlushRound = 3;',
        'public IBattleHudServices Host { get; set; }\n\n\tprivate const int kMaxFlushRound = 3;')
    if name=='IFightMainPanel':text=text.replace('{','{\n\tIBattleHudServices Host { get; }',1)
    text=text.replace('FightSkillListDataProvider provider','object provider')
    text=text.replace('PlayerFightResult fightResult','object fightResult')
    text=text.replace('MeManager.Instance.GameData.IsGamePlayback','panel.Host.GameData.IsGamePlayback')
    text=text.replace('FightUtils.GetShowBulletScreenId(panel.MyGame)','BattleHudFightUtils.GetShowBulletScreenId(panel)')
    return ('namespace Zjcs.Official.BattleHudUI\n{\nusing Object = UnityEngine.Object;\n'
        'using UIBase = Zjcs.Official.ProfessionUI.UIBase;\n'
        'using DisposableBag = Zjcs.Official.WorldUI.WorldStatusDisposableBag;\n'+text+'\n}\n')


def stage(work):
    work=work_directory(work);source=OfficialSource();code=source.prepared_path/'official-code'
    native_path=ROOT/'assets/reference/battle-hud/current-panel-source-manifest.json'
    native=json.loads(native_path.read_bytes());export=json.loads((ROOT/native['native_export']['path']).read_bytes())
    code_manifest=identity(source.prepared_path/'code-manifest.json')
    if (native['manifest']!=source.version or native['apk_sha256']!=source.apk_sha256 or not export['completed']
            or export['code_manifest_sha256']!=code_manifest['sha256']):
        raise ValueError('The original native HUD and selected managed code sources differ')
    outputs={};inputs=[]
    for name in NAMES:
        path=code/'client-source'/(name+'.cs');inputs.append(identity(path))
        outputs[DEST/(name+'.cs')]=port(path.read_text('utf-8-sig'),name)
    path=code/'framework-firstpass-source/AssetGuidProxy.cs';inputs.append(identity(path))
    outputs[DEST/'AssetGuidProxy.cs']=port(path.read_text('utf-8-sig'),'AssetGuidProxy')
    for name in ('BattleHudServices','BattleHudDiagnostics','BattleHudFight','BattleHudServiceScope'):
        path=ROOT/'scripts/templates'/(name+'.cs');inputs.append(identity(path));outputs[DEST/(name+'.cs')]=path.read_text('utf-8-sig')
    definition=dict(name='Zjcs.Official.BattleHudUI',rootNamespace='Zjcs.Official.BattleHudUI',
        references=['Zjcs.Official.WorldUI','Zjcs.Official.ProfessionUI'])
    outputs[DEST/'Zjcs.Official.BattleHudUI.asmdef']=json.dumps(definition,indent=2)+'\n'
    raw={path:text.replace('\r\n','\n').replace('\n','\r\n').encode('utf-8') for path,text in outputs.items()}
    for path in list(raw):
        meta=Path(str(path)+'.meta')
        key=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-battle-hud-runtime:'+path.relative_to(ROOT).as_posix()).hex
        expected=('fileFormatVersion: 2\r\nguid: '+key+'\r\n')
        if path.suffix=='.cs':expected+=('MonoImporter:\r\n  externalObjects: {}\r\n  serializedVersion: 2\r\n  defaultReferences: []\r\n'
            '  executionOrder: 0\r\n  icon: {instanceID: 0}\r\n  userData:\r\n  assetBundleName:\r\n  assetBundleVariant:\r\n')
        else:expected+='AssemblyDefinitionImporter:\r\n  externalObjects: {}\r\n  userData:\r\n  assetBundleName:\r\n  assetBundleVariant:\r\n'
        raw[meta]=expected.encode('utf-8')
    meta=Path(str(DEST)+'.meta');key=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-battle-hud-runtime:directory').hex
    raw[meta]=('fileFormatVersion: 2\r\nguid: '+key+'\r\nfolderAsset: yes\r\nDefaultImporter:\r\n  externalObjects: {}\r\n  userData:\r\n  assetBundleName:\r\n  assetBundleVariant:\r\n').encode()
    planned=[]
    for path,data in raw.items():
        staged=work/'battle-hud-runtime-staged'/path.relative_to(ROOT);staged.parent.mkdir(parents=True,exist_ok=True);staged.write_bytes(data)
        planned.append(dict(path=path.relative_to(ROOT).as_posix(),sha256=sha(data),staged=staged.relative_to(ROOT).as_posix(),
            previous_sha256=sha(path.read_bytes()) if path.exists() else None))
    known={row['path']:row['sha256'] for row in native['interface_sources']}
    for row in inputs:
        if row['path'] in known and row['sha256']!=known[row['path']]:raise ValueError('The recovered HUD code changed: '+row['path'])
    proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,code_manifest=code_manifest,
        native_hud_inputs=identity(native_path),inputs=inputs,outputs=planned,
        dependencies=[identity(ROOT/'unity/Assets/Game/Runtime/Official/ProfessionUI/UIBase.cs'),
                      identity(ROOT/'unity/Assets/Game/Runtime/Official/WorldUI/WorldStatusSpriteServices.cs'),
                      identity(code/'client-source/FightUtils.cs'),identity(code/'client-source/FightSettings.cs'),identity(code/'client-source/UIUtils.cs')],
        generator=identity(Path(__file__).resolve()),
        scope='Complete current common/business module orchestration and contracts. Native HUD prefab binding and replacement remain required; the historical main HUD stays active until all original components can be bound.',
        adaptations=['Desktop fight/scene/settings/resource interfaces replace dependency injection and client-singleton reads.',
            'Reuse the original UIBase lifecycle and exact R3 disposable bag port; preserve native serialized field names and types at the Unity boundary.',
            'Opaque result and skill-provider parameters preserve reference identity; their data/behavior remains owned by the result and skill modules.',
            'Retain every module lifecycle, ordering, type/service lookup, mutex branch, reentrant flush limit, animator rebind, exception boundary and resource release.',
            'Selected UIUtils instantiate/reset, FightUtils bullet-screen selection and FightSettings chat-stage membership retain their original branch/order behind desktop context bindings.'])
    (work/'current-hud-runtime-source-manifest.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Staged current native HUD orchestration:',len(NAMES)+1,'official source files;',len(planned),'runtime/metadata outputs.',flush=True)
    return proof


def verify():
    from conversion_provenance import verify_recorded_source
    proof=json.loads(RECEIPT.read_bytes());source=OfficialSource()
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:raise ValueError('Current HUD module source differs')
    verify_recorded_source(proof['generator'])
    for row in proof['inputs']:
        if (ROOT/row['path']).is_relative_to(ROOT/'scripts'):verify_recorded_source(row)
        elif identity(ROOT/row['path'])!=row:raise ValueError('Original HUD module source changed: '+row['path'])
    for row in [proof['code_manifest'],proof['native_hud_inputs'],*proof['dependencies'],*proof['outputs']]:
        if identity(ROOT/row['path'])!=row:raise ValueError('Current HUD module input or payload changed: '+row['path'])
    for row in [proof['validation']['generator'],*proof['validation']['fixtures']]:verify_recorded_source(row)
    print('Verified complete selected HUD orchestration:',len(proof['outputs']),'current runtime/metadata files; native HUD binding remains separate.',flush=True)


def activate(work):
    work=work_directory(work);proof=json.loads((work/'current-hud-runtime-source-manifest.json').read_bytes())
    result=json.loads((work/'hud-runtime-result.json').read_bytes())
    if not result.get('passed'):raise ValueError('Complete the real native HUD module lifecycle tests first')
    for row in [proof['generator'],proof['code_manifest'],proof['native_hud_inputs'],*proof['inputs'],*proof['dependencies'],
                proof['validation']['generator'],*proof['validation']['fixtures'],*proof['validation']['outputs']]:
        if identity(ROOT/row['path'])!=row:raise ValueError('A current HUD module source or validated fixture changed: '+row['path'])
    project=work/'movement-effects-unity'
    for row in proof['outputs']:
        path=ROOT/row['path']
        if not (path.is_relative_to(DEST) or path==Path(str(DEST)+'.meta')) or path.is_symlink():raise ValueError('Unexpected HUD module output path')
        if (sha(path.read_bytes()) if path.exists() else None)!=row['previous_sha256']:raise ValueError('A previous HUD module file changed: '+row['path'])
        for staged in (ROOT/row['staged'],project/Path(row['path']).relative_to('unity')):
            if sha(staged.read_bytes())!=row['sha256']:raise ValueError('Validate the exact current HUD module payload: '+row['path'])
    for row in proof['outputs']:
        path=ROOT/row['path'];path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes((ROOT/row['staged']).read_bytes())
    proof['outputs']=[dict(path=row['path'],sha256=row['sha256']) for row in proof['outputs']]
    # Runtime fixture products remain disposable; their source and generator identities are retained.
    proof['validation'].pop('outputs')
    RECEIPT.write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode('utf-8'))
    verify()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path)
    phases=parser.add_mutually_exclusive_group();phases.add_argument('--activate',action='store_true');phases.add_argument('--verify',action='store_true');args=parser.parse_args()
    if args.verify:verify()
    elif args.work:(activate if args.activate else stage)(args.work.resolve())
    else:parser.error('--work is required to stage or activate')
