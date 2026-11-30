using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.BattleSkillPlayables;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityViews;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.World.NativeTerrain.Common;

// The status dictionary and entity lookup are explicit shared-state boundaries.
// Selection, fallbacks and playable enumeration run the migrated official view.
public static class CurrentPlayableOverrideValidation
{
    sealed class Data : ECViewEntityData
    {
        public int Type;
        public object Component;
        public override int ClassId => Type;
        public override EcEntityIdentifier Id => new EcEntityIdentifier(1, Type);
        public override T GetComponent<T>() => Component is T value ? value : default;
    }
    sealed class Info : FightSkillComponentInfo
    {
        public override bool FlipSource => false;
        public override bool IsEntityTargetType() => true;
    }
    sealed class Skill : FightSkillComponent
    {
        public override EcEntityIdentifier SrcEntityId => new EcEntityIdentifier(1, 1);
        public override EcEntityIdentifier TargetId => default;
        public override Pos2d TargetPos => default;
        public override int SkillSlot => 0;
        public override bool Interrupted => false;
        public override ECViewEntityData Entity => null;
        public override FightSkillComponentInfo Info => new Info();
    }
    sealed class Status : FightHitSourceStatus
    {
        public int Stack;
        public override ECViewEntityData Entity { get; } = new Data { Type = 24183 };
        public override int StackedCount => Stack;
    }
    sealed class Agent : FightHitSourceStatusAgent
    {
        public override IDictionary<int, int> StatusToShareStack { get; } = new Dictionary<int, int>();
        public override IDictionary<EcEntityIdentifier, FightHitSourceStatus> ApplyStatusDict { get; } =
            new Dictionary<EcEntityIdentifier, FightHitSourceStatus>();
    }
    sealed class Services : IFightSkillViewServices, IFightPlayableOverrideStatusServices
    {
        public MyEntity Source;
        public Agent Agent;
        public MyEntity GetEntity(EcEntityIdentifier id) => Source;
        public Vector3 GridToPos(Pos2d pos) => Vector3.zero;
        public FightHitSourceStatusAgent GetSourceStatusAgent(MyEntity source) => Agent;
    }
    static void Set(object target, string name, object value) => target.GetType().GetField(name,
        BindingFlags.Instance | BindingFlags.NonPublic).SetValue(target, value);
    public static void Run()
    {
        var root = new GameObject("Current override validation boundary");
        try
        {
            var origin = new GameObject("Origin"); origin.transform.SetParent(root.transform);
            var zero = new GameObject("Zero"); zero.transform.SetParent(root.transform);
            var one = new GameObject("One"); one.transform.SetParent(root.transform);
            var source = root.AddComponent<MyEntity>();
            var services = new Services { Source = source, Agent = new Agent() };
            var view = new ECPlayableOverrideView { ViewServices = services, StatusServices = services };
            var infos = new List<PlayableOverrideInfo> { new PlayableOverrideInfo {
                Tag = "myPlayablePrefab", Playables = new List<GameObject> { zero, one, null } } };
            Set(view, "mStatusId", 24183); Set(view, "mHost", new SkillPlayableOverrideHost());
            Set(view, "mOverrideInfos", infos);
            ((IECView)view).Load(new Data { Component = new Skill() }, false);
            int checks = 0;
            void Expect(GameObject expected, string tag = "myPlayablePrefab")
            { if (view.Resolve(tag, origin) != expected) throw new Exception("Current override branch " + checks); checks++; }
            Expect(origin); // Missing status.
            var status = new Status(); var id = new EcEntityIdentifier(1, 3);
            services.Agent.ApplyStatusDict.Add(id, status);
            Expect(zero); status.Stack = 1; Expect(one);
            status.Stack = 2; Expect(origin); status.Stack = 100; Expect(origin);
            infos[0].Playables[2] = one; Expect(one);
            status.Stack = -1; Expect(origin);
            status.Stack = 1; Expect(origin, "unknown");
            services.Source = null; Expect(origin); services.Source = source;
            services.Agent = null; Expect(origin); services.Agent = new Agent();
            services.Agent.ApplyStatusDict.Add(id, status);
            Set(view, "mStatusId", 0); Expect(origin); Set(view, "mStatusId", 24183);
            Set(view, "mHost", null); Expect(origin); Set(view, "mHost", new SkillPlayableOverrideHost());
            infos.Insert(0, new PlayableOverrideInfo { Tag = "myPlayablePrefab", Playables = new List<GameObject> { zero } });
            Expect(zero); // First matching tag wins.
            var playables = new HashSet<GameObject>(); view.TryGetPlayables(ref playables);
            if (!playables.SetEquals(new[] { zero, one })) throw new Exception("Current override enumeration"); checks++;
            foreach (string tag in new[] { "myPlayablePrefab", "UpPlayablePrefab", "DownPlayablePrefab", "LeftPlayablePrefab", "RightPlayablePrefab" })
                if (!new SkillPlayableOverrideHost().SupportsTag(tag)) throw new Exception("Current host tag");
            ((IECView)view).Unload();
            File.WriteAllText(Path.GetFullPath(Path.Combine(Application.dataPath, "../../playable-override-result.json")),
                "{\"passed\":true,\"checks\":" + checks + "}");
            Debug.Log("Current playable override branches passed: " + checks);
            EditorApplication.Exit(0);
        }
        catch (Exception error) { Debug.LogException(error); EditorApplication.Exit(1); }
        finally { UnityEngine.Object.DestroyImmediate(root); }
    }
}
