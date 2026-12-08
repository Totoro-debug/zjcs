"""Port complete original merge controllers to shared explicit scene services."""
import argparse
import hashlib
import json
import re
from pathlib import Path

from official_source import ROOT, OfficialSource
from prepare_pet_score_chest_preview import original_method

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/ItemMergeUI'
RECEIPT = ROOT / 'assets/reference/item-merge-ui-controls-source-manifest.json'
NAMES = ('MergePanel', 'MergeDetailPanel', 'ComposeTargetDialog', 'ComposeTargetPanelListItem',
         'ComposeTargetPanelContainer', 'ComposeTargetToggleType', 'ComposeTargetType', 'ItemTypesToggle')
HEADER = '''// Complete original merge controller; application services explicitly supplied.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.Events;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.ItemMerge;
using Zjcs.Official.HomeCountControlsUI;
using Zjcs.Official.ItemFilterListUI;
using ItemInfo = Zjcs.Official.ProfessionUI.IProfessionItemInfo;
using ItemType = Zjcs.Official.TreasurePanelData.ItemType;
using TabItem = Zjcs.Official.WorldUI.WorldTabItem;
using TabGroup = Zjcs.Official.WorldUI.WorldTabGroup;
using Object = UnityEngine.Object;
namespace Zjcs.Official.ItemMergeUI {
'''


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def adapt(name, text):
    text = re.sub(r'^using [^\n]+\n', '', text, flags=re.M)
    text = re.sub(r'^\s*//IL_[^\n]*\n', '', text, flags=re.M)
    text = re.sub(r'^\s*\[(?:UIWindow|Button|SearchableEnum)(?:\([^\n]*\))?\]\n', '', text, flags=re.M)
    text = text.replace('StateSwitcher<', 'WorldStateSwitcher<')
    if name in ('MergePanel', 'MergeDetailPanel', 'ComposeTargetDialog', 'ComposeTargetPanelListItem'):
        at = text.index('\n{', text.index('public class ')) + 2
        text = text[:at] + '''
    private IItemMergeViewServices services;
    private IItemMergeViewServices Services => services ?? throw new InvalidOperationException("Bind original merge UI services before initialization.");
    public void Configure(IItemMergeViewServices value) { services = value ?? throw new ArgumentNullException(nameof(value)); }
''' + text[at:]
    if name == 'MergePanel':
        text = text.replace('services = value ?? throw new ArgumentNullException(nameof(value)); }',
                            'if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind the original merge page while inactive."); '
                            'services = value ?? throw new ArgumentNullException(nameof(value)); MergeDetailPanel.Configure(value); OnDisable(); }')
        text = text.replace('WindowManager.Instance.Popup((ComposeTargetDialog p) =>', 'Services.PopupTargets((ComposeTargetDialog p) =>')
        text = text.replace('WindowManager.Instance.Close<ComposeTargetDialog>();', 'Services.CloseTargets();')
    if name == 'MergeDetailPanel':
        text = text.replace('PlayerItemDataWrap itemData, long preCount, AwardSourceData sourceData',
                            'IProfessionItemData itemData, long preCount, object sourceData')
        text = text.replace('MeManager.MainPlayer.OnItemCountUpdate', 'Services.OnItemCountUpdate')
        text = text.replace('MeManager.MainPlayer != null', 'Services.PlayerAvailable')
        text = text.replace('AwardManager.Instance != null', 'Services.AwardManagerAvailable')
        text = text.replace('AwardManager.Instance.RegisterHandler', 'Services.RegisterRewardHandler')
        text = text.replace('AwardManager.Instance.RemoveHandler', 'Services.RemoveRewardHandler')
        text = text.replace('MeManager.MainPlayer.GetItemAmount', 'Services.Player.GetItemAmount')
        text = text.replace('FunctionLimitInfo functionLimitInfo = Parsers.Instance.FunctionLimitInfoParser.Get(FunctionType.ItemMerge, mItemId);',
                            'IItemMergeViewLimit functionLimitInfo = Services.GetLimit(mItemId);')
        text = text.replace('functionLimitInfo.Condition.IsMet(MeManager.MainPlayer)', 'functionLimitInfo.IsMet(Services.Player)')
        text = text.replace('LanguageUtils.TextKeyArgWrap limitTextWrap = LanguageUtils.GetLimitTextWrap(functionLimitInfo);',
                            'ItemMergeViewText limitTextWrap = functionLimitInfo.GetLimitText();')
        text = text.replace('ItemMergeInfoParser itemMergeInfoParser = Parsers.Instance.ItemMergeInfoParser;',
                            'OfficialItemMergeRules itemMergeInfoParser = Services.Rules;')
        begin = text.index('\t\tPlayerItemMergeRequest playerItemMergeRequest')
        end = text.index('\n\t}', begin)
        text = text[:begin] + '\t\tServices.Merge(mItemId, SetCountSlider.CurrentCount, Refresh);' + text[end:]
        method = original_method(text, 'private bool HandleReward(')
        text = text.replace(method, '''private bool HandleReward(object msg)
    {
        if (!Services.IsMergeReward(msg)) return false;
        Services.ShowAward(msg, "MergePanel.AwardTitle");
        return true;
    }''')
        text = re.sub(r'BroadcastManager.Instance.SystemMsg\(LanguageManager.Instance.GetText\(("[^"]+")\)\);',
                      r'Services.Broadcast(\1);', text)
    if name in ('MergeDetailPanel', 'ComposeTargetPanelListItem'):
        text = text.replace('Parsers.Instance.ItemMergeInfoParser.', 'Services.Rules.')
        text = text.replace('MeManager.MainPlayer', 'Services.Player')
        text = text.replace('Parsers.Instance.ItemInfoParser.Get(', 'Services.GetItem(')
        text = text.replace('Parsers.GameSettings.ShowCanMergeRedDotItemTypes.Contains(ItemInfo.ItemType)',
                            'Services.ShowCanMergeRedDot(Services.GetItemType(ItemInfo))')
        text = text.replace('Parsers.GameSettings.ShowCanMergeRedDotItemTypes.Contains(itemInfo.ItemType)',
                            'Services.ShowCanMergeRedDot(Services.GetItemType(itemInfo))')
        text = text.replace('Services.Player.IsFunctionLimit(FunctionType.ItemMerge, ItemInfo.ClassId)',
                            'Services.IsFunctionLimited(ItemInfo.ClassId)')
    if name == 'ComposeTargetDialog':
        text = text.replace('\tprivate readonly ItemComparer mComparer = ItemComparer.sDefault;', '')
        text = text.replace('ItemMergeInfo[] all = Parsers.Instance.ItemMergeInfoParser.GetAll();', 'ItemMergeInfo[] all = Services.Recipes;')
        text = text.replace('ItemInfoParser itemInfoParser = Parsers.Instance.ItemInfoParser;', '')
        text = text.replace('Player mainPlayer = MeManager.MainPlayer;', 'IItemMergeViewServices mainPlayer = Services;')
        text = text.replace('itemInfoParser.Get(', 'Services.GetItem(')
        text = text.replace('mainPlayer.IsFunctionLimit(FunctionType.ItemMerge, ', 'mainPlayer.IsFunctionLimited(')
        text = text.replace('MeManager.MainPlayer.IsFunctionLimit(FunctionType.ItemMerge, ', 'Services.IsFunctionLimited(')
        text = text.replace('mComparer.DefaultComparer(a, b)', 'Services.CompareItems(a, b)')
        text = text.replace('itemInfo.ItemType', 'Services.GetItemType(itemInfo)')
        text = text.replace('TryGetComponent<ComposeTargetPanelContainer>(ref ', 'TryGetComponent<ComposeTargetPanelContainer>(out ')
        text = text.replace('TryGetComponent<ItemListTypeMultiText>(ref ', 'TryGetComponent<ItemListTypeMultiText>(out ')
        for variable, message in [('itemId', '没有找到目标合成物品：'), ('index', '合成目标获取错误。错误的编号：')]:
            pattern = r'\t\tGLoggerErrorInterpolatedStringHandler message = .*?\n\t\tLog.Error\([^\n]+\);'
            text, count = re.subn(pattern, '\t\tDebug.LogError("' + message + '" + ' + variable + ');', text, count=1, flags=re.S)
            if count != 1:
                raise ValueError('Original merge diagnostic changed')
        method = original_method(text, 'private void PopLimit(')
        text = text.replace(method, '''private void PopLimit(ItemInfo itemInfo)
    {
        IItemMergeViewLimit functionLimitInfo = Services.GetLimit(itemInfo.ClassId);
        ItemMergeViewText desc;
        if (!functionLimitInfo.TryGetLimitDescribable(Services.Player, out desc)) desc = functionLimitInfo.GetLimitText();
        Services.Broadcast(desc.Key, desc.Args);
    }''')
    for token in ('Parsers.', 'MeManager.', 'WindowManager.', 'AwardManager.', 'ServiceProxyBase', 'GLogger', 'FunctionType.'):
        if token in text:
            raise ValueError('Unbound original merge dependency: ' + name + ': ' + token)
    return (HEADER + text + '\n}\n').encode('utf-8')


