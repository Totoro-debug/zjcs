"""Port the fixed-source shared AwardPanel through a focused presentation boundary."""
import argparse
import json
import re
from pathlib import Path

from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity
from prepare_home_pay_info_table import metadata

NAMES=('AwardPanel','AwardContent','AwardPanelItemBase','AwardPanelItem')
DEST=ROOT/'unity/Assets/Game/Runtime/Official/HomeCartWindowsUI'
RECEIPT=ROOT/'assets/reference/home-award-panel-runtime-source-manifest.json'
SERVICE='''public IHomeAwardPanelServices AwardServices { protected get; set; }
    // Existing cart hosts retain their original binding API.
    public IHomeCartWindowServices Services {
        set => AwardServices=value==null?null:new HomeCartAwardPanelServices(value);
    }'''


def replace(text,old,new):
    if old not in text:raise ValueError('Review the fixed-source award boundary: '+old[:100])
    return text.replace(old,new)


def build():
    source=OfficialSource();inputs=source.verify_code_files([source.prepared_path/'official-code/client-source'/(name+'.cs') for name in NAMES])
    inputs.update(source.verify_code_files([source.prepared_path/'official-code/common-source/Common'/(name+'.cs')
        for name in ('FormulaHandler','AwardData')]))
    outputs={}
    for name in NAMES:
        text=(source.prepared_path/'official-code/client-source'/(name+'.cs')).read_text('utf-8-sig')
        text=re.sub(r'^using [^\n]+;\n','',text,flags=re.M)
        text=re.sub(r'^\[UIWindow\([^\n]*\n','',text,flags=re.M)
        text=re.sub(r'\s*\[Inject\]\s*(?:private|protected|public) [^\n]+ \w+ \{ get; set; \}','',text)
        text=re.sub(r'^\s*//IL_[^\n]*\n','',text,flags=re.M)
        text=text.replace('(Object)(object)','(Object)')
        text=re.sub(r'\(\(Component\)([^)]+)\)',r'\1',text)
        text=re.sub(r'\(\(UnityEvent\)([^)]+\.onClick)\)\.(AddListener|RemoveListener)\(\(UnityAction\)([^)]+)\);',r'\1.\2(\3);',text)
        text=text.replace('((MonoBehaviour)this).','this.').replace('StateSwitcher<','WorldStateSwitcher<')
        if name in ('AwardPanel','AwardContent','AwardPanelItemBase'):
            text=re.sub(r'(public (?:abstract )?class \w+ : [^\n]+\n\{)',r'\1\n    '+SERVICE,text,count=1)
        if name=='AwardPanel':
            text=text.replace('WindowManager.Instance.Close(','AwardServices.Close(')
            text=replace(text,'PlayerAwardMsg msg','IHomeHangUpAwardMessage msg')
            text=replace(text,'Init(msg.DataList, titleKey, needMergeItem, mDefaultInitItemIcon, onClose);',
                'Init(msg.DataList.Cast<AwardData>().ToList(), titleKey, needMergeItem, mDefaultInitItemIcon, onClose);')
            text=text.replace('Parsers.Instance.ItemInfoParser.Get(','AwardServices.GetAwardItemInfo(')
            text=replace(text,'if (itemInfo.CanUse)','if (AwardServices.CanUseItem(data.AwardId))')
            text=replace(text,'go.GetComponentInChildren<ItemDetailDialogUseContent>(true).ShowUseBtn(isShow: true);',
                'AwardServices.EnableAwardItemDetailUseButton(go);')
        elif name=='AwardContent':
            text=re.sub(r'\s*private ItemInfoParser mInfoParser;\n','\n',text)
            text=re.sub(r'\s*if \(mInfoParser == null\)\n\t\t\{\n\t\t\tmInfoParser = Parsers.Instance.ItemInfoParser;\n\t\t\}\n','\n',text)
            text=text.replace('Formula.Instance.MergeAward(','AwardServices.MergeAwardData(')
            text=text.replace('AwardUtils.IsIgnoreShowAward(','AwardServices.IsIgnoreShowAward(')
            text=replace(text,'if (MeManager.MainPlayer != null)','if (AwardServices.HasPlayer)')
            text=text.replace('mItemsWaitingShowQueue.TryDequeue(ref awardItem)','mItemsWaitingShowQueue.TryDequeue(out awardItem)')
        elif name=='AwardPanelItem':
            text=replace(text,'ItemIconManager.InstantiateAward(mAnchor, awardData, initItemIcon, autoTransition: true, isSelf)',
                'AwardServices.AwardItemServices.InstantiateAward(mAnchor, awardData, initItemIcon, autoTransition: true, isSelf, showOutputAddition: true)')
        for forbidden in ('Parsers.','MeManager.','WindowManager.','ItemIconManager.','ItemDetailDialogUseContent','[Inject]','IItemAwardIconManager'):
            if forbidden in text:raise ValueError('Unbound original award dependency: '+forbidden)
        header='''// Fixed official source 911_156995; shared original award presentation.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.HomeFurniture;
using Zjcs.Official.ProfessionUI;
using Object=UnityEngine.Object;
using MultiLanguageText=Zjcs.Official.WorldUI.WorldMultiLanguageText;
using ItemAwardIcon=Zjcs.Official.HomeAwardUI.HomeAwardIcon;
using ItemInfo=Zjcs.Official.HomeAwardUI.ItemInfo;
using ItemType=Zjcs.Official.HomeAwardUI.ItemType;
namespace Zjcs.Official.HomeCartWindowsUI
{
'''
        path=DEST/(name+'.cs');path.write_text(header+text.strip()+'\n}\n','utf8',newline='\n')
        outputs.update({row['path']:row['sha256'] for row in map(identity,(path,Path(str(path)+'.meta')))})
    for name in ('HomeAwardPanelServices','HomeCartAwardPanelServices'):
        path=DEST/(name+'.cs');meta=Path(str(path)+'.meta')
        if not meta.exists():meta.write_bytes(metadata(path.relative_to(ROOT).as_posix()))
        outputs.update({row['path']:row['sha256'] for row in map(identity,(path,meta))})
    proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,original_code=inputs,
        generator=identity(Path(__file__)),outputs=outputs,
        shared_dependencies={row['path']:row['sha256'] for row in map(identity,
            (ROOT/'unity/Assets/Game/Runtime/Official/HomeAwardUI'/name for name in ('HomeAwardFormula.cs','AwardData.cs')))},
        adaptations='Replace only the player-presence, item/merge/filter, icon factory, use-button and close boundaries. Keep original serialized fields, callback signatures, reward order, delay/animation state, pooling and close sequence. Cart hosts adapt their existing binding API to the same focused service; committed rewards are supplied by the actual owner.')
    RECEIPT.write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')
    print('CURRENT_AWARD_PANEL_RUNTIME_PREPARED',flush=True)
    return proof


def verify():
    proof=json.loads(RECEIPT.read_bytes());source=OfficialSource()
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:raise ValueError('Use the fixed original award source')
    for field in ('original_code','outputs','shared_dependencies'):
        for path,digest in proof[field].items():
            if identity(ROOT/path)['sha256']!=digest:raise ValueError('Shared native award source changed: '+path)
    if identity(Path(__file__))!=proof['generator']:raise ValueError('Shared native award generator changed')
    print('CURRENT_AWARD_PANEL_RUNTIME_SOURCE_VERIFIED',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--verify',action='store_true')
    args=parser.parse_args();verify() if args.verify else build()
