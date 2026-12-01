"""Migrate the original honor-list components required by the complete task window."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from official_source import OfficialSource, ROOT
from prepare_home_income_item_details import write_generated

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/HomeTaskHonorUI'
RECEIPT = ROOT / 'assets/reference/home-task-honor-runtime-source-manifest.json'
NAMES = ('TaskPartialListForHonorTitleTask', 'TaskListLiteItemForHonorTitleTask')
PREFIX = '''namespace Zjcs.Official.HomeTaskHonorUI
{
using Object = UnityEngine.Object;
using Zjcs.Official.HomeTaskUI;
using Zjcs.Official.ProfessionUI;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using HonorTitleItemProvider = Zjcs.Official.TeamUI.HonorTitleItemProvider;
using AppendAppearanceInfo = HomeTaskHonorTitleInfo;
using CultureNumberArg = Zjcs.Official.World.NativeLabelUI.Framework.CultureNumberArg;
'''


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def replace_method(text, signature, replacement):
    start = text.index(signature)
    opening = text.index('{', start)
    depth, end = 1, opening + 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[:start] + replacement + text[end:]


def migrate(name, text):
    text = re.sub(r'^using (?:Common|Framework);\n', '', text, flags=re.M)
    text = re.sub(r'^\s*//IL_[^\n]*\n', '', text, flags=re.M)
    if name == NAMES[0]:
        text = text.replace('Singleton<PlayerTaskComparer>.Instance.DefaultComparer(MeManager.MainPlayer, a, b)', 'Services.CompareTasks(a, b)')
    else:
        opening = text.index('{', text.index('public class ')) + 1
        text = text[:opening] + '\n\tpublic IHomeTaskHonorRowServices Services { get; set; }\n' + text[opening:]
        text = text.replace('StateSwitcher<', 'Zjcs.Official.WorldUI.WorldStateSwitcher<')
        text = text.replace('MeManager.MainPlayer?.GetTaskData(mTaskId)', 'Services.Player?.GetTaskData(mTaskId)')
        text = text.replace('MyData.IsFinishState()', 'Services.IsFinished(MyData)')
        text = text.replace('MyData.TaskState == TaskState.Processing', 'Services.IsProcessing(MyData)')
        text = text.replace('protected TaskInfo mTaskInfo;', 'protected IHomeTaskRowInfo mTaskInfo;')
        text = text.replace('mTaskInfo = task.Info;', 'mTaskInfo = Services.Info(task);')
        text = text.replace('MeManager.MainPlayer.OnAddFinishedTask', 'Services.OnFinishedTaskAdded')
        text = text.replace('MeManager.MainPlayer.OnAchievementTitleCompleteCountDataUpdate', 'Services.OnHonorTitleCompleteCountUpdate')
        text = text.replace('new Action<PlayerAchievementTitleCompleteCountDictWrap>', 'new Action')
        text = text.replace('(PlayerAchievementTitleCompleteCountDictWrap data)', '()')
        text = text.replace('MeManager.MainPlayer', 'Services.Player')
        text = text.replace('LanguageUtils.GetTaskTitleKey(mTaskInfo.ClassId)', 'Services.GetTaskTitleKey(mTaskInfo.ClassId)')
        text = text.replace('MyData.GetProgress(Services.Player)', 'Services.Progress(MyData)')
        text = text.replace('honorTitleInfo.ItemInfo.ItemTimeLimitInfo.Duration', 'honorTitleInfo.DurationHours')
        text = text.replace('MyData.Info().Reward', 'Services.Reward(MyData)')
        text = text.replace('Parsers.Instance.AppendAppearanceInfoParser.TryGet(key, out var config)', 'Services.TryGetHonorTitle(key, out var config)')
        text = text.replace('ItemInfo itemInfo = Parsers.Instance.ItemInfoParser.Get(honorTitleInfo.ClassId);\n\t\t\tmQualitySwitcher.SetState(itemInfo.Quality);',
            'mQualitySwitcher.SetState(Services.HonorTitleQuality(honorTitleInfo.ClassId));')
        text = text.replace('Parsers.GameSettings.AchievementTitleTipDict.ContainsKey(classId)', 'Services.HasHonorTitleTip(classId)')
        text = text.replace('\t\t\tPlayer mainPlayer = Services.Player;\n', '')
        text = text.replace('mainPlayer.AchievementTitleCompleteCountDict.TryGetValue(honorTitleInfo.ClassId, out var value)',
            'Services.TryGetHonorTitleCompleteCount(honorTitleInfo.ClassId, out var value)')
        text = text.replace('mainPlayer.AppearanceData.LimitItemExpSet.Contains(honorTitleInfo.ClassId)',
            'Services.HasExpiredHonorTitle(honorTitleInfo.ClassId)')
        text = replace_method(text, 'private void OnTipBtnClick()', '''private void OnTipBtnClick()
    {
        var info = GetHonorTitleInfo();
        if (info != null && Services.TryGetHonorTitleTip(info.ClassId, out var value) && value.Count == 2)
            Services.OpenHonorEntryDetail(value[0], value[1], false);
    }''')
        text, count = re.subn(r'WindowManager.Instance.Popup\(\(HonorTitleItemDetailDialog panel\) =>\s*\{\s*panel.Init\(info.ClassId, 0L\);\s*\}\);',
            'Services.OpenHonorTitleDetail(info.ClassId, 0L);', text)
        if count != 1:
            raise ValueError('Review original honor title detail request')
        text, count = re.subn(r'WindowManager.Instance.Popup\(\(AppendAppearanceHonorTitleDialog panel\) =>\s*\{\s*panel.Init\(MyData\);\s*\}\);',
            'Services.OpenHonorTitleClaim(MyData);', text)
        if count != 1:
            raise ValueError('Review original honor title claim request')
        text = text.replace('MyData.TryCheckPreviewConditionLimit(Services.Player, out var isLimited)',
            'Services.TryPreviewLimit(MyData, out var isLimited)')
    remaining = re.findall(r'\b(?:MeManager|Parsers|WindowManager|Singleton|LanguageUtils|PlayerAchievementTitleCompleteCountDictWrap|TaskState)\b', text)
    if remaining:
        raise ValueError('Unbound honor task dependency: ' + ', '.join(sorted(set(remaining))))
    return (PREFIX + text + '\n}\n').encode('utf8')


def build():
    source = OfficialSource()
    code = source.prepared_path / 'official-code/client-source'
    paths = [code / (name + '.cs') for name in NAMES]
    inputs = source.verify_code_files(paths)
    outputs = {(DEST / (name + '.cs')).relative_to(ROOT).as_posix(): migrate(name, path.read_text('utf-8-sig'))
        for name, path in zip(NAMES, paths)}
    assembly = dict(name='Zjcs.Official.HomeTaskHonorUI', references=['Zjcs.Official.HomeTaskUI',
        'Zjcs.Official.ProfessionUI', 'Zjcs.Official.WorldUI', 'Zjcs.Official.TeamUI', 'Zjcs.Official.World.NativeLabelUI', 'Unity.ugui'])
    outputs[(DEST / 'Zjcs.Official.HomeTaskHonorUI.asmdef').relative_to(ROOT).as_posix()] = (json.dumps(assembly, indent=2) + '\n').encode()
    for name in list(outputs):
        outputs[name + '.meta'] = ('fileFormatVersion: 2\nguid: ' + hashlib.md5(('zjcs:home-task-honor:' + name).encode()).hexdigest() + '\n').encode()
    adapter = DEST / 'IHomeTaskHonorRowServices.cs'
    outputs[adapter.with_name(adapter.name + '.meta').relative_to(ROOT).as_posix()] = ('fileFormatVersion: 2\nguid: '
        + hashlib.md5(b'zjcs:home-task-honor:services').hexdigest() + '\n').encode()
    outputs[DEST.with_name(DEST.name + '.meta').relative_to(ROOT).as_posix()] = ('fileFormatVersion: 2\nguid: '
        + hashlib.md5(b'zjcs:home-task-honor:folder').hexdigest() + '\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n').encode()
    for path in (Path(__file__), adapter, ROOT / 'scripts/official_source.py',
                 ROOT / 'unity/Assets/Game/Runtime/Official/TeamUI/HonorTitleItemProvider.cs',
                 ROOT / 'unity/Assets/Game/Runtime/Official/HomeTaskUI/TaskPartialList.cs',
                 ROOT / 'unity/Assets/Game/Runtime/Official/HomeTaskUI/IHomeTaskRowServices.cs'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    receipt = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs={name: sha(raw) for name, raw in outputs.items()},
        scope='Original honor task list sorting, alternating row anchors, state, title, duration/progress/completion display and original detail/claim requests. '
              'Uses the shared native title provider; real task/title metadata, state, limits and native destinations are explicit host services. Whole task-window acceptance remains separate.')
    return outputs, (json.dumps(receipt, ensure_ascii=False, indent=2) + '\n').encode()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    outputs, receipt = build()
    if args.check:
        for path, raw in outputs.items():
            if (ROOT / path).read_bytes() != raw:
                raise ValueError('Honor task runtime differs: ' + path)
        if RECEIPT.read_bytes() != receipt:
            raise ValueError('Honor task runtime provenance differs')
    else:
        for path, raw in outputs.items():
            write_generated(ROOT / path, raw)
        write_generated(RECEIPT, receipt)
    print('HOME_TASK_HONOR_RUNTIME_VERIFIED')
