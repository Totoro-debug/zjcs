using System.Collections.Generic;
using UnityEngine;

namespace Zjcs.Official.ProfessionUI
{
    // Current launch-source/AnimationSoundPlayer.cs; event posting uses the local sound host.
    [RequireComponent(typeof(AkGameObj))]
    public sealed class AnimationSoundPlayer : MonoBehaviour
    {
        [SerializeField] private List<OfficialWwiseEvent> mEvents;
        public void PostEvent(int index)
        {
            if (index < 0 || index >= mEvents.Count)
                Debug.LogError($"index out of range, index:{index}, event count:{mEvents.Count}");
            mEvents[index].Post(gameObject);
        }
    }
}
