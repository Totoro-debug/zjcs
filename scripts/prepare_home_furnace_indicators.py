"""Migrate original furnace indicators, split graph nodes, and weapon-inlay navigation."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from official_source import ROOT, OfficialSource
from prepare_cooking_ui_controls import clean
from prepare_partner_ui_helpers import meta
from prepare_pet_score_chest_preview import original_method

DEST=ROOT/'unity/Assets/Game/Runtime/Official/HomeFurnaceIndicators'
RECEIPT=ROOT/'assets/reference/home-furnace-indicators-source-manifest.json'
NAMES=('CookingEntryRedDotItem','CookingEntryNewMarkItem','CookingFormulaLearnableRedDotItem','GemCanMergeRedDotItem','GemInlayGo')
NODES=('TipDotCookingMakeConditionNode','TipDotCookingFormulaLearnConditionNode','TipDotHasNewCookingConditionNode','TipDotNewCookingConditionNode','TipDotGemCanMergeConditionNode','TipDotEquipSplitConditionNode','TipDotItemSplitConditionNode')
HEADER='''// Fixed official furnace entry controls; explicit shared role services.
using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.Events;
using Zjcs.Official.CookingUI;
using Zjcs.Official.ProfessionUI;
using RedDotItemBase = Zjcs.Official.ProfessionUI.ProfessionRedDotItemBase;
using CookingInfo = Zjcs.Official.CookingUI.ICookingViewRecipe;
using CookingInfoParser = Zjcs.Official.CookingUI.ICookingViewCatalog;
using Player = Zjcs.Official.CookingUI.ICookingViewPlayer;
using PlayerItemDataWrap = Zjcs.Official.ProfessionUI.IProfessionItemData;
using AwardSourceData = System.Object;
using ItemType = Zjcs.Official.TreasurePanelData.ItemType;
using EquipPos = System.Int32;
namespace Zjcs.Official.HomeFurnaceIndicators {
'''
INJECT='''
    public IFurnaceIndicatorServices Services { private get; set; }
'''
def sha(raw):return hashlib.sha256(raw).hexdigest()
def replace_method(text,signature,body):return text.replace(original_method(text,signature),body)
def adapt(name,original):
    text=clean(original)
    text=re.sub(r'private (?:IGemMergeManager|ICookingNewMarkManager|ISubscriber<INewMarkUpdateEvent>) \w+ \{ get; set; \}', '',text)
    at=text.index('\n{',text.index('public class '))+2
    injection=INJECT
    if name in NODES: injection='\n    [NonSerialized] public IFurnaceTipNodeServices Services;\n'
    if name=='TipDotEquipSplitConditionNode': injection='''
    [NonSerialized] public IFurnaceEquipmentSplitServices EquipmentSplit;
    private IFurnaceEquipmentSplitServices Services => EquipmentSplit ?? throw new InvalidOperationException("Bind original furnace split tip owner before init.");
'''
    if name=='TipDotItemSplitConditionNode': injection='\n    [NonSerialized] public IFurnaceEquipmentTipServices Services;\n'
    text=text[:at]+injection+text[at:]
    text=text.replace('private DisposableBag mEventDisposable;','private IDisposable mEventDisposable;')
    text=text.replace('mEventDisposable = default;','mEventDisposable = null;')
    text=text.replace('Disposable.AddTo<IDisposable>(SubscriberExtensions.Subscribe<INewMarkUpdateEvent>(NewMarkUpdateEventSubscriber, (Action<INewMarkUpdateEvent>)OnNewMarkUpdate, Array.Empty<MessageHandlerFilter<INewMarkUpdateEvent>>()), ref mEventDisposable);',
        'mEventDisposable = Services.SubscribeNewMarks(OnNewMarkUpdate);')
    text=text.replace('OnNewMarkUpdate(INewMarkUpdateEvent _)','OnNewMarkUpdate()')
    text=text.replace('mEventDisposable.Dispose();','mEventDisposable?.Dispose();')
    text=text.replace('CookingNewMarkManager.IsNew(', 'Services.NewMarks.IsNew(')
    text=text.replace('Parsers.Instance.CookingInfoParser.GetUnlockedCookingByEffectType(', 'Services.GetUnlockedCookingByEffectType(')
    text=text.replace('Services.GetUnlockedCookingByEffectType(type,', 'Services.GetUnlockedCookingByEffectType((int)type,').replace('Services.GetUnlockedCookingByEffectType(item,','Services.GetUnlockedCookingByEffectType((int)item,')
    text=text.replace('Parsers.Instance.CookingInfoParser', 'Services.Catalog')
    text=text.replace('Parsers.GameSettings.CookingRecoveryCountThreshold', 'Services.CookingRecoveryCountThreshold')
    text=text.replace('itemData.Info.ItemType == ItemType.CookingFormula', 'Services.ItemType(itemData.Info) == (int)ItemType.CookingFormula')
    text=text.replace('MeManager.MainPlayer.HasFurniture(EFurniture.Danlu)', 'Services.HasFurnace')
    text=text.replace('MeManager.MainPlayer.FindItemsByType(ItemType.CookingFormula)', 'Services.Player.FindItemsByItemType(ItemType.CookingFormula)')
    text=text.replace('MeManager.MainPlayer.IsFunctionLimit(FunctionType.GemMerge)', 'Services.GemMergeLimited')
    text=text.replace('MeManager.MainPlayer.IsFunctionLimit(FunctionType.InlayGem)', 'Services.InlayLimited')
    text=text.replace('MeManager.MainPlayer','Services.Player')
    if name!='TipDotGemCanMergeConditionNode':
        text=text.replace('GemMergeManager != null','Services.GemManagerAvailable').replace('GemMergeManager == null','!Services.GemManagerAvailable')
        text=text.replace('GemMergeManager.', 'Services.')
    text,count=re.subn(r'WindowManager.Instance.Popup\(\(EquipPromotePanel go\) =>\s*\{\s*go.Init\(EquipPos.Weapon, EquipPromotePanel.TabType.Inlay, isWithoutTabGroup: true, isHideRedDot: true\);\s*\}\);',
        'Services.ShowWeaponInlay(withoutTabGroup: true, hideRedDot: true);',text)
    if name=='GemInlayGo' and count!=1:raise ValueError('Original weapon inlay navigation changed')
    if name in NODES:
        text=re.sub(r'^\[MenuPath\([^\n]+\)\]\n','',text,flags=re.M)
        text=text.replace(', IFillable<TipDotNodeBase>','')
        text=text.replace('public class '+name,'[Serializable]\npublic class '+name,1)
        text=text.replace('CloneableHelper.ThrowException(source == null, GetType().Name);','throw new ArgumentException(GetType().Name, nameof(source));')
        text=re.sub(r'ClonerResolver.Instance.GetClonerWithVerify<List<CookingType>>\(\).Fill\(ref (\w+), obj.\1\);',
            r'\1 = obj.\1 == null ? null : new List<CookingType>(obj.\1);',text)
        text=text.replace('private IGemMergeManager GemMergeManager => NodeManager.ScopeDataCollector?.GemMergeManager;',
            'private IFurnaceGemTipScope GemMergeManager => Services.GemScope;')
    if name=='TipDotEquipSplitConditionNode':
        for event in ('OnItemCountUpdate','OnEquipUpdate','OnSplitItem','OnEquipLockedUpdate'):
            text=text.replace('MeManager.MainPlayer.'+event,'Services.'+event).replace('Services.Player.'+event,'Services.'+event)
        text=text.replace('MeManager.MainPlayer != null','Services != null').replace('Services.Player != null','Services != null')
        text=text.replace('if (Services != null)','if (EquipmentSplit != null)')
        text=text.replace('Services.Player.On','Services.On')
        text=text.replace('Parsers.GameSettings.EquipTypes','Services.EquipTypes')
        text=text.replace('Services.EquipTypes.Contains(itemData.Info.ItemType)','Services.EquipTypes.Contains(Services.ItemType(itemData.Info))')
        callback='''public override bool CheckShowTip()
    {
        int count = 0;
        if (Services.IsFunctionLimited(87)) return false;
        foreach (int itemType in Services.EquipTypes)
        {
            int equipPosition = Services.EquipPositionForType(itemType);
            IReadOnlyCollection<PlayerItemDataWrap> items = Services.FindEquipmentByType(itemType);
            bool canEquip = Services.CanEquip(Services.Profession, itemType, equipPosition) == 0;
            if (!Services.TryGetEquipped(equipPosition, out var worn) & canEquip) return false;
            long wornScore = Services.EquipScore(worn, out long blessScore);
            foreach (PlayerItemDataWrap item in items)
            {
                ulong index = Services.ItemIndex(item);
                if ((worn == null || index != Services.ItemIndex(worn)) && !Services.IsEquipLocked(index)
                    && (!canEquip || Services.EquipScore(item, out blessScore) < wornScore)) count++;
            }
        }
        return count >= Services.EquipSplitRedDotThreshold;
    }'''
        text=replace_method(text,'public override bool CheckShowTip()',callback)
    if name=='TipDotItemSplitConditionNode':
        text=text.replace('MeManager.MainPlayer != null','Services?.Player != null')
        text=text.replace('MeManager.MainPlayer.OnItemCountUpdate','Services.EquipmentSplit.OnItemCountUpdate')
        text=text.replace('Parsers.GameSettings.SplitSetting.BlueDotTypes.Contains(itemData.Info.ItemType)',
            'Services.EquipmentSplit.BlueDotSplitTypes.Contains(Services.ItemType(itemData.Info))')
        text=replace_method(text,'public override bool CheckShowTip()','''public override bool CheckShowTip()
    {
        IFurnaceEquipmentSplitServices service = Services.EquipmentSplit;
        IReadOnlyCollection<PlayerItemDataWrap> items = service.FindBlueDotSplitItems();
        if (service.BlueDotSplitTypes.Contains(service.TreasurePieceItemType) && service.HasTreasurePieceCanSplit) return true;
        foreach (var item in items)
            if (service.ItemType(item.Info) != service.TreasurePieceItemType && service.CanSplitBlueDotItem(item)) return true;
        return false;
    }''')
    for token in ('Framework.', 'Parsers.', 'MeManager.', 'WindowManager.', 'Disposable.AddTo', 'ISubscriber<', 'CookingNewMarkManager','ClonerResolver','CloneableHelper','NodeManager.ScopeDataCollector'):
        if token in text:raise ValueError('Unbound original indicator dependency: '+name+' / '+token)
    return (HEADER+'\n'.join(line.rstrip() for line in text.splitlines())+'\n}\n').encode()

def prepare(check=False):
    source=OfficialSource();code=source.prepared_path/'official-code'
    originals={name:code/'client-source'/(name+'.cs') for name in (*NAMES,*NODES)}
    enums={name:code/'common-source/Common'/(name+'.cs') for name in ('CookingType','ItemType','EFurniture','FunctionType')}
    inputs=source.verify_code_files([*originals.values(),*enums.values()])
    template=ROOT/'scripts/templates/home_furnace_indicators/IFurnaceIndicatorServices.cs'
    outputs={DEST/(name+'.cs'):adapt(name,path.read_text('utf-8-sig')) for name,path in originals.items()}
    outputs[DEST/'CookingType.cs']=(HEADER+enums['CookingType'].read_text('utf-8-sig').replace('namespace Common;','')+'\n}\n').encode()
    outputs[DEST/template.name]=template.read_bytes()
    outputs[DEST/'Zjcs.Official.HomeFurnaceIndicators.asmdef']=(json.dumps(dict(name='Zjcs.Official.HomeFurnaceIndicators',autoReferenced=False,
        references=['Zjcs.Official.ProfessionUI','Zjcs.Official.CookingUI','Zjcs.Official.TreasurePanelData','Unity.ugui']),indent=2)+'\n').encode()
    prior=json.loads(RECEIPT.read_bytes()).get('outputs',{}) if RECEIPT.exists() else {}
    for path,raw in list(outputs.items()):
        if check:
            if path.read_bytes()!=raw:raise ValueError('Original indicator differs: '+str(path))
        else:
            if path.exists() and path.read_bytes()!=raw and sha(path.read_bytes())!=prior.get(path.relative_to(ROOT).as_posix()):raise ValueError('Preserve another indicator edit: '+str(path))
            path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw);meta(path)
            sidecar=Path(str(path)+'.meta');sidecar.write_bytes(sidecar.read_bytes().replace(b'\r\n',b'\n'))
        outputs[Path(str(path)+'.meta')]=Path(str(path)+'.meta').read_bytes()
    if not check:
        meta(DEST,True);sidecar=Path(str(DEST)+'.meta');sidecar.write_bytes(sidecar.read_bytes().replace(b'\r\n',b'\n'))
    outputs[Path(str(DEST)+'.meta')]=Path(str(DEST)+'.meta').read_bytes()
    for path in (Path(__file__),template,ROOT/'scripts/test_home_furnace_indicators.ps1',ROOT/'scripts/fixtures/home_furnace_indicators_validation.cs',ROOT/'scripts/fixtures/home_furnace_equipment_tip_validation.cs'):
        inputs[path.relative_to(ROOT).as_posix()]=sha(path.read_bytes())
    record=dict(manifest=source.version,inputs=inputs,outputs={p.relative_to(ROOT).as_posix():sha(raw) for p,raw in outputs.items()},
        scope='Original furnace entry indicators, cooking/gem/equipment-split/item-split graph nodes, subscriptions, cloning and weapon inlay dispatch. Actual role service binding, native window rendering and full building remain separate.')
    raw=(json.dumps(record,ensure_ascii=False,indent=2)+'\n').encode()
    if check:
        if RECEIPT.read_bytes()!=raw:raise ValueError('Indicator source receipt differs')
    else:RECEIPT.write_bytes(raw)
    print('Verified original furnace indicators:',len(NAMES),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--check',action='store_true');prepare(parser.parse_args().check)
