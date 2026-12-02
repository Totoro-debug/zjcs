using UnityEngine;
namespace Zjcs.Official.MainlandUI
{
    public sealed class WorldMapCutSence : MonoBehaviour
    {
        [SerializeField] private Animation mAnimation;
        [SerializeField] private AnimationClip mOpenAnimClip, mCloseAnimClip;
        public float Open() { mAnimation.Play(mOpenAnimClip.name); return mOpenAnimClip.length; }
        public float Close() { mAnimation.Play(mCloseAnimClip.name); return mCloseAnimClip.length; }
    }
}
