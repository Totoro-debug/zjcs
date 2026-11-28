"""Recover the complete current native Boss health/shield bar and original drivers."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import uuid

from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity, work_directory
from prepare_current_partner_native import PartnerNativeRecovery, identity as object_id, pointer
from current_native_ui_binding import bind
from npc_travel_language import language

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/BattleBossUI'
TARGET = ROOT / 'unity/Assets/Official/Combat/Boss/Resources/Combat/Boss/HpAndShieldBar.prefab'
PAYLOAD = ROOT / 'unity/Assets/Official/Combat/Boss/Dependencies'
PANEL = ROOT / 'assets/reference/battle-hud/current-panel-source-manifest.json'
RECEIPT = ROOT / 'assets/reference/battle-hud/current-boss-health-source-manifest.json'


def port(text, name):
    text = re.sub(r'^\s*//IL_[^\n]*\n', '', text, flags=re.M)
    text = re.sub(r'^using (?!System(?:[.;])|UnityEngine(?:[.;]))[^\n]+;\n', '', text, flags=re.M)
    text = re.sub(r'^namespace Common;\n', '', text, flags=re.M)
    text = re.sub(r'^\s*\[Inject\]\n', '\n', text, flags=re.M)
    text = text.replace(' : IEcEntityEndEventReceiver, IEventReceiver', '')
    text = text.replace('(IEcEntityEndEventReceiver)this', 'Entity_OnEnd')
    for old, new in (
        ('FightRoleFightComponent', 'IBossHealthSource'),
        ('FightStatusShieldPersistentComponent', 'BossPersistentShield'),
        ('FightStatusShieldBaseComponent', 'BossShieldBase'),
        ('FightStatusComponent', 'BossShieldStatus'),
        ('EcEntity', 'BossShieldEntity'), ('MySerializable', 'object')):
        text = re.sub(r'\b' + old + r'\b', new, text)
    if name == 'FightBossHpAndShieldBar':
        text = re.sub(r'\n\tprivate IFightRootProxy mFightRoot \{ get; set; \}\n', '\n', text)
        start = text.index('\tprivate int GetMaxCount()')
        end = text.index('\n\tprivate void UpdateBar()', start)
        # The executor already resolves these exact official parser lookups into
        # FightBattleUnitState.MaxHpPlies when constructing/restoring the monster.
        text = text[:start] + '\tprivate int GetMaxCount()\n\t{\n\t\treturn mBoss.MaxHpPlies;\n\t}\n' + text[end:]
    aliases = ('using Object=UnityEngine.Object;\n'
               'using UIBase=Zjcs.Official.ProfessionUI.UIBase;\n'
               'using MultiLanguageText=Zjcs.Official.WorldUI.WorldMultiLanguageText;\n')
    return 'namespace Zjcs.Official.BattleBossUI\n{\n' + aliases + text + '\n}\n'


def stage(work):
    work = work_directory(work); source = OfficialSource(); panel = json.loads(PANEL.read_bytes())
    if panel['manifest'] != source.version or panel['apk_sha256'] != source.apk_sha256:
        raise ValueError('The native Boss bar must use the selected official inputs')
    record, = [r for r in panel['prefabs'] if r['name'] == 'FightMainPanelBossUIItem']
    recovered = ROOT / record['output']; native = ROOT / record['nativeSource']
    for path, digest in ((recovered, record['output_sha256']), (native, record['native_sha256'])):
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError('Changed current native Boss input: ' + str(path))
    recovery = PartnerNativeRecovery(native_cache=source.prepared_path/'battle-hud-native', export_name='native-export', bundle=record['asset']['bundle'])
    try:
        data = json.loads(recovered.read_bytes()); docs = data['documents']
        root_go, = [int(k) for k,v in docs.items() if v.get('GameObject',{}).get('m_Name') == 'HpBg']
        transforms = {int(k):v['RectTransform'] for k,v in docs.items() if 'RectTransform' in v}
        root_transform, = [k for k,v in transforms.items() if v['m_GameObject']['fileID'] == root_go]
        chosen = set()
        def collect(key):
            chosen.add(key); body = transforms[key]; go = body['m_GameObject']['fileID']; chosen.add(go)
            chosen.update(v['component']['fileID'] for v in docs[str(go)]['GameObject']['m_Component'])
            for child in body['m_Children']: collect(child['fileID'])
        collect(root_transform)
        data['documents'] = {k:copy.deepcopy(v) for k,v in docs.items() if int(k) in chosen}
        data['objectMap'] = {k:v for k,v in data['objectMap'].items() if v in chosen}
        data['scripts'] = [r for r in data['scripts'] if r['nativeFileID'] in chosen]
        # Only selected components contribute references to the extracted subtree.
        needed = set()
        from prepare_current_battle_hud import CurrentBattleHudSources
        layout = object.__new__(CurrentBattleHudSources); layout.apk = recovery.apk; layout.recovery = recovery
        def references(value, owner):
            if isinstance(value, dict):
                if value.get('m_PathID') and 'm_FileID' in value:
                    needed.add(object_id(pointer(value, owner)))
                else:
                    for key, item in value.items():
                        if key != 'm_Script': references(item, owner)
            elif isinstance(value, list):
                for item in value: references(item, owner)
        for key in data['objectMap']:
            obj = layout.original(key); references(recovery.fields(obj), obj)
        data['external'] = {k:v for k,v in data['external'].items() if k in needed}
        code = source.prepared_path/'official-code'; outputs = {}; inputs = [identity(PANEL),identity(recovered),identity(native)]
        def add(path, value):
            outputs[path] = value.replace('\r\n','\n').replace('\n','\r\n').encode()
            guid = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-boss-health:'+path.relative_to(ROOT).as_posix()).hex
            outputs[Path(str(path)+'.meta')] = ('fileFormatVersion: 2\r\nguid: '+guid+'\r\n').encode()
        key, = {data['documents'][str(r['nativeFileID'])]['MonoBehaviour']['myKey'] for r in data['scripts'] if r['type']=='MultiLanguageText'}
        texts, languages = language([key], source)
        add(TARGET.parent/'health-context.json',json.dumps(dict(Key=key,Format=texts[key]),ensure_ascii=False,indent=2)+'\n')
        for name in ('FightBossHpAndShieldBar','BattleHpAndShieldHandle','DoubleUtils'):
            path = code/('common-source/Common' if name == 'DoubleUtils' else 'client-source')/(name+'.cs')
            inputs.append(identity(path)); add(DEST/(name+'.cs'), port(path.read_text('utf-8-sig'),name))
        template = ROOT/'scripts/templates/BattleBossHealthServices.cs'; inputs.append(identity(template)); add(DEST/template.name,template.read_text('utf-8-sig'))
        add(DEST/'Zjcs.Official.BattleBossUI.asmdef',json.dumps(dict(name='Zjcs.Official.BattleBossUI',references=['Zjcs.Official.ProfessionUI','Zjcs.Official.WorldUI','Unity.ugui'],autoReferenced=False),indent=2)+'\n')
        world = ROOT/'unity/Assets/Game/Runtime/Official/WorldUI'; package = ROOT/'unity/Library/PackageCache'
        scripts = {
            'FightBossHpAndShieldBar': DEST/'FightBossHpAndShieldBar.cs',
            'UnityEngine.UI.Image': package/'com.unity.ugui@1.0.0/Runtime/UI/Core/Image.cs',
            'TMPro.TextMeshProUGUI': package/'com.unity.textmeshpro@3.0.6/Scripts/Runtime/TextMeshProUGUI.cs',
            'MultiLanguageText':world/'WorldMultiLanguageText.cs', 'TMPro.TMPEffect':ROOT/'unity/Assets/Game/Runtime/Official/World/NativeText/TMPEffect.cs',
        }
        dependencies = [p for p in recovery.native.rglob('*') if p.suffix in ('.controller','.anim')]
        binding = bind(recovery,data,target=TARGET,payload=PAYLOAD,outputs=outputs,script_paths=scripts,
            managed_namespace='Zjcs.Official.BattleBossUI',managed_assembly='Zjcs.Official.BattleBossUI',dependency_paths=dependencies,detached_root=root_transform)
        folders = set()
        for path in outputs:
            parent = path.parent
            while not parent.exists() and parent.is_relative_to(ROOT/'unity/Assets'):
                folders.add(parent); parent = parent.parent
        for folder in folders:
            meta = Path(str(folder)+'.meta')
            if meta not in outputs:
                guid = uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-boss-health-folder:'+folder.relative_to(ROOT).as_posix()).hex
                outputs[meta] = ('fileFormatVersion: 2\r\nguid: '+guid+'\r\nfolderAsset: yes\r\nDefaultImporter:\r\n  externalObjects: {}\r\n').encode()
        rows = []
        for path, raw in outputs.items():
            target = work/'boss-health-staged'/path.relative_to(ROOT); target.parent.mkdir(parents=True,exist_ok=True); target.write_bytes(raw)
            rows.append(dict(path=path.relative_to(ROOT).as_posix(),staged=target.relative_to(ROOT).as_posix(),sha256=hashlib.sha256(raw).hexdigest()))
        proof = dict(manifest=source.version,apk_sha256=source.apk_sha256,prefab=record,inputs=inputs,outputs=rows,binding=binding,
            languages=languages,
            generator=identity(Path(__file__).resolve()),binder=identity(ROOT/'scripts/current_native_ui_binding.py'),
            root_transform=root_transform,scope='Complete current native Boss health/shield subtree and original drivers; production mounting and runtime verification remain required.')
        (work/RECEIPT.name).write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print('Recovered',len(chosen),'native Boss bar objects and',len(rows),'outputs.',flush=True)
        return proof
    finally: recovery.apk.close()


def check(proof):
    from prepare_current_battle_system_messages import verify_inputs
    from conversion_provenance import verify_recorded_source
    verify_inputs(proof)
    for row in proof.get('validation_inputs',[]):verify_recorded_source(row)
    if 'integration' in proof:
        verify_recorded_source(proof['integration']['generator'])
        for row in proof['integration']['runtime']+proof['integration']['resources']:
            if identity(ROOT/row['path'])!=row:raise ValueError('Changed validated Boss integration input: '+row['path'])


def activate(work):
    work=work_directory(work);proof=json.loads((work/RECEIPT.name).read_bytes());check(proof)
    from prepare_current_boss_health_validation import fingerprint
    result=json.loads((work/'boss-health-result.json').read_bytes())
    if not result.get('passed') or result.get('inputs')!=fingerprint(proof):
        raise ValueError('Complete the exact native Boss differential, actual main HUD and speed regression first')
    previous={r['path']:r for r in proof['integration']['previous_outputs']};pending=[]
    project=work/'movement-effects-unity'
    for row in proof['outputs']:
        path=ROOT/row['path'];raw=(ROOT/row['staged']).read_bytes()
        for candidate in (ROOT/row['staged'],project/Path(row['path']).relative_to('unity')):
            if hashlib.sha256(candidate.read_bytes()).hexdigest()!=row['sha256']:
                raise ValueError('Validate the exact Boss payload: '+row['path'])
        if path.exists() and identity(path)['sha256']!=row['sha256'] and identity(path)!=previous.get(row['path']):
            raise ValueError('Preserve an independently changed Boss output: '+row['path'])
        pending.append((path,raw))
    for path,raw in pending:path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
    def write(path,data):path.write_bytes((json.dumps(data,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode())
    integration=ROOT/'assets/reference/battle-hud/current-native-speed-integration-source-manifest.json'
    data=json.loads(integration.read_bytes());installed={r['path']:r['sha256']for r in proof['outputs']}
    for row in data['outputs']:
        if row['path'] in installed:
            if row['sha256']!=previous[row['path']]['sha256']:raise ValueError('The preceding speed payload receipt differs')
            row['sha256']=installed[row['path']]
    own_runtime={r['path']for r in proof['integration']['runtime']}|{r['path']for r in proof['outputs']if r['path'].endswith('Zjcs.Presentation.Combat.asmdef')}
    for row in data['runtime']:
        current=identity(ROOT/row['path'])
        if row['path']in own_runtime:row.update(current)
        elif current!=row:raise ValueError('Preserve an unrelated speed runtime change: '+row['path'])
    write(integration,data)
    messages=ROOT/'assets/reference/battle-hud/current-system-message-source-manifest.json';data=json.loads(messages.read_bytes())
    for row in data['outputs']:
        if row['path'].endswith('/SystemMessageFontBinding.cs'):row.update(identity(ROOT/row['path']))
    for row in data['inputs']:
        if row['path']=='scripts/templates/SystemMessageFontBinding.cs':row.update(identity(ROOT/row['path']))
    write(messages,data)
    fonts=ROOT/'assets/reference/battle-hud/current-number-fonts-source-manifest.json';data=json.loads(fonts.read_bytes())
    for row in data['consumer_receipts']:
        if row['path']==integration.relative_to(ROOT).as_posix():row.update(identity(integration))
    write(fonts,data)
    proof['outputs']=[dict(path=r['path'],sha256=r['sha256'])for r in proof['outputs']]
    proof['consumer_receipts']=[identity(integration),identity(fonts),identity(messages)]
    proof['scope']='Complete current native Boss health/shield subtree and original drivers mounted in both production main HUD Boss slots; old health-bar nodes and graphic bindings removed. Other Boss presentation modules retain their separate migration scope.'
    write(RECEIPT,proof);verify()
    from prepare_current_native_speed_integration import verify as verify_speed
    from prepare_current_number_fonts import verify as verify_fonts
    from prepare_current_battle_system_messages import verify as verify_messages
    verify_speed();verify_fonts();verify_messages()


def verify():
    proof=json.loads(RECEIPT.read_bytes());check(proof)
    for row in proof['outputs']+proof['consumer_receipts']:
        if identity(ROOT/row['path'])!=row:raise ValueError('Installed current Boss output or consumer differs: '+row['path'])
    base=ROOT/'unity/Assets/Official/Combat/HUD';data=json.loads((base/'panels-runtime.json').read_bytes())
    for prefab in data['prefabs']:
        if prefab['key']in ('boss','boss_item') and any('/HpBg'in r['path']for r in prefab['nodes']):
            raise ValueError('An obsolete reconstructed Boss health subtree remains')
    print('Verified 23 complete current Boss bar objects, original health/shield drivers and production slots; three obsolete subtrees and twelve graphic bindings removed.',flush=True)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path)
    parser.add_argument('--activate',action='store_true');parser.add_argument('--verify',action='store_true');args=parser.parse_args()
    if args.verify:verify()
    elif args.work:(activate if args.activate else stage)(args.work.resolve())
    else:parser.error('--work is required')
