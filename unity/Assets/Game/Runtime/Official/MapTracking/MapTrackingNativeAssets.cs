using UnityEngine;
namespace Zjcs.Official.MapTracking
{
    public sealed class MapTrackingNativeAssets : ScriptableObject
    {
        [System.Serializable] public sealed class Resource { public string Path; public UnityEngine.Object Asset; }
        public Resource[] Resources;
        [System.Serializable] public sealed class Text { public string Key, Value; }
        public Text[] Texts;
        public DirectionGuiderDisplayConfig DisplayConfig;
        public GameObject ItemPanel, TaskPanel, WorldWay;
        public GameObject ItemIconPrefab;
        public string ItemParent, TaskParent, WayParent;
        public string SafeAreaPath;
        public float PaddingTop, PaddingBottom;
        public bool DisableTopAdapt, DisableBottomAdapt;
        public GameObject AutoTouchDialog, AutoKillDialog;
        public GameObject AutoWindowMask;
        public MapAutoInteractionHandlerConfig AutoConfig;
        public MapPlayerInteractionTrackerConfig InteractionTrackerConfig;
        [System.Serializable] public sealed class Sound { public uint EventId; public AudioClip Clip; }
        public Sound[] Sounds;
    }
}
