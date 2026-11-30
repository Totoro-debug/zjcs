"""Stage the complete current skill property panel over the shared property-row UI."""
import argparse
import json
from pathlib import Path
import uuid
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity,work_directory


SERVICES='''using System;
using System.Collections.Generic;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.ItemDetailUI
{
    public interface ISkillDetailPropertyBindings
    {
        int MainPlayerSubRank {get;}
        int PlanesRank {get;}
        int MaxSkillSlotBaseLevel(int subRank);
        int SkillPanelShowOrder(ProfessionPropertyType property);
        List<SkillDetailViewPropItem> CalcSkillViewProps(int skillId,int rank,int level,int subRank,int decimalPlaces=-1);
        List<SkillDetailViewPropItem> CalcPetSkillViewProps(object petData,int skillId,int ownerSubRank);
    }
}
'''


def stage(work):
    work=work_directory(work);folder=work/'current-skill-detail-property-panel';folder.mkdir(exist_ok=True)
    source=OfficialSource();code=source.prepared_path/'official-code'
    original=code/'client-source/SkillPanelPropPanel.cs';values=code/'common-source/PropConfigUtils.cs'
    enum=code/'common-source/Common/SubRank.cs'
    inputs=[original,values,enum,code/'client-source/PlayerPropItem.cs',code/'client-source/PropUpgradeEffectAgent.cs']
    source.verify_code_files(inputs)
    if not enum.read_text('utf-8-sig').startswith('namespace Common;\n\npublic enum SubRank\n{\n\tNone,\n\tNorank,'):
        raise ValueError('Resolve current sub-rank None/Norank values before adapting their scalar UI boundary')
    text=original.read_text('utf-8-sig')
    def replace(old,new):
        nonlocal text
        if old not in text:raise ValueError('Review changed original property-panel expression: '+old)
        text=text.replace(old,new)
    replace('using Common;','using SubRank=System.Int32;\nusing PropType=Zjcs.Official.ProfessionUI.ProfessionPropertyType;\n'
        'using PlayerPropItem=Zjcs.Official.ProfessionUI.ProfessionPlayerPropItem;\n'
        'using PropUpgradeEffectAgent=Zjcs.Official.ProfessionUI.PropUpgradeEffectAgent;\n'
        'using MultiLanguageText=Zjcs.Official.WorldUI.WorldMultiLanguageText;\n'
        'using LanguageUtils=Zjcs.Official.ProfessionUI.ProfessionPropertyLanguage;\n'
        'using IPetData=System.Object;\nusing Object=UnityEngine.Object;')
    replace('[UIWindow("Skill/SkillPanelPropPanel")]\n','')
    replace('PropConfigUtils.ViewPropItem','SkillDetailViewPropItem')
    replace('PropConfigUtils.CalcPetSkillViewProps','Bindings.CalcPetSkillViewProps')
    replace('PropConfigUtils.CalcSkillViewProps','Bindings.CalcSkillViewProps')
    replace('SubRank.None','0');replace('SubRank.Norank','1')
    replace('MeManager.MainPlayer.SubRank','Bindings.MainPlayerSubRank')
    replace('Formula.Instance.GetMaxSkillSlotBaseLevel','Bindings.MaxSkillSlotBaseLevel')
    replace('PlanesInfoUtils.PlanesRank','Bindings.PlanesRank')
    replace('subRank, null, decimalPlaces','subRank, decimalPlaces')
    replace('\t\t_ = Parsers.Instance.PropCfgInfoParser;','\t\t_ = Bindings;')
    replace('Parsers.Instance.PropCfgInfoParser.Get(propType)?.SkillPanelShowOrder ?? 0','Bindings.SkillPanelShowOrder(propType)')
    initializer='private Func<int, int, int, SubRank, List<SkillDetailViewPropItem>> mCalcFunc = (int skillId, int rank, int level, SubRank subRank) => Bindings.CalcSkillViewProps(skillId, rank, level, subRank);'
    replace(initializer,'private Func<int, int, int, SubRank, List<SkillDetailViewPropItem>> mCalcFunc;')
    position=text.index('\n{',text.index('public class SkillPanelPropPanel'))+2
    injection='''
    public ISkillDetailPropertyBindings PropertyBindings {get;set;}
    private ISkillDetailPropertyBindings Bindings => PropertyBindings ?? throw new InvalidOperationException("Bind current skill property calculations before initialization.");
    public SkillPanelPropPanel()
    {
        // The original field initializer is lowered to this constructor. Only
        // capture the explicit service boundary here; no Unity API is invoked.
        mCalcFunc=(skillId,rank,level,subRank)=>Bindings.CalcSkillViewProps(skillId,rank,level,subRank);
    }
'''
    text=text[:position]+injection+text[position:]
    text='namespace Zjcs.Official.ItemDetailUI\n{\n'+text+'\n}\n'
    value_source=values.read_text('utf-8-sig');begin=value_source.index('\tpublic class ViewPropItem\n');body=value_source.index('{',begin);depth=1;end=body+1
    while depth:
        depth+=(value_source[end]=='{')-(value_source[end]=='}');end+=1
    value=value_source[begin:end].replace('ViewPropItem','SkillDetailViewPropItem').replace('PropItemValue','Zjcs.Official.ProfessionUI.ProfessionPropertyConfig.PropItemValue')
    value='namespace Zjcs.Official.ItemDetailUI\n{\n'+value+'\n}\n'
    outputs=[]
    def write(name,raw):
        relative='unity/Assets/Game/Runtime/Official/ItemDetailUI/'+name;target=ROOT/relative;path=folder/'staged'/relative;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw.encode())
        outputs.append(dict(path=relative,previous=identity(target)if target.is_file()else None,staged=identity(path)))
        meta=Path(str(path)+'.meta');meta.write_text('fileFormatVersion: 2\nguid: '+uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-skill-property-panel:'+name).hex+'\n',encoding='utf-8')
        target=ROOT/(relative+'.meta');outputs.append(dict(path=relative+'.meta',previous=identity(target)if target.is_file()else None,staged=identity(meta)))
    write('SkillPanelPropPanel.cs',text);write('SkillDetailViewPropItem.cs',value);write('SkillDetailPropertyBindings.cs',SERVICES)
    proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,generator=identity(Path(__file__).resolve()),
        inputs=[identity(path)for path in inputs],outputs=outputs,
        shared_rows=[identity(ROOT/'unity/Assets/Game/Runtime/Official/ProfessionUI'/name)for name in (
            'ProfessionPlayerPropItem.cs','ProfessionPropertyConfig.cs','ProfessionPropertyLanguage.cs','PropUpgradeEffectAgent.cs')],
        scope='Complete current property-panel declarations, sort/preview/level/blessing branches and original ViewPropItem arithmetic staged. '
              'The existing shared property rows and effects are reused. Calculations, current data, native import and runtime integration '
              'must be explicitly verified before installing or switching a production skill detail popup.')
    (folder/'source-manifest.json').write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
    print('Staged complete current skill property-panel controller and original view-property arithmetic.')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--work',required=True,type=Path);stage(p.parse_args().work.resolve())
