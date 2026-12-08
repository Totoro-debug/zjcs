"""Port the complete original cooking controllers to explicit shared services."""
import argparse
import hashlib
import json
import re
import uuid
from pathlib import Path

from official_source import ROOT, OfficialSource
from prepare_pet_score_chest_preview import original_method
from prepare_item_merge_ui_controls import prepare as prepare_shared_comparer

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/CookingUI'
RECEIPT = ROOT / 'assets/reference/cooking-ui-controls-source-manifest.json'
HEADER = '''// Complete original cooking controller; application owners explicitly supplied.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.Events;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.ItemMergeUI;
using Zjcs.Official.HomeCountControlsUI;
using Zjcs.Official.EquipmentUI;
using ItemInfo = Zjcs.Official.ProfessionUI.IProfessionItemInfo;
using PlayerItemDataWrap = Zjcs.Official.ProfessionUI.IProfessionItemData;
using Player = Zjcs.Official.CookingUI.ICookingViewPlayer;
using CookingInfo = Zjcs.Official.CookingUI.ICookingViewRecipe;
using CookingInfoParser = Zjcs.Official.CookingUI.ICookingViewCatalog;
using ItemType = Zjcs.Official.TreasurePanelData.ItemType;
using ItemComparerType = Zjcs.Official.TreasurePanelData.ItemComparerType;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using Object = UnityEngine.Object;
namespace Zjcs.Official.CookingUI {
'''


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def clean(text):
    text = re.sub(r'^using [^\n]+\n', '', text, flags=re.M)
    text = re.sub(r'^\s*//IL_[^\n]*\n', '', text, flags=re.M)
    return re.sub(r'^\s*\[Inject\]\n', '', text, flags=re.M)


def controller(name, original):
    text = clean(original)
    at = text.index('\n{', text.index('public class ')) + 2
    text = text[:at] + '''
    private ICookingViewServices services;
    private ICookingViewServices Services => services ?? throw new InvalidOperationException("Bind original cooking owners before initialization.");
    public void Configure(ICookingViewServices value) {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind original cooking controls while inactive.");
        services = value ?? throw new ArgumentNullException(nameof(value));
    }
''' + text[at:]
    if name == 'CookingPanelItem':
        text = text.replace('private IItemIconManager ItemIconManager { get; set; }',
                            'private IProfessionMaterialServices ItemIconManager => Services.Icons;')
        text = text.replace('TryReuseItemIcon(mItemIcon, mId, mItemSlot)',
                            'TryReuseItemIcon(mItemIcon, mId, mItemSlot, Services.GetItem, info => (int)Services.GetItemType(info))')
    else:
        text = text.replace('private ICookingNewMarkManager CookingNewMarkManager { get; set; }',
                            'private ICookingNewMarkManager CookingNewMarkManager => Services.NewMarks;')
        text = text.replace('\tprivate IScriptableObjectConfig<GlobalColors> GlobalColors { get; set; }', '')
        text = text.replace('StateSwitcher<', 'WorldStateSwitcher<')
        text = text.replace('PlayerItemDataWrap itemData, long preCount, AwardSourceData sourceData',
                            'PlayerItemDataWrap itemData, long preCount, object sourceData')
        text = text.replace('AwardManager.Instance != null', 'Services.AwardManagerAvailable')
        text = text.replace('AwardManager.Instance.RegisterHandler', 'Services.RegisterRewardHandler')
        text = text.replace('AwardManager.Instance.RemoveHandler', 'Services.RemoveRewardHandler')
        text = text.replace('MeManager.MainPlayer != null', 'Services.PlayerAvailable')
        text = text.replace('MeManager.MainPlayer', 'Services.Player')
        text = text.replace('Parsers.Instance.CookingInfoParser', 'Services.Catalog')
        text = text.replace('Parsers.Instance.ItemInfoParser.Get(', 'Services.GetItem(')
        text = text.replace('mFormulaList.Sort(ItemComparer.sDefault.DefaultComparer);',
                            'mFormulaList.Sort(Services.CompareFormulaItems);')
        text = text.replace('new CookingMakeItemComparer(Services.Player)', 'new CookingMakeItemComparer(Services)')
        text = text.replace('Parsers.GameSettings.MaxCookingCountAtATime', 'Services.MaxCookingCountAtATime')
        text = text.replace('Parsers.GameSettings.CookingRecoveryCountThreshold', 'Services.CookingRecoveryCountThreshold')
        text = text.replace('LanguageUtils.SetCookingFormulaDesc(ItemDesc, mSelectedId)', 'Services.SetDescription(ItemDesc, mSelectedId)')
        begin = text.index('\t\t\tGLoggerErrorInterpolatedStringHandler message')
        end = text.index('\n\t\t\treturn;', begin)
        text = text[:begin] + '\t\t\tDebug.LogError("CookingPanel: MaterialsListCount:" + MaterialsList.Count + " < cfg.MaterialsCount:" + count2);' + text[end:]
        text = text.replace('CultureNumberArg.Compact(', 'Services.Compact(')
        text = text.replace('GlobalColors.Value.WrapColor(text, Color32.op_Implicit(GlobalColors.Value.LightRed))',
                            'Services.Icons.DecorateLack(text).ToString()')
        text = text.replace('LanguageUtils.TextKeyArgWrap bottomText = new LanguageUtils.TextKeyArgWrap("{0}/{1}", text, Services.Compact(num3));',
                            'ProfessionItemText bottomText = new ProfessionItemText { Key = "{0}/{1}", Args = new object[] { text, Services.Compact(num3) } };')
        text = text.replace('ItemSourceDataManager.Instance.CanGet(', 'Services.CanGet(')
        body = original_method(text, 'private bool HandleReward(')
        text = text.replace(body, '''private bool HandleReward(object msg)
    {
        if (!Services.IsCookingReward(msg)) return false;
        Services.ShowAward(msg, "ui_cooking_make_success");
        return true;
    }''')
        text = text.replace('BroadcastManager.Instance.SystemMsg(LanguageManager.Instance.GetText("ui_cooking_make_item_not_enough"));',
                            'Services.Broadcast("ui_cooking_make_item_not_enough");')
        begin = text.index('\t\tPlayerCookingRequest playerCookingRequest')
        end = text.index('\n\t}', begin)
        text = text[:begin] + '\t\tServices.Cook(mSelectedId, SetCountSlider.CurrentCount, RefreshContent);' + text[end:]
        text = text.replace('itemInfo.ItemType', 'Services.GetItemType(itemInfo)')
        text = text.replace('ItemDetailDialog.PopupInfoDialog(', 'Services.PopupFormula(')
        text = text.replace('CookingType.Recovery', '0')
        text = text.replace('(itemInfo.PartInfo as CookingInfo)', 'Services.GetRecipePart(itemInfo)')
        text = text.replace('go.GetComponentInChildren<ItemDetailDialogUseContent>(true).ShowUseBtn(isShow: true);',
                            'Services.ShowFormulaUse(go, true);')
    for token in ('Parsers.', 'MeManager.', 'AwardManager.', 'ServiceProxyBase', 'LanguageUtils.', 'GLogger', '[Inject]'):
        if token in text:
            raise ValueError('Unbound original cooking dependency: ' + name + ': ' + token)
    return (HEADER + text + '\n}\n').encode()


