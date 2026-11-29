using System;
using UnityEngine;

namespace Zjcs.Official.DungeonImages
{
    public sealed class OfficialDungeonResultGradeCatalog : ScriptableObject
    {
        public const string ResourcePath = "Dungeons/ResultGrades/Catalog";
        [Serializable] public sealed class Entry { public int Grade; public Sprite Sprite; }
        public string Manifest;
        public Entry[] Entries = Array.Empty<Entry>();

        public static Sprite Find(int grade)
        {
            var catalog = Resources.Load<OfficialDungeonResultGradeCatalog>(ResourcePath);
            if (!catalog) throw new InvalidOperationException("The current dungeon result grade catalog is missing.");
            foreach (var entry in catalog.Entries)
                if (entry.Grade == grade) return entry.Sprite;
            return null;
        }
    }
}
