"""Migrate the fixed official activity subtree retained by the native task window."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from official_source import OfficialSource, ROOT
from prepare_home_income_item_details import write_generated
from prepare_pet_item_detail_native import enum_names

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/HomeTaskActivityUI'
RECEIPT = ROOT / 'assets/reference/home-task-activity-runtime-source-manifest.json'
NAMES = ('PiggyBankTaskActivitySlot', 'PiggyBankTaskActivityContent', 'ActivityPiggyBankStarEffectGo',
         'ActivityPiggyBankStarEffectTaskDriver', 'ActivityPiggyBankStarEffectContent',
         'ActivityPiggyBankStarFlyAndNumberEffectContent')
PREFIX = '''namespace Zjcs.Official.HomeTaskActivityUI
{
using Object = UnityEngine.Object;
using Zjcs.Official.HomeTaskUI;
using Zjcs.Official.ProfessionUI;
'''


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def method(text, signature):
    start = text.index(signature)
    opening = text.index('{', start)
    depth, end = 1, opening + 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return start, end


def migrate(name, text):
    text = re.sub(r'^using (?:Common|Framework(?:\.DependencyInjection)?|R3|MessagePipe|ActivityPiggyBankUI);\n', '', text, flags=re.M)
    text = re.sub(r'^\s*//IL_[^\n]*\n', '', text, flags=re.M)
    if name == 'PiggyBankTaskActivitySlot':
        text = text.replace('StateSwitcher<', 'Zjcs.Official.WorldUI.WorldStateSwitcher<')
        text = text.replace('private const ActivityType kActivityType = ActivityType.ActivityPiggyBank;', 'private const int kActivityType = 55;')
        text = text.replace('ActivityType.ActivityPiggyBank', '55').replace('Action<ActivityType>', 'Action<int>')
        text = text.replace('(ActivityType type)', '(int type)').replace('ActivityData data', 'HomeTaskActivityData data')
        text = text.replace('Action<ActivityData>', 'Action<HomeTaskActivityData>')
        text = text.replace('private DisposableBag mTabSubscribeDisposable;', 'private IDisposable mTabSubscribeDisposable;')
        text = text.replace('ActivityDataManager.Instance.TryGetActivityByType(55, out var _)', 'Services.HasActivity(55)')
        text = text.replace('ActivityDataManager.Instance', 'Services')
        text = text.replace('Disposable.AddTo<IDisposable>(mTaskPanel.OnCurrentTaskTypeChanged.Subscribe(Refresh), ref mTabSubscribeDisposable);',
            'mTabSubscribeDisposable = mTaskPanel.OnCurrentTaskTypeChanged.Subscribe(Refresh);')
    if name == 'PiggyBankTaskActivityContent':
        text = re.sub(r'\s*\[Inject\]\n\s*private INavigateManager NavigateManager \{ get; set; \}', '', text)
        text = text.replace('NavigateManager.Navigate(mNavKey, NavigateUtils.NavigateCallBack);', 'Services.Navigate(mNavKey);')
    if name == 'ActivityPiggyBankStarEffectGo':
        text = text.replace('Object.op_Implicit((Object)(object)val)', 'val')
    if name == 'ActivityPiggyBankStarEffectTaskDriver':
        text = text.replace('private readonly ActivityPiggyBankAwardComparer mPiggyAwardComparer = new ActivityPiggyBankAwardComparer();',
            'private IDisposable mAwardRegistration;')
        text = re.sub(r'\s*\[Inject\]\n\s*private ISubscriber<AwardListItemDisappearEvent> ItemDisappearSubscriber \{ get; set; \}', '', text)
        text = re.sub(r'\bDisposableBag\b', 'ProfessionResourceOperationBag', text)
        text = text.replace('mDisposableBag = default;', 'mDisposableBag = new ProfessionResourceOperationBag();')
        text = re.sub(r'Disposable.AddTo<IDisposable>\(SubscriberExtensions.Subscribe<AwardListItemDisappearEvent>[^\n]+;',
            'mDisposableBag.Add(Services.SubscribeAwardItemDisappear(OnAwardItemDisappear));', text)
        text = text.replace('Disposable.AddTo<IDisposable>(MeManager.MainPlayer.OnActivityPiggyBankDataUpdate.Subscribe(OnPiggyBankDataUpdate), ref mDisposableBag);',
            'mDisposableBag.Add(Services.SubscribePiggyBankUpdate(OnPiggyBankDataUpdate));')
        text = text.replace('AwardManager.Instance.RegisterHandler(HandleAward);', 'mAwardRegistration = Services.RegisterAwardHandler(HandleAward);')
        text = text.replace('AwardManager.Instance?.RemoveHandler(HandleAward);', 'mAwardRegistration?.Dispose();\n\t\tmAwardRegistration = null;')
        text = text.replace('MeManager.MainPlayer.OnItemCountUpdate', 'Services.OnItemCountUpdate')
        text = text.replace('MeManager.MainPlayer != null', 'Services != null')
        text = text.replace('ActivityPiggyBankData.IsOpen(out var data)', 'TryGetPiggyBank(out var data)')
        text = text.replace('PlayerAwardMsg', 'HomeTaskActivityAward').replace('PlayerActivityPiggyBankDataWrap', 'HomeTaskPiggyBankData')
        text = text.replace('PlayerItemDataWrap', 'HomeTaskActivityItemData').replace('AwardSourceData', 'object')
        text = text.replace('sourceData.SourceOperate != SourceOperate.ActivityPiggyBankReward', '!Services.IsPiggyBankRewardSource(sourceData)')
        text = text.replace('\t\tmPiggyAwardComparer.SetPiggyItemId(data.Info.PiggyItemId);\n', '')
        text = text.replace('AwardListPanel.PopupAwardListPanel(msg, notMergeAward: false, null, AwardListPanelItemType.Normal, mPiggyAwardComparer);',
            'Services.ShowPiggyAwards(msg, data.Info.PiggyItemId);')
        text = text.replace('AwardListItemDisappearEvent message', 'HomeTaskActivityAwardItem item')
        text = text.replace('\t\tAwardListPanelItem item = message.Item;\n', '')
        text = text.replace('(Object)(object)item ==', '(Object)(object)item.View ==')
        text = text.replace('if (!((Object)(object)item.View ==', 'if (item != null && !((Object)(object)item.View ==')
        text = text.replace('item.Data.AwardId', 'item.AwardId').replace('((Component)item).transform', 'item.View.transform')
        first, last = method(text, 'private bool IsStarFlyAnimationSource(')
        text = text[:first] + 'private bool IsStarFlyAnimationSource(object sourceData)\n\t{\n\t\treturn Services.IsTaskStarFlySource(sourceData, mTaskTypes);\n\t}' + text[last:]
        opening = text.index('{', text.index('public class ')) + 1
        text = text[:opening] + '\n\tprivate bool TryGetPiggyBank(out HomeTaskPiggyBankData data)\n\t{\n\t\tdata = Services.OpenPiggyBank;\n\t\treturn data != null;\n\t}\n' + text[opening:]
    if name in ('PiggyBankTaskActivitySlot', 'PiggyBankTaskActivityContent', 'ActivityPiggyBankStarEffectTaskDriver'):
        opening = text.index('{', text.index('public class ')) + 1
        text = text[:opening] + '\n\tpublic IHomeTaskActivityServices Services { get; set; }\n' + text[opening:]
    remaining = re.findall(r'\b(?:ActivityDataManager|MeManager|AwardManager|Parsers|DisposableBag|SubscriberExtensions|MessageHandlerFilter|NavigateUtils|Inject)\b', text)
    if remaining:
        raise ValueError('Unbound task activity dependency: ' + name + ': ' + ', '.join(sorted(set(remaining))))
    return (PREFIX + text + '\n}\n').encode('utf8')


def build():
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    paths = [code / 'client-source' / (name + '.cs') for name in NAMES]
    paths += [code / 'common-source/Common/ActivityType.cs', code / 'common-source/Common/RandomUtils.cs',
              code / 'framework-firstpass-source/Framework/GRandom.cs', code / 'client-source/ActivityPiggyBankAwardComparer.cs']
    if enum_names(paths[6]).get(55) != 'ActivityPiggyBank':
        raise ValueError('Review original task activity type')
    inputs = source.verify_code_files(paths)
    outputs = {}
    for name, path in zip(NAMES, paths):
        if name in NAMES[-2:]:
            template = ROOT / 'scripts/templates/home_task_activity' / (name + '.cs')
            raw = template.read_bytes()
            inputs[template.relative_to(ROOT).as_posix()] = sha(raw)
        else:
            raw = migrate(name, path.read_text('utf-8-sig'))
        outputs[(DEST / (name + '.cs')).relative_to(ROOT).as_posix()] = raw
    assembly = dict(name='Zjcs.Official.HomeTaskActivityUI', references=[
        'Zjcs.Official.HomeTaskUI', 'Zjcs.Official.ProfessionUI', 'Zjcs.Official.WorldUI', 'UniTask', 'Coffee.UIParticle'])
    outputs[(DEST / 'Zjcs.Official.HomeTaskActivityUI.asmdef').relative_to(ROOT).as_posix()] = (json.dumps(assembly, indent=2) + '\n').encode()
    for name in list(outputs):
        outputs[name + '.meta'] = ('fileFormatVersion: 2\nguid: ' + hashlib.md5(('zjcs:home-task-activity:' + name).encode()).hexdigest() + '\n').encode()
    adapter = DEST / 'IHomeTaskActivityServices.cs'
    outputs[adapter.with_name(adapter.name + '.meta').relative_to(ROOT).as_posix()] = ('fileFormatVersion: 2\nguid: '
        + hashlib.md5(b'zjcs:home-task-activity:services').hexdigest() + '\n').encode()
    outputs[DEST.with_name(DEST.name + '.meta').relative_to(ROOT).as_posix()] = ('fileFormatVersion: 2\nguid: '
        + hashlib.md5(b'zjcs:home-task-activity:folder').hexdigest() + '\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n').encode()
    for path in (Path(__file__), adapter, ROOT / 'scripts/official_source.py', ROOT / 'scripts/prepare_pet_item_detail_native.py'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    receipt = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs={name: sha(raw) for name, raw in outputs.items()},
        async_reconstruction=dict(PlayStarAnimation='Interval cancellation, borrow, concurrent flights, await all; one arrival notification.',
            PlayStarAnimationAsync='Flight update/yield, arrival/stop/callback/flash, suppressed flash delay, finally return.',
            PlayAnimation='Create lifetime token on first use, await flight, number change from arrival callback.'),
        scope='Complete original task piggy-bank activity visibility, navigation and star/count effects. '
              'Activity records, award sources/comparator and notifications remain explicit host projections; no activity or reward state is created by these views.')
    return outputs, (json.dumps(receipt, ensure_ascii=False, indent=2) + '\n').encode()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    outputs, receipt = build()
    if args.check:
        for path, raw in outputs.items():
            if (ROOT / path).read_bytes() != raw:
                raise ValueError('Task activity runtime differs: ' + path)
        if RECEIPT.read_bytes() != receipt:
            raise ValueError('Task activity provenance differs')
    else:
        for path, raw in outputs.items():
            write_generated(ROOT / path, raw)
        write_generated(RECEIPT, receipt)
    print('HOME_TASK_ACTIVITY_RUNTIME_VERIFIED')
