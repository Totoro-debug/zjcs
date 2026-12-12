#if UNITY_EDITOR || DEVELOPMENT_BUILD || ZJCS_MAINLINE_MODULE_VALIDATION
using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Offline.World;
using Zjcs.Official.World.Map13MiniMap;
using Zjcs.Official.WorldUI;
using Zjcs.Presentation.Character;
using Zjcs.Presentation.CharacterCreation;

namespace Zjcs.Presentation.World
{
    /// <summary>Isolated regression of the shared modules in both Play Mode and a Windows development Player.</summary>
    [UnityEngine.Scripting.Preserve]
    public sealed partial class OfficialMainlineMapModuleProbe : MonoBehaviour
    {
        public const string Argument = "-verify-mainline-modules";
        private OfficialMainlineMapRuntime runtime;
        private string output, root, slot;
        private Action<bool> completed;
        private bool finished;
        private float deadline;
        private Transform canvasRoot;
        private int mapId;
        private bool escape;
        private OfficialWorldMapSession mapSession;
        private OfflineMainlineProgressSession observedProgress;
        private Vector2? press;
        private Vector3? worldPress;
        private bool mutedAudioSuspended;

        [UnityEngine.Scripting.Preserve]
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        private static void StartFromCommandLine()
        {
            string[] args = Environment.GetCommandLineArgs();
            int index = Array.IndexOf(args, Argument);
            if (index < 0) return;
            if (index + 1 >= args.Length) throw new ArgumentException(Argument + " requires an output directory.");
            StartVerification(args[index + 1], success =>
            {
#if UNITY_EDITOR
                UnityEditor.EditorApplication.isPlaying = false;
#else
                Application.Quit(success ? 0 : 1);
#endif
            });
        }

        public static void StartVerification(string outputDirectory, Action<bool> onCompleted)
        {
            AudioListener.volume = 0f;
            Application.runInBackground = true;
            var probe = new GameObject("SharedMainlineModuleProbe").AddComponent<OfficialMainlineMapModuleProbe>();
            DontDestroyOnLoad(probe.gameObject);
            probe.output = Path.GetFullPath(outputDirectory);
            probe.root = Path.Combine(probe.output, "isolated-profile");
            probe.completed = onCompleted;
            probe.deadline = Time.realtimeSinceStartup + (Environment.GetCommandLineArgs().Contains("-verify-map-gathering-countries")
                ? 1200f : Environment.GetCommandLineArgs().Contains("-verify-map-common-modules") ? 900f : 600f);
            Directory.CreateDirectory(probe.output);
            Application.logMessageReceived += probe.LogFailure;
            probe.StartCoroutine(probe.Guarded(probe.Verify()));
        }

        private void LogFailure(string message, string stack, LogType type)
        {
            if (finished || type != LogType.Exception && type != LogType.Error && type != LogType.Assert) return;
            File.WriteAllText(Path.Combine(output, "failed.txt"), message + Environment.NewLine + stack);
            Complete(false);
        }
        private void OnDestroy() => Application.logMessageReceived -= LogFailure;

        private void Update()
        {
            // Keep native event registration available while muted visual probes
            // pause mixing. Background import stalls must not starve audio voices.
            if (!mutedAudioSuspended && Environment.GetCommandLineArgs().Contains("-muteAudio"))
            {
                var engine = Type.GetType("AkSoundEngine, AK.Wwise.Unity.API", true);
                if ((bool)engine.GetMethod("IsInitialized").Invoke(null, null))
                {
                    var result = engine.GetMethod("Suspend", new[] { typeof(bool) }).Invoke(null, new object[] { false });
                    Require(result.ToString() == "AK_Success", "Muted visual validation suspends native audio mixing");
                    mutedAudioSuspended = true;
                }
            }
            observedProgress?.Reload();
            if (finished || Time.realtimeSinceStartup < deadline) return;
            File.WriteAllText(Path.Combine(output, "failed.txt"), "Shared map probe exceeded its validation deadline.");
            Complete(false);
        }

        private IEnumerator Guarded(IEnumerator sequence)
        {
            var stack = new Stack<IEnumerator>();
            stack.Push(sequence);
            while (stack.Count > 0)
            {
                if (finished) yield break;
                object next;
                try
                {
                    if (!stack.Peek().MoveNext()) { stack.Pop(); continue; }
                    next = stack.Peek().Current;
                }
                catch (Exception error)
                {
                    Debug.LogException(error);
                    File.WriteAllText(Path.Combine(output, "failed.txt"), error.ToString());
                    Complete(false);
                    yield break;
                }
                if (next is IEnumerator child) stack.Push(child);
                else yield return next;
            }
            if (finished) yield break;
            File.WriteAllText(Path.Combine(output, "passed.txt"),
                Environment.GetCommandLineArgs().Contains("-verify-story-playable-materials")
                    ? "Map16 original disappearance prefabs: 17 imported material shader bindings and rendered particle samples passed."
                : Environment.GetCommandLineArgs().Contains("-verify-map-common-modules")
                    ? "Common map modules: regions/levels/access, statues, mechanism state, mining, private/public gathering rewards/refresh, exploration UI and cold saves passed."
                : Environment.GetCommandLineArgs().Contains("-verify-map-gathering-countries")
                    ? "Map12/13/14 native gathering: public placement creation, configured rare variant, original reward, legal refresh cell and cold restore passed."
                : Environment.GetCommandLineArgs().Contains("-verify-map-statues-only")
                    ? "Shared hero statue: original pointer interaction, permanent property, public visit and cold restore passed."
                : Environment.GetCommandLineArgs().Contains("-verify-visibility-maps")
                    ? "Map10/14 original visibility/fog, pointer movement, exact disk cold restore and read-only visited-map snapshots passed."
                    : Environment.GetCommandLineArgs().Contains("-verify-exploration-only")
                    ? "Exploration pointer flow: native HUD, confirmation, probability/detail/history, token scrolling/selection/cost, guide chest reward without stamina, ten-times exploration and cold reload passed."
                    : Environment.GetCommandLineArgs().Contains("-verify-map15-only")
                    ? "Whale Island verified data binding, Map15 pointer navigation and cold reload, shared statue visit transaction and cold reload passed."
                    : Environment.GetCommandLineArgs().Contains("-verify-roadblocks-only")
                    ? "Map14 original roadblock display, property dialog, partner invitation, one-use completion, opened path and cold save restore passed."
                    : Environment.GetCommandLineArgs().Contains("-verify-fast-victory-only")
                    ? "Map11 power threshold, simulated map/battle pointers, configured monster rewards without stamina and cold save restore passed."
                    : "Map10/11 shared runtime: region conditions, pointer navigation, HUD, minimap tabs/filter, goddess activation, hero UI/permanent rewards/daily effects, stamina gathering/award animation/respawn, exploration, configured fast victory settlement and cold save reload passed.");
            Debug.Log("Shared mainline map modules passed: " + output);
            Complete(true);
        }

        public static void ValidateWhaleIslandStoryCondition()
        {
            const string tag = "金宝箱_鲸岛神龟";
            var evaluator = new Map13OfflinePlayerConditionEvaluator(Array.Empty<Map13RuntimePlayerCondition>(),
                _ => 0, _ => 0, _ => 0, _ => 0, (_, _) => 0, value => value == tag);
            bool Evaluate(string value, int not) => evaluator.Evaluate(
                "MapLogicEntityEndByTag", new Map13RuntimePlayerConditionData { Tag = value }, null, not);
            if (!Evaluate(tag, 0) || Evaluate(tag, 1) || Evaluate("another-tag", 0) || !Evaluate("another-tag", 1))
                throw new InvalidDataException("Shared mainline completed-tag story condition changed.");
        }

        public static void RunInteractionCatalogs()
        {
            for (int map = 10; map <= 15; map++)
            {
                var heroes = OfficialMainlineInteractionCatalog.Load(map).heroes;
                if (heroes.Length != 4) throw new InvalidDataException("Historical hero selection changed: " + map);
            }
            var catalog = OfficialMainlineInteractionCatalog.Load(16);
            int[] ids = catalog.heroes.Select(hero => hero.EntityClassId).ToArray();
            if (!ids.SequenceEqual(new[] { 6570, 6571, 6572, 6573, 6574, 6575 }))
                throw new InvalidDataException("Whale Island profile did not load all six original hero variants.");
            var regions = catalog.regions;
            if (regions.Length != 43 || regions.Any(region => region.MapClassId != 16))
                throw new InvalidDataException("Whale Island profile did not load its 43 original interaction regions.");
            foreach (object[] invalid in new[] {
                new object[] { "Map16/missing-interactions", 16, 43 },
                new object[] { "Map16/interactions", 13, 43 },
                new object[] { "Map16/interactions", 16, 42 } })
            {
                try { OfficialMainlineInteractionCatalog.Load((string)invalid[0], (int)invalid[1], (int)invalid[2]); }
                catch (InvalidDataException) { continue; }
                throw new InvalidDataException("The shared interaction loader accepted another source identity.");
            }
            Debug.Log("Shared interaction catalog validation passed: historical maps 10-15, six Whale Island heroes and source identity guards.");
        }

        private IEnumerator VerifyStoryPlayableMaterials()
        {
            var catalog = Resources.Load<Zjcs.Offline.World.NativeMap13.NativeMap13AssetCatalog>(
                "Map16/Native/native-story-playables-catalog");
            Require(catalog != null && catalog.Bindings.Length == 2, "Original Map16 playable bindings");
            var pipeline = Resources.Load<Zjcs.Presentation.Combat.OfficialBattleRenderPipelineAssets>(
                "Combat/OfficialBattleRenderPipelineAssets");
            Require(pipeline != null, "Original particle preview pipeline");
            Camera[] previousCameras = FindObjectsOfType<Camera>().Where(value => value.enabled).ToArray();
            foreach (Camera previous in previousCameras) previous.enabled = false;
            var preview = new GameObject("Original particle preview").AddComponent<Camera>();
            preview.orthographic = true;
            preview.clearFlags = CameraClearFlags.SolidColor;
            preview.backgroundColor = new Color(.15f, .18f, .2f);
            var materials = new HashSet<Material>();
            using (pipeline.Enter())
            try
            {
                foreach (var binding in catalog.Bindings)
                {
                    var prefab = catalog.Load<GameObject>(binding.OfficialPath);
                    var instance = Instantiate(prefab);
                    try
                    {
                        instance.SetActive(true);
                        var renderers = instance.GetComponentsInChildren<ParticleSystemRenderer>(true);
                        // The original renderer arrays also contain empty trail slots.
                        foreach (Material material in renderers.SelectMany(value => value.sharedMaterials).Where(value => value != null))
                        {
                            Require(material != null && material.shader != null && material.shader.isSupported
                                && material.shader.name == "Zjcs/Official/World/Map16/StoryPlayables/Noise_Mask_Pro",
                                "Original Map16 material shader resolves through ShaderImporter: "
                                + (material == null ? "null material" : material.name + " / "
                                    + (material.shader == null ? "null shader" : material.shader.name + " / supported=" + material.shader.isSupported)));
                            materials.Add(material);
                        }
                        // This is an isolated material raster sample, separate from
                        // the unfinished story graph's activation and actor binding.
                        var systems = instance.GetComponentsInChildren<ParticleSystem>(true);
                        foreach (var system in systems)
                        {
                            for (Transform node = system.transform; node != instance.transform; node = node.parent)
                                node.gameObject.SetActive(true);
                        }
                        int particles = 0;
                        for (int sample = 0; sample < 40 && particles == 0; sample++)
                            foreach (var system in systems)
                            {
                                system.Simulate(.05f, false, sample == 0, true);
                                system.Pause(false);
                                particles += system.particleCount;
                            }
                        Require(particles > 0, "Original disappearance prefab produces particles");
                        yield return null;
                        Bounds bounds = renderers[0].bounds;
                        foreach (var renderer in renderers) bounds.Encapsulate(renderer.bounds);
                        preview.transform.position = bounds.center + Vector3.back * 50f;
                        preview.orthographicSize = Mathf.Max(1f, bounds.extents.y, bounds.extents.x / preview.aspect) * 1.15f;
                        yield return Capture("map-16-" + prefab.name + "-materials.png");
                    }
                    finally { Destroy(instance); }
                    yield return null;
                }
                Require(materials.Count == 17, "All 17 original Map16 playable materials are bound");
            }
            finally
            {
                Destroy(preview.gameObject);
                foreach (Camera previous in previousCameras) if (previous != null) previous.enabled = true;
            }
        }

