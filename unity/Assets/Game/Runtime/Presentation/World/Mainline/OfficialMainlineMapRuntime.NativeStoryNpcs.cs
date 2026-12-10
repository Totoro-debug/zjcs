using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Threading;
using Newtonsoft.Json.Linq;
using Zjcs.Official.StoryNpcRequests;
using Zjcs.Official.StoryPlayableRequests;
using UnityEngine;
using Cysharp.Threading.Tasks;
using Zjcs.Offline.NativeSpine;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativeMap14SharedViews;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryEntityMovement;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.World.NativeTerrain.Common;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private NativeStoryNpcScope nativeStoryNpcs;
        private NativeSpineAppearanceBindings nativeStoryNpcAppearance, nativeFeileAppearance;
        private AppearanceAssetManager nativeStoryNpcMaterials;
        private NativeStoryMove activeNativeStoryMove;
        private CancellationTokenSource nativeStoryRemovalCancellation;

        private void UpdateNativeStoryNpcMaterials() => nativeStoryNpcMaterials?.Update();

        private IEnumerator EnsureNativeStoryNpcs()
        {
            if (nativeStoryNpcs == null)
            {
                var model = Resources.Load<NativeSpinePrefabAssets>("Map10/Native/Chick/8417-model");
                var config = Resources.Load<AppearanceAssetManagerConfig>("Partners/appearance-asset-manager-config");
                if (!model || !model.Appearance || !config) throw new InvalidOperationException("Original story NPC appearance resources are missing.");
                nativeStoryNpcMaterials = new AppearanceAssetManager(config, OfflineProfessionApplicationEvents.SubscribeLowMemory);
                nativeStoryNpcAppearance = new NativeSpineAppearanceBindings(model.Appearance, nativeStoryNpcMaterials);
                var feile = Resources.Load<NativeSpinePrefabAssets>("Map10/Native/Npcs/8402-model");
                if (!feile || !feile.Appearance) throw new InvalidOperationException("Original FeiLe appearance catalog is missing.");
                nativeFeileAppearance = new NativeSpineAppearanceBindings(feile.Appearance, nativeStoryNpcMaterials);
                var feileRoot = Resources.Load<GameObject>("Map10/Native/Npcs/8402-root");
                var feileView = Resources.Load<GameObject>("Map10/Native/Npcs/8402-view");
                if (!feileRoot || !feileView) throw new InvalidOperationException("Original FeiLe root/view is missing.");
                nativeStoryNpcs = new NativeStoryNpcScope(mainlineSharedWorld, mainlineSharedPlayer, mapRoot.gameObject,
                    nativeStoryNpcAppearance, GetMainlinePlayableScope(), () => avatar.transform.position,
                    prefab => prefab == feileRoot || prefab == feileView ? nativeFeileAppearance : nativeStoryNpcAppearance);
                nativeStoryNpcs.OnUpdate = UpdateNativeStoryNpcMaterials;
                yield return nativeStoryNpcs.Initialize();
            }
        }
        private IEnumerator AddNativeStoryNpc(Map10RuntimeStoryNode node, Vector2 position, int? direction = null, bool resumeStory = true)
        {
            var resume = storyResume;
            yield return EnsureNativeStoryNpcs();
            var fields = JsonUtility.FromJson<NativeStoryNpcFields>(node.sourceJson);
            yield return nativeStoryNpcs.Create(node.entityClassId, new Pos2d(Mathf.RoundToInt(position.x), Mathf.RoundToInt(position.y)),
                fields.Movable != 0, actor => {
                    // AddMapEntityAtPosNode.OnCreateClientEntity updates the
                    // original shared flip before restoring the native scale.
                    actor.myGridTransform.SetPositionByGrid(new Pos2d(Mathf.RoundToInt(position.x), Mathf.RoundToInt(position.y)));
                    var original = ((NativeMap14SharedViewEntity)actor.Entity).Original;
                    var grid = original.GetType().GetMethod("GetComponent", new[] { typeof(Type) }).Invoke(original,
                        new[] { mainlineSharedWorld.Assemblies.CommonType("GridTransformComponent") });
                    grid.GetType().GetProperty("FlipX").SetValue(grid, (direction ?? fields.Direction) == 1);
                    actor.myGridTransform.ResetScale();
                    storyEntities.Add(node.id, actor.gameObject);
                    storyEntityClasses.Add(node.id, node.entityClassId);
                }, exclusive: node.type != "AddMapNpcAtPosNode");
            if (resumeStory && storyRunning) resume(StoryNext(node, "Exit"));
        }
        [Serializable] private sealed class NativeStoryNpcFields { public int Movable, Direction; }
        [Serializable] private sealed class NativeMoveFields
        {
            public int UseCoordinateType, EntityMoveOption, Direction, InstantOnSkip;
            public Pos2d Destination;
            public List<Pos2d> Path;
            public MapEntityMoveBehaviour MoveBehaviour;
            public NativeMovePlayable StoryPlayable;
            public float PlayableDura = -1;
        }
        [Serializable] private sealed class NativeMovePlayable { public int Type; public string PreDefineKey; public NativeMoveProxy CustomAssetProxy; }
        [Serializable] private sealed class NativeMoveProxy { public NativeMoveResource mProxyRes; }
        [Serializable] private sealed class NativeMoveResource { public string mAssetGuid; }

        // Typed identity adaptation only: path selection invokes the actual
        // owning world's original GridMover/GridGround and rotated body data.
        private List<Pos2d> BuildNativeStoryPath(MyEntity actor, NativeMoveFields fields, Pos2d start, Pos2d destination)
        {
            if (fields.EntityMoveOption == 1)
            {
                if (fields.UseCoordinateType == 1) return fields.Path.Select(point => point + start).ToList();
                return fields.Path?.Count > 0 ? fields.Path : null;
            }
            var data = (NativeMap14SharedViewEntity)actor.Entity;
            var assemblies = mainlineSharedWorld.Assemblies;
            object Component(string name) => data.Original.GetType().GetMethod("GetComponent", new[] { typeof(Type) })
                .Invoke(data.Original, new[] { assemblies.CommonType(name) });
            var posType = assemblies.CommonType("Pos2d");
            object Pos(Pos2d value) => Activator.CreateInstance(posType, value.X, value.Y);
            var mover = Component("GridMoverComponent");
            object path;
            if (mover != null)
            {
                var builder = InvokeNativeStoryMethod(mover, "CreatePathBuilder", Pos(start), Pos(destination));
                builder = InvokeNativeStoryMethod(builder, "WithPreciseTarget", true);
                path = InvokeNativeStoryMethod(mover, "FindPath", InvokeNativeStoryMethod(builder, "Build"));
            }
            else
            {
                var grid = Component("GridTransformComponent");
                var offsets = (IList)Activator.CreateInstance(typeof(List<>).MakeGenericType(posType));
                var info = NativeMap14SharedPrefabs.Get(grid, "Info");
                foreach (var body in (IEnumerable)NativeMap14SharedPrefabs.Get(info, "BodyRangeInfos"))
                    offsets.Add(InvokeNativeStoryMethod(grid, "LocalToWorldDir", NativeMap14SharedPrefabs.Get(body, "Pos")));
                var customType = posType.Assembly.GetType("AStar.DefaultAStarMoveCustomContext", true);
                var builderType = posType.Assembly.GetType("AStar.FindPathArgContext+Builder", true);
                var builder = Activator.CreateInstance(builderType, Pos(start), Pos(destination));
                builder = InvokeNativeStoryMethod(builder, "WithPreciseTarget", true);
                builder = InvokeNativeStoryMethod(builder, "WithCustomContext", Activator.CreateInstance(customType, 1));
                builder = InvokeNativeStoryMethod(builder, "WithBodyRanges", offsets);
                path = InvokeNativeStoryMethod(mainlineSharedWorld.Root.Ground, "FindPath", InvokeNativeStoryMethod(builder, "Build"));
            }
            return path == null ? null : ((IEnumerable)path).Cast<object>().Select(point =>
                new Pos2d((int)NativeMap14SharedPrefabs.Get(point, "X"), (int)NativeMap14SharedPrefabs.Get(point, "Y"))).ToList();
        }
        private static object InvokeNativeStoryMethod(object target, string name, params object[] args)
        {
            var method = target.GetType().GetMethods().Single(candidate => candidate.Name == name
                && !candidate.IsGenericMethod && candidate.GetParameters().Length >= args.Length
                && candidate.GetParameters().Skip(args.Length).All(parameter => parameter.HasDefaultValue)
                && candidate.GetParameters().Take(args.Length).Select((parameter, index) => args[index] == null
                    || parameter.ParameterType.IsInstanceOfType(args[index])).All(value => value));
            var parameters = method.GetParameters();
            return method.Invoke(target, args.Concat(parameters.Skip(args.Length).Select(parameter => parameter.DefaultValue)).ToArray());
        }
        private IEnumerator MoveNativeStoryEntity(GameObject target, Map10RuntimeStoryNode node)
        {
            var resume = storyResume;
            var actor = target.GetComponent<MyEntity>();
            if (!actor || nativeStoryNpcs == null || !nativeStoryNpcs.Owns(target))
                throw new InvalidOperationException("Original story movement requires its native entity owner.");
            var fields = JsonUtility.FromJson<NativeMoveFields>(node.sourceJson);
            var start = actor.myGridTransform.GetClientGrid();
            var destination = fields.Destination;
            if (fields.EntityMoveOption == 0 && fields.UseCoordinateType == 1) destination += start;
            if (fields.EntityMoveOption == 0 && destination == start)
            { if (storyRunning) resume(StoryNext(node, "Exit")); yield break; }
            var path = BuildNativeStoryPath(actor, fields, start, destination);
            if (path == null || path.Count == 0)
            { if (storyRunning) resume(StoryNext(node, "Exit")); yield break; }
            var behaviour = fields.MoveBehaviour;
            behaviour.WorldMoveTime = Convert.ToSingle(NativeMap14SharedPrefabs.Get(mainlineSharedWorld.Configuration.Settings, "WorldMoveTime"));
            var lifetime = new NativeStoryMove(actor, behaviour, fields.Direction, start);
            activeNativeStoryMove = lifetime;
            try
            {
                if (!behaviour.TryMove(actor, nativeStoryNpcs.GridGround, path, lifetime.End))
                    throw new InvalidOperationException("Original story movement rejected its actor or source configuration.");
                if (fields.StoryPlayable?.Type != 0)
                {
                    if (fields.StoryPlayable.Type != 1 || fields.StoryPlayable.CustomAssetProxy?.mProxyRes?.mAssetGuid != "2d954c9c9b9e46e4ba67899bde52c880")
                        throw new InvalidOperationException("Original story movement playable has not been bound.");
                    var prefab = Resources.Load<GameObject>("Map10/NativeStoryPlayables/8417_run");
                    if (!prefab) throw new InvalidOperationException("Original chick running playable is missing.");
                    lifetime.Playable = GetMainlinePlayableScope().Play(prefab, target, target);
                    if (lifetime.Playable && fields.PlayableDura > 0) lifetime.Playable.SetAutoStopCountDown(fields.PlayableDura);
                    else if (fields.PlayableDura <= 0 && !Mathf.Approximately(fields.PlayableDura, -1))
                        Debug.LogError("Original story movement PlayableDura config error: " + fields.PlayableDura);
                }
                while (!lifetime.Ended && storyRunning) yield return null;
            }
            finally
            {
                lifetime.Dispose();
                if (ReferenceEquals(activeNativeStoryMove, lifetime)) activeNativeStoryMove = null;
            }
            if (storyRunning) resume(StoryNext(node, "Exit"));
        }
        private sealed class NativeStoryMove : IMyEntityRemoveEventReceiver, IDisposable
        {
            private MyEntity actor;
            private readonly MapEntityMoveBehaviour behaviour;
            private readonly int direction;
            private readonly Pos2d start;
            public MyPlayable Playable;
            public bool Ended { get; private set; }
            public NativeStoryMove(MyEntity actor, MapEntityMoveBehaviour behaviour, int direction, Pos2d start)
            { this.actor = actor; this.behaviour = behaviour; this.direction = direction; this.start = start; actor.RemoveEvent += this; }
            public void End()
            {
                if (Ended) return;
                behaviour.Clear();
                if (Playable) { Playable.Stop(); Playable = null; }
                if (actor)
                {
                    // Original Direction.Left is enum value one; TryGetFlipX
                    // for a horizontal direction returns true/false respectively.
                    actor.myGridTransform.SetScaleByFlipX(direction == 1);
                    actor.RemoveEvent -= this; actor = null;
                }
                Ended = true;
            }
            public void MyEntity_OnRemove(MyEntity entity) => End();
            public void Dispose() { if (!Ended) { behaviour.Stop(start); End(); } }
        }
        private IEnumerator RemoveNativeStoryNpc(int[] classIds, int next)
        {
            var resume = storyResume;
            foreach (int classId in classIds) yield return nativeStoryNpcs.Remove(classId);
            foreach (int id in storyEntityClasses.Where(pair => classIds.Contains(pair.Value)).Select(pair => pair.Key).ToArray())
            { storyEntityClasses.Remove(id); storyEntities.Remove(id); }
            if (storyRunning) resume(next);
        }
        private IEnumerator RemoveNativeStoryEntities(Map10RuntimeStoryNode node)
        {
            var resume = storyResume;
            var fields = JObject.Parse(node.sourceJson);
            var entityPorts = fields["Entitys"] as JArray;
            var targets = new List<MyEntity>();
            var graphIds = new List<int>();
            for (int index = 0; index < (entityPorts?.Count ?? 0); index++)
            {
                int id = StoryNext(node, "Entitys " + index);
                if (!storyEntities.TryGetValue(id, out var target) || !target) continue;
                if (!nativeStoryNpcs.Owns(target) || !target.TryGetComponent<MyEntity>(out var actor))
                    throw new InvalidOperationException("Original story removal requires the restored native entity root: " + id);
                targets.Add(actor); graphIds.Add(id);
            }
            var sourcePlayables = fields["EntityPlayables"] as JArray;
            if (sourcePlayables?.Count > 0)
                throw new InvalidOperationException("Bind the source story entity removal playables before running this graph.");
            var proxy = new StoryHandleProxy();
            proxy.BindMyPlayableManager(new Zjcs.Official.StoryPlayableManager.ActivePlayableManagerInfo
                { MyPlayableManager = GetMainlinePlayableScope().Manager });
            var handler = new StoryEntityPlayRemovePlayableHandler { MapRootManagerProxy = nativeStoryNpcs, StoryHandleProxy = proxy };
            nativeStoryRemovalCancellation ??= new CancellationTokenSource();
            var task = handler.Play(false, targets, new List<StoryPlayableSelect>(), nativeStoryRemovalCancellation.Token);
            while (task.Status == UniTaskStatus.Pending) yield return null;
            task.GetAwaiter().GetResult();
            foreach (int id in graphIds) { storyEntities.Remove(id); storyEntityClasses.Remove(id); }
            if (storyRunning) resume(StoryNext(node, "Exit"));
        }
        private void ClearNativeStoryNpcs()
        {
            activeNativeStoryMove?.Dispose(); activeNativeStoryMove = null;
            nativeStoryRemovalCancellation?.Cancel(); nativeStoryRemovalCancellation?.Dispose(); nativeStoryRemovalCancellation = null;
            nativeStoryNpcs?.ClearActors();
        }
        private void DisposeNativeStoryNpcs()
        {
            ClearNativeStoryNpcs();
            nativeStoryNpcs?.Dispose(); nativeStoryNpcs = null;
            if (nativeStoryNpcAppearance != null) ReleaseNativeStoryNpcAppearance(nativeStoryNpcAppearance, nativeStoryNpcMaterials, nativeFeileAppearance).Forget();
            nativeStoryNpcAppearance = null; nativeFeileAppearance = null; nativeStoryNpcMaterials = null;
        }
        private static async Cysharp.Threading.Tasks.UniTask ReleaseNativeStoryNpcAppearance(NativeSpineAppearanceBindings appearance, AppearanceAssetManager materials, NativeSpineAppearanceBindings secondary = null)
        {
            await Cysharp.Threading.Tasks.UniTask.NextFrame();
            while (appearance.OpenAssetHandles != 0 || appearance.OpenTextureHandles != 0
                || secondary != null && (secondary.OpenAssetHandles != 0 || secondary.OpenTextureHandles != 0)) await Cysharp.Threading.Tasks.UniTask.NextFrame();
            secondary?.Dispose(); appearance.Dispose(); materials.Dispose();
        }
    }
}
