"""Compile current official auto-interaction supporters against the unchanged shared assembly."""
from official_source import current_version
import argparse
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_current_map_root_views import meta
from prepare_current_map_tracking_providers import replace_method
from prepare_unity_story_playable_runtime import logging_adapter

DEST = ROOT / 'unity/Assets/Official/World/Shared/MapTrackingDataCurrent/Resources/MapTracking'
RECEIPT = ROOT / 'assets/reference/official-map/current-map-auto-rules-source-manifest.json'
NAMES = ('AutoInteractionBaseSupporter', 'AutoInteractionTouchSupporter',
    'AutoInteractionMonsterDropItemSupporter', 'AutoInteractionKillMonsterSupporter', 'MapAutoInteractionUtils')


def convert(name, text):
    text, _ = logging_adapter(text)
    text = re.sub(r'(?m)^using Framework[^\n]*\n', '', text)
    text = text.replace('MeManager.MainPlayer', 'Context.Player')
    text = text.replace('IMapRootManagerProxy', 'NativeAutoContext')
    if name == 'AutoInteractionBaseSupporter':
        text = text.replace('protected HashSet<int> mTargetEntityClassIds;', 'protected NativeAutoContext Context;\n\tprotected HashSet<int> mTargetEntityClassIds;')
        text = text.replace('AutoInteractionBaseSupporter(HashSet<int>', 'AutoInteractionBaseSupporter(NativeAutoContext context, HashSet<int>')
        text = text.replace('mTargetEntityClassIds = targetEntityClassIds;', 'Context = context;\n\t\tmTargetEntityClassIds = targetEntityClassIds;')
    if name == 'AutoInteractionTouchSupporter':
        text = text.replace(': base(targetEntities, requireCount, area)', ': base(mapRootManagerProxy, targetEntities, requireCount, area)')
        text = text.replace('private double mMinAwardCount;', 'private double mMinAwardCount;\n\tpublic double MinimumAward => mMinAwardCount;')
        text = text.replace('Context.Player.OnItemCountUpdate', 'Context.ItemUpdated')
        text = replace_method(text, 'private void OnMainPlayerItemCountUpdate(', '''private void OnMainPlayerItemCountUpdate(int itemId, long before, long after)
    {
        if (mItemId == itemId) SetCurrentCount(mCurrentCount + Math.Max(0L, after - before));
    }''')
    if name == 'AutoInteractionMonsterDropItemSupporter':
        start = text.index('public class AutoInteractionMonsterDropItemSupporter(')
        end = text.index('{', start)
        text = text[:start] + '''public class AutoInteractionMonsterDropItemSupporter : AutoInteractionTouchSupporter
{
    public AutoInteractionMonsterDropItemSupporter(NativeAutoContext context, HashSet<int> targetEntities, long requireCount, int itemId, int area)
        : base(context, targetEntities, requireCount, itemId, area) { }
''' + text[end+1:]
    if name == 'AutoInteractionKillMonsterSupporter':
        text = text.replace('AutoInteractionKillMonsterSupporter(HashSet<int>', 'AutoInteractionKillMonsterSupporter(NativeAutoContext context, HashSet<int>')
        text = text.replace(': base(targetEntities, requireCount, area)', ': base(context, targetEntities, requireCount, area)')
        text = text.replace('Context.Player.GetTaskData(mTaskId).GetProgress(Context.Player).current', 'Context.GetCurrentTaskProgress(mTaskId)')
        text = text.replace('Context.Player.OnTaskUpdate', 'Context.TaskUpdated')
        text = text.replace('MainPlayer_OnTaskUpdate(PlayerTaskDataWrap taskDataWrap)', 'MainPlayer_OnTaskUpdate(long taskId)').replace('taskDataWrap.TaskId', 'taskId')
    return 'namespace Zjcs.Native.MapAutoInteraction\n{\n' + text + '\n}\n'


