"""Port the selected client's activity-entry aggregation and dynamic-link nodes."""
import re
from official_source import OfficialSource
from prepare_home_activity_entry_controllers import DEST, replace, write


def build():
    source = OfficialSource()
    code = source.prepared_path / 'official-code/client-source'
    names = ('TipDotActivityEntryHasTipConditionNode', 'TipDotLinkActivityNode')
    originals = source.verify_code_files([code / (name + '.cs') for name in names])
    for name in names:
        text = (code / (name + '.cs')).read_text('utf8')
        text = re.sub(r'(?m)^using [^\n]+;\n|^\s*//IL_[^\n]*\n|^\[MenuPath[^\n]*\n', '', text)
        text = re.sub(r'\n\t\[Inject\]\n\tprivate [^\n]+ \w+ \{ get; set; \}\n', '', text)
        text = re.sub(r'\n\tprivate DisposableBag mEventDisposable;\n', '', text)
        text = text.replace(', IFillable<TipDotNodeBase>', '')
        text = text.replace('ActivityEntryData', 'IHomeActivityEntryData')
        text = text.replace('.IHomeActivityEntryData', '.ActivityEntryData')
        text = text.replace('ActivityEntryManager.ActivityEntryDatas', 'Services.ActivityEntryDatas')
        text = text.replace('private Action mOnShowUpdate;', 'public IHomeActivityEntryTipServices Services { get; set; }\n\n\tprivate Action mOnShowUpdate;') if name == names[0] else replace(text, 'public ActivityCategoryType CategoryType;', 'public IHomeActivityEntryTipServices Services { get; set; }\n\n\tpublic ActivityCategoryType CategoryType;')
        text = text.replace('\n\t\tmEventDisposable = default;', '')
        for original, event, handler in (
            ('IActivitiesUpdate', 'ActivitiesUpdated', 'OnActivitiesUpdate'),
            ('ActivitiesAddEventData', 'ActivityAdded', 'OnActivitiesAdd'),
            ('ActivitiesRemoveEventData', 'ActivityRemoved', 'OnActivitiesRemove')):
            pattern = r'Disposable\.AddTo<IDisposable>\(SubscriberExtensions\.Subscribe<' + original + r'>\([^\n]+\);'
            text = re.sub(pattern, 'Services.' + event + ' += ' + handler + ';', text)
        release = '\n\t\t'.join('Services.' + event + ' -= ' + handler + ';' for event, handler in
            ((('ActivitiesUpdated', 'OnActivitiesUpdate'), ('ActivityRemoved', 'OnActivitiesRemove')) if name == names[0]
             else (('ActivityAdded', 'OnActivitiesAdd'), ('ActivityRemoved', 'OnActivitiesRemove'))))
        text = replace(text, 'mEventDisposable.Dispose();', release)
        for suffix in ('Add', 'Remove'):
            text = text.replace('private void OnActivities' + suffix + '(Activities' + suffix + 'EventData activities' + suffix + 'EventData)',
                                'private void OnActivities' + suffix + '(IHomeActivityEntryData activityEntryData)')
            text = text.replace('\n\t\tIHomeActivityEntryData activityEntryData = activities' + suffix + 'EventData.ActivityEntryData;', '')
        text = text.replace('private void OnActivitiesUpdate(IActivitiesUpdate _)', 'private void OnActivitiesUpdate()')
        text = text.replace('Info.ActivityCategoryType == CategoryType', 'Info.ActivityCategoryType == (int)CategoryType')
        text = text.replace('MeManager.MainPlayer == null', '!Services.HasPlayer')
        text = text.replace('NodeManager.Connect', '((IDynamicTipDotNodeManager)NodeManager).Connect').replace('NodeManager.Disconnect', '((IDynamicTipDotNodeManager)NodeManager).Disconnect')
        text = text.replace('CloneableHelper.ThrowException(source == null, GetType().Name);', 'throw new ArgumentException("Use the original activity-entry node type.", nameof(source));')
        text = text.replace('ClonerResolver.Instance.GetClonerWithVerify<TipDotActivityEntryBinderSO>().Fill(ref NodeBinder, obj.NodeBinder);', 'NodeBinder = obj.NodeBinder;')
        text = text.replace('CloneableHelper.Fill<TipDotGraphNodeSelector, TipDotGraphNodeSelector>(ref mNodeSelector, obj.mNodeSelector);', 'mNodeSelector = obj.mNodeSelector?.Clone();')
        if name == names[0]:
            # Original clears the delegate before removing it, leaving agents
            # retaining a released graph. Keep the subscribed identity to unlink.
            text = replace(text, '\n\t\tmOnShowUpdate = null;', '')
            text = replace(text, 'RemoveListenerActivityEntryRedDotAgent();\n\t\tbase.Release();', 'RemoveListenerActivityEntryRedDotAgent();\n\t\tmOnShowUpdate = null;\n\t\tbase.Release();')
        forbidden = ('DisposableBag', 'SubscriberExtensions', 'CloneableHelper', 'MeManager', 'ActivityEntryManager', '[Inject]', 'IFillable')
        if any(token in text for token in forbidden):
            raise ValueError('Unbound original activity-entry tip dependency: ' + name)
        header = '''// Original activity-entry tip node; explicit local event/profile ports.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.ActivityBattleUI;
using TipDotDynamicLinkNodeBase = Zjcs.Official.HomeTipDots.TipDotDynamicLinkNodeBase;
using ActivityCategoryType = Zjcs.Official.HomeFunctionMenuUI.HomeMenuConfigurationRules.ActivityCategoryType;
using RedDotType = Zjcs.Official.BagTipDots.RedDotType;
using Object = UnityEngine.Object;
'''
        write(name + '.cs', header + '\nnamespace Zjcs.Official.HomeActivityEntryUI\n{\n[Serializable]\n' + text.strip() + '\n}\n')
    print('ORIGINAL_ACTIVITY_ENTRY_TIP_NODES_PREPARED', flush=True)
    return originals


if __name__ == '__main__':
    build()
