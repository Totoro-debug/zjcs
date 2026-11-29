using System;
using UnityEngine;

namespace Zjcs.Presentation.Home
{
    [Serializable]
    public sealed class DailyDungeonEffectsCatalog
    {
        public const string ResourcePath = "Dungeons/Effects/catalog";
        public const string AudioResourcePath = "Dungeons/Effects/AudioCatalog";

        [Serializable] public sealed class GradeEffect { public int chestId; public string effect; }
        [Serializable] public sealed class QualityEffect { public int quality; public string open, loopEquip, loopPiece; }
        [Serializable] public sealed class QualityChange { public int quality; public string effect; }

        public string manifest, openChest, otherOpenChest, defaultQualityChange;
        public GradeEffect[] grades;
        public QualityEffect[] qualities;
        public QualityChange[] resultQualityChanges;

        public static DailyDungeonEffectsCatalog Load()
        {
            var asset = Resources.Load<TextAsset>(ResourcePath);
            if (!asset) throw new InvalidOperationException("The current native dungeon effects catalog is missing.");
            return JsonUtility.FromJson<DailyDungeonEffectsCatalog>(asset.text);
        }
    }
}