        private IEnumerator Verify()
        {
            WorldMapAssets whaleIsland = OfficialWorldMapAssetCatalog.LoadDefault().LoadMap(16);
            Require(whaleIsland.Definition.ClassId == 16 && whaleIsland.Definition.Entities.Length == 1021
                && whaleIsland.Definition.Navigation.Width == 140 && whaleIsland.Definition.Navigation.Height == 120
                && !OfficialMainlineMapProfile.Get(16).IsRuntimeEntryReady,
                "Load Whale Island's verified public data binding without opening its unfinished entry");
            yield return null;
            // Editor startup may already have mounted the normal opening screen.
            foreach (string name in new[] { "CharacterCreationFlow", "CharacterCreationCanvas" })
            {
                GameObject startup = GameObject.Find(name);
                if (startup != null) Destroy(startup);
            }
            yield return null;
            if (Environment.GetCommandLineArgs().Contains("-verify-story-playable-materials"))
            {
                yield return VerifyStoryPlayableMaterials();
                yield break;
            }
            if (EventSystem.current == null) new GameObject("ProbeInput", typeof(EventSystem), typeof(StandaloneInputModule));
            var canvas = new GameObject("ProbeCanvas", typeof(RectTransform), typeof(Canvas), typeof(CanvasScaler), typeof(GraphicRaycaster));
            canvas.GetComponent<Canvas>().renderMode = RenderMode.ScreenSpaceOverlay;
            var scaler = canvas.GetComponent<CanvasScaler>();
            scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            scaler.referenceResolution = new Vector2(1080, 1920);
            scaler.matchWidthOrHeight = .5f;
            var slots = new ProfileSlotCatalog(root);
            slot = slots.CreateSlot();
            bool roadblocksOnly = Environment.GetCommandLineArgs().Contains("-verify-roadblocks-only");
            bool gatheringCountries = Environment.GetCommandLineArgs().Contains("-verify-map-gathering-countries");
            var save = new OfflineMainlineSave { CreatedAtUnixSeconds = DateTimeOffset.UtcNow.ToUnixTimeSeconds() };
            save.Player.CharacterCreated = true;
            save.Player.CharacterName = "公共地图验证";
            save.Player.InitialWeaponType = 200;
            save.Player.Level = roadblocksOnly || gatheringCountries ? 200 : 31;
            save.Player.Experience = OfficialCharacterAssetCatalog.LoadDefault().Load().CumulativeLevelExperience[save.Player.Level];
            save.Player.Rank = save.Player.SubRank = save.Player.SeasonRank = 1;
            save.Player.SubRank = OfficialCharacterAssetCatalog.LoadDefault().Load().LevelLimits
                .Where(value => value.PlayerLevel >= save.Player.Level).Min(value => value.SubRank);
            save.Player.Wardrobe.Profession = 1;
            if (gatheringCountries) save.Player.UnlockedMapClassIds.AddRange(new[] { 12, 13, 14 });
            if (roadblocksOnly || gatheringCountries)
            {
                var assistance = Zjcs.Presentation.Combat.OfficialCombatAssetCatalog.LoadDefault()
                    .LoadNpcAssistance();
                save.Player.CharacterProperties.NpcFriendships = assistance.TeamInviteNpcClassIds()
                    .Distinct().Select(id => new OfflineNpcFriendship
                    {
                        NpcClassId = id,
                        Level = 10,
                        IsCollected = true
                    }).ToList();
                save.Player.Rank = save.Player.SeasonRank = OfficialCharacterAssetCatalog.LoadDefault()
                    .Load().RankOfSubRank(save.Player.SubRank);
            }
            save.Tasks.ClaimedMainlineTaskIds.AddRange(OfficialMainlineTaskCatalog.LoadDefault().OrderedTasks
                .Where(value => value.classId <= 1040).Select(value => value.classId));
            File.WriteAllText(slots.GetProgressPath(slot), JsonUtility.ToJson(save));
            var progress = OfflineMainlineProgressSession.OpenCharacter(slots, slot);
            var characterAssets = OfficialCharacterAssetCatalog.LoadDefault();
            OfflineCharacterProgressionService.Create(progress, new CharacterProgressionInputs(characterAssets.Load(),
                Zjcs.Offline.Equipment.OfficialEquipmentAssetCatalog.LoadDefault().Load(), characterAssets.LoadSkillRules()))
                .InitializeWardrobe("shared-map-probe-wardrobe");
            if (roadblocksOnly)
            {
                yield return VerifyRoadblocks(canvas.transform, slots);
                Destroy(canvas);
                yield break;
            }
            if (gatheringCountries)
            {
                yield return VerifyGatheringCountries(canvas.transform, progress);
                Destroy(canvas);
                yield break;
            }
            if (Environment.GetCommandLineArgs().Contains("-verify-map-statues-only"))
            {
                Open(11, canvas.transform);
                yield return WaitForMapReady();
                yield return VerifyHeroStatues();
                yield return ExitMap();
                Destroy(canvas);
                yield break;
            }
            if (Environment.GetCommandLineArgs().Contains("-verify-visibility-maps"))
            {
                yield return VerifyVisibilityMaps(canvas.transform, slots);
                Destroy(canvas);
                yield break;
            }
            if (Environment.GetCommandLineArgs().Contains("-verify-exploration-only"))
            {
                Open(11, canvas.transform);
                yield return new WaitForSecondsRealtime(1);
                progress = Progress;
                foreach (int region in new[] { 0, 1, 12 })
                {
                    progress.SetMapRegionProgress(11, region, 10000);
                    Require(progress.RecordGoddessActivated(11, region, "probe-explore-public-" + region).IsApplied,
                        "Public exploration region fixture");
                }
                yield return Reopen();
                yield return VerifyExploration();
                yield return ExitMap();
                yield return null;
                Open(11, canvas.transform);
                yield return new WaitForSecondsRealtime(1);
                Require(Progress.Save.World.Exploration.TotalCount == 12,
                    "Pointer exploration result survives a cold runtime reload");
                yield return Capture("map-11-explore-cold");
                yield return ExitMap();
                Destroy(canvas);
                yield break;
            }
            if (Environment.GetCommandLineArgs().Contains("-verify-fast-victory-only"))
            {
                // Finish the entry region to unlock region 1, leaving its
                // original private monsters present for the interaction test.
                foreach (int region in new[] { 0 })
                {
                    progress.SetMapRegionProgress(11, region, 10000);
                    progress.RecordGoddessActivated(11, region, "probe-fast-public-" + region);
                }
                Open(11, canvas.transform);
                yield return new WaitForSecondsRealtime(1);
                yield return VerifyFastVictory();
                yield return ExitMap();
                Destroy(canvas);
                yield break;
            }
            if (Environment.GetCommandLineArgs().Contains("-verify-map-tracking"))
            {
                yield return VerifyMapTracking(canvas.transform,slots);
                Destroy(canvas); yield break;
            }
            bool map15Only = Environment.GetCommandLineArgs().Contains("-verify-map15-only");
            if (!map15Only)
            {
                File.WriteAllText(Path.Combine(slots.GetSlotDirectory(slot), "map-10-save.json"),
                    JsonUtility.ToJson(new Map10LocalSave { slotId = slot, completedStories = new[] { "FirstEnterMap", "FirstBattle" } }));

                foreach (int id in new[] { 10, 11 })
                {
                    Open(id, canvas.transform);
                    yield return new WaitForSecondsRealtime(1);
                    var session = mapSession;
                    var policy = new OfficialMainlineRegionPolicy(session.Definition, OfficialMainlineMapProfile.Get(id));
                    var points = new Dictionary<int, int>();
                    var gate = policy.regionConfigs.Values.First(value => value.AccessibleConditionId == (id == 10 ? 1201 : 1205));
                    Require(!policy.IsAccessible(gate.Region, points, _ => 0), "Incomplete source region remains locked");
                    points[0] = policy.regionPointLimits[0];
                    Require(policy.IsAccessible(gate.Region, points, _ => 0), "Source region at 100% opens its dependent region");
                    if (id == 11)
                    {
                        var storyGate = policy.regionConfigs.Values.First(value => value.AccessibleConditionId == 4003);
                        Require(!policy.IsAccessible(storyGate.Region, points, _ => 0)
                            && policy.IsAccessible(storyGate.Region, points, key => key == "SenSenThanks" ? 1 : 0), "Story gate follows the pinned story count");
                    }
                    Require(SceneRoot("WorldCanvas").activeInHierarchy, "Map HUD mounted");
                    if (Environment.GetCommandLineArgs().Contains("-verify-map-common-modules")) yield return WaitForMapReady();
                    else yield return VerifyPointerMovement(session);
                    yield return Capture("map-" + id + "-hud");
                    yield return VerifyCommonGathering();
                    if (id == 11)
                    {
                        yield return VerifyCommonMechanism();
                        yield return VerifyNativeUi();
                        yield return VerifyHeroStatues();
                        yield return VerifyStaminaGathering();
                        yield return VerifyExploration();
                        yield return VerifyPublicGathering();
                        if (!Environment.GetCommandLineArgs().Contains("-verify-map-common-modules")) yield return VerifyFastVictory();
                    }
                    MapGridPoint position = Position;
                    int savedGoddesses = Progress.Save.World.ActivatedGoddessRegions.Count;
                    int savedShadows = runtime.GetComponentInChildren<OfficialMainlineRegionFog>()?.VisibleShadowCount ?? 0;
                    // Movement and interactions persist through the normal host lifecycle.
                    yield return ExitMap();
                    yield return null;
                    Open(id, canvas.transform);
                    Require(Position.Equals(position), "Map position survives a cold runtime reload");
                    if (id == 11)
                    {
                        Require(Progress.Save.World.ActivatedGoddessRegions.Count == savedGoddesses,
                            "Goddess activation survives a cold reload");
                        VerifyHeroMiniMapVisibility(true);
                        var restoredResources = FindObjectOfType<MiniMapResourcePointManager>();
                        Require(restoredResources.IsBoardActive(1), "Native resource selection restores on map entry");
                        // Original MapUIBase.Start initializes the board's region visibility.
                        yield return null;
                        Require(restoredResources.GetSelectResourcePointDatas(1, 0).Active,
                            "Native public resource area restores before reopening the minimap");
                        Require(runtime.GetComponentInChildren<OfficialMainlineRegionFog>().VisibleShadowCount == savedShadows,
                            "Cold map entry keeps the same public region shadows cleared");
                        yield return Capture("map-11-region-fog-cold");
                    }
                    yield return ExitMap();
                    yield return null;
                }
            }
            if (Environment.GetCommandLineArgs().Contains("-verify-map-common-modules"))
            {
                Destroy(canvas);
                yield break;
            }
            progress = OfflineMainlineProgressSession.OpenCharacter(slots, slot);
            Require(progress.SetPlayerProgress(save.Player.Level, 5, save.Player.SubRank,
                save.Player.MaxProfessionRank, save.Player.GuildName ?? string.Empty,
                map15Only ? progress.Save.Player.UnlockedMapClassIds
                    : progress.Save.Player.UnlockedMapClassIds.Concat(new[] { 15 })).IsApplied,
                "Map15 offline gate fixture");
            if (map15Only)
            {
                long preparedAt = DateTimeOffset.UtcNow.AddDays(-15).ToUnixTimeSeconds();
                Require(progress.StartMap15Preparation(preparedAt).IsApplied
                    && progress.GetMap15PreparationState().Unlocked, "The official tower preparation has finished");
                yield return VerifyMap15Transfer(canvas.transform, slots);
            }
            else
                Open(15, canvas.transform);
            yield return new WaitForSecondsRealtime(2);
            var map15Session = mapSession;
            Require(map15Session.Definition.ClassId == 15
                && map15Session.Definition.Navigation.Width == 25
                && map15Session.Definition.Navigation.Height == 30,
                "Map15 official definition and navigation are loaded");
            var map15Entities = runtime.GetComponentInChildren<OfficialMap10EntityView>();
            Require(map15Entities != null && map15Entities.EntityInfos.Count == 26,
                "Map15 official entity catalog is mounted");
            yield return VerifyPointerMovement(map15Session);
            yield return Capture("map-15-entry");
            MapGridPoint map15Position = Position;
            // Movement and interactions persist through the normal host lifecycle.
            yield return ExitMap();
            yield return null;
            Open(15, canvas.transform);
            Require(Position.Equals(map15Position),
                "Map15 position survives a cold runtime reload");
            yield return Capture("map-15-entry-cold");
            yield return ExitMap();
            yield return null;
            progress = OfflineMainlineProgressSession.OpenCharacter(slots, slot);
            string[] effectsBeforeVisit = progress.Save.Player.PendingStatueBattleEffects
                .Select(value => JsonUtility.ToJson(value)).ToArray();
            Require(progress.ApplyStatueVisit("20261025", "witch", 11, 2801, "probe-witch", -1f, new[] { 28500 },
                Array.Empty<OfflineItemStack>(), 1).IsApplied, "Witch visit transaction");
            Require(progress.ApplyStatueVisit("20261025", "hero", 10, 9002, "probe-hero", 0f, Array.Empty<int>(),
                Array.Empty<OfflineItemStack>(), 1).Status == ProgressionResultStatus.NotReady, "Hero and witch share one daily visit");
            progress = OfflineMainlineProgressSession.OpenCharacter(slots, slot);
            var effects = progress.Save.Player.PendingStatueBattleEffects;
            Require(progress.HasVisitedStatueOn("20261025") && effects.Count == effectsBeforeVisit.Length + 1
                && effects.Take(effectsBeforeVisit.Length).Select(value => JsonUtility.ToJson(value)).SequenceEqual(effectsBeforeVisit)
                && effects.Last().EventId == "probe-witch" && effects.Last().HpPercentChange == -1f
                && effects.Last().StatusEffectClassIds.SequenceEqual(new[] { 28500 }),
                "Daily visit and battle effects survive cold reload");
            Destroy(canvas);
        }

        private IEnumerator VerifyMap15Transfer(Transform canvas, ProfileSlotCatalog slots)
        {
            Open(14, canvas);
            yield return new WaitForSecondsRealtime(1);
            foreach (var region in mapSession.Definition.MaxRegionProgress)
                Progress.SetMapRegionProgress(14, region.Region, 10000);
            yield return Reopen();

            const int entranceId = 103;
            var entrance = Entity(entranceId);
            var center = new MapGridPoint(entrance.Grid[0], entrance.Grid[1]);
            var adjacent = new[] { new MapGridPoint(center.X - 1, center.Y), new MapGridPoint(center.X + 1, center.Y),
                new MapGridPoint(center.X, center.Y - 1), new MapGridPoint(center.X, center.Y + 1) }
                .First(mapSession.Movement.IsFit);
            int requested = 0;
            int closeCount = 0;
            yield return At(adjacent, source =>
            {
                closeCount++;
                requested = source.RequestedMapClassId;
            });
            yield return ClickEntity(entranceId);
            var dialog = SceneRoot("CostItemConfirmDialog")?.GetComponent<WorldCostItemConfirmDialog>();
            Require(dialog != null && dialog.ConfirmBtn.interactable,
                "Unlocked Map14 tower entrance opens its original confirmation");
            yield return Capture("map-14-tower-transfer");

            escape = true;
            yield return new WaitForSecondsRealtime(.5f);
            Require(runtime != null && runtime.IsOpen && dialog == null && closeCount == 0,
                "Escape closes the tower confirmation and leaves the source map open");
            yield return ClickEntity(entranceId);
            dialog = SceneRoot("CostItemConfirmDialog")?.GetComponent<WorldCostItemConfirmDialog>();
            Require(dialog != null, "The tower confirmation reopens after Escape");
            MapGridPoint sourcePosition = Position;
            yield return Click(dialog.ConfirmBtn);
            Require(runtime == null && requested == 15 && closeCount == 1,
                "The original tower confirmation requests Map15 exactly once");

            string sourcePath = Path.Combine(slots.GetSlotDirectory(slot), "map-14-save.json");
            var sourceSave = JsonUtility.FromJson<Map10LocalSave>(File.ReadAllText(sourcePath));
            Require(sourcePosition.Equals(new MapGridPoint(sourceSave.gridX, sourceSave.gridY)),
                "The transfer preserves the source map position");
            Open(requested, canvas);
        }