def comparer(name, original):
    text = clean(original)
    if name == 'CookingItemComparer':
        text = text.replace('public class CookingItemComparer(Player player) : ItemComparerBase(player)',
            '''public class CookingItemComparer : ItemMergeViewComparer''')
        at = text.index('\n{') + 2
        text = text[:at] + '''
    protected readonly ICookingViewServices Services;
    protected Player mPlayer => Services.Player;
    public CookingItemComparer(ICookingViewServices services)
        : base(services.GetItemType, services.GetRank, services.PlayerExpItemId) { Services = services; }
''' + text[at:]
        text = text.replace('Parsers.Instance.CookingInfoParser.', 'Services.Catalog.')
        text = text.replace('itemInfo.PartInfo', 'Services.GetRecipePart(itemInfo)')
        text = text.replace('CookingType.Recovery', '0')
        text = text.replace('Formula.Float2Int(cookingInfo.GetExtraInfo<CookingExtraInfoRecovery>(CookingEffectType.Recovery).GetTotalCurePercent(mPlayer))',
                            'Zjcs.Official.Cooking.OfficialCookingQueries.Float2Int(cookingInfo.RecoveryPercent(mPlayer))')
    else:
        text = text.replace('public class CookingMakeItemComparer(Player player) : CookingItemComparer(player)',
                            'public class CookingMakeItemComparer : CookingItemComparer')
        at = text.index('\n{') + 2
        text = text[:at] + '\n    public CookingMakeItemComparer(ICookingViewServices services) : base(services) { }\n' + text[at:]
        text = text.replace('itemInfo.PartInfo', 'Services.GetRecipePart(itemInfo)')
    text = '\n'.join(line.rstrip() for line in text.splitlines())
    return (HEADER + text + '\n}\n').encode()


