using System;
using UnityEngine;

namespace Zjcs.Official.NpcAdventureUI
{
    // Current native metadata and resource bindings. Local qualification and
    // player state belong to the host, outside this source catalog.
    public sealed class NpcSelectionAssets : ScriptableObject
    {
        [Serializable] public sealed class NpcRow
        {
            public int Id, TravelProfession;
            public string FigureImage, SmallBgImage, NameKey;
        }
        [Serializable] public sealed class LevelRow
        {
            public int ClassId, Rank, MinLevel, MaxLevel, ProfessionDetailId;
        }
        [Serializable] public sealed class ProfessionRow
        {
            public int ClassId, Profession, SkillLevelOffset;
            public int[] ActiveSkills, ActiveSkillRanks, PassiveSkills, PassiveSkillRanks;
        }
        [Serializable] public sealed class ItemRow
        {
            public int ClassId, ItemType, Rank, Quality;
            public bool CanOverlap;
            public string RawIcon, IconEffect;
        }
        [Serializable] public sealed class RankRow { public int Rank, Quality, RankAddition; }
        [Serializable] public sealed class ImageRow
        {
            public string Path, AssetGuid;
            public Sprite Sprite;
        }
        [Serializable] public sealed class ProfessionImageRow
        {
            public int Profession;
            public string AssetGuid;
            public Sprite Sprite;
        }
        public string Manifest;
        public int MaximumPlayers, DefaultSkillPlanOfInfoPanel, SkillPlanMaxCount, ActiveSlots, PassiveSlots;
        public NpcRow[] Npcs;
        public LevelRow[] Levels;
        public ProfessionRow[] Professions;
        public ItemRow[] Items;
        public RankRow[] Ranks;
        public ImageRow[] Images;
        public ProfessionImageRow[] ProfessionImages;
        public GameObject SkillIconPrefab, EmptyIconPrefab;
        public Zjcs.Official.ProfessionUI.ItemIconConfig ItemConfig;
        public Zjcs.Official.ProfessionUI.ItemIconAttachmentConfig AttachmentConfig;
        public GameObject HintPrefab;
        public string HintAssetGuid;
        public TextAsset Colors;

        public static NpcSelectionAssets LoadDefault()
        {
            var result=Resources.Load<NpcSelectionAssets>("NpcAdventure/SelectionAssets");
            if(!result || string.IsNullOrEmpty(result.Manifest))
                throw new InvalidOperationException("The current native NPC selection catalog is missing or has an incorrect source.");
            return result;
        }
    }
}