        private IEnumerator VerifyFastVictory()
        {
            const int level = 50;
            const int subRank = 5;
            var progress = Progress;
            var assets = OfficialCharacterAssetCatalog.LoadDefault();
            var character = assets.Load();
            int rank = character.RankOfSubRank(subRank);
            Require(progress.SetPlayerProgress(level, rank, subRank, progress.Save.Player.MaxProfessionRank,
                progress.Save.Player.GuildName ?? string.Empty,
                progress.Save.Player.UnlockedMapClassIds).IsApplied,
                "Isolated fast-victory profile meets the official level and rank gates");
            progress = Progress;
            var equipmentCatalog = Zjcs.Offline.Equipment.OfficialEquipmentAssetCatalog.LoadDefault().Load();
            int equipmentLevel = equipmentCatalog.Rows("system_level_limit")
                .Where(value => DataInt(value, "SubRank") == subRank && DataInt(value, "PlayerLevel") == level
                    && DataInt(value, "PlayerBlessLevel") == 0)
                .Select(value => DataInt(value, "EquipLevel")).DefaultIfEmpty(0).Max();
            Require(equipmentLevel > 0, "Current equipment rules provide a level cap for the test profile");
            ProgressionResult equipmentProfileResult = progress.ApplyCharacterMutationIfChanged(player =>
            {
                player.Wardrobe.Profession = 2;
                ConfigureFastVictoryEquipment(player, equipmentCatalog, rank, equipmentLevel);
                return true;
            }, "map11-fast-victory-profile-" + Guid.NewGuid().ToString("N"));
            Require(equipmentProfileResult.IsApplied,
                "Isolated fast-victory profile equips current official gear within its level and rank limits: "
                + equipmentProfileResult.Status + " " + equipmentProfileResult.Message);
            yield return Reopen();

            progress = Progress;
            var progression = OfflineCharacterProgressionService.Create(progress,
                new CharacterProgressionInputs(character,
                    equipmentCatalog,
                    assets.LoadSkillRules()));
            long combatRating = progression.EvaluateProps(DateTimeOffset.UtcNow.ToUnixTimeSeconds()).CombatRating;
            var catalog = OfficialMainlineInteractionCatalog.Load(11);
            var fastTemplate = catalog.stageFastTemplates.Single(value => value.EntityClassId == 5003
                && value.Component == "StageBehStageComponent");
            var entityView = runtime.GetComponentInChildren<OfficialMap10EntityView>();
            OfficialMap10EntityInfo stageInfo = null;
            OfficialMainlineInteractionRegion region = null;
            foreach (OfficialMainlineInteractionRegion candidate in catalog.regions
                .Where(value => value.MapClassId == 11 && value.GameFastType == 2
                    && value.FastStageCombatRating > 0 && value.SubRank <= subRank)
                .OrderBy(value => value.FastStageCombatRating).ThenBy(value => value.Region))
            {
                stageInfo = entityView.EntityInfos.FirstOrDefault(value => value.Active
                    && value.Region == candidate.Region && value.EntityClassId == fastTemplate.EntityClassId
                    && value.StageIds != null && value.StageIds.Length > 0
                    && value.StageBindings.Any(binding => binding.Component == "LoStageBehStageComponent")
                    && entityView.FindEntityObject(value.PlacementId) != null
                    && entityView.FindEntityObject(value.PlacementId).activeInHierarchy);
                if (stageInfo == null) continue;
                region = candidate;
                break;
            }
            Require(stageInfo != null && region != null,
                "Current Map11 data contains an unlocked fast-victory stage with a reachable rating gate");
            int stageId = stageInfo.StageIds.First(value => value > 0);
            int placementId = stageInfo.PlacementId;
            long combatThreshold = region.FastStageCombatRating;
            int rankSuppression = Zjcs.Offline.HomeTaskUI.OfflineHomeTaskMapData.LoadDefault().CalcRankSuppression(
                (Zjcs.Official.HomeTaskUI.SubRank)subRank, (Zjcs.Official.HomeTaskUI.SubRank)region.SubRank);
            IReadOnlyDictionary<string, object> settings = progression.EquipmentCatalog.GameSettings;
            int levelLimit = DataInt(settings, "PrivateWorldFastByDifficultyLevelLimit");
            int subRankLimit = DataInt(settings, "PrivateWorldFastByDifficultySubRankLimit");
            Require(combatRating >= combatThreshold,
                "Current Map11 profile rating " + combatRating + " reaches the region threshold " + combatThreshold);
            Require(rankSuppression == 0 && level >= levelLimit && subRank >= subRankLimit
                && fastTemplate.FastForwardType == 7 && region.GameFastType == 2,
                "Fast victory is reached through the current official combat-rating gate without rank suppression");
            Require(OfficialMainlineFastTypeRules.Resolve(fastTemplate.FastForwardType, region.GameFastType,
                    combatThreshold, combatRating, level, subRank, levelLimit, subRankLimit, rankSuppression) == 2
                && OfficialMainlineFastTypeRules.Resolve(fastTemplate.FastForwardType, region.GameFastType,
                    combatThreshold, combatThreshold - 1, level, subRank, levelLimit, subRankLimit, rankSuppression) == 0,
                "Current official power threshold controls fast victory eligibility");

            MapGridPoint target = new MapGridPoint(stageInfo.Grid[0], stageInfo.Grid[1]);
            var entities = entityView.EntityInfos;
            MapGridPoint adjacent = new[] { new MapGridPoint(1, 0), new MapGridPoint(-1, 0),
                new MapGridPoint(0, 1), new MapGridPoint(0, -1) }
                .Select(offset => target + offset)
                .First(point => mapSession.Movement.IsFit(point) && !entities.Any(value => value.Active
                    && value.Grid[0] == point.X && value.Grid[1] == point.Y));
            yield return At(adjacent);
            entityView = runtime.GetComponentInChildren<OfficialMap10EntityView>();
            Map10LocalSave before = MapSave;
            int battleCount = before.battleResults == null ? 0 : before.battleResults.Length;
            int winsBefore = progress.StageWinCount(stageId);
            long staminaBefore = progress.InventoryCount(57);
            Dictionary<int, long> inventoryBefore = InventoryCounts(progress.Save.Player);
            float radarDeadline = Time.realtimeSinceStartup + 30f;
            while (!runtime.IsFastKillRadarReady
                && Time.realtimeSinceStartup < radarDeadline) yield return null;
            yield return new WaitForSecondsRealtime(1f);
            var radar = entityView.FindEntityObject(placementId).GetComponentsInChildren<MonoBehaviour>().FirstOrDefault(component =>
                component.GetType().Name == "MapControllerEntityRadarTipFastKill"
                && component.gameObject.activeInHierarchy);
            yield return Capture("map-11-fast-victory-radar");
            Require(radar != null && radar.GetComponentsInChildren<SpriteRenderer>()
                .Any(renderer => renderer.sprite && renderer.color.a > .95f),
                "Original fast-kill radar prefab and fade-in render for the eligible monster");
            yield return Capture("map-11-fast-victory-ready");
            Require(entityView.HasImmediateStageInteraction(stageInfo.ModelPath, stageInfo.State),
                "Original monster display binds unconditional Click -> StartStage(0)");
            yield return ClickEntity(placementId);
            GameObject dialog = SceneRoot("WorldStageDialog");
            Require(dialog == null || !dialog.activeInHierarchy,
                "Simulated monster pointer follows the original direct interaction without an added confirmation");

            float resultDeadline = Time.realtimeSinceStartup + 8f;
            Map10LocalSave after = MapSave;
            while ((after.battleResults == null || after.battleResults.Length <= battleCount)
                && Time.realtimeSinceStartup < resultDeadline)
            {
                yield return null;
                after = MapSave;
            }
            Require(after.battleResults != null && after.battleResults.Length == battleCount + 1,
                "Fast victory settles without starting an ordinary battle");
            Map10RuntimeBattleResult result = after.battleResults[ battleCount ];
            progress = Progress;
            Require(result.placementId == placementId && result.stageId == stageId && result.won
                && string.IsNullOrEmpty(after.activeBattle) && progress.StageWinCount(stageId) == winsBefore + 1,
                "Fast victory records the normal won result and advances the saved stage count");
            Dictionary<int, long> inventoryAfter = InventoryCounts(progress.Save.Player);
            Require(progress.InventoryCount(57) == staminaBefore
                && inventoryAfter.Any(pair => pair.Value > inventoryBefore.GetValueOrDefault(pair.Key)),
                "Non-stamina fast victory grants configured monster rewards without stamina cost");
            yield return new WaitForSecondsRealtime(.3f);
            yield return Capture("map-11-fast-victory-result");
            yield return new WaitForSecondsRealtime(3f);
            Require(SceneRoot("MapAwardUI") == null, "Original monster reward animation closes after the native delay");
            string rewardSnapshot = JsonUtility.ToJson(progress.Save);
            yield return Reopen();
            Require(JsonUtility.ToJson(Progress.Save) == rewardSnapshot
                && MapSave.battleResults.Length == battleCount + 1,
                "Fast victory rewards, RNG, receipts and battle result survive cold map reload without duplication");
            radarDeadline = Time.realtimeSinceStartup + 30f;
            while (!runtime.IsFastKillRadarReady && Time.realtimeSinceStartup < radarDeadline) yield return null;
            yield return new WaitForSecondsRealtime(1f);
            yield return Capture("map-11-fast-victory-cold");
        }

        private static void ConfigureFastVictoryEquipment(OfflinePlayerProgress player,
            Zjcs.Offline.Equipment.OfficialEquipmentCatalog catalog, int playerRank, int equipmentLevel)
        {
            var profile = new Zjcs.Offline.Equipment.OfflineEquipmentProfile();
            Zjcs.Offline.Progression.OfflineEquipmentOperations.Initialize(profile);
            int subRank = player.SubRank;
            int equipmentRank = Math.Min(playerRank, subRank < 2 ? 1 : 2 + (subRank - 2) / 3);
            foreach (int position in new[] { 10, 11, 12, 13, 14 })
            {
                Dictionary<string, object> selected = null;
                int selectedItemId = 0, selectedQuality = -1, selectedItemRank = -1, selectedLevel = -1;
                foreach (Dictionary<string, object> equip in catalog.Rows("equip"))
                {
                    int itemId = DataInt(equip, "ClassId");
                    Dictionary<string, object> item = catalog.Find("item", itemId);
                    if (item == null || catalog.PositionForItem(itemId) != position
                        || DataInt(item, "LimitRank") > equipmentRank
                        || !catalog.CanWear(itemId, player.Wardrobe.Profession)) continue;
                    int itemLevel = DataInt(equip, "Level");
                    if (itemLevel <= 0) itemLevel = DataInt(equip, "LevelLimit");
                    if (itemLevel <= 0 || itemLevel > equipmentLevel) continue;
                    int quality = DataInt(item, "Quality");
                    int itemRank = DataInt(item, "Rank");
                    if (quality < selectedQuality || quality == selectedQuality && itemRank < selectedItemRank
                        || quality == selectedQuality && itemRank == selectedItemRank && itemLevel < selectedLevel) continue;
                    selected = equip;
                    selectedItemId = itemId;
                    selectedQuality = quality;
                    selectedItemRank = itemRank;
                    selectedLevel = itemLevel;
                }

                if (selected == null)
                    throw new InvalidOperationException("Current equipment has no eligible item for slot " + position);
                long instanceId = profile.NextInstanceId++;
                var instance = Zjcs.Offline.Equipment.OfficialEquipmentGenerator.Generate(catalog, selectedItemId,
                    instanceId, new Zjcs.Offline.Equipment.EquipmentRollContext
                    {
                        DropLevel = equipmentLevel,
                        PlayerLevel = player.Level,
                        SubRank = player.SubRank,
                        SourceOperate = 0
                    }, () => 0.999f);
                if (instance.ItemLevel > equipmentLevel)
                    throw new InvalidOperationException("Generated current equipment exceeds the official slot level limit.");
                profile.Instances.Add(instance);
                if (!Zjcs.Offline.Progression.OfflineEquipmentOperations.Wear(profile, catalog,
                    instanceId, player.Wardrobe.Profession))
                    throw new InvalidOperationException("Current equipment is not wearable by the isolated profession.");
            }
            player.Equipment = profile;
        }

        private static int DataInt(IReadOnlyDictionary<string, object> row, string key)
        {
            return row != null && row.TryGetValue(key, out object value) && value != null
                ? Convert.ToInt32(value) : 0;
        }

        private static Dictionary<int, long> InventoryCounts(OfflinePlayerProgress player)
        {
            return player.Inventory.Where(value => value != null).GroupBy(value => value.ItemId)
                .ToDictionary(group => group.Key, group => group.Sum(value => value.Count));
        }

