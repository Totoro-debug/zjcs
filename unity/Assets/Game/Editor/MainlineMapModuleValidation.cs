using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEngine;
using Zjcs.Presentation.World;

namespace Zjcs.Editor
{
    public static class MainlineMapModuleValidation
    {
        private const string Key = "Zjcs.SharedMainlineProbe";

        public static void ValidateProfileDataManifests()
        {
            string[] battle = { "854_156383", "854_156383", "854_156383", "854_156383", "871_156598", "854_156383", "884_156692" };
            string[] story = { "854_156383", "911_156995", "854_156383", "871_156598", "871_156598", "871_156598", "911_156995" };
            string[] interaction = { "911_156995", "911_156995", "911_156995", "911_156995", "911_156995", "911_156995", "911_156995" };
            for (int mapId = 10; mapId <= 16; mapId++)
            {
                OfficialMainlineMapProfile profile = OfficialMainlineMapProfile.Get(mapId);
                int index = mapId - 10;
                if (profile.BattleDataManifest != battle[index] || profile.StoryDataManifest != story[index]
                    || profile.InteractionManifest != interaction[index])
                    throw new InvalidDataException("Mainline map source manifests differ from the pinned map inputs: " + mapId);
            }
            OfficialMainlineMapProfile whaleIsland = OfficialMainlineMapProfile.Get(16);
            if (whaleIsland.IsRuntimeEntryReady || whaleIsland.NativeUiRoot != null || whaleIsland.RegionCount != 43
                || whaleIsland.DefaultEntryPlacementId != 101 || whaleIsland.LocalChannelCount != 1
                || whaleIsland.GridVisibilityResource != "World/Mainline/Visibility/Map16/visibility"
                || whaleIsland.GridBodiesResource != "World/Mainline/Visibility/Map16/bodies"
                || whaleIsland.GridFogResource != "World/Mainline/Fog/Map16"
                || whaleIsland.InteractionResource != "Map16/interactions"
                || whaleIsland.InteractionManifest != "911_156995")
                throw new InvalidDataException("Whale Island data profile or entry readiness differs from its migrated inputs.");
            if (whaleIsland.RequiredAccessConditions.Count != 0
                || Resources.Load<TextAsset>(whaleIsland.GridVisibilityResource) == null
                || Resources.Load<TextAsset>(whaleIsland.GridBodiesResource) == null
                || Resources.Load<GameObject>(whaleIsland.GridFogResource) == null
                || Resources.Load<TextAsset>(whaleIsland.InteractionResource) == null
                || Resources.Load<TextAsset>(whaleIsland.Resource("battle-runtime")) == null
                || Resources.Load<TextAsset>(whaleIsland.Resource("stories")) == null)
                throw new InvalidDataException("Whale Island profile resources or access condition are not loadable.");
            WorldMapAssets map = OfficialWorldMapAssetCatalog.LoadDefault().LoadMap(16);
            var definition = map.Definition;
            if (definition.Navigation.Width != 140 || definition.Navigation.Height != 120
                || definition.Navigation.MaxSteps != 35 || definition.Entities.Length != 1021
                || definition.MaxRegionProgress.Length != whaleIsland.RegionCount)
                throw new InvalidDataException("Whale Island public catalog definition differs from its official map.");
            int entityCount = OfficialMap10EntityView.ValidateCatalog(
                Resources.Load<TextAsset>(whaleIsland.Resource("Entities/catalog")), 16,
                out int modelCount, out int geometryCount, out int spineCount, out int textureCount);
            if (entityCount != definition.Entities.Length || modelCount != 1
                || geometryCount != 0 || spineCount != 0 || textureCount != 0)
                throw new InvalidDataException("Whale Island placement catalog differs or contains unverified visual bindings.");
            Debug.Log("Whale Island shared entity catalog loaded: 1021 original placements; native visual binding remains pending.");
            var regions = new OfficialMainlineRegionPolicy(definition, whaleIsland);
            var points = new System.Collections.Generic.Dictionary<int, int>();
            foreach (var region in definition.MaxRegionProgress)
                if (!regions.IsAccessible(region.Region, points,
                    _ => throw new InvalidDataException("Whale Island has no regional story-access condition.")))
                    throw new InvalidDataException("Whale Island official regional access condition changed.");
        }