def comparer(source):
    path = source.prepared_path / 'official-code/common-source/ItemComparerBase.cs'
    text = path.read_text('utf-8-sig')
    members = []
    for name in ('DefaultComparerPriorityList', 'CookingFormulaComparerPriorityList', 'RewardItemComparerPriorityList'):
        match = re.search(r'\tprotected virtual List<[^\n]+> ' + name + r'[^\n]+\n\t\{.*?\n\t\};', text, re.S)
        if not match:
            raise ValueError('Original item-info comparer priority changed: ' + name)
        members.append(match[0])
    for signature in ('public static int ComparerResult(', 'public virtual int DefaultComparer(ItemInfo ',
                      'public int CookingFormulaComparer(', 'public virtual int RewardItemComparer(ItemInfo ',
                      'protected virtual long GetScore(ItemInfo ', 'protected int Comparer(ItemInfo ',
                      'public static int ConvertLong2IntForSort('):
        body = original_method(text, signature)
        body = body.replace('Parsers.GameSettings.PlayerExpItemId', 'playerExpItemId')
        body = body.replace('itemInfo.ItemType', 'itemType(itemInfo)').replace('itemInfo.Rank', 'rank(itemInfo)')
        body = re.sub(r'\t\t\tGLoggerErrorInterpolatedStringHandler message = .*?\n\t\t\tLog.Error\([^\n]+\);',
                      '\t\t\tDebug.LogError("unsupport comparerOrderType : " + type);', body, flags=re.S)
        members.append(body)
    return (HEADER + '''
using ItemComparerType = Zjcs.Official.TreasurePanelData.ItemComparerType;
public enum ComparerOrderType { Asc, Desc }
public class ItemMergeViewComparer
{
    private readonly Func<ItemInfo, ItemType> itemType;
    private readonly Func<ItemInfo, int> rank;
    private readonly int playerExpItemId;
    public ItemMergeViewComparer(Func<ItemInfo, ItemType> itemType, Func<ItemInfo, int> rank, int playerExpItemId)
    { this.itemType = itemType; this.rank = rank; this.playerExpItemId = playerExpItemId; }
''' + '\n\n'.join(members) + '\n}\n}\n').encode('utf-8')