        private IEnumerator VerifyVisibilityMaps(Transform canvas, ProfileSlotCatalog slots)
        {
            // Existing saves have no fog/history fields. Rebuild only from the
            // current position and activated regions, without inventing history.
            File.WriteAllText(Path.Combine(slots.GetSlotDirectory(slot), "map-10-save.json"),
                JsonUtility.ToJson(new Map10LocalSave { slotId = slot, gridX = 24, gridY = 23,
                    completedStories = new[] { "FirstEnterMap", "FirstBattle" } }));
            var snapshots = new MainlineMapMiniMapSnapshots(OfficialWorldMapAssetCatalog.LoadDefault(), slots, slot);
            var saved = new Dictionary<int, byte[]>();
            foreach (int id in new[] { 10, 14 })
            {
                Open(id, canvas);
                yield return new WaitForSecondsRealtime(3);
                var session = mapSession;
                var visibility = new MainlineMapMiniMapSnapshots(OfficialWorldMapAssetCatalog.LoadDefault(), slots, slot);
                var entrySnapshot = visibility.Read(id);
                Require(entrySnapshot.Width == session.Definition.Navigation.Width
                    && entrySnapshot.Height == session.Definition.Navigation.Height,
                    "Formal map entry persists valid exploration visibility");
                var position = Position;
                Require(position.Equals(id == 10 ? new MapGridPoint(24, 23) : new MapGridPoint(247, 115)),
                    "Visibility binding preserves legacy position and original Map14 entry");
                Require(runtime.GetComponentsInChildren<Zjcs.Official.MapRootFog.CloudController2>(true).Length == 1,
                    "Formal map entry mounts exactly one original fog subtree");
                byte[] before = visibility.Read(id).GridVisibility;
                yield return Capture("map-" + id + "-visibility-entry");
                yield return VerifyPointerMovement(session);
                position = Position;
                Require(Zjcs.Official.World.Map13GridVisibility.GridVisibilityCompressUtils
                    .DoMyUnzip(visibility.Read(id).GridVisibility).GetPosValue(position.X, position.Y),
                    "Pointer movement reveals the actual player cell");
                // Movement and interactions persist through the normal host lifecycle.
                saved[id] = visibility.Read(id).GridVisibility;
                Require(!before.SequenceEqual(saved[id]), "Pointer movement expands the original revealed-cell payload");
                int[] discovered = MapSave.exploredEntityPlacements;
                string file = Path.Combine(slots.GetSlotDirectory(slot), "map-" + id + "-save.json");
                string persisted = File.ReadAllText(file);
                var snapshot = snapshots.Read(id);
                Require(saved[id].SequenceEqual(snapshot.GridVisibility) && persisted == File.ReadAllText(file),
                    "Offline minimap reads exact exploration without writing the map save");
                yield return Capture("map-" + id + "-visibility-moved");
                yield return ExitMap();
                yield return null;
                Open(id, canvas);
                yield return new WaitForSecondsRealtime(3);
                visibility = new MainlineMapMiniMapSnapshots(OfficialWorldMapAssetCatalog.LoadDefault(), slots, slot);
                Require(Position.Equals(position)
                    && saved[id].SequenceEqual(visibility.Read(id).GridVisibility)
                    && discovered.SequenceEqual(MapSave.exploredEntityPlacements),
                    "Formal cold entry preserves position, original fog bytes and discovered entities");
                yield return Capture("map-" + id + "-visibility-cold");
                yield return ExitMap();
                yield return null;
            }
            foreach (int id in new[] { 10, 14 })
                Require(saved[id].SequenceEqual(snapshots.Read(id).GridVisibility),
                    "Both visited maps remain readable after their live scenes are disposed");
        }

        private IEnumerator VerifyRoadblocks(Transform canvas, ProfileSlotCatalog slots)
        {
            WorldMapAssets map = OfficialWorldMapAssetCatalog.LoadDefault().LoadMap(14);
            Open(14, canvas);
            yield return new WaitForSecondsRealtime(2);
            foreach (var region in map.Definition.MaxRegionProgress)
                Require(Progress.SetMapRegionProgress(14, region.Region, 10000).IsApplied,
                    "Roadblock probe unlocks the original Map14 region " + region.Region);
            yield return ExitMap();
            yield return null;
            Open(14, canvas);
            yield return new WaitForSecondsRealtime(2);
            foreach (var rule in OfficialMainlineRoadblockRules.All.Skip(1)
                .Where(_ => !Environment.GetCommandLineArgs().Contains("-verify-roadblock-core-only")))
            {
                var placement = Entity(rule.PlacementId);
                var center = new MapGridPoint(placement.Grid[0], placement.Grid[1]);
                var placements = runtime.GetComponentInChildren<OfficialMap10EntityView>().EntityInfos;
                var adjacent = new[] { new MapGridPoint(center.X - 1, center.Y), new MapGridPoint(center.X + 1, center.Y),
                    new MapGridPoint(center.X, center.Y - 1), new MapGridPoint(center.X, center.Y + 1) }
                    .First(point => mapSession.Movement.IsFit(point)
                        && !placements.Any(value => value.Active && value.Grid[0] == point.X && value.Grid[1] == point.Y));
                yield return At(adjacent);
                var nativeGate = runtime.GetComponentInChildren<OfficialMap10EntityView>().FindEntityObject(rule.PlacementId);
                float readyAt = Time.realtimeSinceStartup + 120f;
                while (nativeGate.GetComponentsInChildren<SpriteRenderer>(true).Length == 0
                    && Time.realtimeSinceStartup < readyAt) yield return null;
                Require(nativeGate.GetComponentsInChildren<SpriteRenderer>(true).Length > 0,
                    "Original gate variant is mounted: " + rule.EntityClassId);
                yield return ClickEntity(rule.PlacementId);
                yield return new WaitForSecondsRealtime(.7f);
                var preview = SceneRoot("RoadblockTeamPropStageDialog");
                Require(preview != null && preview.activeInHierarchy,
                    "Simulated pointer opens original gate variant: " + rule.EntityClassId);
                yield return WaitForRoadblockPopup(preview);
                Require(preview.GetComponentsInChildren<TMPro.TMP_Text>().Any(value => value.text ==
                    OfficialRoadblockUiData.Load().Localize("entity_" + rule.EntityClassId + "_name")),
                    "Original gate variant title is localized");
                yield return Capture("map-14-roadblock-" + rule.PlacementId);
                yield return Click(RoadblockTopMask());
                Require(!MapSave.completedRoadblockPlacements.Contains(rule.PlacementId),
                    "Closing the variant preview does not complete the gate");
            }
            OfficialMap10EntityInfo gate = Entity(701);
            Require(gate.EntityClassId == 8625 && gate.Active,
                "Original Map14 first roadblock entity is loaded and visible");
            var gateGrid = new MapGridPoint(gate.Grid[0], gate.Grid[1]);
            var info = runtime.GetComponentInChildren<OfficialMap10EntityView>().EntityInfos;
            MapGridPoint leftInteract = new MapGridPoint(gateGrid.X, gateGrid.Y - 1);
            MapGridPoint rightInteract = new MapGridPoint(gateGrid.X, gateGrid.Y + 1);
            bool IsOccupied(MapGridPoint point) => info.Any(value => value.Active
                && value.Grid[0] == point.X && value.Grid[1] == point.Y);
            bool startOnLeft = !IsOccupied(leftInteract);
            MapGridPoint interactFrom = startOnLeft ? leftInteract : rightInteract;
            int destinationY = startOnLeft ? gateGrid.Y + 1 : gateGrid.Y - 1;
            MapGridPoint crossTo = new[] { 0, 1, -1, 2, -2, 3, -3 }
                .Select(offset => new MapGridPoint(gateGrid.X + offset, destinationY))
                .First(point => !IsOccupied(point) && mapSession.Movement.IsFit(point));
            MapGridPoint returnTo = interactFrom;
            Require(!IsOccupied(interactFrom) && !IsOccupied(crossTo) && !IsOccupied(returnTo),
                "Original roadblock interaction and passage cells have no unrelated entity collision");

            yield return At(interactFrom);
            var gateObject = runtime.GetComponentInChildren<OfficialMap10EntityView>().FindEntityObject(701);
            float displayDeadline = Time.realtimeSinceStartup + 120f;
            while (gateObject.GetComponentsInChildren<SpriteRenderer>(true).Length == 0
                && Time.realtimeSinceStartup < displayDeadline) yield return null;
            Require(gateObject.GetComponentsInChildren<SpriteRenderer>(true).Length > 0,
                "Original roadblock native display is mounted on the actual placement");
            Require(!mapSession.Movement.IsFit(gateGrid), "Original stage zero blocks the gate center");
            yield return Capture("map-14-roadblock-closed");
            yield return ClickEntity(701);
            GameObject dialog = SceneRoot("RoadblockTeamPropStageDialog");
            float dialogDeadline = Time.realtimeSinceStartup + 15f;
            while (dialog == null && Time.realtimeSinceStartup < dialogDeadline)
            {
                yield return null;
                dialog = SceneRoot("RoadblockTeamPropStageDialog");
            }
            Require(dialog != null && dialog.activeInHierarchy,
                "Simulated map pointer opens the original Map14 roadblock window");
            yield return WaitForRoadblockPopup(dialog);
            yield return new WaitForSecondsRealtime(.7f);
            yield return Click(RoadblockButton(dialog.transform,
                "BgDialog3WorldMap/Content/DialogContent (1)/TitleGo/TitleGo/RuleBtn"));
            yield return new WaitForSecondsRealtime(.7f);
            var rules = SceneRoot("RoadblockRuleDialog");
            Require(rules != null && rules.activeInHierarchy && rules.GetComponentsInChildren<Zjcs.Official.ProfessionUI.TipInfo>().Length == 3,
                "Original roadblock rules show all three localized rows");
            yield return WaitForRoadblockPopup(rules);
            yield return Capture("map-14-roadblock-rules");
            var masks = Resources.FindObjectsOfTypeAll<Zjcs.Presentation.Combat.OfficialBattlePopupMask>()
                .Where(value => value.gameObject.scene.IsValid() && value.IsReady).ToArray();
            Require(masks.Length >= 2, "Nested original popup blur masks are ready");
            yield return Click(RoadblockTopMask());
            Require(SceneRoot("RoadblockRuleDialog") == null && dialog.activeInHierarchy,
                "Simulated mask click closes only the original rules popup");

            Button stageConfirm = RoadblockButton(dialog.transform,
                "BgDialog3WorldMap/Content/DialogContent (1)/BottomContent/CommonBtn_12");
            bool initiallyMet = stageConfirm.gameObject.activeInHierarchy && stageConfirm.IsInteractable();
            yield return Capture("map-14-roadblock-requirement");
            var catalog = Zjcs.Presentation.Combat.OfficialCombatAssetCatalog.LoadDefault()
                .LoadNpcAssistance();
            const int playType = (int)NpcAssistPlayType.PropGate;
            var invite = catalog.InviteRule(playType);
            int maximum = Math.Max(0, Math.Min(3, invite.MaxPlayer));
            Require(maximum > 0, "Original PropGate rule allows at least one partner");
            var selectedNpcs = new List<int>();
            for (int index = 0; index < maximum && (!initiallyMet || selectedNpcs.Count == 0); index++)
            {
                Button inviteButton = RoadblockButton(dialog.transform,
                    "BgDialog3WorldMap/Content/DialogContent (1)/TeamGo/PlayersGo/Player"
                    + (index + 1) + "/InviteBtn");
                yield return Click(inviteButton);
                GameObject picker = SceneRoot("BattleAssistSelection");
                Require(picker != null && picker.activeInHierarchy,
                    "Simulated pointer opens the original partner invitation list");
                yield return WaitForRoadblockPopup(picker);
                if (index == 0)
                {
                    escape = true;
                    yield return new WaitForSecondsRealtime(.5f);
                    Require(runtime != null && SceneRoot("BattleAssistSelection") == null && dialog.activeInHierarchy,
                        "Simulated Escape closes the partner invitation and leaves the roadblock open");
                    yield return Click(inviteButton);
                    picker = SceneRoot("BattleAssistSelection");
                    Require(picker != null && picker.activeInHierarchy,
                        "Simulated pointer reopens the roadblock partner invitation after Escape");
                    yield return WaitForRoadblockPopup(picker);
                }
                yield return Capture("map-14-roadblock-partners-" + (index + 1));
                int selectedNpc = 0;
                yield return SelectRoadblockCandidate(picker, value => selectedNpc = value);
                Require(selectedNpc > 0, "A qualified official partner is selected");
                selectedNpcs.Add(selectedNpc);
                Button pickerConfirm = picker.transform.Find(
                    "BgPanel1/Content/MiddleGo/FriendRobotGo/BottomGo")
                    .GetComponentsInChildren<Button>(true).Single(value => value.name == "CommonBtn_12");
                yield return Click(pickerConfirm);
                dialog = SceneRoot("RoadblockTeamPropStageDialog");
                Require(dialog != null && dialog.activeInHierarchy,
                    "Partner picker returns to the original roadblock window");
                if (index == 0)
                {
                    yield return Click(RoadblockButton(dialog.transform,
                        "BgDialog3WorldMap/Content/DialogContent (1)/TeamGo/PlayersGo/Player1/PublicPlayerIcon/ExitBtn"));
                    var pending = OfflineNpcAssistanceProgress.Open(slots, slot);
                    Require(pending.Selected(playType, "map14:roadblock:701").Count == 0,
                        "Simulated remove button removes the selected partner");
                    yield return Click(inviteButton);
                    picker = SceneRoot("BattleAssistSelection");
                    selectedNpc = 0;
                    yield return SelectRoadblockCandidate(picker, value => selectedNpc = value);
                    selectedNpcs[0] = selectedNpc;
                    pickerConfirm = picker.transform.Find("BgPanel1/Content/MiddleGo/FriendRobotGo/BottomGo")
                        .GetComponentsInChildren<Button>(true).Single(value => value.name == "CommonBtn_12");
                    yield return Click(pickerConfirm);
                }
                stageConfirm = RoadblockButton(dialog.transform,
                    "BgDialog3WorldMap/Content/DialogContent (1)/BottomContent/CommonBtn_12");
                if (stageConfirm.gameObject.activeInHierarchy && stageConfirm.IsInteractable()) break;
            }
            yield return Capture("map-14-roadblock-qualified");
            Require(stageConfirm.gameObject.activeInHierarchy && stageConfirm.IsInteractable(),
                "Official player and selected partner properties meet the original gate threshold; active="
                + stageConfirm.gameObject.activeSelf + "; interactive=" + stageConfirm.IsInteractable()
                + "; labels=" + string.Join("|", dialog.GetComponentsInChildren<TMPro.TMP_Text>(true).Select(t => t.text)));
            yield return Click(RoadblockTopMask());
            Require(SceneRoot("RoadblockTeamPropStageDialog") == null,
                "Simulated mask click cancels the roadblock dialog");
            var unconsumed = OfflineNpcAssistanceProgress.Open(slots, slot);
            long selectedAt = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            Require(!MapSave.completedRoadblockPlacements.Contains(701)
                && selectedNpcs.All(npc => unconsumed.AssistCount(playType, npc,
                    (NpcAssistRefreshCycle)invite.RefreshCycle, selectedAt) == 0),
                "Invitation, removal and dialog cancellation do not consume a gate attempt");
            yield return ClickEntity(701);
            yield return new WaitForSecondsRealtime(.7f);
            dialog = SceneRoot("RoadblockTeamPropStageDialog");
            Require(dialog != null && unconsumed.Selected(playType, "map14:roadblock:701").SequenceEqual(selectedNpcs),
                "Reopening the gate preserves the selected partners");
            stageConfirm = RoadblockButton(dialog.transform,
                "BgDialog3WorldMap/Content/DialogContent (1)/BottomContent/CommonBtn_12");

            string playerBefore = JsonUtility.ToJson(Progress.Save.Player);
            string battlesBefore = JsonUtility.ToJson(MapSave.battleResults);
            Button currentConfirm = stageConfirm;
            yield return Click(currentConfirm);
            Map10LocalSave completed = MapSave;
            Require(completed.completedRoadblockPlacements.Contains(701),
                "Confirmed roadblock is persisted as completed");
            Require(string.IsNullOrEmpty(completed.activeBattle)
                && JsonUtility.ToJson(completed.battleResults) == battlesBefore,
                "Roadblock completion does not create or change a battle");
            Progress.Reload();
            Require(JsonUtility.ToJson(Progress.Save.Player) == playerBefore,
                "Roadblock completion grants no player inventory or progression reward");

            var assistProgress = OfflineNpcAssistanceProgress.Open(new ProfileSlotCatalog(root), slot);
            long now = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            foreach (int npcId in selectedNpcs)
                Require(assistProgress.AssistCount(playType, npcId,
                    (NpcAssistRefreshCycle)invite.RefreshCycle, now) == 1,
                    "Original PropGate invite usage persists for partner " + npcId);
            yield return Capture("map-14-roadblock-open");

            var passage = mapSession.FindPath(new OfficialMapPathRequest
            {
                Start = interactFrom,
                End = crossTo,
                PreciseTarget = true,
                BodyOffsets = new[] { new MapGridPoint(0, 0) }
            });
            Require(passage != null && passage.Contains(gateGrid),
                "Opened Map14 roadblock is present in the actual runtime path");
            worldPress = GridToWorld(crossTo);
            float crossingDeadline = Time.realtimeSinceStartup + 15f;
            while (!Position.Equals(crossTo) && Time.realtimeSinceStartup < crossingDeadline)
                yield return null;
            Require(Position.Equals(crossTo),
                "Simulated pointer crosses the completed roadblock through its opened ground");
            yield return ExitMap();
            yield return null;
            Open(14, canvas);
            yield return new WaitForSecondsRealtime(2);
            Require(MapSave.completedRoadblockPlacements.Contains(701)
                && Position.Equals(crossTo),
                "Roadblock completion, opened path and player position restore after a cold map reload");
            var restoredGate = runtime.GetComponentInChildren<OfficialMap10EntityView>().FindEntityObject(701);
            float restoredDisplayDeadline = Time.realtimeSinceStartup + 120f;
            while (restoredGate.GetComponentsInChildren<SpriteRenderer>(true).Length == 0
                && Time.realtimeSinceStartup < restoredDisplayDeadline) yield return null;
            Require(restoredGate.GetComponentsInChildren<SpriteRenderer>(true).Length > 0,
                "Cold reload restores the original gate display before capture");
            yield return new WaitForSecondsRealtime(.5f);
            yield return Capture("map-14-roadblock-open-cold");
            passage = mapSession.FindPath(new OfficialMapPathRequest
            {
                Start = crossTo,
                End = returnTo,
                PreciseTarget = true,
                BodyOffsets = new[] { new MapGridPoint(0, 0) }
            });
            Require(passage != null && passage.Contains(gateGrid),
                "Cold reload restores the Map14 roadblock overlay to the actual pathfinder");
            worldPress = GridToWorld(returnTo);
            crossingDeadline = Time.realtimeSinceStartup + 15f;
            while (!Position.Equals(returnTo) && Time.realtimeSinceStartup < crossingDeadline)
                yield return null;
            Require(Position.Equals(returnTo),
                "Restored roadblock remains traversable through its saved ground overlay");
            yield return ExitMap();
        }

