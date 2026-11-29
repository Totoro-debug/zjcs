using System;
using Spine.Unity;
using UnityEngine;
using Zjcs.Presentation.Combat;

namespace Zjcs.Presentation.Opening
{
    /// <summary>Serialized legacy import data for the editor asset tool.
    /// Runtime NPCs use the shared battle model and Mecanim catalogs.</summary>
    [CreateAssetMenu(menuName = "Zjcs/Opening NPC Model Catalog")]
    public sealed class OpeningNpcModelCatalog : ScriptableObject
    {
        public const string DefaultResourcePath = "Opening/OpeningNpcModelCatalog";

        [Serializable]
        public sealed class Entry
        {
            public int classId;
            public SkeletonDataAsset skeleton;
            public string skin = string.Empty;
            public float scale = 0.01f;
            public string[] skins = Array.Empty<string>();
            public OfficialBattleAnimationAlias[] animations = Array.Empty<OfficialBattleAnimationAlias>();
        }

        [SerializeField] private Entry[] entries = Array.Empty<Entry>();

        public static OpeningNpcModelCatalog LoadDefault()
        {
            return Resources.Load<OpeningNpcModelCatalog>(DefaultResourcePath);
        }

    }
}
