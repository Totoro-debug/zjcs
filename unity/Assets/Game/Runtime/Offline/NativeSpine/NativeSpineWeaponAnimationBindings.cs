using Spine.Unity;
using UnityEngine;
using Zjcs.Official.HomeFurniture;

namespace Zjcs.Offline.NativeSpine
{
    // The current local skeleton payload contains the original split timelines.
    // Reuse its resource endpoint if a requested clip is not already cached.
    internal sealed class NativeSpineWeaponAnimationBindings : IHomeWeaponAnimationBindings
    {
        public static readonly NativeSpineWeaponAnimationBindings Instance = new NativeSpineWeaponAnimationBindings();
        public Spine.Animation GetOrLoadSpineAnimation(ISkeletonComponent component,string name)
        {
            if (!(component is MonoBehaviour owner) || string.IsNullOrEmpty(name) || !component.SkeletonDataAsset)
                return null;
            var data=component.SkeletonDataAsset.GetSkeletonData(true);
            if (data==null)return null;
            var animation=data.FindAnimation(name);
            if (animation!=null)return animation;
            var lazy=owner.GetComponent<SpineLazyAnimLoad>();
            if (!lazy || lazy.ResourceLoader==null || !lazy.SplitBinarySo)return null;
            var assetName=component.SkeletonDataAsset.name;
            if (!string.IsNullOrEmpty(assetName) && !lazy.SplitBinarySo.name.Contains(assetName))return null;
            return lazy.ResourceLoader.TryLoad(component,name,lazy.SplitBinarySo,out animation)?animation:null;
        }
        public void UpdateAnimation(SkeletonRenderer renderer)
        {
            if (renderer.TryGetComponent<SkeletonMecanim>(out var mecanim))mecanim.ApplyAnimation();
            else if (renderer.TryGetComponent<SkeletonAnimation>(out var animation))animation.ApplyAnimation();
            renderer.LateUpdateMesh();
        }
        public void UpdateAnimation(SkeletonGraphic graphic)
        { graphic.ApplyAnimation();graphic.UpdateMesh(); }
    }
}