def prepare(check=False):
    source = OfficialSource()
    code = source.prepared_path / 'official-code/client-source'
    paths = [code / (name + '.cs') for name in NAMES]
    original_type = code.parent / 'common-source/Common/ItemType.cs'
    shared_type = ROOT / 'unity/Assets/Game/Runtime/Official/TreasurePanelData/ItemType.cs'
    members = lambda path: re.findall(r'^\s*(\w+)\s*=\s*(-?\d+)', path.read_text('utf-8-sig'), re.M)
    if members(original_type) != members(shared_type):
        raise ValueError('Reconcile the current original shared item-type identities')
    base_comparer = code.parent / 'common-source/ItemComparerBase.cs'
    comparer_type = code.parent / 'common-source/ItemComparerType.cs'
    comparer_order = code.parent / 'common-source/ComparerOrderType.cs'
    icon_helper = code / 'ItemIconHelper.cs'
    name_ending = code.parent / 'framework-firstpass-source/Framework/RightSubstringArg.cs'
    award_manager = code.parent / 'common-source/AwardManager.cs'
    inputs = source.verify_code_files([*paths, original_type, base_comparer, comparer_type, comparer_order, icon_helper, name_ending, award_manager])
    inputs[shared_type.relative_to(ROOT).as_posix()] = sha(shared_type.read_bytes())
    inputs[Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__).read_bytes())
    services = DEST / 'IItemMergeViewServices.cs'
    outputs = {DEST / (path.stem + '.cs'): adapt(path.stem, path.read_text('utf-8-sig')) for path in paths}
    outputs[DEST / 'ItemMergeViewComparer.cs'] = comparer(source)
    ending = name_ending.read_text('utf-8-sig').replace('namespace Framework;',
        'using Zjcs.Official.World.NativeLabelUI.Framework;\nnamespace Zjcs.Official.ItemMergeUI {')
    outputs[DEST / 'RightSubstringArg.cs'] = (ending + '\n}\n').encode('utf8')
    award = award_manager.read_text('utf-8-sig').replace('using Common;\n', '').replace('using Framework;\n', '')
    award = re.sub(r'\tpublic delegate bool (?:AwardDel|SyncAwardDataHandler)\(PlayerAwardMsg msg\);\n', '', award)
    award = re.sub(r'\tpublic static AwardManager Instance => [^\n]+\n', '', award)
    award = award.replace('public class AwardManager', 'public class ProfessionAwardManager<T>')
    award = award.replace('public AwardManager()\n\t{', '''public ProfessionAwardManager(Action<T> syncAward, Func<T, int> sourceOperate)
    {
        this.syncAward = syncAward ?? throw new ArgumentNullException(nameof(syncAward));
        this.sourceOperate = sourceOperate ?? throw new ArgumentNullException(nameof(sourceOperate));''')
    award = award.replace('MeManager.MainPlayer.Award(msg.DataList, msg.SourceData);', 'syncAward(msg);')
    award = award.replace('playerAwardMsg.SourceData.SourceOperate', 'this.sourceOperate(playerAwardMsg)')
    award = award.replace('PlayerAwardMsg', 'T').replace('SourceOperate sourceOperate', 'int sourceOperate')
    award = re.sub(r'\b(?:AwardDel|SyncAwardDataHandler)\b', 'Func<T, bool>', award)
    award = award.replace('public class ProfessionAwardManager<T>\n{', '''public class ProfessionAwardManager<T>
{
    private readonly Action<T> syncAward;
    private readonly Func<T, int> sourceOperate;''')
    # Keep the original public method names despite replacing their parameter types.
    award = award.replace('HandleTListByType', 'HandlePlayerAwardMsgListByType').replace('GetTListByMatch', 'GetPlayerAwardMsgListByMatch')
    outputs[DEST.parent / 'ProfessionUI/ProfessionAwardManager.cs'] = (
        '// Original award routing and history; an explicit scene owns packet data and synchronization.\n'
        + 'namespace Zjcs.Official.ProfessionUI {\n' + award + '\n}\n').encode('utf8')
    assembly = DEST / 'Zjcs.Official.ItemMergeUI.asmdef'
    outputs[assembly] = (json.dumps(dict(name='Zjcs.Official.ItemMergeUI', references=[
        'Zjcs.Official.ItemMerge', 'Zjcs.Official.ProfessionUI', 'Zjcs.Official.WorldUI',
        'Zjcs.Official.HomeCountControlsUI', 'Zjcs.Official.ItemFilterListUI', 'Zjcs.Official.World.NativeLabelUI',
        'Zjcs.Official.TreasurePanelData', 'Unity.ugui']), indent=2) + '\n').encode()
    for path in [*outputs, services]:
        token = hashlib.md5(('zjcs:item-merge-ui:' + path.relative_to(ROOT).as_posix()).encode()).hexdigest()
        importer = 'AssemblyDefinitionImporter' if path.suffix == '.asmdef' else 'MonoImporter'
        outputs[Path(str(path) + '.meta')] = ('fileFormatVersion: 2\nguid: ' + token + '\n' + importer + ':\n  externalObjects: {}\n').encode()
    outputs[Path(str(DEST) + '.meta')] = ('fileFormatVersion: 2\nguid: ' + hashlib.md5(b'zjcs:item-merge-ui:folder').hexdigest()
                                        + '\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n').encode()
    inputs[services.relative_to(ROOT).as_posix()] = sha(services.read_bytes())
    outputs = {path: b'\n'.join(line.rstrip() for line in raw.split(b'\n')) for path, raw in outputs.items()}
    record = dict(manifest=source.version, inputs=inputs,
                  outputs={path.relative_to(ROOT).as_posix(): sha(raw) for path, raw in outputs.items()},
                  adaptations=['Preserve complete original selection, grouped loop-scroll, quantity, costs, limit and reward branches.',
                               'Inactive dependency injection replays the original first-disable reset before activation, retaining its empty/detail visibility and selection state.',
                               'Replace application globals and server callbacks with explicit shared scene services; reuse existing native controls.'])
    prior = json.loads(RECEIPT.read_bytes()) if RECEIPT.exists() else {}
    for path, raw in outputs.items():
        if path.is_file() and path.read_bytes() == raw:
            continue
        if check:
            raise ValueError('Original merge output differs: ' + str(path))
        if path.exists() and sha(path.read_bytes()) != prior.get('outputs', {}).get(path.relative_to(ROOT).as_posix()):
            raise ValueError('Preserve another merge UI edit: ' + str(path))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    raw = (json.dumps(record, ensure_ascii=False, indent=2) + '\n').encode()
    if check:
        if not RECEIPT.is_file() or RECEIPT.read_bytes() != raw:
            raise ValueError('Original merge provenance differs')
    else:
        RECEIPT.write_bytes(raw)
    print('Verified complete original merge UI controllers', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    prepare(parser.parse_args().check)
