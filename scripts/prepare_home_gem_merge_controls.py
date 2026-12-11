"""Port the complete original furnace gem list, selection and center controls."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from official_source import ROOT, OfficialSource
from prepare_cooking_ui_controls import clean
from prepare_partner_ui_helpers import meta
from prepare_pet_score_chest_preview import original_method

DEST = ROOT/'unity/Assets/Game/Runtime/Official/HomeGemMergeUI'
RECEIPT = ROOT/'assets/reference/home-gem-merge-controls-source-manifest.json'
NAMES = ('GemMergePanelListPanel', 'GemMergePanelListPanelItem', 'GemMergePanelCenterItem', 'GemMergePanel')
HEADER = '''// Fixed official source 911_156995; original gem merge controls.
using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.EquipmentUI;
using NonStackableGemData = Zjcs.Official.HomeGemMergeUI.HomeGemMergeItemData;
using ItemInfo = Zjcs.Official.HomeGemMergeUI.IHomeGemMergeItemInfo;
using GemMergeInfo = Zjcs.Official.HomeGemMergeUI.HomeGemMergeRule;
using GemPartInfo = Zjcs.Official.HomeGemMergeUI.HomeGemMergePartInfo;
using GemType = System.Int32;
using Rank = System.Int32;
using Object = UnityEngine.Object;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using PlayerCostMoneyContent = Zjcs.Official.HomeCurrencyWindowsUI.PlayerCostMoneyContent;
using AwardData = Zjcs.Official.HomeAwardUI.AwardData;
using PlayerMergeGemRequest = Zjcs.Official.HomeGemMergeUI.HomeGemMergeRequest;
using PlayerAwardMsg = Zjcs.Official.HomeGemMergeUI.HomeGemMergeAward;
using PlayerItemDataWrap = Zjcs.Official.HomeGemMergeUI.HomeGemMergeStack;
using Player = Zjcs.Official.HomeGemMergeUI.IHomeGemMergeEquipmentPlayer;
using PlayerEquip = System.Object;
using GemMergeInfoParser = Zjcs.Official.HomeGemMergeUI.IHomeGemMergeCatalog;
using NavigateResult = Zjcs.Official.HomeGemMergeUI.HomeGemMergeNavigateResult;
namespace Zjcs.Official.HomeGemMergeUI {
'''
INJECT = '''
    private IHomeGemMergeViewServices services;
    private IHomeGemMergeViewServices Services => services ?? throw new InvalidOperationException("Bind original gem merge controls before activation.");
    public void Configure(IHomeGemMergeViewServices value) {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind original gem merge controls while inactive.");
        services = value ?? throw new ArgumentNullException(nameof(value));
    }
'''

def sha(raw): return hashlib.sha256(raw).hexdigest()

def adapt(name, original):
    text = clean(original).replace('StateSwitcher<', 'WorldStateSwitcher<')
    text = re.sub(r'private (?:IGemMergeManager|IItemIconManager|INavigateManager) \w+ \{ get; set; \}', '', text)
    at = text.index('\n{', text.index('public class ')) + 2
    injection=INJECT.replace('IHomeGemMergeViewServices','IHomeGemMergePanelServices') if name=='GemMergePanel' else INJECT
    text = text[:at] + injection + text[at:]
    if name=='GemMergePanel': text=panel_leaves(text)
    # Only logging implementation changes; original branches and return values remain.
    text = re.sub(r'GLoggerErrorInterpolatedStringHandler message = .*?Log.Error\(ref message,[^;]+;',
        lambda match: 'Services.ReportError('+re.search(r'message.AppendLiteral\(("[^"]+")\)', match[0])[1]+');', text, flags=re.S)
    text = re.sub(r'GLoggerInfoInterpolatedStringHandler message = .*?Log.Info\(ref message,[^;]+;', '', text, flags=re.S)
    text = text.replace('GemMergeManager.', 'Services.').replace('ItemIconManager.', 'Services.')
    text = text.replace('Parsers.Instance.GemMergeInfoParser.Get(', 'Services.GetMergeRule(')
    text = text.replace('Parsers.Instance.GemMergeInfoParser.LowRankGemRankLimit', 'Services.LowRankGemRankLimit')
    text = text.replace('Parsers.Instance.GemMergeInfoParser.HighRankGemMinRank', 'Services.HighRankGemMinRank')
    text = text.replace('Parsers.Instance.GemMergeInfoParser;', 'Services.Catalog;')
    text = text.replace('Parsers.Instance.GemPartInfoParser.Get(', 'Services.GetGemPartInfo(')
    text = text.replace('Parsers.Instance.ItemInfoParser.Get(', 'Services.GetItemInfo(')
    text = text.replace('Parsers.GameSettings.MoneyId', 'Services.MoneyId')
    text = text.replace('MeManager.MainPlayer.FindItemsByType(ItemType.Gem)', 'Services.Player.FindGemItems()')
    text = text.replace('MeManager.MainPlayer.IsFunctionLimit(FunctionType.MergeAllGem)', 'Services.MergeAllLimited')
    text = text.replace('EquipPromoteUtils.CanJumpEuiqpInlayPanel()', 'Services.CanJumpEquipmentInlay')
    text = text.replace('MeManager.MainPlayer', 'Services.Player')
    text = text.replace('Parsers.Instance.GemMergeInfoParser.IsGemMergeMaterial(', 'Services.IsGemMergeMaterial(')
    text = text.replace('Parsers.Instance.GemPartInfoParser.GetItemId(', 'Services.GetItemId(')
    text = text.replace('Parsers.Instance.PlayerSubRankInfoParser.Get(PlanesInfoUtils.PlanesRank.GetHighSubRank()).GemLevelLimit', 'Services.GemLevelLimit')
    text = text.replace('Formula.Instance.IsMaxGemRank(', 'Services.IsMaxGemRank(')
    text = text.replace('LanguageManager.Instance.GetTextFormated(', 'Services.Text(').replace('LanguageManager.Instance.GetText(', 'Services.Text(')
    text = text.replace('BroadcastManager.Instance.SystemMsg(', 'Services.Broadcast(')
    text, count = re.subn(r'WindowManager.Instance.Popup\(\(ConfirmDialog dialog\) =>\s*\{\s*dialog.Init\(text, \(\) =>\s*\{\s*DoSelect\(\);\s*\}\);\s*\}\);',
        'Services.Confirm(text, () => { DoSelect(); });', text)
    if name == 'GemMergePanelListPanelItem' and count != 1: raise ValueError('Original gem confirmation changed')
    for token in ('Parsers.', 'Formula.', 'Framework.', 'PlanesInfoUtils.', 'WindowManager.', 'LanguageManager.', 'GLogger', '[Inject]', 'ServiceProxyBase', 'AwardManager.', 'NavigateManager.', 'MeManager.'):
        if token in text: raise ValueError('Unbound gem controller leaf: '+token)
    return (HEADER+'\n'.join(line.rstrip() for line in text.splitlines())+'\n}\n').encode()

def replace_method(text,signature,body):
    return text.replace(original_method(text,signature),body)

def panel_leaves(text):
    text=text.replace('AwardManager.Instance.RegisterHandler(', 'Services.RegisterAwardHandler(').replace('AwardManager.Instance.RemoveHandler(', 'Services.RemoveAwardHandler(')
    text=text.replace('AwardManager.Instance != null','Services.AwardManagerAvailable')
    text=text.replace('msg.SourceData.SourceOperate != SourceOperate.GemMerge','!msg.IsGemMerge')
    text=text.replace('Formula.Instance.SortAward(', 'Services.SortAwards(')
    text=text.replace('GemMergeManager.Gems.Count','Services.GemCount')
    text=text.replace('BroadcastManager.ShowErrText(1135, null, false)','Services.ShowError(1135)')
    start=text.index('ServiceProxyBase<PlayerServiceProxyImpl>.Instance.OperPlayerMergeAllGem()')
    end=text.index('\n\t}',start)
    text=text[:start]+'''Services.MergeAll(() =>
        {
            StateSwitcher.SetState(0);
            Services.ShowAwards(mAwardData, false, icon => icon.SetBottomName().SetClickPopupInfoDialog().HideText());
        });'''+text[end:]
    start=text.index('ServiceProxyBase<PlayerServiceProxyImpl>.Instance.OperPlayerMergeGem(req)')
    end=text.index('\n\t}',start)
    text=text[:start]+'''Services.Merge(req, () =>
        {
            StateSwitcher.SetState(0);
            Services.ShowAwards(mAwardData, true, icon => {
                icon.SetBottomName().SetClickPopupInfoDialog().HideText();
                icon.ShowInlaid(req.MainGemData.EquipPos, req.MainGemData.IsEquiped);
            });
        });'''+text[end:]
    text=replace_method(text,'private void OnNpcGoBtnClick()', '''private void OnNpcGoBtnClick()
    {
        int map = Services.FurnaceMapClassId;
        int entityClass = Services.FurnaceEntityClassId;
        var entities = Services.GetFurnaceEntityIds(map, entityClass).ToList();
        _ = Services.Player;
        if (entities.Count == 0) Services.ReportError("没有配置宝石熔炉NPC");
        else Services.Navigate(map, entities[0], NavigateCallBack);
    }''')
    text=text.replace('ret.TipMsg.IsTxtVaildForNavigate()', 'Services.IsValidNavigationTip(ret.TipMsg)')
    text=text.replace('NavigateUtils.BroadcastTipMsg(', 'Services.BroadcastNavigationTip(')
    return text

def prepare(check=False):
    source = OfficialSource()
    originals = {name: source.prepared_path/'official-code/client-source'/(name+'.cs') for name in NAMES}
    inputs = source.verify_code_files(list(originals.values()))
    template = ROOT/'scripts/templates/home_gem_merge_ui/HomeGemMergeViewServices.cs'
    inputs[template.relative_to(ROOT).as_posix()] = sha(template.read_bytes())
    inputs[Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__).read_bytes())
    outputs = {DEST/(name+'.cs'): adapt(name, path.read_text('utf-8-sig')) for name,path in originals.items()}
    outputs[DEST/template.name] = template.read_bytes()
    panel_template=template.with_name('IHomeGemMergePanelServices.cs')
    outputs[DEST/panel_template.name]=panel_template.read_bytes()
    inputs[panel_template.relative_to(ROOT).as_posix()]=sha(panel_template.read_bytes())
    outputs[DEST/'Zjcs.Official.HomeGemMergeUI.asmdef'] = (json.dumps(dict(name='Zjcs.Official.HomeGemMergeUI',autoReferenced=False,
        references=['Zjcs.Official.ProfessionUI','Zjcs.Official.WorldUI','Zjcs.Official.EquipmentUI','Zjcs.Official.HomeCurrencyWindowsUI','Zjcs.Official.HomeAwardUI','Unity.ugui']),indent=2)+'\n').encode()
    prior = json.loads(RECEIPT.read_bytes()).get('outputs',{}) if RECEIPT.exists() else {}
    for path,raw in list(outputs.items()):
        if check:
            if not path.exists() or path.read_bytes()!=raw: raise ValueError('Gem controller differs: '+str(path))
        else:
            if path.exists() and path.read_bytes()!=raw and sha(path.read_bytes())!=prior.get(path.relative_to(ROOT).as_posix()):
                raise ValueError('Preserve another gem controller change: '+str(path))
            path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw);meta(path)
        sidecar=Path(str(path)+'.meta')
        if not check: sidecar.write_bytes(sidecar.read_bytes().replace(b'\r\n',b'\n'))
        outputs[sidecar]=sidecar.read_bytes()
    if not check: meta(DEST,folder=True)
    folder_meta=Path(str(DEST)+'.meta')
    if not check: folder_meta.write_bytes(folder_meta.read_bytes().replace(b'\r\n',b'\n'))
    outputs[folder_meta]=folder_meta.read_bytes()
    for path in (ROOT/'scripts/test_home_gem_merge_controls.ps1',ROOT/'scripts/fixtures/home_gem_merge_controls_validation.cs',ROOT/'scripts/fixtures/home_gem_merge_panel_validation.cs'):
        inputs[path.relative_to(ROOT).as_posix()]=sha(path.read_bytes())
    record=dict(manifest=source.version,inputs=inputs,outputs={p.relative_to(ROOT).as_posix():sha(raw) for p,raw in outputs.items()},
        scope='Complete original gem selection, center and low-rank merge panel controllers, including batch cost calculation, request/award completion and furnace navigation dispatch. Actual role services, native assets, transactions and full furnace flow remain separate.')
    raw=(json.dumps(record,ensure_ascii=False,indent=2)+'\n').encode()
    if check:
        if RECEIPT.read_bytes()!=raw: raise ValueError('Gem controller provenance differs')
    else: RECEIPT.write_bytes(raw)
    print('Verified original gem merge controls:',len(NAMES),flush=True)

def oracle(work):
    work=work.resolve()
    if work.parent!=ROOT/'output/validation' or not (work/'.zjcs-validation.json').is_file(): raise ValueError('Use an owned validation workspace')
    source=OfficialSource();code=source.prepared_path/'official-code/client-source'
    paths=[code/(name+'.cs') for name in NAMES];source.verify_code_files(paths)
    item=paths[1].read_text('utf-8-sig');listing=paths[0].read_text('utf-8-sig')
    methods='\n'.join(original_method(item,signature) for signature in ('private (IconStatus, int) GetIconStatus()', 'private bool CheckTipCondition('))
    slots='\n'.join(original_method(listing,signature) for signature in ('private int SelectGem(', 'private int UnSelectedGem(', 'private void ClearAllSelectedGem()'))
    slots=re.sub(r'GLoggerErrorInterpolatedStringHandler message = .*?Log.Error\(ref message,[^;]+;', '',slots,flags=re.S)
    body='''
public sealed class OriginalGemSelection {
    readonly IHomeGemMergeViewServices services;
    public OriginalGemSelection(IHomeGemMergeViewServices value){services=value;}
    enum IconStatus {Unselected,Selected,Locked,Full,MaxRank}
    HomeGemMergeItemData myItemData;IReadOnlyList<int> mSelectedItems;bool mIsHighRankMergePanel;
    public List<int> SelectedItems=new List<int>();public Dictionary<int,int> SelectedItemsDic=new Dictionary<int,int>();
    IHomeGemMergeViewServices GemMergeManager=>services;
    sealed class MergeParser {
        public IHomeGemMergeViewServices Owner;
        public HomeGemMergeRule Get(int rank)=>Owner.GetMergeRule(rank);
        public bool IsGemMergeMaterial(int rank,out int minimum,out int maximum)=>Owner.IsGemMergeMaterial(rank,out minimum,out maximum);
    }
    sealed class PartParser {
        public IHomeGemMergeViewServices Owner;
        public int GetItemId(int type,int rank,int level)=>Owner.GetItemId(type,rank,level);
    }
    sealed class ParserOwner {
        public MergeParser GemMergeInfoParser;public PartParser GemPartInfoParser;
        public ParserOwner Instance=>this;
    }
    sealed class FormulaOwner {public IHomeGemMergeViewServices Owner;public FormulaOwner Instance=>this;public bool IsMaxGemRank(IHomeGemMergeItemInfo info)=>Owner.IsMaxGemRank(info);}
    ParserOwner Parsers=>new ParserOwner{GemMergeInfoParser=new MergeParser{Owner=services},GemPartInfoParser=new PartParser{Owner=services}};
    FormulaOwner Formula=>new FormulaOwner{Owner=services};
    public void Set(HomeGemMergeItemData data,IReadOnlyList<int> selected,bool high){myItemData=data;mSelectedItems=selected;mIsHighRankMergePanel=high;}
    public string Status()=>GetIconStatus().ToString();
    public (bool,int,int) Tip(GemMergePanelListPanelItem item){bool result=CheckTipCondition(item,out int min,out int max);return(result,min,max);}
    public int Slot(bool select,int index)=>select?SelectGem(index):UnSelectedGem(index);
    public void Clear()=>ClearAllSelectedGem();
'''
    reference_header=HEADER.replace('using Zjcs.Official.EquipmentUI;\n','').replace('namespace Zjcs.Official.HomeGemMergeUI {','using Zjcs.Official.HomeGemMergeUI;\n')
    (work/'OriginalGemSelection.cs').write_text(reference_header+body+methods+slots+'\n}\n','utf8')
    panel=(code/'GemMergePanel.cs');source.verify_code_files([panel])
    cost=original_method(panel.read_text('utf-8-sig'),'private long CalcMergeAllGemCost()')
    reference='''
public sealed class OriginalGemCost {
    sealed class GemCountRecord {public long UnlaidCount,InlaidCount;}
    readonly IHomeGemMergePanelServices services;
    public OriginalGemCost(IHomeGemMergePanelServices value){services=value;}
    sealed class PlayerOwner {public IHomeGemMergeEquipmentPlayer MainPlayer;}
    PlayerOwner MeManager=>new PlayerOwner{MainPlayer=services.Player};
    enum ItemType {Gem}
    sealed class PartParser {public IHomeGemMergePanelServices Owner;public HomeGemMergePartInfo Get(int id)=>Owner.GetGemPartInfo(id);}
    sealed class ItemParser {public IHomeGemMergePanelServices Owner;public IHomeGemMergeItemInfo Get(int id)=>Owner.GetItemInfo(id);}
    sealed class ParserOwner {
        public IHomeGemMergeCatalog GemMergeInfoParser;public PartParser GemPartInfoParser;public ItemParser ItemInfoParser;
        public ParserOwner Instance=>this;
    }
    ParserOwner Parsers=>new ParserOwner{GemMergeInfoParser=services.Catalog,GemPartInfoParser=new PartParser{Owner=services},ItemInfoParser=new ItemParser{Owner=services}};
    public long Cost()=>CalcMergeAllGemCost();
'''
    # Original query adapter; the complete arithmetic and traversal below remain verbatim.
    cost_header=reference_header+'\nstatic class OriginalGemCostPlayerQuery {\npublic static IReadOnlyCollection<HomeGemMergeStack> FindItemsByType(this IHomeGemMergeEquipmentPlayer player,object type)=>player.FindGemItems();\n}\n'
    (work/'OriginalGemCost.cs').write_text(cost_header+reference+cost+'\n}\n','utf8')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--check',action='store_true');parser.add_argument('--oracle',type=Path)
    args=parser.parse_args()
    if args.oracle: oracle(args.oracle)
    else: prepare(args.check)
