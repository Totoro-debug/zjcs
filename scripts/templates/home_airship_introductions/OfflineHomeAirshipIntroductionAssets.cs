using System;
using UnityEngine;
using Zjcs.Offline.NativeSpine;
using Zjcs.Offline.ProfessionUI;

namespace Zjcs.Offline.HomeAirshipUI
{
    public sealed class OfflineHomeAirshipIntroductionAssets : ScriptableObject
    {
        [Serializable] public sealed class Text { public string Key, Value; }
        [Serializable] public sealed class Alias { public string Path, Address; }
        [Serializable] public sealed class Page
        {
            public int ActivityId;
            public GameObject Prefab;
            public NativeSpineAppearanceCatalog Appearance;
            public OfflineProfessionImageCatalog Images;
            public Alias[] Aliases = Array.Empty<Alias>();
            public Text[] Texts = Array.Empty<Text>();
        }
        public string Manifest;
        public Page[] Pages = Array.Empty<Page>();
    }
}
