using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Rendering;
using UnityEngine;
using UnityEngine.Rendering;

namespace Zjcs.Editor
{
    // These translated shaders contain the original executable keyword combinations,
    // which are a sparse subset of the Cartesian product emitted by multi_compile.
    // Never compile an absent program, or substitute another program for it.
    public sealed class OfficialSparseShaderVariants : IPreprocessShaders
    {
        private static readonly Dictionary<string, int> originalPrograms = new Dictionary<string, int>
        {
            ["Assets/Game/Runtime/Official/ProfessionUI/SpineSkeletonGraphicHeightClip.shader"] = 16,
            ["Assets/Game/Runtime/Official/Dungeons/Spine/SpineSkeletonGraphic.shader"] = 6,
            ["Assets/Game/Resources/Treasure/NativePromote/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/Combat/RoundUI/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Game/Runtime/Official/World/NativeWater/Shaders/EnvironmentNoise.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Home/Shaders/FruitTree_59de19d261370c02.shader"] = 272,
            ["Assets/Official/Home/DiningTable/Native/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/Home/Bed/Native/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/Home/Desk/Native/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/Home/Airship/Native/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/Home/Cart/Native/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/Home/UI/CartWindows/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/Home/UI/TaskWindow/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/Home/UI/TaskWindow/Converted/6a51e3ded6b39a3c.shader"] = 12,
            ["Assets/Official/Home/House/Native/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/Mainland/Native/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/Home/StorageBox/Native/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/Home/WeaponParts/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/Home/WeatherNative/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/Home/FruitTree/Native/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Game/Runtime/Official/Combat/Shaders/OfficialSummonSkeletonEffect2D.shader"] = 768,
            ["Assets/Game/Runtime/Official/World/NativeMap13Entities/Shaders/SpineSkeletonGraphicCustom_05649282.shader"] = 16,
            ["Assets/Game/Runtime/Official/World/NativeMap13Entities/Shaders/UniversalRenderPipelineSpineSkeletonEffect2D_19e49995.shader"] = 768,
            ["Assets/Game/Runtime/Official/World/NativeMap13Entities/Shaders/BoundEntity/UniversalRenderPipelineSpineSkeletonEffect2D_19e49995.shader"] = 768,
            ["Assets/Game/Runtime/Official/World/NativeMap13Entities/Shaders/BoundEntity/EffectNoiseMaskPro_6d8d993d.shader"] = 272,
            ["Assets/Game/Runtime/Official/World/NativeMap14/Shaders/Butterfly1.shader"] = 272,
            ["Assets/Game/Runtime/Offline/World/Map12/BuildingPreview.shader"] = 6,
            ["Assets/Official/Partners/UI/Card/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/Cast_Noise_Mask_Pro_0.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/ConquerorGraph_Noise_Mask_Pro_0.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/DarkStatus_Noise_Mask_Pro_0.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/ExtinctionBladeStatus_Noise_Mask_Pro.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/FearGraph_Noise_Mask_Pro_0.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/FirstPromotionStatus_Noise_Mask_Pro_0.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/FirstPromotionStatus_SpriteSequence.shader"] = 4,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/GroundEffectNoiseMaskPro.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/GridEntity_Noise_Mask_Pro_0.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/FireCoreSkillGraph_Noise_Mask_Pro.shader"] = 260,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/FinalShadowSkillGraph_Noise_Mask_Pro.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/FrenzyTotemSkillGraph_Noise_Mask_Pro.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/FrenzyTotemStatus_Noise_Mask_Pro.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/ShadowRevengeStatus_Noise_Mask_Pro.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/WarlockExplosionSkillGraph_Noise_Mask_Pro.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/QuickCastingSkillGraph_Noise_Mask_Pro.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/DivineThunderSkillGraph_Noise_Mask_Pro.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/LightScorchSkillGraph_Noise_Mask_Pro.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/LightScorchStatus_Noise_Mask_Pro.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/IceGuardianSkillGraph_Noise_Mask_Pro.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/IceGuardianStatus_Noise_Mask_Pro.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/WindRoarSkillGraph_Noise_Mask_Pro.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/WaterVortexSkillGraph_Noise_Mask_Pro.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/WaterSummonSkillGraph_Noise_Mask_Pro.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/MeteorFireSkillGraph_Noise_Mask_Pro.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/PotentialRebirthSkillGraph_Noise_Mask_Pro.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/RepellingWindSkillGraph_Noise_Mask_Pro.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/MonsterBodyEffect_Noise_Mask_Pro_0.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/MovementEffect_Noise_Mask_Pro_0.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/PartnerHp_Noise_Mask_Pro_0.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/PetFollower_Noise_Mask_Pro_0.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/PetTransfer_Noise_Mask_Pro_0.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/PlayerEffect_Noise_Mask_Pro_0.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/ProfessionStatus_Noise_Mask_Pro_0.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/SkillGraph_FullScreen-Polar.shader"] = 3,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/SkillGraph_Spine-SkeletonEffect-URP-2D.shader"] = 768,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/StatusAnimation_Noise_Mask_Pro_0.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/StatusFrozen_Noise_Mask_Pro_0.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/StatusMaterial_Noise_Mask_Pro_0.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/StatusOrbit_Noise_Mask_Pro_0.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/StatusSpineFollower_Noise_Mask_Pro_0.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/SummonRoleViews_Noise_Mask_Pro_0.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/SummonRoleViews_Noise_Mask_Pro.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/Track_Noise_Mask_Pro_0.shader"] = 272,
            ["Assets/Game/Runtime/Presentation/Combat/Shaders/WeaponPrefab_Noise_Mask_Pro_0.shader"] = 272,
            ["Assets/Official/Combat/NativeMonsters/OriginalSkeletonEffect.shader"] = 768,
            ["Assets/Official/Combat/SageRockSummonActor/OriginalSkeletonEffect.shader"] = 768,
            ["Assets/Official/Combat/SageVoodooDollActor/OriginalSkeletonEffect.shader"] = 768,
            ["Assets/Official/Combat/SoulSplashGroupActor3205/OriginalSkeletonEffect.shader"] = 768,
            ["Assets/Official/Combat/SoulSplashGroupActor3401/OriginalSkeletonEffect.shader"] = 768,
            ["Assets/Official/Combat/WaterSummonActor/OriginalSkeletonEffect.shader"] = 768,
            ["Assets/Official/Combat/FrenzyTotemActor/OriginalSkeletonEffect.shader"] = 768,
            ["Assets/Official/Combat/NativePartnerAssets/OriginalSkeletonEffect.shader"] = 768,
            ["Assets/Official/Combat/DemonResultRtModels/OriginalSkeletonEffect.shader"] = 768,
            ["Assets/Official/Combat/DemonResultRtModels/shaders/0acd001ab2a50fe9138876feb10a6193dd286155a16607a22e1c5900ec55c414.shader"] = 3,
            ["Assets/Official/Combat/DemonResultRtPrefab/Resources/Combat/DemonResultRtPrefab/Payload/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/Combat/DemonResultRtPrefab/Resources/Combat/DemonResultRtPrefab/Payload/Converted/a6ffae7daff41fb6.shader"] = 3,
            ["Assets/Official/Combat/DemonResultRtPrefab/Resources/Combat/DemonResultRtPrefab/Payload/Converted/b29a473e62738eea.shader"] = 768,
            ["Assets/Official/Combat/NativeMonsters/shaders/0acd001ab2a50fe9138876feb10a6193dd286155a16607a22e1c5900ec55c414.shader"] = 3,
            ["Assets/Official/DailyChallenges/ActivityRtMonsters/OriginalSkeletonEffect.shader"] = 768,
            ["Assets/Official/DailyChallenges/ActivityRtPrefab/Resources/DailyChallenges/ActivityRtPrefab/Payload/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/DailyChallenges/ActivityRtPrefab/Resources/DailyChallenges/ActivityRtPrefab/Payload/Converted/b29a473e62738eea.shader"] = 768,
            ["Assets/Official/DailyChallenges/Resources/ActivityMonsterIcons/Converted/893dda98db004c56.shader"] = 16,
            ["Assets/Official/DailyChallenges/Resources/ActivityMonsterIcons/Converted/b29a473e62738eea.shader"] = 768,
            ["Assets/Official/DailyChallenges/UI/Activity/Converted/4e00a32c496e3e94.shader"] = 16,
            ["Assets/Official/DailyChallenges/UI/Activity/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/DailyChallenges/UI/Activity/Converted/6a51e3ded6b39a3c.shader"] = 12,
            ["Assets/Official/DailyChallenges/UI/Activity/Converted/b29a473e62738eea.shader"] = 768,
            ["Assets/Official/DailyChallenges/UI/Rank/Converted/4e00a32c496e3e94.shader"] = 16,
            ["Assets/Official/DailyChallenges/UI/Rank/Converted/b29a473e62738eea.shader"] = 768,
            ["Assets/Official/Partners/UI/DetailActors/Converted/5dfd400a7875c92f.shader"] = 6,
            ["Assets/Official/Partners/UI/DetailActors/Converted/b29a473e62738eea.shader"] = 768,
            ["Assets/Official/Combat/ThemeUI/Resources/Combat/Theme/LuoTianYi/Converted/5dfd400a7875c92f.shader"] = 6,
            ["Assets/Official/Combat/ThemeUI/Resources/Combat/Theme/LuoTianYi/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/World/Shared/NativeMiniMapMarkersCurrent/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/World/Shared/NativeMiniMapPanelCurrent/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/World/Map/16/NativeStoryPlayables/Shaders/Noise_Mask_Pro.shader"] = 272,
            ["Assets/Official/Dungeons/Chests/Dependencies/Converted/5dfd400a7875c92f.shader"] = 6,
            ["Assets/Official/Combat/StageActors/3281/OriginalSkeletonEffect.shader"] = 768,
            ["Assets/Official/Combat/StageActors/3282/OriginalSkeletonEffect.shader"] = 768,
            ["Assets/Official/Combat/StageActors/3283/OriginalSkeletonEffect.shader"] = 768,
            ["Assets/Official/Dungeons/Effects/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/Home/NpcModels/Converted/b29a473e62738eea.shader"] = 768,
            ["Assets/Official/Home/NpcStoryPlayables/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/Home/Airship/Introductions/Converted/893dda98db004c56.shader"] = 16,
            ["Assets/Official/Home/Airship/Introductions/Converted/b29a473e62738eea.shader"] = 768,
            ["Assets/Game/Runtime/Official/World/NativeMap13Entities/Shaders/SkyboxProcedural_776bbedf.shader"] = 3,
            ["Assets/Official/Home/ActorPlayables/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/Home/Ground/Current/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/Home/Ground/Current/Converted/b29a473e62738eea.shader"] = 768,
            ["Assets/Official/Home/HouseOutside/Current/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/Home/RandomReward/Current/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/World/Map/10/NativeNpcPlayablesCurrent/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/World/Map/10/NativeNpcViewsCurrent/Converted/b29a473e62738eea.shader"] = 768,
            ["Assets/Official/World/Map/10/NativeRootCurrent/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/World/Shared/ChatEmojiNativeCurrent/Converted/5dfd400a7875c92f.shader"] = 6,
            ["Assets/Official/World/Shared/GatheringNativeCurrent/Dependencies/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/World/Shared/MapTrackingNativeCurrent/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/World/Shared/MapTrackingNativeCurrent/Converted/5dfd400a7875c92f.shader"] = 6,
            ["Assets/Official/World/Shared/MonsterModelsCurrent/3204/Converted/b29a473e62738eea.shader"] = 768,
            ["Assets/Official/World/Shared/MonsterModelsCurrent/3206/Converted/b29a473e62738eea.shader"] = 768,
            ["Assets/Official/World/Shared/MonsterModelsCurrent/3207/Converted/b29a473e62738eea.shader"] = 768,
            ["Assets/Official/World/Shared/MonsterModelsCurrent/3254/Converted/b29a473e62738eea.shader"] = 768,
            ["Assets/Official/World/Shared/MonsterModelsCurrent/3255/Converted/b29a473e62738eea.shader"] = 768,
            ["Assets/Official/World/Shared/MonsterModelsCurrent/3281/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/World/Shared/MonsterModelsCurrent/3281/Converted/b29a473e62738eea.shader"] = 768,
            ["Assets/Official/World/Shared/MonsterModelsCurrent/3282/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/World/Shared/MonsterModelsCurrent/3282/Converted/b29a473e62738eea.shader"] = 768,
            ["Assets/Official/World/Shared/MonsterModelsCurrent/3283/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/World/Shared/MonsterModelsCurrent/3283/Converted/b29a473e62738eea.shader"] = 768,
            ["Assets/Official/World/Shared/MonsterModelsCurrent/3401/Converted/b29a473e62738eea.shader"] = 768,
            ["Assets/Official/World/Shared/MonsterModelsCurrent/3411/Converted/b29a473e62738eea.shader"] = 768,
            ["Assets/Official/World/Shared/MonsterModelsCurrent/3603/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/World/Shared/MonsterModelsCurrent/3603/Converted/b29a473e62738eea.shader"] = 768,
            ["Assets/Official/World/Shared/MonsterViewsCurrent/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/World/Shared/NativeCharacterHonorsCurrent/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/World/Shared/NativeCharacterHonorsCurrent/Converted/6a51e3ded6b39a3c.shader"] = 12,
            ["Assets/Official/World/Shared/NativeIslandPlayerCurrent/Resources/IslandPlayer/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/World/Shared/NativePlayerBubblesCurrent/Converted/59de19d261370c02.shader"] = 272,
            ["Assets/Official/World/Shared/NativePlayerBubblesCurrent/Converted/5dfd400a7875c92f.shader"] = 6,
        };
        private static readonly Dictionary<string, Selection> selections = new Dictionary<string, Selection>();
        public int callbackOrder => -100;

        private sealed class Selection
        {
            public LocalKeyword[] Keywords;
            public string[] Names;
            public HashSet<int> Programs;
            public int PassCount;
        }

        public static void ValidateProgramDomains()
        {
            selections.Clear();
            AssetDatabase.StartAssetEditing();
            try
            {
                foreach (var original in originalPrograms)
                    AssetDatabase.ImportAsset(original.Key, ImportAssetOptions.ForceSynchronousImport | ImportAssetOptions.ForceUpdate);
            }
            finally { AssetDatabase.StopAssetEditing(); }
            int stages = 0;
            foreach (var original in originalPrograms)
            {
                Shader shader = AssetDatabase.LoadAssetAtPath<Shader>(original.Key);
                if (shader == null) throw new BuildFailedException("Original shader is missing: " + original.Key);
                Selection selection = Read(shader, original.Key, original.Value);
                selections.Add(original.Key, selection);
                stages += selection.PassCount * selection.Programs.Count * 2;
            }
            ValidateCoverage();
            if (stages != 153374) throw new BuildFailedException("Original shader stage domain changed: " + stages);
            Debug.Log("Original sparse shader domains validated: " + originalPrograms.Count + " assets / " + stages + " GPU stages.");
        }

        [MenuItem("Zjcs/Assets/Validate Original Sparse Shader Programs")]
        public static void Validate() => ValidatePrograms(originalPrograms, 153374);

        public static void ValidateCurrentSkillShaders()
        {
            string[] prefixes = { "FireCoreSkillGraph_", "ConquerorGraph_" };
            ValidateCoverage();
            ValidatePrograms(originalPrograms.Where(row => prefixes.Any(prefix =>
                Path.GetFileName(row.Key).StartsWith(prefix, StringComparison.Ordinal)))
                .ToDictionary(row => row.Key, row => row.Value), 2128, validateProject: false);
        }

        public static void ValidateHomeFurnitureShaders() => ValidatePrograms(originalPrograms.Where(row =>
            row.Key.StartsWith("Assets/Official/Home/", StringComparison.Ordinal))
            .ToDictionary(row => row.Key, row => row.Value), 23160, validateProject: false);

        public static void ValidateDiningTableShaders()
        {
            ValidateCoverage();
            ValidatePrograms(originalPrograms.Where(row => row.Key.StartsWith(
                "Assets/Official/Home/DiningTable/", StringComparison.Ordinal))
                .ToDictionary(row => row.Key, row => row.Value), 1088, validateProject: false);
        }

        public static void ValidateProtectiveRunes() => ValidatePrograms(originalPrograms.Where(row =>
            row.Key.StartsWith("Assets/Game/Runtime/Presentation/Combat/Shaders/ConquerorGraph_", StringComparison.Ordinal))
            .ToDictionary(row => row.Key, row => row.Value), 1088);

        public static void ValidateBattlecry() => ValidatePrograms(originalPrograms.Where(row =>
            row.Key.StartsWith("Assets/Game/Runtime/Presentation/Combat/Shaders/ConquerorGraph_", StringComparison.Ordinal))
            .ToDictionary(row => row.Key, row => row.Value), 1088);

        public static void ValidateSpiralWindBlade() => ValidatePrograms(originalPrograms.Where(row =>
            row.Key.StartsWith("Assets/Game/Runtime/Presentation/Combat/Shaders/ConquerorGraph_", StringComparison.Ordinal))
            .ToDictionary(row => row.Key, row => row.Value), 1088);

        public static void ValidateStarBurst() => ValidatePrograms(originalPrograms.Where(row =>
            row.Key.StartsWith("Assets/Game/Runtime/Presentation/Combat/Shaders/ConquerorGraph_", StringComparison.Ordinal))
            .ToDictionary(row => row.Key, row => row.Value), 1088);

        public static void ValidateWindOrbs() => ValidatePrograms(originalPrograms.Where(row =>
            row.Key.StartsWith("Assets/Game/Runtime/Presentation/Combat/Shaders/ConquerorGraph_", StringComparison.Ordinal))
            .ToDictionary(row => row.Key, row => row.Value), 1088);

        public static void ValidateTacticalAdaptation() => ValidatePrograms(originalPrograms.Where(row =>
            row.Key.StartsWith("Assets/Game/Runtime/Presentation/Combat/Shaders/ConquerorGraph_", StringComparison.Ordinal))
            .ToDictionary(row => row.Key, row => row.Value), 1088);

        public static void ValidateStandfastSoul() => ValidatePrograms(originalPrograms.Where(row =>
            row.Key.StartsWith("Assets/Game/Runtime/Presentation/Combat/Shaders/ConquerorGraph_", StringComparison.Ordinal))
            .ToDictionary(row => row.Key, row => row.Value), 1088);

        public static void ValidateStoneSkin() => ValidatePrograms(originalPrograms.Where(row =>
            row.Key.StartsWith("Assets/Game/Runtime/Presentation/Combat/Shaders/ConquerorGraph_", StringComparison.Ordinal))
            .ToDictionary(row => row.Key, row => row.Value), 1088);

        public static void ValidateRockSummonAssets() => ValidatePrograms(originalPrograms.Where(row =>
            row.Key == "Assets/Official/Combat/SageRockSummonActor/OriginalSkeletonEffect.shader"
            || row.Key.StartsWith("Assets/Game/Runtime/Presentation/Combat/Shaders/ConquerorGraph_", StringComparison.Ordinal))
            .ToDictionary(row => row.Key, row => row.Value), 2624, validateProject: false);

        public static void ValidateConquerorSkills() => ValidatePrograms(originalPrograms.Where(row =>
            row.Key.StartsWith("Assets/Game/Runtime/Presentation/Combat/Shaders/ConquerorGraph_", StringComparison.Ordinal))
            .ToDictionary(row => row.Key, row => row.Value), 1088);

        public static void ValidateFearStatus() => ValidatePrograms(originalPrograms.Where(row =>
            row.Key.StartsWith("Assets/Game/Runtime/Presentation/Combat/Shaders/FearGraph_", StringComparison.Ordinal))
            .ToDictionary(row => row.Key, row => row.Value), 1088);

        public static void ValidateConquerorStatus() => ValidatePrograms(originalPrograms.Where(row =>
            row.Key.StartsWith("Assets/Game/Runtime/Presentation/Combat/Shaders/ConquerorGraph_", StringComparison.Ordinal))
            .ToDictionary(row => row.Key, row => row.Value), 1088);

        public static void ValidateProfessionStatus() => ValidatePrograms(originalPrograms.Where(row =>
            row.Key.StartsWith("Assets/Game/Runtime/Presentation/Combat/Shaders/ProfessionStatus_", StringComparison.Ordinal)
            || row.Key.StartsWith("Assets/Game/Runtime/Presentation/Combat/Shaders/ConquerorGraph_", StringComparison.Ordinal))
            .ToDictionary(row => row.Key, row => row.Value), 2128);

        public static void ValidateBattleThemeUi()
        {
            ValidateProgramDomains();
            ValidatePrograms(originalPrograms.Where(row => row.Key.StartsWith(
                "Assets/Official/Combat/ThemeUI/", StringComparison.Ordinal))
                .ToDictionary(row => row.Key, row => row.Value), 1100);
        }

        private static void ValidatePrograms(IReadOnlyDictionary<string, int> programsToValidate, int expectedStages,
            bool validateProject = true)
        {
            bool previousAsync = ShaderUtil.allowAsyncCompilation;
            int stages = 0;
            try
            {
                ShaderUtil.allowAsyncCompilation = false;
                foreach (var original in programsToValidate)
                {
                    string path = original.Key;
                    // Clear messages left by a previous build of absent combinations.
                    AssetDatabase.ImportAsset(path, ImportAssetOptions.ForceSynchronousImport | ImportAssetOptions.ForceUpdate);
                    Shader shader = AssetDatabase.LoadAssetAtPath<Shader>(path);
                    if (shader == null) throw new BuildFailedException("Original shader is missing: " + path);
                    Selection selection = Read(shader, path, original.Value);
                    Debug.Log("Validating original shader programs: " + path);
                    selections[path] = selection;
                    var source = ShaderUtil.GetShaderData(shader).GetSubshader(0);
                    for (int pass = 0; pass < selection.PassCount; pass++)
                        foreach (int program in selection.Programs)
                        {
                            string[] keywords = selection.Names.Where((name, index) => (program & 1 << index) != 0).ToArray();
                            foreach (ShaderType stage in new[] { ShaderType.Vertex, ShaderType.Fragment })
                            {
                                var result = source.GetPass(pass).CompileVariant(stage, keywords,
                                    ShaderCompilerPlatform.D3D, BuildTarget.StandaloneWindows64);
                                if (!result.Success) throw new BuildFailedException("Original shader program failed: "
                                    + path + " " + pass + " " + stage + " " + string.Join(",", keywords));
                                stages++;
                            }
                        }
                    if (ShaderUtil.ShaderHasError(shader))
                        throw new BuildFailedException("Original shader has compilation errors: " + path);
                }
            }
            finally { ShaderUtil.allowAsyncCompilation = previousAsync; }
            if (stages != expectedStages) throw new BuildFailedException("Original shader stage count changed: " + stages);
            Debug.Log("Original sparse shaders: all " + stages + " Windows GPU stages across "
                + programsToValidate.Count + " original shader assets compiled.");
            if (validateProject) ProjectTools.Validate();
        }

        public void OnProcessShader(Shader shader, ShaderSnippetData snippet, IList<ShaderCompilerData> data)
        {
            string path = AssetDatabase.GetAssetPath(shader);
            if (!originalPrograms.TryGetValue(path, out int expected)) return;
            if (!selections.TryGetValue(path, out Selection selection))
            {
                selection = Read(shader, path, expected);
                selections.Add(path, selection);
            }
            int before = data.Count;
            for (int i = data.Count - 1; i >= 0; i--)
            {
                int signature = 0;
                for (int k = 0; k < selection.Keywords.Length; k++)
                    if (data[i].shaderKeywordSet.IsEnabled(selection.Keywords[k])) signature |= 1 << k;
                if (!selection.Programs.Contains(signature)) data.RemoveAt(i);
            }
            Debug.Log("[Original shader programs] " + shader.name + " " + snippet.passType + " "
                + snippet.shaderType + ": " + before + " -> " + data.Count);
        }

        private static Selection Read(Shader shader, string path, int expected)
        {
            var blocks = Regex.Matches(File.ReadAllText(path), @"CGPROGRAM\s*\n(.*?)ENDCG", RegexOptions.Singleline);
            string[] names = null;
            HashSet<int> programs = null;
            foreach (Match block in blocks)
            {
                string source = block.Groups[1].Value;
                string[] currentNames = ReadKeywordNames(source);
                if (currentNames.Length == 0 || currentNames.Length > 30
                    || names != null && !names.SequenceEqual(currentNames))
                    throw new BuildFailedException("Original shader keyword domain changed: " + path);
                names = currentNames;
                HashSet<int> currentPrograms = ReadExactPrograms(source, names);
                if (currentPrograms == null)
                    throw new BuildFailedException("Original shader exact keyword selection changed: " + path);
                if (currentPrograms.Count != expected || programs != null && !programs.SetEquals(currentPrograms))
                    throw new BuildFailedException("Recheck original shader program domains for each pass: " + path);
                programs = currentPrograms;
            }
            if (programs == null) throw new BuildFailedException("Original shader programs are missing: " + path);
            return new Selection { Keywords = names.Select(name => new LocalKeyword(shader, name)).ToArray(),
                Names = names, Programs = programs, PassCount = blocks.Count };
        }

        private static string[][] ReadKeywordGroups(string source) => Regex.Matches(source,
            @"(?m)^#pragma multi_compile(?:_local)?[ \t]+([^\r\n]+)\r?$")
            .Cast<Match>().Select(value => value.Groups[1].Value.Split((char[])null,
                StringSplitOptions.RemoveEmptyEntries)).ToArray();

        private static string[] ReadKeywordNames(string source)
        {
            var groups = ReadKeywordGroups(source);
            string[] names = groups.SelectMany(group => group).Where(value => value != "__" && value != "_")
                .OrderBy(value => value, StringComparer.Ordinal).ToArray();
            if (names.Length != names.Distinct(StringComparer.Ordinal).Count()
                || groups.Any(group => group.Length < 2 || group.Count(value => value == "__" || value == "_") > 1))
                throw new BuildFailedException("Invalid original shader keyword declarations.");
            return names;
        }

        private static long ReadDeclaredProgramCount(string source)
        {
            long count = 1;
            foreach (var group in ReadKeywordGroups(source)) count = checked(count * group.Length);
            return count;
        }

        private static HashSet<int> ReadExactPrograms(string source, string[] names)
        {
            var programs = new HashSet<int>();
            int depth = 0;
            foreach (Match branch in Regex.Matches(source,
                @"(?m)^\s*#(if|ifdef|ifndef|elif|else|endif)\b([^\r\n]*)"))
            {
                string directive = branch.Groups[1].Value;
                bool selectsProgram = directive == "if" && depth == 0 || directive == "elif" && depth == 1;
                if (directive == "else" && depth == 1) return null;
                if (directive == "if" || directive == "ifdef" || directive == "ifndef") depth++;
                else if (directive == "endif") depth--;
                // Platform branches inside an original program do not select variants.
                if (!selectsProgram) continue;
                string condition = branch.Groups[2].Value.Trim();
                MatchCollection terms = Regex.Matches(condition, @"(!?)defined\((\w+)\)");
                if (terms.Count != names.Length || string.Join(" && ", terms.Cast<Match>().Select(value => value.Value)) != condition
                    || !terms.Cast<Match>().Select(value => value.Groups[2].Value)
                        .OrderBy(value => value, StringComparer.Ordinal).SequenceEqual(names)) return null;
                int signature = 0;
                foreach (Match term in terms)
                    if (term.Groups[1].Value.Length == 0) signature |= 1 << Array.IndexOf(names, term.Groups[2].Value);
                if (!programs.Add(signature)) return null;
            }
            return depth == 0 && programs.Count > 0 ? programs : null;
        }

        public static void ValidateCoverage()
        {
            foreach (string file in Directory.EnumerateFiles(Application.dataPath, "*.shader", SearchOption.AllDirectories))
            {
                string path = "Assets" + file.Substring(Application.dataPath.Length).Replace('\\', '/');
                if (originalPrograms.ContainsKey(path)) continue;
                foreach (Match block in Regex.Matches(File.ReadAllText(file), @"CGPROGRAM\s*\n(.*?)ENDCG", RegexOptions.Singleline))
                {
                    string source = block.Groups[1].Value;
                    string[] names = ReadKeywordNames(source);
                    if (names.Length == 0 || names.Length > 30) continue;
                    HashSet<int> programs = ReadExactPrograms(source, names);
                    if (programs != null && programs.Count < ReadDeclaredProgramCount(source))
                        throw new BuildFailedException("Original sparse shader is not bound to the shared program filter: " + path);
                }
            }
            Debug.Log("Original sparse shader program coverage verified.");
        }
    }
}
