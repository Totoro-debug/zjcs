using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.MapRootFog;

namespace Zjcs.Offline.World.NativeMapRootPresentation
{
    // CloudController2 writes its mask texture in Awake and creates one more
    // material in Initialize. Both belong to this live map, never its assets.
    public sealed class NativeMapRootMaterialScope : IDisposable
    {
        private readonly Dictionary<Material, Material> clones = new Dictionary<Material, Material>();
        private readonly HashSet<Material> owned = new HashSet<Material>();
        private readonly HashSet<CloudController2> controllers = new HashSet<CloudController2>();
        private bool disposed;

        public void Bind(CloudController2 cloud)
        {
            if (disposed) throw new ObjectDisposedException(nameof(NativeMapRootMaterialScope));
            if (!cloud) throw new ArgumentNullException(nameof(cloud));
            if (cloud.gameObject.activeInHierarchy)
                throw new InvalidOperationException("Bind original cloud materials before Awake on an inactive instance.");
            if (!controllers.Add(cloud)) throw new InvalidOperationException("Original cloud instance is already owned.");
            foreach (var renderer in cloud.GetComponentsInChildren<Renderer>(true))
            {
                var materials = renderer.sharedMaterials;
                for (int i = 0; i < materials.Length; i++) materials[i] = Clone(materials[i]);
                renderer.sharedMaterials = materials;
            }
            cloud.CloudMat = Clone(cloud.CloudMat);
            cloud.DisappearMat = Clone(cloud.DisappearMat);
            cloud.CloudMaskMat = Clone(cloud.CloudMaskMat);
        }
        private Material Clone(Material source)
        {
            if (!source) return null;
            if (!clones.TryGetValue(source, out var clone))
            {
                clone = UnityEngine.Object.Instantiate(source);
                clones.Add(source, clone); owned.Add(clone);
            }
            return clone;
        }
        public void CaptureInitialized(CloudController2 cloud)
        {
            if (disposed) throw new ObjectDisposedException(nameof(NativeMapRootMaterialScope));
            if (!cloud || !controllers.Contains(cloud)) throw new ArgumentException("The owning original cloud controller is required.", nameof(cloud));
            // Call immediately after the original root's Start/Load sequence.
            // SetupMat has now replaced the renderer's material with its clone.
            if (cloud.Cloud && cloud.Cloud.sharedMaterial) owned.Add(cloud.Cloud.sharedMaterial);
        }
        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            foreach (var material in owned) if (material) UnityEngine.Object.Destroy(material);
            owned.Clear(); clones.Clear(); controllers.Clear();
        }
    }
}
