using System;
using UnityEngine;

namespace Zjcs.Presentation.Combat
{
    public sealed class OfficialBattleNpcMecanimCatalog : ScriptableObject
    {
        [Serializable] public sealed class Entry
        {
            public int NpcId, EntityId;
            public RuntimeAnimatorController Controller;
            public TextAsset Settings;
            public Spine.Unity.SkeletonDataAsset Skeleton;
        }
        public Shader Shader;
        public Entry[] Entries = Array.Empty<Entry>();
        public static OfficialBattleNpcMecanimCatalog Load() => Resources.Load<OfficialBattleNpcMecanimCatalog>("Combat/NpcMecanim/catalog");
        public Entry Find(int npcId) => Array.Find(Entries, entry => entry.NpcId == npcId);
    }
}