        public static void ValidateWhaleIslandStoryCondition() => OfficialMainlineMapModuleProbe.ValidateWhaleIslandStoryCondition();

        public static void RunInteractionCatalogs()
        {
            OfficialMainlineMapModuleProbe.RunInteractionCatalogs();
            ValidateGameFastTypeRules();
        }

        private static void ValidateGameFastTypeRules()
        {
            CheckFastType(0, 50, 5, 1000, 0, 0);
            CheckFastType(1, 50, 5, 1000, 0, 1);
            CheckFastType(2, 50, 5, 1000, 0, 2);
            CheckFastType(3, 50, 5, 1000, 0, 3);
            CheckFastType(4, 49, 5, 2000, 0, 0);
            CheckFastType(4, 50, 5, 0, 0, 3);
            CheckFastType(4, 50, 5, 0, 0, 1, 1, 1000);
            CheckFastType(5, 49, 5, 2000, 1, 0);
            CheckFastType(5, 50, 5, 0, 1, 2);
            CheckFastType(5, 50, 5, 1000, 0, 3);
            CheckFastType(5, 50, 5, 999, 0, 0);
            CheckFastType(5, 50, 5, 11000, 0, 3, 3, 11000);
            CheckFastType(5, 50, 5, 10999, 0, 0, 3, 11000);
            CheckFastType(5, 50, 5, 2000, 0, 0, 3, 0);
            CheckFastType(6, 50, 5, 0, 1, 2);
            CheckFastType(6, 50, 5, 0, 0, 0);
            CheckFastType(7, 50, 5, 0, 1, 2);
            CheckFastType(7, 49, 5, 2000, 1, 0);
            CheckFastType(7, 50, 5, 1000, 0, 3);
            CheckFastType(7, 50, 5, 999, 0, 0);
        }

        private static void CheckFastType(int mode, int level, int subRank, long combatRating,
            int rankSuppression, int expected, int regionFastType = 3,
            long regionCombatRating = 1000, int levelLimit = 50, int subRankLimit = 5)
        {
            int actual = OfficialMainlineFastTypeRules.Resolve(mode, regionFastType, regionCombatRating,
                combatRating, level, subRank, levelLimit, subRankLimit, rankSuppression);
            if (actual != expected)
                throw new InvalidDataException("Official mainline fast type rule changed: " + mode + "/" + actual);
        }

        public static void RunRoadblocks()
        {
            OfficialMap11UiTools.ImportMap14Roadblocks();
            ProjectTools.Validate();
            RoadblockAssistanceAcceptance.Run();
            StartPlayMode();
        }

        public static void Run()
        {
            OfficialMap11UiTools.Import();
            ProjectTools.Validate();
            Zjcs.Editor.Progression.OfflineMainlineProgressValidation.Run();
            Zjcs.Editor.Progression.OfflineMapStaminaValidation.Run();
            Zjcs.Editor.Progression.OfflineWorldExplorationValidation.Run();
            StartPlayMode();
        }

        public static void RunPlayMode()
        {
            OfficialMap11UiTools.Import();
            RunLoadedPlayMode();
        }

        public static void RunLoadedPlayMode()
        {
            ValidateFastKillTipAssets();
            ProjectTools.Validate();
            Zjcs.Editor.Progression.OfflineMainlineProgressValidation.Run();
            Zjcs.Editor.Progression.OfflineMapStaminaValidation.Run();
            Zjcs.Editor.Progression.OfflineWorldExplorationValidation.Run();
            StartPlayMode();
        }

        // For repeated interaction checks after ProjectTools.Validate and the
        // progression checks have passed for the current validation session.
        public static void RunLoadedProbe()
        {
            ValidateFastKillTipAssets();
            StartPlayMode();
        }

