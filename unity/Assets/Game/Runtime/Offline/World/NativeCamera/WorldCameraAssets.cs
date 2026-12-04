using UnityEngine;
using Zjcs.Official.World.NativeCamera;

namespace Zjcs.Offline.World.NativeCamera
{
    public sealed class WorldCameraAssets : ScriptableObject
    {
        public GameObject Prefab;
        public CameraControlSettings Settings;

        public static WorldCameraAssets LoadDefault()
        {
            var assets = Resources.Load<WorldCameraAssets>("WorldCameraAssets");
            if (!assets || !assets.Prefab || !assets.Settings)
                throw new System.IO.InvalidDataException("The complete original world camera is not bound.");
            return assets;
        }
    }
}
