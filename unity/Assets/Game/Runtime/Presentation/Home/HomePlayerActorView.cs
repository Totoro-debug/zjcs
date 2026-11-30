using System;
using System.IO;
using Newtonsoft.Json.Linq;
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

    public sealed class HomePlayerActorView : IDisposable
    {
        private GameObject actor;
        private bool disposed;
        private readonly HomeSceneView scene;
        private JObject actionSource;
        private HomeForcedStoryActionPlayer storyActions;
        private OfflineProfessionBattlePlayerResources nativeResources;
        private OfflineProfessionBattlePlayerResources.HomePlayer nativePlayer;
        private OfflineMainlineProgressSession profile;

        public Transform Transform => actor == null ? null : actor.transform;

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
                sorting.sortingLayerName = "Default";
                sorting.sortingOrder = scene.GetNextSortingOrder(runtime.sorting_layer, runtime.sorting_order);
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

        public void PlayStoryBehaviour(string behaviour)
        {
            if (disposed) throw new ObjectDisposedException(nameof(HomePlayerActorView));
            actionSource ??= HomeForcedStoryActionPlayer.LoadSources("Home/forced-story-actions", "Home/Decoration/actor-actions");
            storyActions ??= new HomeForcedStoryActionPlayer(actionSource, ExecuteStoryAction);
            storyActions.Force("Player", behaviour);
            nativePlayer.Actor.FlushTrigger();
        }

        public void FinishForcedBehaviour(string behaviour)
        {
            if (disposed) throw new ObjectDisposedException(nameof(HomePlayerActorView));
            storyActions?.ForceFinish(behaviour);
        }

        public void Tick(float unscaledDeltaTime)
        {
            if (disposed) return;
            nativeResources.Update();
            storyActions?.Tick(unscaledDeltaTime);
            nativePlayer.Actor.FlushTrigger();
        }

        private void ExecuteStoryAction(JObject command)
        {
            switch ((string)command["_type"])
            {
                case "ActionSnapToAnchorNode":
                    JObject anchor = actionSource["anchors"]?[(string)command["AnchorId"]] as JObject
                        ?? throw new InvalidDataException("Original Home player anchor is missing.");
                    JToken point = anchor["LocalPosition"];
                    actor.transform.localPosition = new Vector3((float)point["x"], (float)point["y"], (float)point["z"]);
                    ApplyStorySorting(anchor["Sorting"]);
                    break;
                case "ActionApplyRenderPresetNode":
                    ApplyStorySorting(actionSource["renderPresets"]?[(string)command["PresetId"]]);
                    break;
                case "ActionPlayOverrideClipNode":
                    nativePlayer.Actor.PlayMotion((string)command["_clipName"]);
                    break;
                case "ActionSetDirectionNode":
                    // HomeActorMoveRuntime.SetDirection operates on ActorTransform.
                    Vector3 scale = actor.transform.localScale;
                    float width = Mathf.Abs(scale.x);
                    scale.x = (int)command["Direction"] == 0 ? -width : width;
                    actor.transform.localScale = scale;
                    break;
                default:
                    throw new NotSupportedException("Original Home player action is not bound: " + (string)command["_type"]);
            }
        }

        private void ApplyStorySorting(JToken sorting)
        {
            string layer = (string)sorting?["SortingLayerName"];
            int? originalLayer = (int?)actionSource["sortingLayers"]?[layer ?? string.Empty];
            if (!originalLayer.HasValue) throw new InvalidDataException("Original Home player sorting layer is missing: " + layer);
            var group = actor.GetComponent<SortingGroup>();
            group.sortingLayerName = "Default";
            group.sortingOrder = scene.GetNextSortingOrder(originalLayer.Value, (int)sorting["SortingOrder"]);
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            nativePlayer?.Dispose();
            nativePlayer = null;
            nativeResources?.Dispose();
            nativeResources = null;
            actor = null;
        }
    }
}
