"""Keep the current client's transfer eligibility, landing candidates and route choice."""
import re
from pathlib import Path

from official_apk import ROOT
from native_spine_assets import sha
from prepare_current_map_tracking_providers import replace_method
from prepare_unity_story_playable_runtime import logging_adapter


def method(text, signature):
    start = text.index(signature); end = text.index('{', start) + 1; depth = 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}'); end += 1
    return text[start:end]


def generate(source, folder, inputs):
    code = source.prepared_path / 'official-code/client-source'
    names = ('WorldTransferableEntityHandler', 'MapTransferableWaypointHelper', 'MapInputSupportHandlerBase', 'MapMyEntityUtils')
    inputs.update(source.verify_code_files([code / (name + '.cs') for name in names]))
    generated = []
    text = (code / 'WorldTransferableEntityHandler.cs').read_text('utf-8-sig')
    text, _ = logging_adapter(text)
    text = re.sub(r'(?m)^using Framework[^\n]*\n', '', text)
    text = text.replace('using GameFramework;\n', '')
    text = text.replace('SceneScopeBackgroundServiceBase, IMapScopeBackgroundService, IWorldTransferableEntityHandler, ', 'IDisposable, ')
    text = 'using System;\n' + text
    text = text.replace('protected override void Initialize()', 'public void Initialize()')
    text = text.replace('protected override void Dispose()', 'public void Dispose()')
    text = text.replace('mHelper = new MapTransferableWaypointHelper(this);', 'mHelper = new MapTransferableWaypointHelper(this);')
    text = re.sub(r'(?m)^\s*MeManager.Instance.MapData\.(AddEntityEvent|RemoveEntityEvent|ReplaceEntityEvent) [+-]=[^\n]*\n', '\n', text)
    text = text.replace('MeManager.MainPlayer', 'Context.Player')
    text = text.replace('MeManager.Instance.MapData.MapCharacter', 'Context.Character')
    text = text.replace('foreach (KeyValuePair<EcEntityIdentifier, EcEntity> item in MeManager.Instance.MapContainer.EntityDict)', 'foreach (EcEntity item in Context.Entities)')
    text = text.replace('DoOnEntityAdd(item.Value);', 'DoOnEntityAdd(item);')
    text = text.replace('MapMyEntityUtils.LoEntityIdToEntity(info.ActiveEntLoId)', 'Context.FindPlacement(info.ActiveEntLoId)')
    text = text.replace('item.Deconstruct(ref ecEntityIdentifier, ref transferableEntityData);', 'ecEntityIdentifier = item.Key; transferableEntityData = item.Value;')
    text = text.replace('mEntDict.Remove(entId, ref transferableEntityData)', 'mEntDict.TryGetValue(entId, out transferableEntityData)')
    text = text.replace('mPosDict.Remove(transferableEntityData.ArriveInPos);', 'mEntDict.Remove(entId);\n\t\t\tmPosDict.Remove(transferableEntityData.ArriveInPos);')
    opening = text.index('{', text.index('public class WorldTransferableEntityHandler'))
    text = text[:opening+1] + '''
    public NativeTransferContext Context { get; }
    public WorldTransferableEntityHandler(NativeTransferContext context) { Context = context; }
    public void Added(object entity) => DoOnEntityAdd((EcEntity)entity);
    public void Removed(long container, int entity) => DoOnEntityRemove(new EcEntityIdentifier(container, entity));
''' + text[opening+1:]
    generated.append(('WorldTransferableEntityHandler', text))
    text = (code / 'MapTransferableWaypointHelper.cs').read_text('utf-8-sig')
    text = text.replace('MeManager.MainPlayer', 'mWorldTransferableEntityHandler.Context.Player')
    text = text.replace('MapMyEntityUtils.CheckCanPeriodicityInteraction(wayPoint.Entity)', 'mWorldTransferableEntityHandler.Context.CheckCanPeriodicityInteraction(wayPoint.Entity)')
    generated.append(('MapTransferableWaypointHelper', text))
    route = (code / 'MapInputSupportHandlerBase.cs').read_text('utf-8-sig')
    utility = (code / 'MapMyEntityUtils.cs').read_text('utf-8-sig')
    body = method(route, 'private List<Pos2d> GetBestPath(').replace('private List<Pos2d>', 'public List<Pos2d>', 1)
    body += '\n' + method(route, 'private int GetDistance(')
    periodicity = method(utility, 'public static int CheckCanPeriodicityInteraction(EcEntity').replace('public static', 'public', 1)
    periodicity += '\n' + method(utility, 'public static int CheckCanPeriodicityInteraction(long').replace('public static', 'public', 1)
    periodicity = periodicity.replace('MeManager.MainPlayer', 'Player')
    generated.append(('NativeTransferContext', '''using System;
using System.Collections.Generic;
using System.Linq;
using Common;
public sealed class NativeTransferContext : IDisposable
{
    public Player Player { get; }
    public IMapCharacter Character { get; }
    public IEnumerable<EcEntity> Entities => EntitySource().Cast<EcEntity>();
    public Func<object[]> EntitySource;
    public Func<int,object> PlacementSource;
    public EcEntity FindPlacement(int id) => (EcEntity)PlacementSource(id);
    readonly WorldTransferableEntityHandler handler;
    public NativeTransferContext(object player, object character, Func<object[]> entities, Func<int,object> placement)
    {
        Player = (Player)player; Character = ((EcEntity)character).GetComponent<IMapCharacter>();
        EntitySource = entities; PlacementSource = placement;
        handler = new WorldTransferableEntityHandler(this); handler.Initialize();
    }
    public void Added(object entity) => handler.Added(entity);
    public void Removed(long container, int entity) => handler.Removed(container, entity);
    public int[][] Arrivals() => handler.GetEntityArriveInPosList().Select(p => new[] { p.X,p.Y }).ToArray();
    public object At(int x,int y) => handler.TryGetEntityByArriveInPos(new Pos2d(x,y),out var entity) && handler.CanEntityDoTransfer(entity) == 0 ? entity : null;
    public int[][] Choose(int x,int y,int[][] walk,int[][] transfer,object target)
    {
        List<Pos2d> Unpack(int[][] path) => path?.Select(p => new Pos2d(p[0],p[1])).ToList();
        return GetBestPath(new Pos2d(x,y),Unpack(walk),Unpack(transfer),((EcEntity)target)?.GridTransform)?.Select(p => new[] { p.X,p.Y }).ToArray();
    }
    public void Dispose() => handler.Dispose();
''' + body + '\n' + periodicity + '\n}\n'))
    result = []
    for name, text in generated:
        target = folder / (name + '.cs')
        # Source usings must stay inside the transplanted namespace.
        target.write_text('namespace Zjcs.Native.MapAutoInteraction\n{\n' + text + '\n}\n', 'utf8')
        result.append(target)
    inputs[Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__).read_bytes())
    return result