        public static void ValidateFastKillTipAssets()
        {
            var catalog = Resources.Load<OfficialMainlineFastKillTipCatalog>("World/Mainline/fast-kill-tip");
            if (!catalog || !catalog.Prefab || !catalog.FastKillPrefab || catalog.Manifest != "911_156995")
                throw new InvalidDataException("Original fast-kill tip catalog is not bound.");
            var clone = UnityEngine.Object.Instantiate(catalog.FastKillPrefab);
            try
            {
                var animation = clone.GetComponent<Animation>();
                var fadeIn = animation.GetClip("StageFastKillTipFadeIn");
                var fadeOut = animation.GetClip("StageFastKillTipFadeOut");
                if (!fadeIn || !fadeOut || !fadeIn.legacy || !fadeOut.legacy
                    || !Mathf.Approximately(fadeIn.length, .5f)
                    || !Mathf.Approximately(fadeOut.length, 2f / 3f))
                    throw new InvalidDataException("Original fast-kill legacy animations failed native import or binding.");
                var renderer = clone.GetComponentsInChildren<SpriteRenderer>().Single();
                fadeIn.SampleAnimation(clone, 0);
                if (!Mathf.Approximately(renderer.color.a, 0)) throw new InvalidDataException("Original fast-kill fade start is unbound.");
                fadeIn.SampleAnimation(clone, .5f);
                if (!Mathf.Approximately(renderer.color.a, 1)) throw new InvalidDataException("Original fast-kill fade end is unbound.");
            }
            finally { UnityEngine.Object.DestroyImmediate(clone); }
            Debug.Log("Original fast-kill prefab legacy clips imported, bound and sampled successfully.");
        }

        private static void StartPlayMode()
        {
            string[] args = Environment.GetCommandLineArgs();
            int index = Array.IndexOf(args, OfficialMainlineMapModuleProbe.Argument);
            if (index < 0 || index + 1 >= args.Length)
                throw new ArgumentException("Pass -verify-mainline-modules and an isolated output directory.");
            SessionState.SetString(Key, Path.GetFullPath(args[index + 1]));
            Hook();
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            ConfigureBackgroundGameView();
            EditorApplication.isPlaying = true;
        }

        private static void ConfigureBackgroundGameView()
        {
            const System.Reflection.BindingFlags flags = System.Reflection.BindingFlags.Instance
                | System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.NonPublic;
            var editor = typeof(EditorWindow).Assembly;
            var sizesType = editor.GetType("UnityEditor.GameViewSizes", true);
            var singleton = typeof(ScriptableSingleton<>).MakeGenericType(sizesType);
            var sizes = singleton.GetProperty("instance").GetValue(null);
            var group = sizesType.GetMethod("GetGroup").Invoke(sizes, new[] {
                Enum.Parse(editor.GetType("UnityEditor.GameViewSizeGroupType", true), "Standalone") });
            int count = (int)group.GetType().GetMethod("GetTotalCount").Invoke(group, null), selected = -1;
            for (int i = 0; i < count; i++)
            {
                var size = group.GetType().GetMethod("GetGameViewSize").Invoke(group, new object[] { i });
                if ((int)size.GetType().GetProperty("width").GetValue(size) == 540
                    && (int)size.GetType().GetProperty("height").GetValue(size) == 960) { selected = i; break; }
            }
            if (selected < 0)
            {
                var size = Activator.CreateInstance(editor.GetType("UnityEditor.GameViewSize", true), flags,
                    null, new[] { Enum.ToObject(editor.GetType("UnityEditor.GameViewSizeType", true), 1),
                        (object)540, 960, "Mainline map verification" }, null);
                group.GetType().GetMethod("AddCustomSize").Invoke(group, new[] { size });
                selected = count;
            }
            var viewType = editor.GetType("UnityEditor.GameView", true);
            foreach (EditorWindow old in Resources.FindObjectsOfTypeAll(viewType)) old.Close();
            var view = (EditorWindow)ScriptableObject.CreateInstance(viewType);
            var behavior = viewType.GetProperty("enterPlayModeBehavior", flags);
            behavior.SetValue(view, Enum.Parse(behavior.PropertyType, "PlayUnfocused"));
            var bounds = EditorGUIUtility.GetMainWindowPosition();
            view.titleContent = new GUIContent("Mainline map verification");
            view.position = new Rect(bounds.x + 40, bounds.y + 40, 540, 981);
            var hostType = editor.GetType("UnityEditor.HostView", true);
            var host = ScriptableObject.CreateInstance(hostType);
            hostType.GetProperty("actualView", flags).SetValue(host, view);
            var containerType = editor.GetType("UnityEditor.ContainerWindow", true);
            var container = ScriptableObject.CreateInstance(containerType);
            containerType.GetProperty("position", flags).SetValue(container, view.position);
            containerType.GetProperty("rootView", flags).SetValue(container, host);
            typeof(EditorWindow).GetMethod("MakeParentsSettingsMatchMe", flags).Invoke(view, null);
            // The final parameter is setFocus. Never use EditorWindow.Show here.
            containerType.GetMethod("Show", flags).Invoke(container, new[] {
                Enum.Parse(editor.GetType("UnityEditor.ShowMode", true), "NormalWindow"),
                (object)false, true, false });
            SessionState.SetInt(Key + ".SizeIndex", selected);
            PublishBackgroundViewport(view);
            view.Repaint();
        }