def icon_reuse(original):
    body = original_method(original, 'public static ItemIcon TryReuseItemIcon(this IItemIconManager itemIconManager, ItemIcon itemIcon, ItemInfo info, Transform slot)')
    begin = body.index('{')
    body = body[begin:]
    body = body.replace('itemIconManager.GetIcon(info, slot)', 'itemIconManager.GetIcon(info.ClassId, slot)')
    body = body.replace('itemIcon.myInfo.ItemType != info.ItemType', 'itemType(itemIcon.myInfo) != itemType(info)')
    return ('''using System;
using UnityEngine;
using Object = UnityEngine.Object;
namespace Zjcs.Official.ProfessionUI {
public static class ProfessionItemIconReuse {
    // Original IItemIconManagerExtensions type-aware reuse branch.
    public static ItemIcon TryReuseItemIcon(this IProfessionMaterialServices itemIconManager, ItemIcon itemIcon,
        int classId, Transform slot, Func<int, IProfessionItemInfo> readItem, Func<IProfessionItemInfo, int> itemType)
    ''' + body.replace('{', '{\n        var info = readItem(classId);', 1) + '\n}\n}\n').encode()


def cooking_icon(original):
    text = re.sub(r'\bDisposableBag\b', 'ProfessionResourceOperationBag', clean(original))
    text = text.replace('private IResourceLoader ResourceLoader { get; set; }',
                        'private IProfessionImageResourceLoader ResourceLoader => ProfessionImageResourceBridge.Resolve(EffectIcon);')
    text = text.replace('mDisposableBag = default;', 'mDisposableBag = new ProfessionResourceOperationBag();')
    text = text.replace('mDisposableBag.Dispose();', 'mDisposableBag?.Dispose();')
    text = text.replace('CookingInfo cookingInfo = myInfo.PartInfo as CookingInfo;',
                        'CookingIconEffect cookingInfo = (readEffect ?? throw new InvalidOperationException("Bind the original cooking icon data."))(myInfo.ClassId);')
    text = text.replace('Disposable.AddTo<AssetOperationHandle<Sprite>>(ResourceLoader.LoadSprite(effectIcon), ref mDisposableBag).Result',
                        'mDisposableBag.Add(ResourceLoader.LoadAsset<Sprite>("Assets/Image/" + effectIcon)).Result')
    text = text.replace('TryParseHtmlString(cookingInfo.EffectIconColor, ref color)', 'TryParseHtmlString(cookingInfo.EffectIconColor, out color)')
    for token in ('Disposable.', 'AssetOperationHandle<', '.LoadSprite(', 'IResourceLoader ', 'mDisposableBag = default;'):
        if token in text:
            raise ValueError('Unbound original cooking icon dependency: ' + token)
    at = text.index('\n{') + 2
    text = text[:at] + '''
    private Func<int, CookingIconEffect> readEffect;
    public void ConfigureCooking(Func<int, CookingIconEffect> value) {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind original cooking icon data while inactive.");
        readEffect = value ?? throw new ArgumentNullException(nameof(value));
    }
''' + text[at:]
    value = '''[Serializable]
public struct CookingIconEffect {
    public int Id;
    public string EffectIcon;
    public string EffectIconColor;
}
'''
    return (HEADER + value + text + '\n}\n').encode()


