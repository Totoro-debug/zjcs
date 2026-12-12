"""Port the original delegate row with formal shared widgets and explicit local service ports."""
from official_source import current_version
import argparse
import hashlib
import json
import re
from official_apk import Apk, ROOT
from prepare_home_income_item_details import write_generated
from prepare_home_task_panel_runtime import PREFIX, diagnostics
from prepare_home_task_row_runtime import replace_method

DEST = 'unity/Assets/Game/Runtime/Official/HomeTaskUI/'
RECEIPT = ROOT / 'assets/reference/home-delegate-task-row-runtime-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build():
    with Apk.current() as apk:
        if apk.version != current_version():
            raise ValueError('Review delegate rows before changing the selected source')
        code = apk.source.prepared_path / 'official-code'
        path = code / 'client-source/TaskListLiteItemForDelegateTask.cs'
        inputs = apk.source.verify_code_files([path] + [code / 'client-source' / (name + '.cs')
            for name in ('ListItemShowSequence', 'IShowSequenceItem', 'NpcMeetProgressItem', 'NpcFriendshipLevelShowGroup', 'ItemProgress')])
        text = path.read_text('utf-8-sig')
        # The multiplayer purchase state machine is unreachable under the confirmed
        # offline-access policy. Preserve its original function-locked goto branch.
        start = text.index('\t[StructLayout(LayoutKind.Auto)]')
        end = text.index('\n\tpublic GameObject ContentGo;', start)
        text = text[:start] + text[end:]
        for signature in ('private long CalcTradingPostGroupCount(long count, int fixedCount)',
                          'private void OpenAutoTradingPostBuyDialog(int itemId, long count, long groupCount, long totalCount, long price)',
                          'private UniTask BuyItemInTradingPost(int itemId, long price, long count)',
                          'private void PopBanTip(string key, TimeSpan span)'):
            text = replace_method(text, signature, '')
        text = re.sub(r'^\s*\[AsyncStateMachine[^\n]+\n', '', text, flags=re.M)
        text = replace_method(text, 'private void TryBuyInTradingPost(int itemId, long count)', '''\tprivate void TryBuyInTradingPost(int itemId, long count)
    {
        if (count <= 0) { UnityEngine.Debug.LogError("购买数量不能小于等于0！"); return; }
        // Confirmed single-player policy disables real-player trade. The original
        // locked-trading branch navigates to the task source without a purchase.
        base.OnJumpBtnClick();
    }
''')
        text = replace_method(text, 'private void OpenAutoMergeDialog(int itemId, long count)', '''\tprivate void OpenAutoMergeDialog(int itemId, long count)
    {
        DelegateServices.OpenAutoMergeConfirmation(itemId, count,
            () => DelegateServices.QuickMerge(itemId, count, success => { if (success) OnClickHandInBtn(); }),
            () => base.OnJumpBtnClick());
    }
''')
        text = re.sub(r'^using (?:Common|Framework(?:\.DependencyInjection|\.Logging(?:\.InterpolatedStringHandler)?)?|R3|Cysharp.Threading.Tasks(?:.CompilerServices)?);\n', '', text, flags=re.M)
        text = re.sub(r'^\s*//IL_[^\n]*\n', '', text, flags=re.M)
        text = re.sub(r'\bObject\b', 'UnityEngine.Object', text)
        text = re.sub(r'\bDebug\.', 'UnityEngine.Debug.', text)
        text = text.replace('UnityEngine.UnityEngine.Debug.', 'UnityEngine.Debug.')
        text = text.replace('StateSwitcher<', 'WorldStateSwitcher<')
        text = text.replace('public ItemProgress GoalProgress;', 'public WorldItemProgress GoalProgress;')
        text = text.replace('ItemProgress.ProgressType.Require', 'WorldItemProgress.ProgressType.Require')
        text = text.replace('private DisposableBag mDisposableBag;', 'private readonly List<IDisposable> mAssetHandles = new List<IDisposable>();')
        text = text.replace('mDisposableBag = default;', '')
        text = text.replace('mDisposableBag.Dispose();', 'foreach (var handle in mAssetHandles) handle.Dispose();\n        mAssetHandles.Clear();')
        text = re.sub(r'\[Inject\]\n\tprivate IItemIconManager ItemIconManager \{ get; set; \}', 'private IItemIconManager ItemIconManager => Services.ItemIconManager;', text)
        text = re.sub(r'\[Inject\]\n\tprivate IResourceLoader ResourceLoader \{ get; set; \}', '''private IHomeDelegateTaskRowServices DelegateServices => (IHomeDelegateTaskRowServices)Services;
    private Sprite LoadSprite(string path)
    {
        var handle = DelegateServices.LoadSprite(path);
        mAssetHandles.Add(handle);
        return handle.Result;
    }''', text)
        for old, new in (
            ('MeManager.MainPlayer', 'Services.Player'),
            ('Parsers.Instance.ItemMergeInfoParser.GetMaterialItemIds(key, mMaterialItemIdSet, recursion: true)', 'DelegateServices.GetMergeMaterialIds(key, mMaterialItemIdSet, true)'),
            ('GetTaskStyle(task.Info)', 'GetTaskStyle(Services.Info(task))'),
            ('GetTaskStyle(TaskInfo info)', 'GetTaskStyle(IHomeTaskRowInfo info)'),
            ('NpcInfo npcInfo = Parsers.Instance.NpcInfoParser.Get(', 'IHomeDelegateNpcInfo npcInfo = DelegateServices.NpcInfo('),
            ('MyData.GetLessOfHandInItems(Services.Player)', 'DelegateServices.MissingHandInItems(MyData)'),
            ('Parsers.Instance.ItemMergeInfoParser.CalcCanMergeAmout(Services.Player, keyValuePair.Key, recursion: true)', 'DelegateServices.CanMergeAmount(keyValuePair.Key, true)'),
            ('Disposable.AddTo<AssetOperationHandle<Sprite>>(ResourceLoader.LoadSprite(mapUIDisplayInfo.MapBgPath), ref mDisposableBag).Result', 'LoadSprite(mapUIDisplayInfo)'),
            ('Disposable.AddTo<AssetOperationHandle<Sprite>>(ResourceLoader.LoadSprite(npcInfo.FigureImage), ref mDisposableBag).Result', 'LoadSprite(npcInfo.FigureImage)'),
            ('NpcHelper.GetNpcMeetStatus(Services.Player, publishNpcId) == NpcMeetStatus.HadMeet', 'DelegateServices.HasMetNpc(publishNpcId)'),
            ('PlayerNpcDataWrap byNpcClassId = Services.Player.NpcManager.GetByNpcClassId(publishNpcId)', 'var byNpcClassId = DelegateServices.Npc(publishNpcId)'),
            ('mTaskInfo.NpcFriendshipReward.TryGetValue(byNpcClassId.NpcClassId, out var value);', 'long value = DelegateServices.NpcFriendshipReward(MyData, byNpcClassId.NpcClassId);'),
            ('byNpcClassId.FriendShipLevel', 'byNpcClassId.FriendshipLevel'),
            ('byNpcClassId.FriendShip', 'byNpcClassId.FriendshipExp'),
            ('MyData.GetMainMonster()', 'DelegateServices.MainMonster(MyData)'),
            ('TaskJumpableUtils.GetFirstMapClassIdByMonsterId(mainMonster)', 'DelegateServices.FirstMapForMonster(mainMonster)'),
            ('LanguageUtils.GetMonsterIcon(Parsers.Instance.MonsterInfoParser.Get(mainMonster).IconId)', 'DelegateServices.MonsterIconPath(mainMonster)'),
            ('Disposable.AddTo<AssetOperationHandle<Sprite>>(ResourceLoader.LoadSprite(monsterIcon), ref mDisposableBag).Result', 'LoadSprite(monsterIcon)'),
            ('MyData.GetProgress(Services.Player)', 'Services.Progress(MyData)'),
            ('Parsers.Instance.NpcInfoParser.Get(publishNpcId)', 'DelegateServices.NpcInfo(publishNpcId)'),
            ('icon.SetRequireCountInfo(item.Value).SetCenterHintContent(show: true);', 'DelegateServices.SetRequireCountInfo(icon, item.Value);\n            icon.SetCenterHintContent(show: true);'),
            ('item.SetAttachment(ItemIconAttachmentType.GotTip, itemAmount >= value).SetRequireCountInfo(value);', 'item.SetAttachment(ItemIconAttachmentType.GotTip, itemAmount >= value);\n                DelegateServices.SetRequireCountInfo(item, value);'),
            ('MapUIDisplayInfo mapUIDisplayInfo = Parsers.Instance.MapUIDisplayInfoParser.Get(mapClassId, "IgnoreKey");', 'string mapUIDisplayInfo = DelegateServices.MapBackgroundPath(mapClassId);'),
        ):
            text = text.replace(old, new)
        old = '''HasItemCondition hasItemCanMeetCondition = npcInfo.GetHasItemCanMeetCondition();
\t\t\tif (hasItemCanMeetCondition != null)
\t\t\t{
\t\t\t\tvar (curValue, targetValue) = hasItemCanMeetCondition.GetProgress(Services.Player);'''
        new = '''var hasItemCanMeetCondition = DelegateServices.NpcMeetProgress(publishNpcId);
            if (hasItemCanMeetCondition.HasValue)
            {
                var (curValue, targetValue) = hasItemCanMeetCondition.Value;'''
        if text.count(old) != 1:
            raise ValueError('Review the original NPC meeting progress block')
        text = text.replace(old, new)
        old = '''ItemMapLocationData locationInfos = Parsers.Instance.ItemMapLocationInfoParser.GetLocationInfos(item.Key);
\t\t\t\tif (locationInfos != null && Services.Player.TryFindItemMapAndAreaInfo(locationInfos.AreaDatas, out (int, List<int>) result))
\t\t\t\t{
\t\t\t\t\t(num, _) = result;'''
        new = '''if (DelegateServices.TryItemSourceMap(item.Key, out int result))
                {
                    num = result;'''
        if text.count(old) != 1:
            raise ValueError('Review the original item source map block')
        text = text.replace(old, new)
        text = replace_method(text, 'private GoalType GetCurrentGoalType()', '''\tprivate GoalType GetCurrentGoalType()
    {
        return DelegateServices.GoalType(MyData);
    }
''')
        text, count = re.subn(r'WindowManager.Instance.Popup\(\(DelegateTaskDetailDialog panel\) =>\s*\{\s*panel.Init\(MyData\);\s*\}\);', 'DelegateServices.OpenDelegateTaskDetail(MyData);', text)
        if count != 1:
            raise ValueError('Review the original delegate detail action')
        text = diagnostics(text)
        text = re.sub(r"(?<![\w.])Debug\.", "UnityEngine.Debug.", text)
        if re.search(r'\b(?:MeManager|Parsers|ResourceLoader|Disposable|Inject|WindowManager|LanguageUtils|AssetOperationHandle|TaskState|ServiceProxyBase|RPCOperation|UniTask|ConditionType)\b', text):
            raise ValueError('An original delegate row dependency remains unbound')
        text = "\n".join(line.rstrip() for line in text.splitlines()) + "\n"
        outputs = {DEST + 'TaskListLiteItemForDelegateTask.cs': (PREFIX + 'using Zjcs.Official.PartnersUI;\n' + text + '}\n').encode('utf-8')}
        for name in list(outputs):
            outputs[name + '.meta'] = ('fileFormatVersion: 2\nguid: ' + hashlib.md5(('zjcs:home-delegate-task-row-runtime:' + name).encode()).hexdigest() + '\n').encode()
        for name in ('scripts/prepare_home_delegate_task_row_runtime.py', 'scripts/prepare_home_task_panel_runtime.py',
                     'scripts/prepare_home_task_row_runtime.py', 'scripts/official_source.py', 'docs/common/offline-access.md',
                     DEST + 'IHomeDelegateTaskRowServices.cs', DEST + 'IHomeDelegateTaskRowServices.cs.meta',
                     DEST + 'BaseTaskListLiteItem.cs',
                     'unity/Assets/Game/Runtime/Official/PartnersUI/ListItemShowSequence.cs',
                     'unity/Assets/Game/Runtime/Official/PartnersUI/Roster/NpcFriendshipLevelShowGroup.cs',
                     'unity/Assets/Game/Runtime/Official/WorldUI/WorldItemProgress.cs'):
            inputs[name] = sha((ROOT / name).read_bytes())
        receipt = dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256, inputs=inputs,
            outputs={name: sha(raw) for name, raw in outputs.items()},
            scope='Original delegate row style, NPC meeting/friendship, item/monster targets, icon refresh/recycle, resource handle lifetime, merge/navigation/submit dispatch and entrance sequence. Real-player trading follows the confirmed disabled branch. Actual local service bindings, original prefab rendering and building acceptance remain separate work.')
        return outputs, (json.dumps(receipt, ensure_ascii=False, indent=2) + '\n').encode('utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    outputs, receipt = build()
    if args.check:
        for name, raw in outputs.items():
            if (ROOT / name).read_bytes() != raw:
                raise ValueError('The original delegate row differs: ' + name)
        if RECEIPT.read_bytes() != receipt:
            raise ValueError('The delegate row provenance differs')
    else:
        for name, raw in outputs.items():
            write_generated(ROOT / name, raw)
        write_generated(RECEIPT, receipt)
    print('HOME_DELEGATE_TASK_ROW_RUNTIME_VERIFIED')