        [InitializeOnLoadMethod]
        private static void Restore()
        {
            if (!string.IsNullOrEmpty(SessionState.GetString(Key, ""))) Hook();
        }

        private static void Hook()
        {
            EditorApplication.playModeStateChanged -= Changed;
            EditorApplication.playModeStateChanged += Changed;
            EditorApplication.update -= RepaintBackgroundView;
            EditorApplication.update += RepaintBackgroundView;
        }

        private static void PublishBackgroundViewport(EditorWindow view)
        {
            const System.Reflection.BindingFlags flags = System.Reflection.BindingFlags.Instance
                | System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.NonPublic;
            var editor = typeof(EditorWindow).Assembly;
            var playView = editor.GetType("UnityEditor.PlayModeView", true);
            view.GetType().GetProperty("selectedSizeIndex", flags).SetValue(view, SessionState.GetInt(Key + ".SizeIndex", 0));
            playView.GetProperty("targetSize", flags).SetValue(view, new Vector2(540, 960));
            // Publish the logical rendering view; never send a focus event or
            // activate its OS window. Domain reload can recreate a default view.
            playView.GetField("s_LastFocused", flags | System.Reflection.BindingFlags.Static).SetValue(null, view);
            var host = typeof(EditorWindow).GetField("m_Parent", flags).GetValue(view);
            editor.GetType("UnityEditor.GUIView", true).GetMethod("SetAsLastPlayModeView", flags).Invoke(host, null);
            typeof(Display).GetProperty("activeEditorGameViewTarget", flags | System.Reflection.BindingFlags.Static).SetValue(null, 0);
            typeof(EditorWindow).GetMethod("SetMainPlayModeViewSize", flags).Invoke(view, new object[] { new Vector2(540, 960) });
            typeof(EditorWindow).GetMethod("SetDisplayViewSize", flags).Invoke(view, new object[] { 0, new Vector2(540, 960) });
            typeof(EditorWindow).GetMethod("SetPlayModeViewSize", flags).Invoke(view, new object[] { new Vector2(540, 960) });
        }

        private static void RepaintBackgroundView()
        {
            if (!EditorApplication.isPlaying) return;
            const System.Reflection.BindingFlags flags = System.Reflection.BindingFlags.Instance
                | System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.NonPublic;
            var viewType = typeof(EditorWindow).Assembly.GetType("UnityEditor.GameView", true);
            foreach (EditorWindow view in Resources.FindObjectsOfTypeAll(viewType))
            {
                PublishBackgroundViewport(view);
                typeof(EditorWindow).GetMethod("RepaintImmediately", flags).Invoke(view, null);
            }
        }

