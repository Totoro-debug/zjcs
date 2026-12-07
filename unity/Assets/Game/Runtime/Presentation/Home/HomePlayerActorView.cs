using System;
using System.IO;
using Zjcs.Official.HomeActorGraphs;
using Zjcs.Official.HomeEntityBindings;
using Zjcs.Official.HomeUI;
using Sex = Zjcs.Official.ProfessionUI.Sex;
using UnityEngine;
using UnityEngine.Rendering;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;

namespace Zjcs.Presentation.Home
{
    [Serializable]
    public sealed class HomePlayerRuntimeData
    {
        public float[] position;
        public float[] scale;
        public float rotation_z;
        public string sorting_layer_name;
        public int sorting_layer;
        public int sorting_order;
        public string animation;
    }

    public sealed class HomePlayerActorView : IDisposable, IHomePlayerGraphView
    {
        private GameObject actor;
        private bool disposed;
        private readonly HomeSceneView scene;
        private HomePlayerGraphRuntime graphRuntime;
        private IDisposable animatorRegistration;
        private OfflineProfessionBattlePlayerResources nativeResources;
        private OfflineProfessionBattlePlayerResources.HomePlayer nativePlayer;
        private OfflineMainlineProgressSession profile;

        public Transform Transform => actor == null ? null : actor.transform;
        public GameObject GameObject => actor;
        public HomePlayerGraphHost GraphHost => graphRuntime?.Host;
        internal string CurrentPlayerBehaviour => graphRuntime?.CurrentPlayerBehaviour;

        public HomePlayerActorView(HomeSceneView scene, string runtimePath, string slotId, string savesRoot)
        {
            if (scene == null) throw new ArgumentNullException(nameof(scene));
            this.scene = scene;
            HomePlayerRuntimeData runtime = JsonUtility.FromJson<HomePlayerRuntimeData>(File.ReadAllText(runtimePath));
            if (runtime?.position == null || runtime.position.Length != 3
                || runtime.scale == null || runtime.scale.Length != 3
                || runtime.sorting_layer_name != "Mansion_Front01" || runtime.animation != "home/idle_01")
                throw new InvalidDataException("Official home player runtime data is missing or unsupported.");
            try
            {
                profile = OfflineMainlineProgressSession.OpenCharacter(new ProfileSlotCatalog(savesRoot), slotId);
                if (!profile.Save.Player.CharacterCreated)
                    throw new InvalidOperationException("Create the character before entering its original Home.");
                var characterCatalog = OfficialCharacterAssetCatalog.LoadDefault().Load();
                nativeResources = new OfflineProfessionBattlePlayerResources();
                nativePlayer = nativeResources.CreateHome(scene.Root.transform, 10001, ReadPlayer,
                    item => characterCatalog.ItemType(item));
                actor = nativePlayer.Actor.Root;
                actor.name = "HomePlayer";
                actor.transform.SetParent(scene.Root.transform, false);
                actor.transform.localPosition = new Vector3(runtime.position[0], runtime.position[1], runtime.position[2]);
                actor.transform.localScale = new Vector3(runtime.scale[0], runtime.scale[1], runtime.scale[2]);
                actor.transform.localRotation = Quaternion.Euler(0f, 0f, runtime.rotation_z);
                var sorting = actor.GetComponent<SortingGroup>();
                if (sorting == null) sorting = actor.AddComponent<SortingGroup>();
                sorting.sortingLayerName = runtime.sorting_layer_name;
                sorting.sortingOrder = runtime.sorting_order;
            }
            catch
            {
                nativePlayer?.Dispose();
                nativeResources?.Dispose();
                throw;
            }
        }

        private OfflinePlayerProgress ReadPlayer()
        {
            profile.Reload();
            return profile.Save.Player;
        }

        public void RefreshAppearance()
        {
            if (disposed) throw new ObjectDisposedException(nameof(HomePlayerActorView));
            nativePlayer.RefreshAppearance();
        }

        public void InitializeGraph(HomeEnvironmentView environment, IHomeEntityDataAgent entities,
            Func<string> groundName, Func<EFurniture, bool> furniture, Func<bool> limited,
            Action<Zjcs.Official.HomeFurniture.ActionEventData> publish,
            Action<string, Zjcs.Official.HomeModelEnvironment.BehaviourActTiming, bool> notify,
            Func<Animator, IDisposable> registerAnimator)
        {
            if (graphRuntime != null) throw new InvalidOperationException("Original Home player graph is already initialized.");
            animatorRegistration = registerAnimator(nativePlayer.Actor.Animator);
            try
            {
                graphRuntime = new HomePlayerGraphRuntime(this, environment, entities, groundName,
                    () => (Sex)ReadPlayer().Wardrobe.Sex, ReadBaseProfession, furniture, limited, publish, notify, null);
            }
            catch { animatorRegistration.Dispose(); animatorRegistration = null; throw; }
        }
        public void RefreshGraphBindings() => graphRuntime?.RefreshBindings();
        private Zjcs.Official.ProfessionUI.Profession ReadBaseProfession()
        {
            nativePlayer.Appearance.Refresh(Zjcs.Official.ProfessionUI.AppearanceOperateSource.Normal, false);
            return (Zjcs.Official.ProfessionUI.Profession)nativePlayer.Appearance.GetBaseProfession(nativePlayer.Appearance.Profession);
        }
        public void PlayStoryBehaviour(string behaviour)
        {
            if (disposed) throw new ObjectDisposedException(nameof(HomePlayerActorView));
            if (graphRuntime == null || !graphRuntime.Host.ForceBehaviour(behaviour))
                throw new InvalidOperationException("Original Home player behaviour could not start: " + behaviour);
        }
        public void FinishForcedBehaviour(string behaviour)
        {
            if (disposed) throw new ObjectDisposedException(nameof(HomePlayerActorView));
            graphRuntime?.Host.FinishForcedBehaviour(behaviour);
        }
        public void Tick(float unscaledDeltaTime)
        {
            if (disposed) return;
            nativeResources.Update(); graphRuntime?.Tick();
        }
        public bool TryPlayAnimation(string trigger) => nativePlayer.Actor.TryPlayAnimation(trigger);
        public bool TryPlayClip(AnimationClip clip) => nativePlayer.Actor.TryPlayClip(clip);
        public void FlushTrigger() => nativePlayer.Actor.FlushTrigger();
        public bool TrySetFadeAlpha(float alpha)
        {
            var skeleton = nativePlayer.Actor.Renderer.State;
            if (skeleton == null) return false;
            skeleton.A = alpha;
            return true;
        }
        public bool SetSleepClothAppearance(bool isWear) => nativePlayer.SetSleepClothAppearance(isWear);
        public bool IsWearingSleepCloth() => nativePlayer.IsWearingSleepCloth();

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            graphRuntime?.Dispose(); graphRuntime = null;
            animatorRegistration?.Dispose(); animatorRegistration = null;
            nativePlayer?.Dispose();
            nativePlayer = null;
            nativeResources?.Dispose();
            nativeResources = null;
            actor = null;
        }
    }
}
