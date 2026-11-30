"""Stage current shared skill-detail tags, profession marks and range widgets."""
import argparse
import json
from pathlib import Path
import uuid
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity,work_directory


NAMES=('SkillTagGo','SkillTagItem','SkillDetailDialogSkillTagGridLayout',
       'SkillDetailDialogRangeUI','SkillDetailDialogRangeUIItem','ItemDetailDialogProfessionIcon')
SERVICES='''using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Pos2d=Zjcs.Official.World.NativeTerrain.Common.Pos2d;

namespace Zjcs.Official.ItemDetailUI
{
    public sealed class SkillDetailWidgetInfo
    {
        public int ClassId;
        public List<ESkillTag> Tags;
    }
    public sealed class SkillDetailRangeData
    {
        public int ShowDiameterSize;
        public Pos2d ShowRangeCenterOffset;
        public Pos2d[] RangeArray;
        public int[] TypeArray;
    }
    public interface ISkillDetailWidgetBindings
    {
        SkillDetailWidgetInfo Skill(int id);
        bool TryGetRangeData(int id,out SkillDetailRangeData range);
        string SkillTagKey(ESkillTag tag);
        void DestroyActiveChildren(Transform slot);
        SkillTagItem InstantiateTag(GameObject prefab,Transform slot);
        bool IsPreProfession(int profession,int ancestor);
        string FirstProfessionIconPath(int profession);
        IProfessionAssetOperation<Sprite> LoadSprite(string path);
    }
}
'''


