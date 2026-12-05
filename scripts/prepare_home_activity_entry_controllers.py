"""Port original activity list/pool and rebate-entry controllers with explicit local services."""
import hashlib
import json
import re
import uuid
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/HomeActivityEntryUI'


def replace(text, old, new):
    if old not in text:
        raise ValueError('Review changed original activity controller: ' + old)
    return text.replace(old, new)


def write(name, text):
    path = DEST / name
    path.write_text(text, 'utf8', newline='\n')
    metadata = Path(str(path) + '.meta')
    if not metadata.exists():
        importer = 'AssemblyDefinitionImporter' if path.suffix == '.asmdef' else 'MonoImporter'
        metadata.write_text('fileFormatVersion: 2\nguid: ' + uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:' + path.relative_to(ROOT).as_posix()).hex
            + '\n' + importer + ':\n  externalObjects: {}\n', 'utf8', newline='\n')


def build():
    source = OfficialSource(); code = source.prepared_path / 'official-code/client-source'
    names = ('ActivityEntryBaseClicker', 'ActivityEntryBaseHandler', 'ActivityEntryCommonItem',
        'ActivityEntryTopUpRebateItem', 'ActivityEntryTopUpRebateClicker', 'ActivityEntryPayRebateClicker',
        'ActivitySingerEntryRedDot', 'ActivityEntryPayRebateRedDotAgent', 'RedDotMutexItem', 'TipDotActivityEntryBinderSO',
        'ActivityEntryOverview', 'ActivityEntryWrapper', 'IActivityEntryItemPool', 'ActivityEntryPanel')
    original = source.verify_code_files([code / (name + '.cs') for name in names])
    DEST.mkdir(exist_ok=True)
    folder = Path(str(DEST) + '.meta')
    if not folder.exists():
        folder.write_text('fileFormatVersion: 2\nguid: ' + uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:' + DEST.relative_to(ROOT).as_posix()).hex
            + '\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n', 'utf8', newline='\n')
    header = '''// Verified original controller; explicit dependency and serialization ports.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.HomeFunctionMenuUI;
using Zjcs.Official.HomeHudUI;
using Zjcs.Official.ActivityBattleUI;
using Object = UnityEngine.Object;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using ShowRemainTimeInfo = Zjcs.Official.WorldUI.WorldShowRemainTimeInfo;
using ETimeSpanFormatType = Zjcs.Official.WorldUI.WorldTimeSpanFormatType;
using RedDotType = Zjcs.Official.BagTipDots.RedDotType;
using NavigateResult = Zjcs.Official.HomeActivityEntryUI.HomeActivityNavigateResult;
using StateSwitcherBool = Zjcs.Official.WorldUI.WorldStateSwitcher<bool>;
'''
    for name in names:
        text = (code / (name + '.cs')).read_text('utf8')
        text = re.sub(r'^using [^\n]+;\n', '', text, flags=re.M)
        text = re.sub(r'^\s*//IL_[^\n]*\n', '', text, flags=re.M)
        text = text.replace('ActivityEntryData', 'IHomeActivityEntryData')
        # Restore member names after adapting only the original data type.
        text = text.replace('mIHomeActivityEntryData', 'mActivityEntryData').replace('SetIHomeActivityEntryData', 'SetActivityEntryData').replace('.IHomeActivityEntryData', '.ActivityEntryData')
        text = text.replace('StateSwitcher<bool>', 'StateSwitcherBool')
        if name == 'ActivityEntryCommonItem':
            text = replace(text, '[Inject]\n\tprivate INavigateManager NavigateManager { get; set; }',
                'public IHomeActivityEntryServices Services { get; set; }\n\tprivate IHomeActivityEntryData Data => (IHomeActivityEntryData)mActivityEntryData;')
            text = text.replace('mActivityEntryData.', 'Data.')
            text = replace(text, 'mEntryHandler.InitData(IHomeActivityEntryData);', 'mEntryHandler.InitData(Data);')
            text = text.replace('SetActivityEntryData(mActivityEntryData)', 'SetActivityEntryData(Data)')
            text = text.replace('mEntryClicker.OnClick(mActivityEntryData)', 'mEntryClicker.OnClick(Data)')
            text = replace(text, 'private ActivityType mActivityType;', 'private int mActivityType;')
            text = text.replace('LanguageUtils.GetEntryMainTitleKey', 'Services.GetEntryMainTitleKey').replace('LanguageUtils.GetEntrySubTitleKey', 'Services.GetEntrySubTitleKey')
            text = replace(text, 'ServerInfoManager.Instance.CheckFunctionDisabled(MeManager.MainPlayer, ServerFunctionType.Activity, new ActivityFunctionsDisabledKey(mActivityType, Data.Id))', 'Services.CheckActivityDisabled(mActivityType, Data.Id)')
            text = text.replace('BroadcastManager.ShowErrText', 'Services.ShowError').replace('NavigateManager.Navigate', 'Services.Navigate')
            text = text.replace('ret.TipMsg.IsTxtVaildForNavigate()', 'Services.IsValidNavigateTip(ret.TipMsg)').replace('NavigateUtils.BroadcastTipMsg', 'Services.BroadcastNavigateTip')
            text = text.replace('TimeManager.Instance.GetDateTime()', 'Services.Now')
        elif name == 'ActivityEntryTopUpRebateItem':
            text = text.replace('mActivityEntryData.', '((IHomeActivityEntryData)mActivityEntryData).')
            text = text.replace('TimeManager.Instance.GetDateTime()', 'Services.Now').replace('Parsers.GameSettings.TopUpRebateShowTimeBeforeEndDays', 'Services.TopUpRebateShowTimeBeforeEndDays')
        elif name in ('ActivityEntryTopUpRebateClicker', 'ActivityEntryPayRebateClicker'):
            token = 'PayRebate' if name == 'ActivityEntryTopUpRebateClicker' else 'PayRebateTaken'
            panel = 'TopUpRebatePanel' if name == 'ActivityEntryTopUpRebateClicker' else 'PayRebateTakePanel'
            method = 'OpenIntroduction' if name == 'ActivityEntryTopUpRebateClicker' else 'OpenTake'
            text = replace(text, 'ServerInfoManager.Instance.CheckFunctionDisabled(MeManager.MainPlayer, ServerFunctionType.' + token + ')', 'Services.CheckFunctionDisabled("' + token + '")')
            text = text.replace('BroadcastManager.ShowErrText', 'Services.ShowError')
            text = replace(text, 'WindowManager.Instance.Popup((' + panel + ' panel) =>\n\t\t{\n\t\t\tpanel.Init();\n\t\t});', 'Services.' + method + '();')
        elif name == 'ActivityEntryBaseClicker':
            text = replace(text, 'public abstract void OnClick', 'public IHomeActivityEntryServices Services { get; set; }\n\tpublic abstract void OnClick')
        elif name == 'ActivityEntryOverview':
            text = re.sub(r'\n\tprivate DisposableBag m(?:Event|Prefab)Disposable;\n', '', text)
            text = re.sub(r'\n\t\[Inject\]\n\tprivate [^\n]+ \w+ \{ get; set; \}\n', '', text)
            text = text.replace('private ActivityCategoryType mCategoryType;', 'private int mCategoryType;')
            text = replace(text, 'private void Awake()', 'public IHomeActivityEntryServices Services { get; set; }\n\n\tprivate void Awake()')
            text = text.replace('\n\t\tmPrefabDisposable = default;', '').replace('\n\t\tmEventDisposable = default;', '')
            text = replace(text, 'Disposable.AddTo<IDisposable>(SubscriberExtensions.Subscribe<IActivitiesUpdate>(ActivitiesUpdateSubscriber, (Action<IActivitiesUpdate>)OnActivitiesUpdate, Array.Empty<MessageHandlerFilter<IActivitiesUpdate>>()), ref mEventDisposable);', 'Services.ActivitiesUpdated += OnActivitiesUpdate;')
            text = text.replace('mEventDisposable.Dispose();', 'Services.ActivitiesUpdated -= OnActivitiesUpdate;').replace('mPrefabDisposable.Dispose();', '// Prefab handles belong to the local window resource scope.')
            text = text.replace('private void OnActivitiesUpdate(IActivitiesUpdate _)', 'private void OnActivitiesUpdate()').replace('MeManager.MainPlayer != null', 'Services.HasPlayer')
            text = text.replace('ActivityEntryManager.ActivityEntryDatas', 'Services.ActivityEntryDatas')
            text = replace(text, 'UIUtils.Instantiate<ActivityEntryBaseItem>(Disposable.AddTo<AssetOperationHandle<GameObject>>(ResourceLoader.LoadPrefab(activityEntryData.Info.EntryPrefabPath), ref mPrefabDisposable).Result, (Transform)(object)mPoolSlot)', 'Services.InstantiateEntry(activityEntryData.Info.EntryPrefabPath, mPoolSlot)')
            start = text.index('\t\t\tGLoggerErrorInterpolatedStringHandler message')
            end = text.index('\n\t\t}', start)
            text = text[:start] + '\t\t\tDebug.LogError("EntryPools Return Id :" + item.ActivityEntryData.Id + " Type :" + item.ActivityEntryData.Type + " Is Repetition");' + text[end:]
        elif name == 'ActivityEntryPanel':
            text = text.replace('[UIWindow("ActivityEntry/ActivityEntryPanel")]\n', '')
            text = replace(text, '[Inject]\n\tprivate IPayManager PayManager { get; set; }', 'public IHomeActivityEntryServices Services { get; set; }\n\tpublic void Init() => InitWrapper(null);')
            text = text.replace('PayManager.TryRefreshProducts()', 'Services.RefreshProducts()')
        text = header + '\nnamespace Zjcs.Official.HomeActivityEntryUI\n{\n' + text + '\n}\n'
        write(name + '.cs', text)
    references = ['Unity.ugui', 'Zjcs.Official.ProfessionUI', 'Zjcs.Official.HomeFunctionMenuUI',
        'Zjcs.Official.HomeHudUI', 'Zjcs.Official.WorldUI', 'Zjcs.Official.ActivityBattleUI', 'Zjcs.Official.BagTipDots',
        'Zjcs.Official.HomeTipDots']
    write('Zjcs.Official.HomeActivityEntryUI.asmdef', json.dumps(dict(name='Zjcs.Official.HomeActivityEntryUI', references=references), indent=2) + '\n')
    write('HomeActivityEntryServices.cs', (DEST / 'HomeActivityEntryServices.cs').read_text('utf8'))
    print('ORIGINAL_ACTIVITY_ENTRY_CONTROLLERS_PREPARED:', len(names))
    return original


if __name__ == '__main__':
    build()