        private IEnumerator SelectRoadblockCandidate(GameObject picker, Action<int> selected)
        {
            Transform content = picker.transform.Find(
                "BgPanel1/Content/MiddleGo/FriendRobotGo/Scroll/Viewport/Content");
            Require(content != null, "Original invitation virtual list content is present");
            LoopVerticalScrollRect scroll = content.GetComponentInParent<LoopVerticalScrollRect>();
            Require(scroll != null, "Original NPC invitation scroll is present");
            for (int page = 0; page < 20; page++)
            {
                foreach (Transform row in content)
                {
                    Toggle toggle = row.GetComponentInChildren<Toggle>(true);
                    if (toggle == null || !toggle.isActiveAndEnabled || !toggle.interactable || toggle.isOn
                        || !row.name.StartsWith("Npc_", StringComparison.Ordinal)
                        || !int.TryParse(row.name.Substring(4), out int npcId)) continue;
                    if (!TryGetToggleClickPosition(toggle, out var position)) continue;
                    yield return Click(toggle, position);
                    selected(npcId);
                    yield break;
                }
                yield return DragScroll(scroll);
            }
            throw new InvalidOperationException("No available official roadblock partner appeared in the invite list.");
        }

        private static Button RoadblockButton(Transform root, string path)
        {
            Transform node = root == null ? null : root.Find(path);
            Button button = node == null ? null : node.GetComponent<Button>()
                ?? node.GetComponentInChildren<Button>(true);
            return button ?? throw new InvalidOperationException("Roadblock probe button is missing: " + path);
        }

        private static Button RoadblockTopMask() => Resources.FindObjectsOfTypeAll<Button>()
            .Where(value => value.gameObject.scene.IsValid() && value.isActiveAndEnabled && value.name == "BlurMask")
            .OrderByDescending(value => value.GetComponentInParent<Canvas>().sortingOrder).First();

        private static IEnumerator WaitForRoadblockPopup(GameObject window)
        {
            var mask = window.GetComponent<Zjcs.Presentation.Combat.OfficialBattlePopupMask>();
            var group = window.GetComponent<CanvasGroup>();
            float until = Time.realtimeSinceStartup + 15f;
            while ((mask != null && !mask.IsReady || group != null &&
                (group.alpha < .99f || !group.interactable || !group.blocksRaycasts))
                && Time.realtimeSinceStartup < until) yield return null;
            Require(mask == null || mask.IsReady, "Original popup backdrop is ready");
            Require(group == null || group.alpha >= .99f && group.interactable && group.blocksRaycasts,
                "Original popup animation and input have become visible");
            yield return new WaitForSecondsRealtime(.6f);
            yield return null;
        }

        private void Open(int id, Transform canvas, Action<OfficialMainlineMapRuntime> onClose = null)
        {
            escape = false;
            press = null;
            worldPress = null;
            GameObject model = CharacterCreationNativeModelFactory.CreateWorldModel(slot, root, out string name);
            runtime = new GameObject("SharedMap" + id).AddComponent<OfficialMainlineMapRuntime>();
            runtime.MapMusicVolume = runtime.MapVoiceVolume = () => 0;
            runtime.AutoStartPaused = true;
            runtime.PointerPressProvider = () =>
            {
                Vector2? result = worldPress.HasValue ? (Vector2?)WorldCamera.WorldToScreenPoint(worldPress.Value) : press;
                press = null;
                worldPress = null;
                return result;
            };
            canvasRoot = canvas; mapId = id;
            mapSession = OfficialWorldMapSession.Load(OfficialWorldMapAssetCatalog.LoadDefault(), id);
            observedProgress ??= OfflineMainlineProgressSession.OpenCharacter(new ProfileSlotCatalog(root), slot);
            runtime.KeyDownProvider = key => { bool result = key == KeyCode.Escape && escape; escape = false; return result; };
            var openingRuntime = runtime;
            runtime.Begin(id, slot, root, canvas, model, name, () => onClose?.Invoke(openingRuntime));
            mapSession = runtime.CurrentSession;
            ValidatePublicMapModule(id);
        }

        private void ValidatePublicMapModule(int id)
        {
            IMainlineMapModule module = runtime;
            ValidateCommonModules(module);
            MainlineMapStateSnapshot state = module.ReadState();
            Require(state.MapClassId == id && state.RegionProgress != null
                && state.Statues != null && state.ResourcePoints != null,
                "Public mainline map module exposes a complete state projection");
            Require((module.Profile.Capabilities & MainlineMapFeatures.MapModel) != 0
                && (module.Profile.Capabilities & MainlineMapFeatures.Regions) != 0
                && (module.Profile.Capabilities & MainlineMapFeatures.Statues) != 0
                && (module.Profile.Capabilities & MainlineMapFeatures.Exploration) != 0,
                "Map profile advertises the shared mainline capabilities");
            if (state.GridVisibility.Length > 0)
            {
                byte original = state.GridVisibility[0];
                state.GridVisibility[0] ^= 0xFF;
                Require(module.ReadState().GridVisibility[0] == original,
                    "Map state snapshot does not mutate the live fog save");
            }
        }

        private IEnumerator VerifyPointerMovement(OfficialWorldMapSession session)
        {
            yield return WaitForMapReady();
            float readyDeadline = Time.realtimeSinceStartup + 120;
            while (!runtime.CommonModules.IsReady && Time.realtimeSinceStartup < readyDeadline) yield return null;
            Require(runtime.CommonModules.IsReady, "Original map world and camera are ready for simulated input");
            yield return Capture("map-" + mapId + "-ready");
            MapGridPoint start = Position;
            var camera = WorldCamera;
            var entities = runtime.GetComponentInChildren<OfficialMap10EntityView>();
            foreach (MapGridPoint offset in new[] { new MapGridPoint(1, 0), new MapGridPoint(-1, 0), new MapGridPoint(0, 1), new MapGridPoint(0, -1) })
            {
                MapGridPoint target = start + offset;
                if (!session.Movement.IsFit(target) || !session.Movement.CanMoveToNext(start, target)) continue;
                Vector3 world = GridToWorld(target);
                Vector2 screen = camera.WorldToScreenPoint(world);
                if (Hits(screen).Count != 0 || entities.EntityInfos.Any(value => value.Active
                    && value.Grid[0] == target.X && value.Grid[1] == target.Y)) continue;
                worldPress = world;
                float deadline = Time.realtimeSinceStartup + 5;
                while (!Position.Equals(target) && Time.realtimeSinceStartup < deadline) yield return null;
                MapGridPoint actual = Position;
                Require(actual.Equals(target), "Simulated map press expected " + target.X + "," + target.Y + "; got " + actual.X + "," + actual.Y);
                Debug.Log("Shared map pointer moved to " + target.X + "," + target.Y);
                yield break;
            }
            throw new InvalidOperationException("No visible unoccupied neighbor for pointer navigation regression.");
        }

