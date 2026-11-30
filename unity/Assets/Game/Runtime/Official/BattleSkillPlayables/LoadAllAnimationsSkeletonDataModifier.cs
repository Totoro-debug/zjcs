using Spine;
using Spine.Unity;
using UnityEngine;

namespace AppearanceSystem.SpineExt
{
    // The selected original application Apply method is empty. Keep the
    // serialized modifier and its SDK lifecycle rather than dropping the asset.
    [CreateAssetMenu(menuName = "AppearanceSystem/LoadAllAnimationsSkeletonDataModifier", fileName = "LoadAllAnimationsSkeletonDataModifier")]
    public sealed class LoadAllAnimationsSkeletonDataModifier : SkeletonDataModifierAsset
    {
        public override void Apply(SkeletonData skeletonData) { }
    }
}