CONTEXT = '''using System;
using System.Collections.Generic;
using Common;
namespace Zjcs.Native.MapAutoInteraction
{
    public sealed class NativeAutoContext
    {
        public Player Player { get; }
        public int CurrentMapClassId { get; }
        public Func<long, long[]> TaskProgressSource;
        public Func<Action<int,long,long>,IDisposable> SubscribeItem;
        public Func<Action<long>,IDisposable> SubscribeTask;
        readonly Dictionary<Delegate,IDisposable> listeners = new Dictionary<Delegate,IDisposable>();
        public event Action<int,long,long> ItemUpdated
        {
            add { listeners.Add(value, SubscribeItem(value)); }
            remove { if (listeners.TryGetValue(value, out var lease)) { lease.Dispose(); listeners.Remove(value); } }
        }
        public event Action<long> TaskUpdated
        {
            add { listeners.Add(value, SubscribeTask(value)); }
            remove { if (listeners.TryGetValue(value, out var lease)) { lease.Dispose(); listeners.Remove(value); } }
        }
        public NativeAutoContext(object player, int map) { Player = (Player)player; CurrentMapClassId = map; }
        public void SynchronizeInventory(Dictionary<int,long> items)
        {
            foreach (int id in new List<int>(Player.ItemManager.ItemIdDict.Keys))
                if (!items.ContainsKey(id)) foreach (var entry in Player.ItemManager.ItemIdDict[id]) entry.SetCount(0);
            foreach (var pair in items)
            {
                if (Player.ItemManager.ItemIdDict.TryGetValue(pair.Key,out var entries)) entries[0].SetCount(pair.Value);
                else {
                    ulong index = (ulong)(uint)pair.Key;
                    var item = PlayerItemDataWrap.Create(Player,index,pair.Key,pair.Value,Player.Level,Player.SubRank,null);
                    Player.ItemManager.Add(index,item);
                }
            }
        }
        public void SynchronizeLevel(int level, int subRank)
        {
            Player.Level = level; Player.SubRank = (SubRank)subRank;
            Player.BaseLevel = Math.Min(level, Parsers.Instance.SystemLevelLimitInfoParser.GetPlayerBaseLevelLimit(Player.SubRank));
        }
        public long GetCurrentTaskProgress(long id) => TaskProgressSource(id)[0];
        public object CreateTouch(HashSet<int> classes, long required, int item, int area, bool monsterDrop)
            => monsterDrop ? (object)new AutoInteractionMonsterDropItemSupporter(this, classes, required, item, area)
                : new AutoInteractionTouchSupporter(this, classes, required, item, area);
        public object CreateKill(HashSet<int> classes, long task, long required, int monster, int area)
            => new AutoInteractionKillMonsterSupporter(this, classes, task, required, monster, area);
        public Dictionary<int,long> Costs(object entity) => MapAutoInteractionUtils.GetCosts((EcEntity)entity);
        public int TiliId => Parsers.GameSettings.TiliId;
        public int InteractionItem(int entityClass) => Parsers.Instance.ItemEntityLocationInfoParser.GetInfoByEntityClassId(CurrentMapClassId, entityClass)?.ItemId ?? -1;
        public List<int> MaxPublicAreas(int item)
        {
            var location = Parsers.Instance.ItemMapLocationInfoParser.GetLocationInfos(item);
            var map = location.AreaDatas.Find(row => row.MapClassId == CurrentMapClassId);
            return map != null && Player.TryGetMaxPublicArea(CurrentMapClassId, map.Areas, out var result) ? result : null;
        }
        public int EvaluateStageMainMonster(object entity) => Formula.Instance.GetMainMonster(Parsers.Instance, ((EcEntity)entity).GetComponent<IStageBehStageMonsterData>().GetMonsterList());
        public bool CheckCosts(object entity)
        { var costs = Costs(entity); return costs == null || Player.HasItems(costs); }
        public bool FunctionDisabled(int entityClass) => Parsers.Instance.MapEntityFunctionDisableInfoParser.MapEntityFunctionIsDisable(Player, entityClass);
        public bool IsActivityRefresh(object entity) => ((EcEntity)entity).GetComponent<EntitySourceComponent>()?.EntitySourceType == EcEntitySourceType.ActivityRefresh;
        public float InteractionDuration(object stage, int entityClass)
        {
            var worldStage = (WorldStageComponent)stage;
            var info = Parsers.Instance.EntityExtendParameterInfoParser.Get(entityClass);
            var map = MapInfoManager.Instance.GetMapInfo(CurrentMapClassId);
            var entity = worldStage.Entity;
            int action = info.GetInteractionPlayerActionId(map.MapGroupId, CurrentMapClassId, entity, entity.GetEntityTag());
            return action > 0 ? Parsers.Instance.EcDataCenterParser.GetCommonPrefabComponent<ActionWorldEntityInteractionComponent>(action).GetActionDurationS() : 0f;
        }
    }
}
'''