        private IEnumerator VerifyNativeUi()
        {
            var data = JsonUtility.FromJson<OfficialMap11UiData>(Resources.Load<TextAsset>("Map11/UI/catalog").text);
            var mini = SceneRoot("MiniMapMaskedUI");
            string buttonPath = data.components.Single(value => value.panel == "MiniMapMaskedUI" && value.type == "MiniMapMaskedUI").fields.MiniMapBtn;
            yield return Click(mini.transform.Find(buttonPath.Substring("/MiniMapMaskedUI/".Length)).GetComponent<Button>());
            Require(SceneRoot("MiniMapFullScreenPanel") != null, "Pointer opens the original full minimap");

            yield return Click(SceneRoot("MiniMapTab_10").GetComponent<Button>());
            Require(!SceneRoot("MinimapCharacter").activeSelf, "Pointer switches to visited Map10");
            yield return Click(SceneRoot("MiniMapTab_11").GetComponent<Button>());
            yield return Capture("map-11-minimap");
            var fields = data.components.Single(value => value.panel == "MiniMapFullScreenPanel" && value.type == "MiniMapMarkUIFilter").fields;
            var full = SceneRoot("MiniMapFullScreenPanel");
            yield return Click(full.transform.Find(fields.mEntryBtn.Substring("/MiniMapFullScreenPanel/".Length)).GetComponent<Button>());
            bool before = FilterSelection("MiniMapGoddess");
            yield return Click(FilterItem("MiniMapGoddess").GetComponentInChildren<Button>(true));
            Require(FilterSelection("MiniMapGoddess") != before, "Pointer changes the original mark filter");
            // Close through the original button; reopening cold-reads the durable selection.
            yield return ExitMap();
            Open(11, canvasRoot);
            yield return new WaitForSecondsRealtime(1);
            mini = SceneRoot("MiniMapMaskedUI");
            yield return Click(mini.transform.Find(buttonPath.Substring("/MiniMapMaskedUI/".Length)).GetComponent<Button>());
            Require(FilterSelection("MiniMapGoddess") != before, "Minimap filter cold-reads from its profile save file");
            yield return Click(SceneRoot("MiniMapFullScreenPanel").transform.Find("Content/CloseBtn_dark").GetComponent<Button>());

            var progress = Progress;
            var goddess = Entity(202); // pinned Map11 lost goddess placement
            progress.SetMapRegionProgress(11, 1, 10000);
            yield return At(new MapGridPoint(goddess.Grid[0], goddess.Grid[1] + 1));
            yield return new WaitForSecondsRealtime(1);
            var fog = runtime.GetComponentInChildren<OfficialMainlineRegionFog>();
            Require(fog != null && fog.ShadowCount == 73, "All native region light meshes are mounted");
            int shadows = fog.VisibleShadowCount;
            yield return Capture("map-11-region-fog");
            yield return ClickEntity(202);
            float goddessDeadline = Time.realtimeSinceStartup + 15;
            while (FindObjectOfType<GoddessTouchDialog>() == null && Time.realtimeSinceStartup < goddessDeadline) yield return null;
            Require(FindObjectOfType<GoddessTouchDialog>() != null, "Original goddess interaction opens its native dialog after movement");
            yield return Capture("map-11-goddess");
            yield return Click(FindObjectOfType<GoddessTouchDialog>().myTouchBtn);
            Require(progress.Save.World.ActivatedGoddessRegions.Count == 1, "Pointer activates the original goddess stage");
            yield return new WaitForSecondsRealtime(.7f);
            yield return Capture("map-11-region-fog-clearing");
            yield return new WaitForSecondsRealtime(1.5f);
            Require(fog.VisibleShadowCount == shadows - 1, "Native region shadow disappears after its original animation duration");
            yield return Capture("map-11-region-fog-cleared");
        }

        private void VerifyHeroMiniMapVisibility(bool expected)
        {
            var binding = UiData.minimapMarkBindings.Single(value => value.placementId == 1401);
            var marker = SceneRoot(binding.key + "_1401");
            Require((marker != null && marker.activeInHierarchy) == expected,
                "Hero minimap visibility follows current private/public state");
        }

        private IEnumerator VerifyHeroStatues()
        {
            var hero = Entity(1401);
            Progress.SetStoryProgress("OldManAlways2", 1, 2); // Original region 12 story gate.
            yield return Reopen();
            VerifyHeroMiniMapVisibility(true);
            var progress = Progress;
            yield return At(StatueApproach(1401));
            Require(runtime.CommonModules.Statues.TryInteract(1401), "Shared statue entry accepts an original standable interaction cell");
            float heroDeadline = Time.realtimeSinceStartup + 15;
            while (StatueWindow == null && Time.realtimeSinceStartup < heroDeadline) yield return null;
            var window = StatueWindow;
            Require(window != null, "Hero interaction opens its original dialog after arriving at its interaction range");
            yield return Capture("map-11-hero-touch");
            yield return Click(window.Find(window.Source("StageUIWithPreview").fields.myTouchBtn).GetComponent<Button>());
            window = StatueWindow;
            yield return new WaitForSecondsRealtime(1);
            var previewText = window.Root.GetComponentsInChildren<TMPro.TMP_Text>().Single(value => value.text == "生命+170");
            Require(previewText.rectTransform.rect.height > 0 && previewText.isActiveAndEnabled,
                "Native hero property preview has visible layout");
            yield return Capture("map-11-hero-first-reward");
            yield return Click(window.Find(window.Source("WorldStageInteractionPreviewDialog").fields.mCloseBtn).GetComponent<Button>());
            Require(progress.Save.Player.CharacterProperties.ExtraProperties.Count(value => value.SourceId == "hero-activation:11:1401") == 1,
                "Hero activation atomically grants its permanent original property");
            VerifyHeroMiniMapVisibility(false);
            yield return ClickEntity(1401);
            Require(StatueWindow == null, "Private completed hero waits for its region to become public");
            progress.SetMapRegionProgress(11, 12, 10000);
            Require(progress.RecordGoddessActivated(11, 12, "probe-public-hero-region").IsApplied, "Public hero fixture");
            yield return Reopen();
            VerifyHeroMiniMapVisibility(true);
            yield return At(StatueApproach(1401));
            yield return new WaitForSecondsRealtime(1);
            yield return Capture("map-11-hero-public-marker");
            yield return ClickEntity(1401);
            window = StatueWindow;
            yield return new WaitForSecondsRealtime(.5f);
            yield return Capture("map-11-hero-daily");
            yield return Click(window.Find(window.Source("PeriodicityInteractionStageUI").fields.mInteractionBtn).GetComponent<Button>());
            yield return new WaitForSecondsRealtime(4.6f);
            window = StatueWindow;
            yield return Capture("map-11-hero-daily-reward");
            yield return Click(window.Find(window.Source("WorldStageInteractionPreviewDialog").fields.mCloseBtn).GetComponent<Button>());
            Require(progress.HasVisitedStatueOn(DateTime.Now.ToString("yyyyMMdd")), "Hero daily visit is durable");
            var cold = OfflineMainlineProgressSession.OpenCharacter(new ProfileSlotCatalog(root), slot);
            Require(cold.Save.Player.CharacterProperties.ExtraProperties.Count(value => value.SourceId == "hero-activation:11:1401") == 1,
                "Hero permanent property restores exactly once");
        }

        private IEnumerator SelectNativeResourceLayers()
        {
            var data = JsonUtility.FromJson<OfficialMap11UiData>(Resources.Load<TextAsset>("Map11/UI/catalog").text);
            string button = data.components.Single(row => row.panel == "MiniMapMaskedUI"
                && row.type == "MiniMapMaskedUI").fields.MiniMapBtn;
            var openButton = SceneRoot("MiniMapMaskedUI").transform
                .Find(button.Substring("/MiniMapMaskedUI/".Length)).GetComponent<Button>();
            yield return Click(openButton);
            var full = SceneRoot("MiniMapFullScreenPanel");
            var fields = data.components.Single(row => row.panel == "MiniMapFullScreenPanel"
                && row.type == "MiniMapMarkUIFilter").fields;
            yield return Click(full.transform.Find(fields.mEntryBtn.Substring("/MiniMapFullScreenPanel/".Length)).GetComponent<Button>());
            yield return Click(full.transform.Find(fields.mButton.Substring("/MiniMapFullScreenPanel/".Length)).GetComponent<Button>());
            var manager = FindObjectOfType<MiniMapResourcePointManager>();
            Require(manager.IsBoardActive(1) && !manager.GetSelectResourcePointDatas(1, 0).Active,
                "Original resource board is selected while its private area remains hidden");
            var allButton = full.transform.Find(fields.mButton.Substring("/MiniMapFullScreenPanel/".Length)).GetComponent<Button>();
            yield return Click(allButton);
            Require(!manager.IsBoardActive(1), "Canceling the original resource filter hides its board");
            yield return Click(allButton);
            Require(manager.IsBoardActive(1), "Selecting the original resource filter restores its board");
            yield return Click(full.transform.Find("Content/CloseBtn_dark").GetComponent<Button>());
            yield return Click(openButton);
        }

        private IEnumerator VerifyStaminaGathering()
        {
            var progress = Progress;
            yield return SelectNativeResourceLayers();
            progress.SetMapRegionProgress(11, 0, 10000);
            Require(progress.RecordGoddessActivated(11, 0, "probe-public-stamina-region").IsApplied, "Public resource region fixture");
            Require(progress.ApplyInventoryTransaction("probe-map-stamina", save =>
            {
                if (!OfflineInventoryOperations.Grant(save.Player, 57, 20, DateTimeOffset.UtcNow.ToUnixTimeSeconds()).IsApplied)
                    throw new InvalidOperationException("Stamina fixture failed.");
            }).IsApplied, "Isolated gather stamina fixture");
            yield return Reopen();
            var resourceArea = FindObjectOfType<MiniMapResourcePointManager>().GetSelectResourcePointDatas(1, 0);
            Require(resourceArea.Active && resourceArea.Datas.All(row => row.Item.gameObject.activeInHierarchy),
                "The original resource board responds to the region becoming public");
            var miniMapButton = UiData.components.Single(row => row.panel == "MiniMapMaskedUI"
                && row.type == "MiniMapMaskedUI").fields.MiniMapBtn;
            yield return Click(SceneRoot("MiniMapMaskedUI").transform
                .Find(miniMapButton.Substring("/MiniMapMaskedUI/".Length)).GetComponent<Button>());
            yield return Capture("map-11-resource-layers");
            yield return Click(SceneRoot("MiniMapFullScreenPanel").transform.Find("Content/CloseBtn_dark").GetComponent<Button>());
            var entity = Entity(115);
            var grid = new MapGridPoint(entity.Grid[0], entity.Grid[1]);
            var session = mapSession;
            MapGridPoint adjacent = new[] { new MapGridPoint(1, 0), new MapGridPoint(-1, 0), new MapGridPoint(0, 1), new MapGridPoint(0, -1) }
                .Select(value => grid + value).First(value => session.Movement.IsFit(value));
            yield return At(adjacent);
            yield return new WaitForSecondsRealtime(1);
            var view = runtime.GetComponentInChildren<OfficialMap10EntityView>();
            var node = view.FindEntityObject(115);
            Require(node.activeInHierarchy, "Public resource point is visible");
            Vector3 point = node.GetComponentsInChildren<Collider2D>().First(value => value.enabled).bounds.center;
            var camera = WorldCamera;
            Require(Hits(camera.WorldToScreenPoint(point)).Count == 0, "Resource pointer is exposed to world picking");
            long gold = progress.InventoryCount(1), stamina = progress.InventoryCount(57);
            worldPress = point;
            float timeout = Time.realtimeSinceStartup + 3;
            while (progress.InventoryCount(57) == stamina && Time.realtimeSinceStartup < timeout) yield return null;
            Require(progress.InventoryCount(57) == stamina - 5 && progress.InventoryCount(1) > gold
                && !node.activeInHierarchy, "Simulated map click spends five stamina, grants gold and hides the point");
            yield return new WaitForSecondsRealtime(.65f);
            Require(FindObjectOfType<OfficialMapAwardList>() != null, "The original animated award list is mounted");
            yield return Capture("map-11-stamina-gold-award");
            timeout = Time.realtimeSinceStartup + 4;
            while (!node.activeInHierarchy && Time.realtimeSinceStartup < timeout) yield return null;
            Require(node.activeInHierarchy && progress.InventoryCount(57) == stamina - 5, "The point returns after its native three second interval");
            yield return Capture("map-11-stamina-respawn");
        }