def prepare(check=False):
    prepare_shared_comparer(True)
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    originals = {name: code / folder / (name + '.cs') for name, folder in (
        ('CookingPanel', 'client-source'), ('CookingPanelItem', 'client-source'),
        ('ICookingNewMarkManager', 'client-source'), ('CookingItemComparer', 'common-source'),
        ('CookingMakeItemComparer', 'common-source'), ('IItemIconManagerExtensions', 'client-source'),
        ('LoopScrollRecyclable', 'client-source'), ('ILoopScrollItemRecyclable', 'client-source'),
        ('TMPFloatEffect', 'client-source'), ('ItemIconCooking', 'client-source'), ('StateAnimatorConfig', 'framework-source'),
        ('StateAnimatorData', 'framework-source'))}
    original_loader = code / 'framework-firstpass-source/ResourceLoaderExtensions.cs'
    if '"Assets/Image/" + spriteName' not in original_loader.read_text('utf-8-sig'):
        raise ValueError('Reconcile the original cooking effect sprite address prefix')
    inputs = source.verify_code_files([*originals.values(), original_loader])
    for path in (ROOT / 'assets/reference/item-merge-ui-controls-source-manifest.json',
                 DEST.parent / 'ItemMergeUI/ItemMergeViewComparer.cs'):
        inputs[path.relative_to(ROOT).as_posix()] = digest(path.read_bytes())
    for name in ('StateAnimatorConfig', 'StateAnimatorData'):
        shared = DEST.parent / 'PartnersUI' / (name + '.cs')
        adapted = clean(originals[name].read_text('utf-8-sig')).replace('IStateConfig', 'IWorldStateConfig')
        adapted = adapted.replace('StateConfigValue', 'WorldStateConfigValue').replace('switch (parameterType - 1)', 'switch ((int)parameterType - 1)')
        normalized = lambda text: re.sub(r'\s+', '', original_method(text, 'public class ' + name))
        if normalized(clean(shared.read_text('utf-8-sig'))) != normalized(adapted):
            raise ValueError('Reconcile the shared original animator state implementation: ' + name)
        inputs[shared.relative_to(ROOT).as_posix()] = digest(shared.read_bytes())
    for name, folder in (('LoopScrollRecyclable', 'EquipmentUI'), ('ILoopScrollItemRecyclable', 'EquipmentUI'),
                         ('TMPFloatEffect', 'HomeFastHangUpProgressUI')):
        shared = DEST.parent / folder / (name + '.cs')
        signature = 'public ' + ('interface ' if name == 'ILoopScrollItemRecyclable' else 'class ') + name
        normalized = lambda text: re.sub(r'\s+', '', original_method(clean(text), signature))
        if normalized(shared.read_text('utf-8-sig')) != normalized(originals[name].read_text('utf-8-sig')):
            raise ValueError('Reconcile the shared original cooking dependency: ' + name)
        inputs[shared.relative_to(ROOT).as_posix()] = digest(shared.read_bytes())
    inputs[Path(__file__).relative_to(ROOT).as_posix()] = digest(Path(__file__).read_bytes())
    services = DEST / 'ICookingViewServices.cs'
    inputs[services.relative_to(ROOT).as_posix()] = digest(services.read_bytes())
    outputs = {DEST / (name + '.cs'): controller(name, originals[name].read_text('utf-8-sig'))
               for name in ('CookingPanel', 'CookingPanelItem')}
    outputs.update({DEST / (name + '.cs'): comparer(name, originals[name].read_text('utf-8-sig'))
                    for name in ('CookingItemComparer', 'CookingMakeItemComparer')})
    outputs[DEST / 'ICookingNewMarkManager.cs'] = (HEADER + originals['ICookingNewMarkManager'].read_text('utf-8-sig') + '\n}\n').encode()
    outputs[DEST / 'ItemIconCooking.cs'] = cooking_icon(originals['ItemIconCooking'].read_text('utf-8-sig'))
    outputs[DEST.parent / 'ProfessionUI/ProfessionItemIconReuse.cs'] = icon_reuse(originals['IItemIconManagerExtensions'].read_text('utf-8-sig'))
    assembly = dict(name='Zjcs.Official.CookingUI', autoReferenced=False, references=[
        'Unity.TextMeshPro', 'Unity.ugui', 'Zjcs.Official.ProfessionUI', 'Zjcs.Official.WorldUI',
        'Zjcs.Official.ItemMergeUI', 'Zjcs.Official.HomeCountControlsUI', 'Zjcs.Official.TreasurePanelData',
        'Zjcs.Official.Cooking', 'Zjcs.Official.EquipmentUI'])
    outputs[DEST / 'Zjcs.Official.CookingUI.asmdef'] = (json.dumps(assembly, indent=2) + '\n').encode()
    for path in [*outputs, services, DEST]:
        token = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:cooking-ui:' + path.relative_to(ROOT).as_posix()).hex
        outputs[Path(str(path) + '.meta')] = ('fileFormatVersion: 2\nguid: ' + token + '\n' + ('folderAsset: yes\n' if path == DEST else '')).encode()
    prior = json.loads(RECEIPT.read_bytes()).get('outputs', {}) if RECEIPT.exists() else {}
    for path, raw in outputs.items():
        if path.exists() and path.read_bytes() == raw:
            continue
        if check:
            raise ValueError('Original cooking controls differ: ' + str(path))
        if path.exists() and digest(path.read_bytes()) != prior.get(path.relative_to(ROOT).as_posix()):
            raise ValueError('Preserve another cooking controller edit: ' + str(path))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    record = dict(manifest=source.version, inputs=inputs,
        outputs={path.relative_to(ROOT).as_posix(): digest(raw) for path, raw in outputs.items()},
        adaptations=['Scene services replace original global owners; full original controller and comparator methods retained.',
            'Original item icon reuse uses the common material factory and explicit type lookup.',
            'Original cooking request completion and award presentation become explicit application callbacks.',
            'Original recovery type identity is zero; recovery score delegates to the shared original query.'],
        scope='Original controllers only; native resources, actual scene services and complete furnace host remain separate.')
    raw = (json.dumps(record, ensure_ascii=False, indent=2) + '\n').encode()
    if check:
        if not RECEIPT.exists() or RECEIPT.read_bytes() != raw:
            raise ValueError('Cooking controller provenance differs')
    else:
        RECEIPT.write_bytes(raw)
    print('Verified original cooking UI controls:', len(outputs), 'files', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    prepare(parser.parse_args().check)
