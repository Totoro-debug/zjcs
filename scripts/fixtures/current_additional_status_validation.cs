using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Combat.Official;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityActions;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.BattleStatusPlayables;
using Zjcs.Official.StoryPlayableManager;
using Zjcs.Offline.World.NativeMap14EntityLifecycle;

namespace Zjcs.Editor
{
    public static partial class OfficialBattleStatusPlayableAcceptance
    {
        private sealed class CurrentAdditionalStatusContainer : MyContainer, IEntityContainerLocalPosition
        {
            public override IECViewMapRootLifetime Container => throw new NotSupportedException();
            public override MyEntity MyRootEntity => throw new NotSupportedException();
            public override ILogger Logger => Debug.unityLogger;
            public Vector3 ToLocalPos(Vector3 position) => transform.InverseTransformPoint(position);
        }
        private sealed class CurrentAdditionalStatusData : ECViewEntityData
        {
            public int Type;
            public IFightStatusPlayableState State;
            private readonly CurrentAdditionalStatusAction action = new CurrentAdditionalStatusAction();
            public override int ClassId => Type;
            public override EcEntityIdentifier Id => new EcEntityIdentifier(1, Type);
            public override T GetComponent<T>() => State is T value ? value : action is T component ? component : default;
        }
        private sealed class CurrentAdditionalStatusAction : ActionComponentData
        {
            public override EcEntityIdentifier ApplyId => new EcEntityIdentifier(1, 1);
            public override object ComponentInfo => null;
        }
        private sealed class CurrentAdditionalStatusLookup : IMyActionEntityLookup
        {
            public MyEntity Owner;
            public MyEntity GetEntity(EcEntityIdentifier id) => Owner;
        }
        private sealed class CurrentAdditionalStatusContext : IFightStatusPlayableContext, ICurrentFightStatusPlayableContext
        {
            public IFightStatusPlayableState State { get; set; }
            public GameObject Owner { get; set; }
            public GameObject Creator { get; set; }
            public GameObject Master { get; set; }
            public MyFightStatusAgent Agent { get; set; }
            public int? ShareId => null;
            public bool HasIcon => true;
            public ICurrentFightStatusPlayableView CurrentPlayableView { get; set; }
        }
        private sealed class CurrentAdditionalStatusServices : IServiceProvider, IECViewInjection
        {
            public IMyPlayableManager Manager;
            public object GetService(Type type) => null;
            public void Inject(object value)
            {
                if (value is ECFightStatusPlayableView view) view.MyPlayableManager = Manager;
            }
        }
        private sealed partial class Scope
        {
            public IEnumerator CurrentAdditionalStatusSteps()
            {
                var text = Resources.Load<TextAsset>("Combat/additional-statuses");
                Require(text && text.text.Contains("911_156995"), "Current additional status catalog source is wrong.");
                var entries = JsonUtility.FromJson<OrbitCatalog>(text.text).graphs;
                Require(entries.Length == 1 && entries[0].id == 25035, "Grid catalog scope changed.");
                foreach (var prefab in Resources.LoadAll<GameObject>("Combat/AdditionalStatuses"))
                    Require(prefab.GetComponentsInChildren<Component>(true).All(value => value != null), "Missing component: " + prefab.name);
                sourceA.AddComponent<MyEntity>(); sourceB.AddComponent<MyEntity>();
                var agent = sourceA.AddComponent<MyFightStatusAgent>();
                var container = root.AddComponent<CurrentAdditionalStatusContainer>();
                var services = new CurrentAdditionalStatusServices { Manager = manager };
                var previousSound = OfficialWwiseEvent.Host;
                OfficialWwiseEvent.Host = new BurnSound();
                int rendered = 0;
                try
                {
                    foreach (var entry in entries.Where(row => row.id >= 10000))
                    {
                        var prefab = Resources.Load<GameObject>(entry.resource);
                        Require(prefab && prefab.GetComponentsInChildren<Transform>(true).Length == 2, "Current status hierarchy differs: " + entry.id);
                        var saved = new FightBattleUnitState { Id = 1 };
                        saved.Statuses.Add(new FightBattleStatusState { StackCount = 1, IsOpenStack = true, MaxStackedCount = 100 });
                        string snapshot = JsonUtility.ToJson(saved);
                        string snapshotPath = System.IO.Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "additional-status-checkpoint.json");
                        System.IO.File.WriteAllText(snapshotPath, snapshot);
                        for (int pass = 0; pass < 2; pass++)
                        {
                            var owner = pass == 0 ? saved : JsonUtility.FromJson<FightBattleUnitState>(System.IO.File.ReadAllText(snapshotPath));
                            Require(JsonUtility.ToJson(owner) == snapshot, "Status snapshot did not round trip.");
                            var state = new State(owner, owner.Statuses[0]); state.ObserveExecutorStep();
                            var staging = new GameObject("Current additional status inactive staging");
                            staging.transform.SetParent(root.transform, false); staging.SetActive(false);
                            var instance = UnityEngine.Object.Instantiate(prefab, staging.transform, false);
                            var entity = instance.GetComponent<MyEntity>();
                            var shell = instance.GetComponent<MyFightStatus>();
                            var driver = instance.GetComponentInChildren<ECViewDriver>(true);
                            var view = driver ? driver.GetView<ECFightStatusPlayableView>() : null;
                            Require(entity && shell && driver && view != null, "Current managed view failed to deserialize: " + entry.id);
                            var declared = new HashSet<GameObject>(); view.TryGetPlayables(ref declared);
                            // The complete current native record has five null playable fields
                            // and an empty stack map; it must not create an effect.
                            Require(declared.Count == 0, "Current graph reference is missing.");
                            instance.AddComponent<NativeMyEntityBinding>();
                            driver.ServiceProvider = services;
                            driver.ClientVisibilitySupporterFactory = new ConstantClientVisibilitySupporterFactory();
                            shell.Bind(new CurrentAdditionalStatusContext { State = state, Owner = sourceA, Creator = sourceB,
                                Master = sourceB, Agent = agent, CurrentPlayableView = view }, manager);
                            foreach (var action in instance.GetComponentsInChildren<MyAction>(true))
                            {
                                action.EntityLookup = new CurrentAdditionalStatusLookup { Owner = sourceA.GetComponent<MyEntity>() };
                                action.mMyPlayableManager = manager; action.mMyPlayableCenter = center;
                            }
                            entity.Bind(container, new CurrentAdditionalStatusData { Type = entry.id, State = state }, pass == 0);
                            staging.SetActive(true);
                            shell.OnStart(pass == 0); entity.MyStart();
                            Require(agent.MyStatuses.Contains(shell) && state.Listeners > 0, "Current view failed to register: " + entry.id);
                            for (int frame = 0; frame < 40; frame++) { yield return null; Flush(); camera.Render(); }
                            var particles = root.GetComponentsInChildren<ParticleSystem>().Where(value => value.gameObject.activeInHierarchy).ToArray();
                            foreach (var particle in particles) particle.Simulate(.4f, false, true, true);
                            // Several native fire graphs use SpriteRenderer
                            // animation rather than ParticleSystem renderers.
                            var renderers = root.GetComponentsInChildren<Renderer>()
                                .Where(value => value.enabled && value.gameObject.activeInHierarchy).ToArray();
                            if (renderers.Length > 0)
                            {
                                Bounds bounds = renderers[0].bounds;
                                foreach (var renderer in renderers) bounds.Encapsulate(renderer.bounds);
                                camera.transform.position = bounds.center - new Vector3(0, 0, 10);
                                camera.orthographicSize = Mathf.Max(bounds.size.x, bounds.size.y) * .65f + .2f;
                                Capture("current-grid-" + entry.id + "-" + pass); rendered++;
                            }
                            Capture("current-additional-status-" + entry.id + "-" + pass, false);
                            state.Stack(2); state.Invoke(); state.Forbid(2, true); Flush();
                            state.Forbid(2, false); yield return null; Flush();
                            shell.OnEnd(); entity.End(null); entity.Remove(null);
                            for (int frame = 0; frame < 10; frame++) { yield return null; Flush(); }
                            Require(state.Listeners == 0 && !agent.MyStatuses.Contains(shell) && burnDeaths.Count == 0,
                                "Current additional status lifecycle leaked subscriptions: " + entry.id);
                            manager.RemoveAllPlayable(true); center.RemoveAll();
                            UnityEngine.Object.Destroy(staging); yield return null;
                        }
                        Debug.Log("[Current additional status] fresh/JSON restore passed " + entry.id);
                    }
                    Require(rendered == 0, "The native status has no visual prefab; no renderer should be created.");
                    System.IO.File.WriteAllText(System.IO.Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),
                        "current-additional-status-result.json"), "{\"passed\":true,\"statuses\":1,\"lifecyclePasses\":2,\"rasters\":" + rendered + "}");
                }
                finally { OfficialWwiseEvent.Host = previousSound; }
            }
        }
    }
}