        private OfficialMap11WitchWindow ExploreTop => Window(SceneRoot("Official exploration UI").transform.Cast<Transform>()
            .Where(value => value.name != "BlurMask" && value.gameObject.activeInHierarchy)
            .OrderBy(value => value.GetComponent<Canvas>()?.sortingOrder ?? 0).Last().gameObject);
        private Dictionary<string, object> ExploreFields(OfficialMap11WitchWindow window, string kind) =>
            ExploreFields(window.Key, kind);
        private Button ExploreButton(OfficialMap11WitchWindow window, string kind, string field) =>
            window.Find((string)ExploreFields(window, kind)[field]).GetComponent<Button>();
        private IEnumerator VerifyExploration()
        {
            var progress = Progress;
            Require(progress.ApplyInventoryTransaction("probe-world-explore-items", save =>
            {
                foreach (int id in new[] { 115, 4016, 2011, 2012, 2013, 2014, 2015, 2016 })
                    if (!OfflineInventoryOperations.Grant(save.Player, id, id == 115 ? 30 : 2, DateTimeOffset.UtcNow.ToUnixTimeSeconds()).IsApplied)
                        throw new InvalidOperationException("Explore inventory fixture failed.");
            }).IsApplied, "Explore inventory fixture");
            var entity = Entity(115);
            var grid = new MapGridPoint(entity.Grid[0], entity.Grid[1]);
            yield return At(grid + new MapGridPoint(0, 1));
            yield return new WaitForSecondsRealtime(1.1f);
            var data = UiData;

            var binding = data.worldBindings.exploreButtons.First(v => v.isOneTime);
            var worldFields = data.components.Single(v => v.panel == "WorldCanvas" && v.type == "WorldExploreBtn" && v.path == binding.path).fields;
            var cost = data.components.Single(v => v.panel == "WorldCanvas" && v.type == "PlayerCostMoneyContent" && v.path == worldFields.mCostMoneyContent).fields;
            Button entry = UiFind("WorldCanvas", cost.Btn).GetComponent<Button>();
            yield return Capture("map-11-explore-hud");

            Require(entry.IsActive(), "Original exploration HUD entry is visible for the isolated saved position");
            yield return Click(UiFind("WorldCanvas", cost.Btn).GetComponent<Button>());
            yield return new WaitForSecondsRealtime(.65f);
            var confirm = ExploreTop;
            yield return Capture("map-11-explore-confirm-first");
            var firstMask = ExploreMask(confirm);
            var maskImage = firstMask.GetComponent<RawImage>();
            Require(maskImage.rectTransform.rect.width > 0 && maskImage.rectTransform.rect.height > 0,
                "Original blur mask expands to the active root canvas");
            Require(confirm.Key == "ExploreConfirmDialog", "Original exploration confirmation opens from HUD");
            yield return Click(ExploreButton(confirm, confirm.Key, "mProbabilityBtn"));
            yield return new WaitForSecondsRealtime(.65f);
            var detail = ExploreTop;
            Require(detail.Key == "ExploreDetailDialog", "Original probability dialog opens");
            yield return Capture("map-11-explore-probability");
            // Close the native blur mask through an exposed top-screen point.
            yield return Click(ExploreMask(detail).GetComponent<Button>());
            yield return new WaitForSecondsRealtime(.6f);
            Require(ExploreTop.Root == confirm.Root, "Native mask click closes the upper dialog");
            long food = progress.InventoryCount(115), guide = progress.InventoryCount(56);
            yield return Click(ExploreButton(confirm, "ConfirmDialog", "ConfirmBtn"));
            yield return new WaitForSecondsRealtime(.8f);
            Require(progress.Save.World.Exploration.TotalCount == 1 && progress.InventoryCount(115) == food - 1
                && progress.InventoryCount(56) == guide + 1, "Pointer exploration spends original fruit and grants guide exactly once");
            var spawned = progress.Save.World.Exploration.Entities.Single();
            Require(spawned.Group == 51 && spawned.EntityClassId == 8201, "First result uses original guide entity");
            var view = runtime.GetComponentInChildren<OfficialMap10EntityView>();
            Require(view.FindEntityObject(spawned.PlacementId) != null, "Generated original map view is mounted");
            yield return Capture("map-11-explore-guide-entity");
            yield return new WaitForSecondsRealtime(2);
            long stamina = progress.InventoryCount(57);
            Vector3 chestPoint = view.FindEntityObject(spawned.PlacementId).GetComponentsInChildren<Collider2D>()
                .First(v => v.enabled).bounds.center;
            Require(Hits(WorldCamera.WorldToScreenPoint(chestPoint)).Count == 0, "Guide chest is exposed to world picking");
            var beforeItems = progress.Save.Player.Inventory.ToDictionary(v => v.ItemId, v => v.Count);
            var staticGridInput = view.ContainsGridInput;
            view.ContainsGridInput = (_, __) => false; // Puzzle adapters have no static rule for generated placements.
            yield return ClickEntity(spawned.PlacementId);
            view.ContainsGridInput = staticGridInput;
            float collectDeadline = Time.realtimeSinceStartup + 15;
            while (!progress.Save.World.Exploration.Entities.Single(v => v.Serial == spawned.Serial).Completed
                && Time.realtimeSinceStartup < collectDeadline) yield return null;
            Require(progress.Save.World.Exploration.Entities.Single(v => v.Serial == spawned.Serial).Completed
                && progress.InventoryCount(57) == stamina
                && progress.Save.Player.Inventory.Any(v => v.Count > (beforeItems.TryGetValue(v.ItemId, out long old) ? old : 0)),
                "World pointer opens guide chest, grants native rewards and consumes no stamina");
            yield return Capture("map-11-explore-guide-collected");
            yield return new WaitForSecondsRealtime(2.2f);
            yield return Click(UiFind("WorldCanvas", cost.Btn).GetComponent<Button>());
            yield return new WaitForSecondsRealtime(.65f);
            confirm = ExploreTop;
            yield return Click(ExploreButton(confirm, confirm.Key, "mProbabilityBtn"));
            yield return new WaitForSecondsRealtime(.65f);
            detail = ExploreTop;
            var rewardIcon = detail.Root.GetComponentsInChildren<WorldItemIcon>().First(v => v.GetComponent<Button>() != null);
            yield return Click(rewardIcon.GetComponent<Button>());
            yield return new WaitForSecondsRealtime(.65f);
            var rewardDetail = ExploreTop;
            Require(rewardDetail.Key == "ExploreRewardPreviewItemDetailDialog", "Native exploration reward detail opens from its icon");
            Canvas rewardCanvas = rewardDetail.Root.GetComponent<Canvas>();
            Canvas detailMaskCanvas = ExploreMask(rewardDetail).GetComponent<Canvas>();
            Require(rewardCanvas.overrideSorting && detailMaskCanvas.overrideSorting
                && detailMaskCanvas.sortingOrder == rewardCanvas.sortingOrder - 1
                && detailMaskCanvas.sortingOrder > detail.Root.GetComponent<Canvas>().sortingOrder,
                "Stacked native blur mask covers the previous popup beneath its attached window: window="
                + rewardCanvas.sortingOrder + ", mask=" + detailMaskCanvas.sortingOrder
                + ", previous=" + detail.Root.GetComponent<Canvas>().sortingOrder);
            yield return Capture("map-11-explore-reward-detail");
            yield return Click(ExploreMask(rewardDetail).GetComponent<Button>());
            yield return new WaitForSecondsRealtime(.6f);
            var detailFields = ExploreFields(detail, detail.Key);
            var tabs = (List<object>)detailFields["mTabItems"];
            var historyTab = (Dictionary<string, object>)tabs.Single(v => Convert.ToInt32(((Dictionary<string, object>)v)["State"]) == 1);
            yield return Click(detail.Find((string)historyTab["TabItem"]).GetComponent<Button>());
            yield return Capture("map-11-explore-history");
            yield return Click(ExploreMask(detail).GetComponent<Button>());
            yield return new WaitForSecondsRealtime(.6f);
            yield return Click(ExploreButton(confirm, confirm.Key, "SelectNewBtn"));
            yield return new WaitForSecondsRealtime(.65f);
            var tokens = ExploreTop;
            Require(tokens.Key == "ExploreSelectTokenDialog", "Original token dialog opens");
            yield return Capture("map-11-explore-tokens");
            var tokenFields = ExploreFields(tokens, tokens.Key);
            var scroll = tokens.Find((string)tokenFields["ScrollRect"]).GetComponent<LoopVerticalScrollRect>();
            yield return DragScroll(scroll);
            yield return Capture("map-11-explore-tokens-scrolled");
            var row = scroll.content.GetComponentsInChildren<Button>().First(v => v.name == "Btn"
                && ExecuteEvents.GetEventHandler<IPointerClickHandler>(Hits(RectTransformUtility.WorldToScreenPoint(null,
                    ((RectTransform)v.transform).TransformPoint(((RectTransform)v.transform).rect.center)))
                    .FirstOrDefault().gameObject) == v.gameObject);
            yield return Click(row);
            yield return Click(ExploreButton(tokens, tokens.Key, "ConfirmButton"));
            yield return new WaitForSecondsRealtime(.6f);
            yield return Capture("map-11-explore-selected-token");
            var tokensBefore = new[] { 2011, 2012, 2013, 2014, 2015, 2016 }.ToDictionary(id => id, id => progress.InventoryCount(id));
            food = progress.InventoryCount(115);
            yield return Click(ExploreButton(confirm, "ConfirmDialog", "ConfirmBtn"));
            yield return new WaitForSecondsRealtime(.8f);
            Require(progress.Save.World.Exploration.TotalCount == 2 && progress.InventoryCount(115) == food - 1
                && tokensBefore.Count(pair => progress.InventoryCount(pair.Key) == pair.Value - 1) == 1 && progress.InventoryCount(56) == guide + 1,
                "Token exploration consumes one native token and fruit without repeating the guide award");
            // Locate an open original area for the ten-result fixture. The
            // spawn service keeps its native distance and occupancy checks.
            var map = mapSession;
            var occupied = new HashSet<MapGridPoint>(runtime.GetComponentInChildren<OfficialMap10EntityView>().EntityInfos
                .Select(value => new MapGridPoint(value.Grid[0], value.Grid[1])));
            OfficialMapNavigationView.TryGetCell(map.Definition.Navigation, Position.X, Position.Y, out int currentArea, out _);
            var open = new List<KeyValuePair<MapGridPoint, int>>();
            for (int y = 3; y < map.Definition.Navigation.Height - 3; y++)
                for (int x = 3; x < map.Definition.Navigation.Width - 3; x++)
                {
                    if (!OfficialMapNavigationView.TryGetCell(map.Definition.Navigation, x, y, out int area, out int ground)
                        || area != currentArea || !map.Movement.IsFit(new MapGridPoint(x, y))) continue;
                    int free = 0;
                    for (int dy = -3; dy <= 3; dy++) for (int dx = -3; dx <= 3; dx++)
                    {
                        var p = new MapGridPoint(x + dx, y + dy);
                        if (dx * dx + dy * dy <= 9 && !occupied.Contains(p)
                            && OfficialMapNavigationView.TryGetCell(map.Definition.Navigation, p.X, p.Y, out int a, out int g)
                            && a == area && (g == 0 || g == 6) && map.Movement.IsFit(p)) free++;
                    }
                    open.Add(new KeyValuePair<MapGridPoint, int>(new MapGridPoint(x, y), free));
                }
            Require(open.Count > 0, "Original area contains a ten-times exploration test position");
            yield return At(open.OrderByDescending(v => v.Value).First().Key);
            yield return new WaitForSecondsRealtime(.8f);
            // The pre-refactor module fixture selected seed 16 for this original
            // area. Keep its input fixed instead of inspecting the live host.
            Require(progress.ApplyInventoryTransaction("probe-ten-seed", save => save.Player.InventoryRandomState = 16).IsApplied,
                "Deterministic isolated exploration seed");
            yield return Reopen();
            var manyBinding = data.worldBindings.exploreButtons.Single(v => !v.isOneTime);
            var manyWorld = data.components.Single(v => v.panel == "WorldCanvas" && v.type == "WorldExploreBtn" && v.path == manyBinding.path).fields;
            var manyCost = data.components.Single(v => v.panel == "WorldCanvas" && v.type == "PlayerCostMoneyContent" && v.path == manyWorld.mCostMoneyContent).fields;
            yield return Click(UiFind("WorldCanvas", manyCost.Btn).GetComponent<Button>());
            yield return new WaitForSecondsRealtime(.65f);
            confirm = ExploreTop;
            yield return Capture("map-11-explore-ten-confirm");
            food = progress.InventoryCount(115);
            yield return Click(ExploreButton(confirm, "ConfirmDialog", "ConfirmBtn"));
            yield return new WaitForSecondsRealtime(.8f);
            Require(progress.Save.World.Exploration.TotalCount == 12 && progress.InventoryCount(115) == food - 10
                && progress.Save.World.Exploration.History.Count == 12 && progress.InventoryCount(56) == guide + 1,
                "Original ten-times HUD button commits ten independent results and native fruit cost; count="
                + progress.Save.World.Exploration.TotalCount + "; fruit=" + progress.InventoryCount(115));
            yield return Capture("map-11-explore-ten-results");
            yield return new WaitForSecondsRealtime(2.1f);
            yield return Click(UiFind("WorldCanvas", cost.Btn).GetComponent<Button>());
            yield return new WaitForSecondsRealtime(.65f);
            confirm = ExploreTop;
            yield return Click(ExploreButton(confirm, confirm.Key, "mProbabilityBtn"));
            yield return new WaitForSecondsRealtime(.65f);
            detail = ExploreTop;
            yield return Click(detail.Find((string)historyTab["TabItem"]).GetComponent<Button>());
            var historyFields = ExploreFields(detail.Key, "ExploreHistoryContent", ExploreFields(detail, detail.Key)["mExploreHistoryContent"]);
            var paging = ExploreFields(detail.Key, "TurnPageUI", historyFields["mTurnPageUI"]);
            var nextPage = ExploreFields(detail.Key, "TurnPageBtn", paging["mNextBtn"]);
            yield return Click(detail.Find((string)nextPage["Btn"]).GetComponent<Button>());
            Require(detail.Find((string)paging["mCurPageText"]).GetComponent<TMPro.TMP_Text>().text.Contains("2"),
                "Native history pagination advances to the second page");
            yield return Capture("map-11-explore-history-second-page");
            yield return Click(ExploreMask(detail).GetComponent<Button>());
            yield return new WaitForSecondsRealtime(.6f);
            yield return Click(ExploreButton(confirm, "ConfirmDialog", "CancelBtn"));
            yield return new WaitForSecondsRealtime(.6f);
        }

        private static IEnumerator DragScroll(LoopVerticalScrollRect scroll)
        {
            Canvas.ForceUpdateCanvases();
            Vector2 start = RectTransformUtility.WorldToScreenPoint(null, scroll.viewport.TransformPoint(scroll.viewport.rect.center));
            var hit = Hits(start).First();
            Require(ExecuteEvents.GetEventHandler<IDragHandler>(hit.gameObject) == scroll.gameObject,
                "Native loop scroll receives pointer drag through its viewport");
            var pointer = new PointerEventData(EventSystem.current) { position = start, pressPosition = start, button = PointerEventData.InputButton.Left };
            ExecuteEvents.Execute(scroll.gameObject, pointer, ExecuteEvents.initializePotentialDrag);
            ExecuteEvents.Execute(scroll.gameObject, pointer, ExecuteEvents.beginDragHandler);
            for (int step = 1; step <= 12; step++)
            {
                Vector2 next = start + Vector2.up * (step * 14);
                pointer.delta = next - pointer.position; pointer.position = next;
                ExecuteEvents.Execute(scroll.gameObject, pointer, ExecuteEvents.dragHandler);
                yield return null;
            }
            ExecuteEvents.Execute(scroll.gameObject, pointer, ExecuteEvents.endDragHandler);
            yield return new WaitForSecondsRealtime(.4f);
        }

        private static List<RaycastResult> Hits(Vector2 position)
        {
            var hits = new List<RaycastResult>();
            EventSystem.current.RaycastAll(new PointerEventData(EventSystem.current) { position = position }, hits);
            return hits;
        }

