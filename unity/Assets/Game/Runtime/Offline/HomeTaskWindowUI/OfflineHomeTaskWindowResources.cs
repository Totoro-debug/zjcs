using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeHudUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Offline.ProfessionUI;

namespace Zjcs.Offline.HomeTaskWindowUI
{
    // Original state sprites resolve their serialized ContainerSource against
    // this window. Retain handles through the native closing animation; release
    // any still held when its root is destroyed, without a global scene loader.
    public sealed class OfflineHomeTaskWindowResources : MonoBehaviour, IHomeHudResourceLoader
    {
        OfflineProfessionImageResourceLoader images;
        readonly List<IDisposable> handles = new List<IDisposable>();
        public int HeldHandleCount { get; private set; }

        public void Configure(OfflineProfessionImageCatalog catalog)
        {
            if (images != null) throw new InvalidOperationException("Task window resources are already bound.");
            images = new OfflineProfessionImageResourceLoader(catalog);
        }

        public IHomeHudAssetHandle<T> LoadAssetByGuid<T>(string guid) where T : UnityEngine.Object
        {
            if (!this || images == null) throw new InvalidOperationException("Bind a live original task window resource scope.");
            var operation = images.LoadAssetByGuid<T>(guid);
            if (!operation.Result)
            {
                operation.Dispose();
                throw new InvalidOperationException("Original task window resource is unavailable: " + guid);
            }
            var handle = new Handle<T>(operation, () => HeldHandleCount--);
            handles.Add(handle); HeldHandleCount++;
            return handle;
        }
        public IHomeHudAssetHandle<T> LoadAssetAsyncByGuid<T>(string guid) where T : UnityEngine.Object => LoadAssetByGuid<T>(guid);

        void OnDestroy()
        {
            foreach (var handle in handles) handle.Dispose();
            handles.Clear();
        }

        sealed class Handle<T> : IHomeHudAssetHandle<T> where T : UnityEngine.Object
        {
            IProfessionAssetOperation<T> operation;
            Action released;
            public Handle(IProfessionAssetOperation<T> operation, Action released) { this.operation = operation; this.released = released; }
            public bool IsValid => operation != null && operation.IsValid;
            public int Status => IsValid ? operation.Status : 0;
            public T Result => operation?.Result;
            public T WaitForAsyncComplete() => Result;
            public event Action<IHomeHudAssetHandle<T>> Completed { add { if (IsValid) value?.Invoke(this); } remove { } }
            public void Dispose()
            {
                if (operation == null) return;
                operation.Dispose(); operation = null;
                released(); released = null;
            }
        }
    }
}