def prepare(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file(): raise ValueError('Owned workspace required')
    source = OfficialSource()
    if source.version != current_version(): raise ValueError('Pinned current source required')
    folder = work / 'native-auto-rules'; folder.mkdir(exist_ok=True)
    code = source.prepared_path / 'official-code/client-source'
    inputs = source.verify_code_files([code / (n + '.cs') for n in NAMES + ('MapAutoInteractionHandler',)]
        + [code.parent / 'common-source/Common' / (name + '.cs') for name in
            ('LanguageUtils', 'Player', 'LevelCondition', 'SystemLevelLimitInfoParser')])
    generated = []
    for name in NAMES:
        target = folder / (name + '.cs'); target.write_text(convert(name, (code / (name + '.cs')).read_text('utf-8-sig')), 'utf8'); generated.append(target)
    target = folder / 'NativeAutoContext.cs'; target.write_text(CONTEXT, 'utf8'); generated.append(target)
    from prepare_current_map_transfer_rules import generate
    generated.extend(generate(source, folder, inputs))
    unity = Path('D:/Tool/Unity/Editor/Data')
    refs = [unity / 'MonoBleedingEdge/lib/mono/4.8-api' / n for n in ('mscorlib.dll', 'System.dll', 'System.Core.dll', 'Facades/netstandard.dll')]
    refs += [work / 'world-unity/Library/ScriptAssemblies/Config.dll']
    refs += [unity / 'Managed/UnityEngine/UnityEngine.CoreModule.dll']
    for name in ('Console', 'Luban', 'GFrameCore', 'Framework.FirstPass.Runtime'):
        original = ROOT / 'unity/Assets/Official/World/Map/14/SharedRuntime' / (name + '.bytes')
        if not original.is_file():
            matches = list((ROOT / 'unity/Assets').glob('**/' + name + '.bytes'))
            if len(matches) != 1: raise ValueError('Resolve original shared dependency: ' + name)
            original = matches[0]
        copy = folder / (name + '.dll'); shutil.copy2(original, copy); refs.append(copy)
        inputs[original.relative_to(ROOT).as_posix()] = sha(original.read_bytes())
    output = folder / 'Zjcs.Native.MapAutoInteraction.dll'
    compiler = unity / 'DotNetSdkRoslyn/csc.dll'
    command = [str(unity / 'NetCoreRuntime/dotnet.exe'), str(compiler), '/nologo', '/target:library', '/optimize+', '/deterministic+', '/nostdlib+', '/langversion:9.0', '/out:' + str(output)]
    command += ['/reference:' + str(p) for p in refs] + [str(p) for p in generated]
    result = subprocess.run(command, text=True, capture_output=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    (folder / 'compile.log').write_text(result.stdout + result.stderr, 'utf8')
    if result.returncode: raise ValueError(result.stdout + result.stderr)
    DEST.mkdir(parents=True, exist_ok=True)
    target = DEST / 'auto-rules.bytes'; target.write_bytes(output.read_bytes()); meta(target)
    proof = DEST / 'auto-rules-hash.json'; proof.write_text(json.dumps(dict(Manifest=source.version, Sha256=sha(target.read_bytes()))) + '\n', 'utf8'); meta(proof)
    for p in (Path(__file__), ROOT / 'scripts/prepare_current_map_tracking.py', ROOT / 'scripts/prepare_current_map_tracking_providers.py'): inputs[p.relative_to(ROOT).as_posix()] = sha(p.read_bytes())
    RECEIPT.write_text(json.dumps(dict(manifest=source.version, inputs=inputs,
        generated_sources={p.name:sha(p.read_bytes()) for p in generated}, compiler_sha256=sha(compiler.read_bytes()),
        outputs={p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for p in (target,Path(str(target)+'.meta'),proof,Path(str(proof)+'.meta'))}), ensure_ascii=False, indent=2)+'\n', 'utf8')
    print('Compiled unchanged shared auto-interaction rules:', len(target.read_bytes()), 'bytes', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--workspace', type=Path, required=True)
    prepare(parser.parse_args().workspace)