        private static IEnumerator Click(Button button)
        {
            Require(button != null && button.IsActive() && button.IsInteractable(), "Pointer target is active and interactable: "
                + (button == null ? "missing" : button.name));
            Canvas.ForceUpdateCanvases();
            Vector2 position = RectTransformUtility.WorldToScreenPoint(null, ((RectTransform)button.transform).TransformPoint(((RectTransform)button.transform).rect.center));
            var hits = Hits(position);
            GameObject target = hits.Count > 0 ? ExecuteEvents.GetEventHandler<IPointerClickHandler>(hits[0].gameObject) : null;
            if (target != button.gameObject)
            {
                // Full-screen close buttons are intentionally covered by the native
                // scroll viewport. Click an exposed point inside their own rectangle.
                RectTransform rect = (RectTransform)button.transform;
                foreach (Vector2 sample in new[] { new Vector2(.5f, .08f), new Vector2(.08f, .5f), new Vector2(.92f, .5f), new Vector2(.5f, .92f) })
                {
                    position = RectTransformUtility.WorldToScreenPoint(null, rect.TransformPoint(
                        rect.rect.min + Vector2.Scale(rect.rect.size, sample)));
                    hits = Hits(position);
                    target = hits.Count > 0 ? ExecuteEvents.GetEventHandler<IPointerClickHandler>(hits[0].gameObject) : null;
                    if (target == button.gameObject) break;
                }
            }
            if (target != button.gameObject)
                for (Transform node = button.transform; node != null; node = node.parent)
                    if (node is RectTransform bounds)
                        Debug.Log("Common map pointer rectangle " + node.name + ": " + bounds.rect
                            + "; anchors=" + bounds.anchorMin + "/" + bounds.anchorMax + "; position=" + bounds.anchoredPosition);
            Require(target == button.gameObject, "Original button receives the topmost raycast at " + button.name
                + "; position=" + position + "; rect=" + ((RectTransform)button.transform).rect
                + "; hits=" + string.Join(",", hits.Take(6).Select(value => value.gameObject.name)));
            var pointer = new PointerEventData(EventSystem.current) { position = position, button = PointerEventData.InputButton.Left };
            ExecuteEvents.Execute(target, pointer, ExecuteEvents.pointerDownHandler);
            yield return null;
            ExecuteEvents.Execute(target, pointer, ExecuteEvents.pointerUpHandler);
            ExecuteEvents.Execute(target, pointer, ExecuteEvents.pointerClickHandler);
            yield return new WaitForSecondsRealtime(.3f);
        }

        private static bool TryGetToggleClickPosition(Toggle toggle, out Vector2 position)
        {
            Canvas.ForceUpdateCanvases();
            var graphic = toggle.GetComponent<NoDrawingRayCast>();
            if (graphic != null)
            {
                RectTransform rect = graphic.rectTransform;
                Canvas canvas = graphic.canvas;
                Camera camera = canvas == null || canvas.renderMode == RenderMode.ScreenSpaceOverlay
                    ? null : canvas.worldCamera;
                foreach (Vector2 sample in new[] { new Vector2(.5f, .5f), new Vector2(.1f, .5f),
                    new Vector2(.9f, .5f), new Vector2(.5f, .2f), new Vector2(.5f, .8f) })
                {
                    position = RectTransformUtility.WorldToScreenPoint(camera,
                        rect.TransformPoint(rect.rect.min + Vector2.Scale(rect.rect.size, sample)));
                    var hits = Hits(position);
                    if (hits.Count > 0 && ExecuteEvents.GetEventHandler<IPointerClickHandler>(hits[0].gameObject) == toggle.gameObject)
                        return true;
                }
            }
            position = default;
            return false;
        }

        private static IEnumerator Click(Toggle toggle, Vector2 position)
        {
            Require(toggle != null && toggle.isActiveAndEnabled && toggle.IsInteractable(),
                "Pointer target is active and interactable: " + (toggle == null ? "missing" : toggle.name));
            Canvas.ForceUpdateCanvases();
            var hits = Hits(position);
            GameObject target = hits.Count > 0
                ? ExecuteEvents.GetEventHandler<IPointerClickHandler>(hits[0].gameObject) : null;
            Require(target == toggle.gameObject, "Original partner toggle receives the topmost raycast: "
                + toggle.name + "; hits=" + string.Join(",", hits.Take(6).Select(value => value.gameObject.name)));
            var pointer = new PointerEventData(EventSystem.current)
            { position = position, button = PointerEventData.InputButton.Left };
            ExecuteEvents.Execute(target, pointer, ExecuteEvents.pointerDownHandler);
            yield return null;
            ExecuteEvents.Execute(target, pointer, ExecuteEvents.pointerUpHandler);
            ExecuteEvents.Execute(target, pointer, ExecuteEvents.pointerClickHandler);
            yield return new WaitForSecondsRealtime(.3f);
        }

        private IEnumerator Capture(string name)
        {
            yield return new WaitForEndOfFrame();
            Debug.Log("MAP_CAPTURE_VIEWPORT " + name + ": screen=" + Screen.width + "x" + Screen.height
                + "; display=" + Display.main.renderingWidth + "x" + Display.main.renderingHeight + "; safe=" + Screen.safeArea);
            if (name.EndsWith("-hud")) foreach (var canvas in FindObjectsOfType<Canvas>().Where(c => c.isRootCanvas))
                Debug.Log("MAP_CANVAS_VIEWPORT " + canvas.name + ": render=" + canvas.renderingDisplaySize
                    + "; pixels=" + canvas.pixelRect + "; scale=" + canvas.scaleFactor);
            var image = new Texture2D(Screen.width, Screen.height, TextureFormat.RGB24, false);
            image.ReadPixels(new Rect(0, 0, Screen.width, Screen.height), 0, 0);
            image.Apply();
            File.WriteAllBytes(Path.Combine(output, name + ".png"), image.EncodeToPNG());
            Destroy(image);
        }

        private OfflineMainlineProgressSession Progress { get { observedProgress.Reload(); return observedProgress; } }
        private Map10LocalSave MapSave => MainlineMapLocalSaveFile.Read(
            Path.Combine(new ProfileSlotCatalog(root).GetSlotDirectory(slot), "map-" + mapId + "-save.json"), slot, mapId,
            mapSession.Definition.Navigation.Width, mapSession.Definition.Navigation.Height);
        private MapGridPoint Position => new MapGridPoint(MapSave.gridX, MapSave.gridY);
        private Camera WorldCamera => runtime.GetComponentsInChildren<Camera>(true).First(value => (value.cullingMask & (1 << 30)) == 0);
        private OfficialMap11UiData UiData => JsonUtility.FromJson<OfficialMap11UiData>(Resources.Load<TextAsset>("Map11/UI/catalog").text);
        private static GameObject SceneRoot(string name) => Resources.FindObjectsOfTypeAll<Transform>()
            .FirstOrDefault(value => value.gameObject.scene.IsValid() && (value.name == name || value.name == name + "(Clone)"))?.gameObject;
        private GameObject UiFind(string panel, string path) => path == "/" + panel ? SceneRoot(panel)
            : SceneRoot(panel).transform.Find(path.Substring(panel.Length + 2)).gameObject;
        private OfficialMap10EntityInfo Entity(int id) => runtime.GetComponentInChildren<OfficialMap10EntityView>().EntityInfos.Single(value => value.PlacementId == id);
        private Vector3 GridToWorld(MapGridPoint grid)
        {
            var value = OfficialMapNavigationView.GridToWorld(mapSession.Definition.Navigation, grid.X, grid.Y);
            return new Vector3(value.X, value.Y, value.Z - .1f);
        }
        private OfficialMap11WitchWindow Window(GameObject node) => node == null ? null : new OfficialMap11WitchWindow(node.name, node, UiData, "Map11/UI/");
        private OfficialMap11WitchWindow StatueWindow => Window(new[] { "WorldTouchDialogWithPreview", "WorldStageInteractionPreviewDialogHeroStatue", "WorldTouchDialogPeriodicityInteraction", "WorldStageInteractionPreparePlayableDialog" }
            .Select(SceneRoot).FirstOrDefault(value => value && value.activeInHierarchy));
        private Dictionary<string, object> ExploreFields(string panel, string kind, object path = null) =>
            (Dictionary<string, object>)((List<object>)((Dictionary<string, object>)Zjcs.Offline.Equipment.OfficialEquipmentJson.Parse(
                Resources.Load<TextAsset>("Map11/UI/catalog").text, true))["components"])
                .Cast<Dictionary<string, object>>().Single(value => (string)value["panel"] == panel && (string)value["type"] == kind
                    && (path == null || (string)value["path"] == (string)path))["fields"];
        private GameObject ExploreMask(OfficialMap11WitchWindow window) => window.Root.transform.parent.Cast<Transform>()
            .Single(value => value.name == "BlurMask" && value.GetComponent<Canvas>().sortingOrder == window.Root.GetComponent<Canvas>().sortingOrder - 1).gameObject;
        private GameObject FilterItem(string key)
        {
            int index = Array.FindIndex(UiData.minimapMarks, value => value.name == key);
            var fields = UiData.components.Single(value => value.panel == "MiniMapFullScreenPanel" && value.type == "MiniMapMarkUIFilter").fields;
            return UiFind("MiniMapFullScreenPanel", fields.mFilterContent).transform.GetChild(index).gameObject;
        }
        private bool FilterSelection(string key) => new MainlineMiniMapFilterPersistentState(new ProfileSlotCatalog(root), slot).State.FilterState.TryGetValue(key, out bool selected) ? selected : !int.TryParse(key, out _);
        private IEnumerator ExitMap()
        {
            for (int attempt = 0; runtime != null && attempt < 12; attempt++)
            {
                escape = true;
                yield return new WaitForSecondsRealtime(.4f);
            }
            Require(runtime == null, "Simulated Escape closes the map through its normal lifecycle");
        }
        private IEnumerator Reopen()
        {
            int id = mapId;
            var canvas = canvasRoot;
            yield return ExitMap();
            Open(id, canvas);
            yield return WaitForMapReady();
        }
        private IEnumerator At(MapGridPoint point, Action<OfficialMainlineMapRuntime> onClose = null)
        {
            int id = mapId;
            var canvas = canvasRoot;
            yield return ExitMap();
            var save = MapSave; save.gridX = point.X; save.gridY = point.Y;
            File.WriteAllText(Path.Combine(new ProfileSlotCatalog(root).GetSlotDirectory(slot), "map-" + id + "-save.json"), JsonUtility.ToJson(save));
            Open(id, canvas, onClose);
            yield return WaitForMapReady();
        }
        private IEnumerator WaitForMapReady()
        {
            float readyDeadline = Time.realtimeSinceStartup + 120;
            while (!runtime.CommonModules.IsReady && Time.realtimeSinceStartup < readyDeadline) yield return null;
            if (!runtime.CommonModules.IsReady)
            {
                var flags = System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic;
                var original = (Zjcs.Offline.World.NativeMap14SharedEntities.MainlineSharedWorld)typeof(OfficialMainlineMapRuntime).GetField("mainlineSharedWorld", flags).GetValue(runtime);
                var pending = typeof(OfficialMainlineMapRuntime).GetField("mainlineSharedLoad", flags).GetValue(runtime);
                var handle = typeof(OfficialMainlineMapRuntime).GetField("mainlineSharedLoading", flags).GetValue(runtime);
                throw new InvalidOperationException("Original map cold entry is not ready: map=" + mapId + "; open=" + runtime.IsOpen
                    + "; world=" + original?.IsReady + "; loader=" + pending + "; handle=" + (handle != null));
            }
            yield return new WaitForSecondsRealtime(.3f);
            foreach (var canvas in FindObjectsOfType<Canvas>().Where(c => c.isRootCanvas && (c.name == "WorldCanvas" || c.name == "ProbeCanvas")))
                Require(Vector2.Distance(canvas.renderingDisplaySize, new Vector2(Screen.width, Screen.height)) < 1,
                    "Background verification UI uses the actual game viewport: " + canvas.name + " " + canvas.renderingDisplaySize);
        }
        private IEnumerator ClickEntity(int id)
        {
            var view = runtime.GetComponentInChildren<OfficialMap10EntityView>();
            GameObject node = null;
            float deadline = Time.realtimeSinceStartup + 3f;
            while (Time.realtimeSinceStartup < deadline)
            {
                node = view.FindEntityObject(id);
                if (node != null && node.activeInHierarchy) break;
                yield return null;
            }
            Require(node != null && node.activeInHierarchy,
                "Original world entity is active after map load for pointer input: " + id
                + " (registered=" + view.EntityInfos.Any(value => value.PlacementId == id) + ")");
            worldPress = node.GetComponentsInChildren<Collider2D>().First(value => value.enabled).bounds.center;
            int? picked = null;
            Action<OfficialMap10EntityInfo> capturePick = value => picked = value.PlacementId;
            view.EntitySelected += capturePick;
            yield return new WaitForSecondsRealtime(.7f);
            view.EntitySelected -= capturePick;
            Debug.Log("MAP_ENTITY_PICK requested=" + id + "; selected=" + picked);
            // Background rendering can advance fewer simulation frames than
            // wall-clock waits. Wait for the actual injected navigation request.
            var navigation = typeof(OfficialMainlineMapRuntime).GetField("navigation",
                System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic).GetValue(runtime);
            var moving = navigation.GetType().GetProperty("IsMoving");
            deadline = Time.realtimeSinceStartup + 45;
            while ((worldPress.HasValue || (bool)moving.GetValue(navigation)) && Time.realtimeSinceStartup < deadline) yield return null;
            Require(!worldPress.HasValue && !(bool)moving.GetValue(navigation), "Injected entity click finishes its original navigation: " + id);
            yield return null;
        }
        private static void Require(bool condition, string message) { if (!condition) throw new InvalidOperationException(message); }
        private void Complete(bool success)
        {
            if (finished) return;
            finished = true;
            Application.logMessageReceived -= LogFailure;
            if (runtime != null) Destroy(runtime.gameObject);
            completed?.Invoke(success);
        }
    }
}
#endif
