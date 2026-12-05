using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Official.ProfessionUI;
using Object=UnityEngine.Object;

namespace Zjcs.Offline.PartnersUI
{
    // Complete original UI part prefabs, configured before their first Awake.
    // Uses the existing weapon model/material/texture catalogs and shared pose.
    public sealed class OfflineNativeUiPartBindings : IProfessionAppearancePartBindings, IProfessionAppearanceTextureBindings, IDisposable
    {
        readonly OfflineProfessionAppearancePartBindings prefabs;
        readonly ProfessionNativeWeaponCatalog catalog;
        readonly ProfessionNativeWeaponTextureResources textures;
        readonly AppearanceAssetManager manager;
        readonly OfflineProfessionWeaponTextureResources materials;
        readonly HashSet<string> textureGuids;
        IProfessionAppearanceTextureBindings previous;
        bool registered,disposed;
        public AppearanceConfig Config => prefabs.Config;

        public OfflineNativeUiPartBindings(AppearanceConfig config, SpineSkinInfoParser skins,
            OfflineProfessionImageCatalog prefabs, ProfessionNativeWeaponCatalog catalog,
            ProfessionNativeWeaponTextureResources textures)
        {
            this.catalog=catalog?catalog:throw new ArgumentNullException(nameof(catalog));
            this.textures=textures?textures:throw new ArgumentNullException(nameof(textures));
            this.prefabs=new OfflineProfessionAppearancePartBindings(config,skins,prefabs);
            manager=new AppearanceAssetManager(textures.ManagerConfig,LowMemory);
            materials=new OfflineProfessionWeaponTextureResources(config,manager,textures);
            textureGuids=new HashSet<string>(textures.TextureGuids,StringComparer.Ordinal);
        }
        static IDisposable LowMemory(Action callback)
        { Application.lowMemory+=callback.Invoke;return new Release(()=>Application.lowMemory-=callback.Invoke); }
        public void RegisterTextures()
        {
            if(disposed)throw new ObjectDisposedException(nameof(OfflineNativeUiPartBindings));
            if(registered)throw new InvalidOperationException("Register this native UI part owner once.");
            previous=ProfessionAppearanceTextureBindings.Current;
            ProfessionAppearanceTextureBindings.Current=this;registered=true;
        }
        public bool HasEffect(string skinName)=>prefabs.HasEffect(skinName);
        public IProfessionAppearancePartAsset LoadPrefab(string path)=>prefabs.LoadPrefab(path);
        public GameObject Instantiate(GameObject prefab,Transform parent,bool worldPositionStays)
        {
            if(disposed)throw new ObjectDisposedException(nameof(OfflineNativeUiPartBindings));
            var staging=new GameObject("InactiveNativeUiPart",typeof(RectTransform));staging.SetActive(false);
            GameObject root=null;
            var poses=new List<NativeUiAnimationPose>();
            try {
                staging.transform.SetParent(parent,false);
                root=Object.Instantiate(prefab,staging.transform,worldPositionStays);
                bool active=root.activeSelf;root.SetActive(false);
                foreach(var graphic in root.GetComponentsInChildren<ProfessionNativeUiGraphic>(true)) {
                    if(graphic.skeletonDataAsset!=catalog.Model)throw new InvalidOperationException("Bind the selected original shared weapon model.");
                    var pose=new NativeUiAnimationPose(catalog.Model,graphic,
                        (page,blend)=>blend==0?graphic.material:blend==1?graphic.additiveMaterial:blend==2?graphic.multiplyMaterial:blend==3?graphic.screenMaterial:
                            throw new NotSupportedException("Unbound original UI part blend mode: "+blend),
                        page=>catalog.FindPage(page).Placeholder);
                    poses.Add(pose);graphic.Configure(pose);
                }
                foreach(var lite in root.GetComponentsInChildren<AppearanceUILite>(true))lite.Configure(materials);
                foreach(var part in root.GetComponentsInChildren<AppearanceSkeletonPart>(true))part.ConfigurePart(this);
                root.AddComponent<OfflineUiBindingLifetime>().Token=new Release(()=>{foreach(var pose in poses)pose.Dispose();});
                root.transform.SetParent(parent,worldPositionStays);root.SetActive(active);
                return root;
            }
            catch { if(root)Object.Destroy(root);foreach(var pose in poses)pose.Dispose();throw; }
            finally {Object.Destroy(staging);}
        }
        public IProfessionUnsafeAssetHandle<T> LoadAssetSyncByGuid<T>(string guid) where T:Object
            =>textureGuids.Contains(guid)?materials.LoadAssetSyncByGuid<T>(guid):
                previous?.LoadAssetSyncByGuid<T>(guid)??throw new InvalidOperationException("Unbound original UI texture: "+guid);
        public Material GetAtlasMaterial(ScriptableObject atlas,int materialIndex)
            =>atlas==textures.Atlas?materials.GetAtlasMaterial(atlas,materialIndex):
                previous?.GetAtlasMaterial(atlas,materialIndex)??throw new InvalidOperationException("Unbound original UI atlas.");
        public void Dispose()
        {
            if(disposed)return;
            if(registered) {
                if(!ReferenceEquals(ProfessionAppearanceTextureBindings.Current,this))
                    throw new InvalidOperationException("Dispose native UI texture owners after their child owners.");
                ProfessionAppearanceTextureBindings.Current=previous;previous=null;registered=false;
            }
            disposed=true;
            manager.Dispose();
        }
        sealed class Release:IDisposable
        {
            Action release;internal Release(Action release){this.release=release;}
            public void Dispose(){var callback=release;release=null;callback?.Invoke();}
        }
    }
}
