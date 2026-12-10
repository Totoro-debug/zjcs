using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using Cysharp.Threading.Tasks;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Offline.World.MainlineStoryPlayables;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.StoryEntityMovement;
using Zjcs.Official.StoryNpcRequests;
using Zjcs.Official.StoryPlayableRequests;
using Zjcs.Official.World.NativeTerrain.Common;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        [Serializable] private sealed class NativeNpcAroundFields
        {
            public int Range, IsTryGetInMap, IsWaitPlayableStop;
            public float PlayableDura = -1;
            public NativeMovePlayable StoryPlayable;
        }

        private RegisteredStoryPlayableAssets nativeNpcPlayableAssets;

        internal static void BindNativeIslandPlayableSound(Zjcs.Official.StorySounds.MyPlayableSound sound)
        {
            var host = Zjcs.Offline.BattleNativePlayables.OfflineBattleWwiseRuntime.WindowSoundHost();
            if (sound.SoundEvent != null) sound.SoundEvent.InstanceHost = host;
            if (sound.StopSoundEvent != null) sound.StopSoundEvent.InstanceHost = host;
        }

        private StoryHandleProxy NativeNpcStoryProxy()
        {
            nativeNpcPlayableAssets ??= RegisteredStoryPlayableAssets.Load("Map10/Native/NpcPlayables/registry", "911_156995");
            var proxy = new StoryHandleProxy { RegisterProxyLookup = nativeNpcPlayableAssets.GetRegisterProxy };
            proxy.BindMyPlayableManager(new Zjcs.Official.StoryPlayableManager.ActivePlayableManagerInfo
                { MyPlayableManager = GetMainlinePlayableScope().Manager });
            return proxy;
        }

        private static StoryPlayableSelect NativeNpcPlayable(NativeMovePlayable value)
        {
            if (value == null || value.Type == 0) return new StoryPlayableSelect();
            if (value.Type != 2 || string.IsNullOrEmpty(value.PreDefineKey))
                throw new InvalidOperationException("Bind the original custom NPC playable before executing this node.");
            return new StoryPlayableSelect { Type = EStoryPlayableSelectType.PreDefine, PreDefineKey = value.PreDefineKey };
        }

        private sealed class NativeSpawnGrid : IStorySpawnGrid
        {
            private readonly object original;
            public NativeSpawnGrid(object original) { this.original = original ?? throw new ArgumentNullException(nameof(original)); }
            public Pos2d Pos => Position(NativeMap14SharedPrefabs.Get(original, "Pos"));
            public IEnumerable<Pos2d> RangeList => ((IEnumerable)NativeMap14SharedPrefabs.Get(original, "RangeList"))
                .Cast<object>().Select(Position);
            private static Pos2d Position(object value) => new Pos2d((int)NativeMap14SharedPrefabs.Get(value, "X"),
                (int)NativeMap14SharedPrefabs.Get(value, "Y"));
        }

        private sealed class NativeSpawnCharacter : IStorySpawnCharacter
        {
            public Pos2d GridPos { get; set; }
            public IStorySpawnGrid OriginalGrid { get; set; }
            public bool FlipX { get; set; }
        }

        private IEnumerator AddNativeStoryNpcAroundPlayer(Map10RuntimeStoryNode node)
        {
            var resume = storyResume;
            // All selected island nodes have literal inputs. Reject an unbound
            // connection instead of silently replacing its original value.
            foreach (string input in new[] { "EntityClassId", "Range", "Movable", "ThirdEntity", "SourceEntity", "TargetEntity" })
                if (StoryNext(node, input) > 0) throw new InvalidOperationException("Bind the original NPC input: " + input);
            var fields = JsonUtility.FromJson<NativeNpcAroundFields>(node.sourceJson);
            yield return EnsureNativeStoryNpcs();
            var existing = nativeStoryNpcs.MyContainer.MyClientStoryNPCEntityHandler.GetClientEntity(node.entityClassId);
            if (fields.IsTryGetInMap != 0 && existing)
            {
                storyEntities.Add(node.id, existing.gameObject); storyEntityClasses.Add(node.id, node.entityClassId);
                if (storyRunning) resume(StoryNext(node, "Exit"));
                yield break;
            }

            var shared = mainlineSharedWorld.Assemblies;
            var posType = shared.CommonType("Pos2d");
            var character = mainlineSharedWorld.ClientCharacter;
            object Component(string name) => character.GetType().GetMethod("GetComponent", new[] { typeof(Type) })
                .Invoke(character, new[] { shared.CommonType(name) });
            var grid = new NativeSpawnGrid(Component("GridTransformComponent"));
            int mask = (int)NativeMap14SharedPrefabs.Get(Component("GridMoverComponent"), "MoveMask");
            var candidates = (IList)Activator.CreateInstance(typeof(List<>).MakeGenericType(posType));
            var args = new object[] { Activator.CreateInstance(posType, navigation.currentGrid.X, navigation.currentGrid.Y), fields.Range, mask, candidates };
            mainlineSharedWorld.Root.Ground.GetType().GetMethod("GetCanStandPosInRange").Invoke(mainlineSharedWorld.Root.Ground, args);
            var positions = ((IEnumerable)args[3]).Cast<object>().Select(value =>
                new Pos2d((int)NativeMap14SharedPrefabs.Get(value, "X"), (int)NativeMap14SharedPrefabs.Get(value, "Y"))).ToList();
            // StoryUtils.GetClientCreateEntitiesPos visits ordinary then
            // exclusive entities and only excludes roots with MapEntityTag.
            foreach (var actor in nativeStoryNpcs.MyContainer.MyClientEntityHandler.ClientEntities.Values
                .Concat(nativeStoryNpcs.MyContainer.MyClientStoryNPCEntityHandler.ClientEntities.Values))
                if (actor && actor.TryGetComponent<MapEntityTag>(out _)) positions.Remove(actor.myGridTransform.GetClientGrid());
            var source = new NativeSpawnCharacter { GridPos = new Pos2d(navigation.currentGrid.X, navigation.currentGrid.Y),
                OriginalGrid = grid, FlipX = avatar.transform.localScale.x == -1f };
            Pos2d target = default; Direction direction = Direction.Left;
            if (!new MapEntityAroundPlayerPosition().GeneralEntityPosition(positions, source, fields.Range, null, ref target, ref direction))
            {
                if (storyRunning) resume(StoryNext(node, "Exit"));
                yield break;
            }
            nativeStoryNpcs.MyContainer.MyClientStoryNPCEntityHandler.RemoveClientEntity(node.entityClassId, null);
            yield return AddNativeStoryNpc(node, new Vector2(target.X, target.Y), direction == Direction.Left ? 1 : 0, false);
            var entity = storyEntities[node.id];
            var select = NativeNpcPlayable(fields.StoryPlayable);
            var proxy = NativeNpcStoryProxy();
            try
            {
                if (select.Type != EStoryPlayableSelectType.None)
                {
                    var playable = proxy.PlayPlayable(select.Load(proxy), entity, entity);
                    if (playable && fields.PlayableDura > 0) playable.SetAutoStopCountDown(fields.PlayableDura);
                    if (playable && fields.IsWaitPlayableStop != 0)
                        while (storyRunning && playable && playable.myStatus != Zjcs.Official.StoryPlayables.MyPlayable.PlayableStatus.Stop) yield return null;
                }
            }
            finally { select.UnLoad(); }
            if (storyRunning) resume(StoryNext(node, "Exit"));
        }

        private IEnumerator RemoveNativeExclusiveStoryNpcs(Map10RuntimeStoryNode node)
        {
            var resume = storyResume;
            var fields = JObject.Parse(node.sourceJson);
            var entries = new List<StoryEntityPlayablePair>();
            foreach (var item in (JArray)fields["RemoveEntities"])
                entries.Add(new StoryEntityPlayablePair { EntityClassId = (int)item["EntityClassId"],
                    StoryPlayableSelect = NativeNpcPlayable(item["StoryPlayableSelect"].ToObject<NativeMovePlayable>()) });
            var removal = new ExclusiveNpcRemoval { MapRootManagerProxy = nativeStoryNpcs, mStoryHandleProxy = NativeNpcStoryProxy(),
                HasMap = () => nativeStoryNpcs != null && !nativeStoryNpcs.Destroying,
                RemoveEntities = entries, PlayableDura = (float?)fields["PlayableDura"] ?? -1 };
            nativeStoryRemovalCancellation ??= new CancellationTokenSource();
            var token = nativeStoryRemovalCancellation.Token;
            try
            {
                var task = removal.Play(token);
                while (task.Status == UniTaskStatus.Pending) yield return null;
                task.GetAwaiter().GetResult();
            }
            finally { removal.OnEnd(); if (token.IsCancellationRequested) removal.CleanWhileStoryAllEnd(); }
            var classes = new HashSet<int>(entries.Select(entry => entry.EntityClassId));
            foreach (int id in storyEntityClasses.Where(pair => classes.Contains(pair.Value)).Select(pair => pair.Key).ToArray())
            { storyEntityClasses.Remove(id); storyEntities.Remove(id); }
            if (storyRunning) resume(StoryNext(node, "Exit"));
        }
    }
}
