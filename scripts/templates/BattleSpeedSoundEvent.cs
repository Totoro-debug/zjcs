using UnityEngine;
namespace Zjcs.Official.BattleSpeedUI
{
    // Serialized AK.Wwise.EventReference fields; the scene audio host owns playback.
    public sealed class BattleSpeedSoundEvent : ScriptableObject
    {
        public string objectName;
        public uint id;
        public string guid;
    }
}
