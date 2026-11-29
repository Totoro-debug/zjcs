using System;
using UnityEngine;

namespace Zjcs.Presentation.Home
{
    [Serializable]
    public sealed class DailyDungeonChestCatalog
    {
        public const string ResourcePath = "Dungeons/Chests/catalog";
        public const string DefaultMaterialPath = "Dungeons/Chests/Materials/SkeletonGraphicDefault";

        [Serializable] public sealed class ChestEntry { public int chestId; public string resource; }
        [Serializable] public sealed class GradeEntry { public int grade, chestId; }
        [Serializable] public sealed class AwardRow
        {
            public string awardRoot;
            public float showInterval, defaultSlotScale;
            public int scrollMinCount;
        }

        public string manifest;
        public ChestEntry[] chests;
        public GradeEntry[] grades;
        public AwardRow row;

        public static DailyDungeonChestCatalog Load()
        {
            var asset = Resources.Load<TextAsset>(ResourcePath);
            if (!asset) throw new InvalidOperationException("The current native dungeon chest catalog is missing.");
            return JsonUtility.FromJson<DailyDungeonChestCatalog>(asset.text);
        }
    }
}