def stage(work):
    work=work_directory(work);folder=work/'current-skill-detail-widgets';folder.mkdir(exist_ok=True)
    source=OfficialSource();code=source.prepared_path/'official-code';client=code/'client-source'
    inputs=[client/(name+'.cs')for name in NAMES]
    inputs.extend(code/'common-source/Common'/(name+'.cs')for name in ('ESkillTag','ESkillItemRangeType','Pos2d','LanguageUtils'))
    inputs.append(code/'framework-source/Framework/TransformExtensions.cs')
    source.verify_code_files(inputs)
    outputs=[]
    def write(name,text):
        relative='unity/Assets/Game/Runtime/Official/ItemDetailUI/'+name
        path=folder/'staged'/relative;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(text.encode())
        target=ROOT/relative;outputs.append(dict(path=relative,previous=identity(target)if target.is_file()else None,staged=identity(path)))
        meta=Path(str(path)+'.meta');token=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-skill-detail-widget:'+name).hex
        meta.write_text('fileFormatVersion: 2\nguid: '+token+'\n',encoding='utf-8')
        target=ROOT/(relative+'.meta');outputs.append(dict(path=relative+'.meta',previous=identity(target)if target.is_file()else None,staged=identity(meta)))
    write('SkillDetailWidgetBindings.cs',SERVICES)
    rewrites={}
    def replace(text,old,new):
        if old not in text:raise ValueError('Review changed original widget expression: '+old)
        return text.replace(old,new)
    for name in NAMES:
        text=(client/(name+'.cs')).read_text('utf-8-sig')
        for directive in ('using Common;\n','using Framework;\n','using Framework.DependencyInjection;\n','using R3;\n',
                          'using Framework.Logging;\n','using Framework.Logging.InterpolatedStringHandler;\n'):
            text=text.replace(directive,'')
        aliases='using UIBase=Zjcs.Official.ProfessionUI.UIBase;\nusing Object=UnityEngine.Object;\n'
        if name in ('SkillTagGo','SkillDetailDialogSkillTagGridLayout','SkillDetailDialogRangeUI'):
            aliases+='using SkillInfo=Zjcs.Official.ItemDetailUI.SkillDetailWidgetInfo;\n'
        if name=='SkillTagItem':aliases+='using MultiLanguageText=Zjcs.Official.WorldUI.WorldMultiLanguageText;\n'
        if name=='SkillDetailDialogRangeUI':
            aliases+='using SkillItemRangeData=Zjcs.Official.ItemDetailUI.SkillDetailRangeData;\nusing Pos2d=Zjcs.Official.World.NativeTerrain.Common.Pos2d;\nusing Zjcs.Official.ProfessionUI;\n'
            text=replace(text,'Parsers.Instance.SkillInfoParser.Get(skillItemId)','Bindings.Skill(skillItemId)')
            text=replace(text,'Parsers.Instance.SkillItemRangeInfoParser.TryGetRangeData','Bindings.TryGetRangeData')
        if name=='SkillDetailDialogRangeUIItem':aliases+='using IGameObjectPoolItem=Zjcs.Official.ProfessionUI.IGameObjectPoolItem;\n'
        if name in ('SkillTagGo','SkillDetailDialogSkillTagGridLayout'):
            text=replace(text,'Parsers.Instance.SkillInfoParser.Get(mSkillId)','Bindings.Skill(mSkillId)')
        if name=='SkillTagGo':
            text=replace(text,'SkillTagSlot.DestroyActivedChildren();','Bindings.DestroyActiveChildren(SkillTagSlot);')
            text=replace(text,'UIUtils.Instantiate<SkillTagItem>(((Component)SkillTagItem).gameObject, SkillTagSlot)',
                         'Bindings.InstantiateTag(((Component)SkillTagItem).gameObject, SkillTagSlot)')
            begin=text.index('\t\t\t\tGLoggerWarnInterpolatedStringHandler')
            end=text.index('\n\t\t\t}',begin)
            text=text[:begin]+'\t\t\t\tDebug.LogWarning("SkillDetailDialog Get skill info failed! SkillItemId:"+mSkillId);'+text[end:]
        if name=='SkillTagItem':
            text=replace(text,'LanguageUtils.GetSkillTagKey(mSkillTag)','Bindings.SkillTagKey(mSkillTag)')
            begin=text.index('\t\t\tGLoggerErrorInterpolatedStringHandler');end=text.index('\n\t\t}',begin)
            text=text[:begin]+'\t\t\tDebug.LogError("[SkillTagItem] There is no corresponding skill label configured. SkillTag:"+mSkillTag);'+text[end:]
        if name=='ItemDetailDialogProfessionIcon':
            aliases+='using Profession=System.Int32;\nusing DisposableBag=Zjcs.Official.WorldUI.WorldStatusDisposableBag;\nusing Disposable=Zjcs.Official.WorldUI.WorldStatusDisposable;\nusing Zjcs.Official.ProfessionUI;\n'
            text=replace(text,'\t[Inject]\n\tprivate IResourceLoader ResourceLoader { get; set; }\n','')
            text=replace(text,'\t\tProfessionBaseInfoParser professionBaseInfoParser = Parsers.Instance.ProfessionBaseInfoParser;\n','')
            text=replace(text,'professionBaseInfoParser.IsPreProfession','Bindings.IsPreProfession')
            text=replace(text,'professionBaseInfoParser.GetFirstIconPath','Bindings.FirstProfessionIconPath')
            text=replace(text,'Disposable.AddTo<AssetOperationHandle<Sprite>>(ResourceLoader.LoadSprite(',
                         'Disposable.AddTo<IProfessionAssetOperation<Sprite>>(Bindings.LoadSprite(')
        if name!='SkillDetailDialogRangeUIItem':
            index=text.index('\n{',text.index('public class '+name))+2
            injection='\n    public ISkillDetailWidgetBindings WidgetBindings {get;set;}\n    private ISkillDetailWidgetBindings Bindings => WidgetBindings ?? throw new System.InvalidOperationException("Bind current shared skill-detail widget services before initialization.");\n'
            text=text[:index]+injection+text[index:]
        text='namespace Zjcs.Official.ItemDetailUI\n{\n'+aliases+text+'\n}\n'
        write(name+'.cs',text);rewrites[name]=dict(original=identity(client/(name+'.cs')),output=outputs[-2]['staged'])
    for name in ('ESkillTag','ESkillItemRangeType'):
        text=(code/'common-source/Common'/(name+'.cs')).read_text('utf-8-sig')
        text=replace(text,'namespace Common;','namespace Zjcs.Official.ItemDetailUI;')
        # Project Unity uses C# 9; preserve the complete enum with a block namespace.
        text=text.replace('namespace Zjcs.Official.ItemDetailUI;','namespace Zjcs.Official.ItemDetailUI\n{')+'\n}\n'
        write(name+'.cs',text)
    definition=ROOT/'unity/Assets/Game/Runtime/Official/ItemDetailUI/Zjcs.Official.ItemDetailUI.asmdef'
    data=json.loads(definition.read_bytes())
    if 'Zjcs.Official.World.NativeTerrain'not in data['references']:data['references'].append('Zjcs.Official.World.NativeTerrain')
    path=folder/'staged'/definition.relative_to(ROOT);path.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
    outputs.append(dict(path=definition.relative_to(ROOT).as_posix(),previous=identity(definition),staged=identity(path)))
    proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,generator=identity(Path(__file__).resolve()),
        inputs=[identity(path)for path in inputs],rewrites=rewrites,outputs=outputs,
        scope='Complete current tag, range and profession-mark controllers staged in the existing shared item-detail module. '
              'All original declarations and native fields are retained with explicit parser/resource/instantiation boundaries. '
              'No production popup, local save or prefab has been switched by staging these controllers.')
    (folder/'source-manifest.json').write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
    print('Staged current shared skill-detail widgets:',len(NAMES),'controllers and both complete enums.')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--work',required=True,type=Path);stage(p.parse_args().work.resolve())