        private static void Changed(PlayModeStateChange state)
        {
            if (state == PlayModeStateChange.EnteredPlayMode)
            {
                var viewType = typeof(EditorWindow).Assembly.GetType("UnityEditor.GameView", true);
                foreach (EditorWindow view in Resources.FindObjectsOfTypeAll(viewType)) PublishBackgroundViewport(view);
                Debug.Log("MAP_VALIDATION_VIEWPORT " + Screen.width + "x" + Screen.height);
                return;
            }
            if (state != PlayModeStateChange.EnteredEditMode) return;
            string root = SessionState.GetString(Key, "");
            if (string.IsNullOrEmpty(root)) return;
            SessionState.EraseString(Key);
            EditorApplication.playModeStateChanged -= Changed;
            EditorApplication.update -= RepaintBackgroundView;
            bool success = File.Exists(Path.Combine(root, "passed.txt")) && !File.Exists(Path.Combine(root, "failed.txt"));
            EditorApplication.Exit(success ? 0 : 1);
        }

        public static void BuildWindowsPlayer()
        {
            ValidateFastKillTipAssets();
            ProjectTools.Validate();
            OfficialSparseShaderVariants.ValidateProgramDomains();
            string destination = null;
            string[] args = Environment.GetCommandLineArgs();
            int output = Array.IndexOf(args, "-mainline-player-output");
            bool releaseProbe = args.Contains("-mainline-release-probe");
            if (output >= 0)
            {
                if (output + 1 >= args.Length) throw new ArgumentException("Pass a Windows executable path after -mainline-player-output.");
                destination = Path.GetFullPath(args[output + 1]);
            }
            if (destination == null)
            {
                string workspace = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
                if (string.IsNullOrWhiteSpace(workspace))
                    throw new ArgumentException("Set ZJCS_VALIDATION_DIR or pass -mainline-player-output.");
                destination = Path.Combine(Path.GetFullPath(workspace), "player", "Zjcs.exe");
            }
            Directory.CreateDirectory(Path.GetDirectoryName(destination));
            ScriptingImplementation previous = PlayerSettings.GetScriptingBackend(NamedBuildTarget.Standalone);
            BuildReport report;
            int loggedErrors = 0;
            string firstError = null;
            Application.LogCallback observe = (message, stack, type) => {
                if (type != LogType.Error && type != LogType.Exception && type != LogType.Assert) return;
                loggedErrors++;
                if (firstError == null) firstError = message;
            };
            Application.logMessageReceived += observe;
            try
            {
                PlayerSettings.SetScriptingBackend(NamedBuildTarget.Standalone, ScriptingImplementation.Mono2x);
                Skills.OfficialSkillRuntimeShaderBuild.Prepare();
                BuildOptions options = releaseProbe ? BuildOptions.None : BuildOptions.Development;
                if (Environment.GetEnvironmentVariable("ZJCS_CLEAN_BUILD_CACHE") == "1")
                    options |= BuildOptions.CleanBuildCache;
                report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
                {
                    scenes = EditorBuildSettings.scenes.Where(value => value.enabled).Select(value => value.path).ToArray(),
                    locationPathName = destination,
                    target = BuildTarget.StandaloneWindows64,
                    options = options,
                    extraScriptingDefines = releaseProbe ? new[] { "ZJCS_MAINLINE_MODULE_VALIDATION" } : Array.Empty<string>()
                });
            }
            finally
            {
                Application.logMessageReceived -= observe;
                Skills.OfficialSkillRuntimeShaderBuild.Restore();
                PlayerSettings.SetScriptingBackend(NamedBuildTarget.Standalone, previous);
            }
            if (report == null || report.summary.result != BuildResult.Succeeded
                || report.summary.totalErrors != 0 || loggedErrors != 0)
                throw new BuildFailedException("Shared mainline module Windows regression build failed. " + firstError);
            Debug.Log("Shared mainline module Windows regression Player: " + destination);
        }
    }
}
