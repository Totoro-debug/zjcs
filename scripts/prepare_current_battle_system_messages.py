"""Recover the selected complete native system-message panel and control scripts."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import uuid
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_partner_native import PartnerNativeRecovery
from prepare_current_battle_hud import CurrentBattleHudSources, identity, work_directory

DEST=ROOT/'unity/Assets/Game/Runtime/Official/SystemMessages'
BUNDLE='defaultpackage_assets_prefabs_ui_public.bundle'
TARGET=ROOT/'unity/Assets/Official/Shared/SystemMessages/Resources/UI/SystemMessages/SystemMsgPanel.prefab'
PAYLOAD=ROOT/'unity/Assets/Official/Shared/SystemMessages/Dependencies'
RECEIPT=ROOT/'assets/reference/battle-hud/current-system-message-source-manifest.json'


def port(text,name):
    text=re.sub(r'^\s*//IL_[^\n]*\n','',text,flags=re.M)
    text=text.replace('StateSwitcher<Status>','Zjcs.Official.World.NativeLabelUI.StateSwitcher<Status>')
    text=text.replace('switch (parameterType - 1)','switch ((int)parameterType - 1)')
    if name=='SystemMsgPanel':
        text=text.replace('public class SystemMsgPanel : MonoBehaviour\n{',
            'public class SystemMsgPanel : MonoBehaviour\n{\n\tpublic ISystemMessageSource Messages { private get; set; }')
        text=text.replace('BroadcastManager.Instance','Messages')
    aliases='''using MultiLanguageText=Zjcs.Official.WorldUI.WorldMultiLanguageText;
using IStateConfig=Zjcs.Official.World.NativeLabelUI.IStateConfig;
using StateConfigValue=Zjcs.Official.World.NativeLabelUI.StateConfigValue;
'''
    return 'namespace Zjcs.Official.SystemMessages\n{\n'+aliases+text+'\n}\n'


def stage(work):
    work=work_directory(work);source=OfficialSource();code=source.prepared_path/'official-code'
    recovery=PartnerNativeRecovery(bundle=BUNDLE)
    try:
        recovery.recover('SystemMsgPanel',work/'current-system-message-recovery',bundle=BUNDLE,
            native_relative='Prefabs/UI/Public/SystemMsgPanel.prefab')
        native,_,data,record=recovery.outputs[0]
        layout=object.__new__(CurrentBattleHudSources);layout.apk=recovery.apk;layout.recovery=recovery
        record['restored_layout']=layout.restore_layout(data);record['verified_layout_fields']=layout.validate_layout(data)
        recovery.finalize()
        outputs={};inputs=[identity(native),identity(Path(str(native)+'.meta'))]
        for name,folder in (('SystemMsgPanel','client-source'),('StateAnimatorConfig','framework-source'),('StateAnimatorData','framework-source')):
            path=code/folder/(name+'.cs');inputs.append(identity(path));outputs[DEST/(name+'.cs')]=port(path.read_text('utf-8-sig'),name)
        template=ROOT/'scripts/templates/SystemMessageFontBinding.cs';inputs.append(identity(template));outputs[DEST/'SystemMessageFontBinding.cs']=template.read_text('utf-8-sig')
        outputs[DEST/'SystemMessageSource.cs']='''using System;
namespace Zjcs.Official.SystemMessages
{
    public interface ISystemMessageSource { event Action<string> OnSystemMsg; }
    // BroadcastManager.SystemMsg: the owning local scene supplies the event source.
    public sealed class SystemMessageSource : ISystemMessageSource
    {
        public event Action<string> OnSystemMsg;
        public void SystemMsg(string message) { OnSystemMsg?.Invoke(message); }
    }
}
'''
        outputs[DEST/'Zjcs.Official.SystemMessages.asmdef']=json.dumps(dict(name='Zjcs.Official.SystemMessages',rootNamespace='Zjcs.Official.SystemMessages',references=[
            'Zjcs.Official.WorldUI','Zjcs.Official.World.NativeLabelUI','Unity.TextMeshPro']),indent=2)+'\n'
        raw={p:t.replace('\r\n','\n').replace('\n','\r\n').encode()for p,t in outputs.items()}
        for path in list(raw):
            guid=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-system-messages:'+path.relative_to(ROOT).as_posix()).hex
            meta='fileFormatVersion: 2\r\nguid: '+guid+'\r\n'
            if path.suffix=='.cs':meta+='MonoImporter:\r\n  externalObjects: {}\r\n  serializedVersion: 2\r\n  defaultReferences: []\r\n  executionOrder: 0\r\n  icon: {instanceID: 0}\r\n'
            else:meta+='AssemblyDefinitionImporter:\r\n  externalObjects: {}\r\n'
            raw[Path(str(path)+'.meta')]=(meta+'  userData:\r\n  assetBundleName:\r\n  assetBundleVariant:\r\n').encode()
        guid=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-system-messages:folder').hex
        raw[Path(str(DEST)+'.meta')]=('fileFormatVersion: 2\r\nguid: '+guid+'\r\nfolderAsset: yes\r\nDefaultImporter:\r\n  externalObjects: {}\r\n  userData:\r\n  assetBundleName:\r\n  assetBundleVariant:\r\n').encode()
        from current_native_ui_binding import bind
        world=ROOT/'unity/Assets/Game/Runtime/Official/WorldUI';package=ROOT/'unity/Library/PackageCache'
        ui=package/'com.unity.ugui@1.0.0/Runtime/UI/Core/Layout'
        paths={'SystemMsgPanel':DEST/'SystemMsgPanel.cs','SafeArea':world/'WorldSafeArea.cs','MirrorImage':world/'MirrorImage.cs',
            'MultiLanguageText':world/'WorldMultiLanguageText.cs','TMPro.TextMeshProUGUI':package/'com.unity.textmeshpro@3.0.6/Scripts/Runtime/TextMeshProUGUI.cs',
            'TMPro.TMPEffect':ROOT/'unity/Assets/Game/Runtime/Official/World/NativeText/TMPEffect.cs'}
        for name in ('VerticalLayoutGroup','ContentSizeFitter','LayoutElement'):paths['UnityEngine.UI.'+name]=ui/(name+'.cs')
        binding=bind(recovery,data,target=TARGET,payload=PAYLOAD,outputs=raw,script_paths=paths,
            managed_namespace='Zjcs.Official.SystemMessages',managed_assembly='Zjcs.Official.SystemMessages',
            dependency_paths=[recovery.native/'Animation/UI'/name for name in (
                'SystemMsgPanelController.controller','SystemMsgPanel_Show.anim','SystemMsgPanel_Hide.anim')])
        folders=set()
        for path in raw:
            parent=path.parent
            while not parent.exists() and parent.is_relative_to(ROOT/'unity/Assets'):
                folders.add(parent);parent=parent.parent
        for folder in folders:
            meta=Path(str(folder)+'.meta')
            if meta in raw:continue
            guid=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-system-message-folder:'+folder.relative_to(ROOT).as_posix()).hex
            raw[meta]=('fileFormatVersion: 2\r\nguid: '+guid+'\r\nfolderAsset: yes\r\nDefaultImporter:\r\n  externalObjects: {}\r\n  userData:\r\n  assetBundleName:\r\n  assetBundleVariant:\r\n').encode()
        rows=[]
        for path,value in raw.items():
            target=work/'system-message-staged'/path.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(value)
            rows.append(dict(path=path.relative_to(ROOT).as_posix(),staged=target.relative_to(ROOT).as_posix(),sha256=hashlib.sha256(value).hexdigest()))
        proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,prefab=record,recovery=recovery.proof,
            inputs=inputs,outputs=rows,generator=identity(Path(__file__).resolve()),binding=binding,
            binder=identity(ROOT/'scripts/current_native_ui_binding.py'),
            scope='Complete original current system-message prefab, scripts and dependencies are staged; real import, lifecycle and raster validation remain required before installation.')
        (work/'current-system-message-source-manifest.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print('Recovered current system message:',len(data['documents']),'native objects;',len(data['scripts']),'script components;',len(rows),'staged script outputs.',flush=True)
        return proof
    finally:recovery.apk.close()


def verify_inputs(proof):
    from conversion_provenance import verify_recorded_source
    source=OfficialSource()
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:raise ValueError('Current system-message source differs')
    for row in (proof['generator'],proof['binder']):verify_recorded_source(row)
    for row in proof['inputs']+proof['binding']['inputs']:
        if row['path'].startswith('scripts/'):verify_recorded_source(row)
        elif identity(ROOT/row['path'])!=row:raise ValueError('Current system-message input changed: '+row['path'])
    for name,value in proof['binding']['shared_resources'].items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=value:raise ValueError('Current system-message shared resource changed: '+name)
    for row in proof['binding']['canonical_font_inputs']:
        if row['origin']=='working_tree':
            if hashlib.sha256((ROOT/row['path']).read_bytes()).hexdigest()!=row['sha256']:raise ValueError('Current canonical font input changed: '+row['path'])
        else:
            import subprocess
            raw=subprocess.run(['git','show',row['commit']+':'+row['path']],check=True,capture_output=True).stdout
            if row['sha256']not in {hashlib.sha256(value).hexdigest()for value in (raw,raw.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n'))}:
                raise ValueError('Canonical current-source font blob differs: '+row['path'])


def activate(work):
    work=work_directory(work);proof=json.loads((work/'current-system-message-source-manifest.json').read_bytes());verify_inputs(proof)
    from prepare_current_battle_system_message_validation import fingerprint
    result=json.loads((work/'system-message-ui-result.json').read_bytes())
    if not result.get('passed') or result.get('inputs')!=fingerprint(proof):raise ValueError('Complete the exact current native system-message flow and Chinese glyph checks first')
    project=work/'movement-effects-unity'
    fixture=ROOT/'scripts/fixtures/current_system_message_validation.cs'
    if fixture.read_bytes()!=(project/'Assets/Game/Validation/CurrentSystemMessages/CurrentSystemMessageValidationRunner.cs').read_bytes():raise ValueError('Validate the exact current system-message fixture')
    for row in proof['outputs']:
        path=ROOT/row['path'];staged=ROOT/row['staged']
        for candidate in (staged,project/Path(row['path']).relative_to('unity')):
            if hashlib.sha256(candidate.read_bytes()).hexdigest()!=row['sha256']:raise ValueError('Validate the exact current system-message output: '+row['path'])
        if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest()!=row['sha256']:raise ValueError('Preserve an existing changed system-message output: '+row['path'])
    for row in proof['outputs']:
        path=ROOT/row['path'];path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes((ROOT/row['staged']).read_bytes())
    proof['outputs']=[dict(path=r['path'],sha256=r['sha256'])for r in proof['outputs']];proof['fixture']=identity(fixture)
    proof['scope']='Complete current public system-message native prefab, source scripts, original mirrored background, independent current font closure and animation controller; production battle mounting remains a separate integration.'
    RECEIPT.write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode());verify()


def verify():
    from conversion_provenance import verify_recorded_source
    proof=json.loads(RECEIPT.read_bytes());verify_inputs(proof);verify_recorded_source(proof['fixture'])
    for row in proof['outputs']:
        if identity(ROOT/row['path'])!=row:raise ValueError('Current installed system-message output changed: '+row['path'])
    print('Verified complete current native system-message prefab, original controls and full image/font/animation dependencies.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path)
    parser.add_argument('--activate',action='store_true');parser.add_argument('--verify',action='store_true');args=parser.parse_args()
    if args.verify:verify()
    elif args.work is None:parser.error('--work is required')
    elif args.activate:activate(args.work.resolve())
    else:stage(args.work.resolve())
