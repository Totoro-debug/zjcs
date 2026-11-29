using System;
using UnityEngine;

namespace Zjcs.Offline.ProfessionUI
{
    public sealed class ProfessionNativeHomePlayerAssets : ScriptableObject
    {
        [Serializable] public sealed class ControllerBinding { public string Address; public RuntimeAnimatorController Controller; }
        [Serializable] public sealed class MotionBinding { public string Name; public AnimationClip Clip; }
        public GameObject Prefab;
        public TextAsset Hierarchy;
        public ControllerBinding[] Controllers;
        public MotionBinding[] Motions;

        public static ProfessionNativeHomePlayerAssets Load()
        {
            var assets = Resources.Load<ProfessionNativeHomePlayerAssets>("Home/NativePlayer/assets");
            if (!assets || !assets.Prefab || !assets.Hierarchy || assets.Controllers == null || assets.Motions == null)
                throw new InvalidOperationException("Original native Home player assets are not bound.");
            return assets;
        }

        public RuntimeAnimatorController LoadAnimator(string address)
        {
            foreach (var binding in Controllers)
                if (binding.Address == address) return binding.Controller;
            return null;
        }

        public AnimationClip Motion(string name)
        {
            foreach (var binding in Motions)
                if (binding.Name == name && binding.Clip) return binding.Clip;
            throw new NotSupportedException("Original forced Home player motion is not bound: " + name);
        }
    }
}
