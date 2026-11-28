using System;
using UnityEngine;
namespace Zjcs.Official.BattleSpeedUI
{
    [Serializable]
    public sealed class BattleSpeedEventValue
    {
        // Keep the SDK Event/BaseType serialized wrapper and native reference.
        [SerializeField,HideInInspector] private int idInternal;
        [SerializeField,HideInInspector] private byte[] valueGuidInternal;
        public BattleSpeedSoundEvent WwiseObjectReference;
        public void Post(GameObject owner, IBattleSpeedAudio audio)
        {
            if(WwiseObjectReference==null)return;
            audio.Post(WwiseObjectReference.id,owner);
        }
    }
}
