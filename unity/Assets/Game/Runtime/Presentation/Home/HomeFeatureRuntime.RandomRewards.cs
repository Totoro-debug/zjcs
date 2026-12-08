using System;
using UnityEngine;
using Zjcs.Offline.HomeRandomRewards;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Official.HomeEntityBindings;
using Zjcs.Official.HomeEntityCreation;
using Zjcs.Official.HomeFurniture;
using Zjcs.Official.HomeRandomRewardItems;
using Zjcs.Official.HomeSkinConfiguration;
using Zjcs.Official.HomeUI;
using Zjcs.Official.ProfessionUI;
using Object = UnityEngine.Object;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeFeatureRuntime
    {
        internal int NativeRandomRewardCount => storage?.NativeRandomRewardCount ?? 0;
        internal void SynchronizeNativeRandomRewards() => storage?.RefreshNativeRandomRewards();

        internal sealed partial class NativeFurniture : IHomeRandomRewardItemServices
        {
            OfflineHomeRandomRewardBindings rewardBindings;
            HomeRandomReward rewardOwner;
            Transform rewardSlot;
            string rewardGroundLocation;
            OfflineProfessionImageResourceLoader rewardLeafResources;
            HomeSkinConfig rewardSkinConfiguration;
            Action<HomeEnvironmentType, int> rewardWeatherChanged;
            Action<EFurniture, int> rewardFurnitureChanged;
            int rewardWeather, rewardFruitTree;
            internal int RewardPreviewFruitTree;

            internal int NativeRandomRewardCount => rewardOwner
                ? rewardOwner.GetComponentsInChildren<HomeRandomRewardItem>().Length : 0;

            void OpenNativeRandomRewards(Transform slot)
            {
                rewardSlot = slot;
                rewardLeafResources = new OfflineProfessionImageResourceLoader(
                    Resources.Load<OfflineProfessionImageCatalog>("Home/NativeRewardLeafPrefabs"));
                rewardSkinConfiguration = Resources.Load<HomeSkinConfig>("Home/SkinConfiguration/HomeSkinConfig");
                if (!rewardSkinConfiguration) throw new InvalidOperationException("Original leaf configuration is unavailable.");
                rewardBindings = new OfflineHomeRandomRewardBindings(() => home.session, factory.Instantiate,
                    UnityEngine.Random.Range, list => entityRegistry.GetDatas(list), callback => {
                        entityRegistry.DataAdded += callback;
                        return new ActionDisposable(() => entityRegistry.DataAdded -= callback);
                    }, () => { home.DrainHomeInventory(); home.hud?.RefreshAll(); },
                    error => Debug.LogWarning("Home pickup commit failed: " + error.Message));
                RefreshNativeRandomRewards();
            }

            internal void RefreshNativeRandomRewards()
            {
                if (disposed || rewardBindings == null) return;
                int weather = PreviewWeatherId != 0 ? PreviewWeatherId : GetEnvironmentSkinId(HomeEnvironmentType.Weather);
                int tree = RewardPreviewFruitTree != 0 ? RewardPreviewFruitTree : GetFurnitureSkinId(EFurniture.FruitTree);
                int ground = decorationPreviewGroundId != 0 ? decorationPreviewGroundId : GetThemeSkinId(HomeThemeType.Ground);
                var variant = tables.GetWeatherOverride(ground, weather);
                string location = variant == null ? paths.GetThemePrefabPath(ground)
                    : paths.GetThemePrefabPath(ground, variant.PrefabName);
                if (location != rewardGroundLocation)
                {
                    using var handle = loader.LoadPrefab(location);
                    var original = handle.Result ? handle.Result.GetComponentInChildren<HomeRandomReward>(true) : null;
                    if (!original || original.Slots.Count != 29)
                        throw new InvalidOperationException("Original pickup hierarchy is unavailable: " + location);
                    // All six selected ground roots have identity transforms. Keep
                    // the original pickup subtree and every serialized slot intact.
                    if (original.transform.parent != handle.Result.transform
                        || handle.Result.transform.localPosition != Vector3.zero
                        || handle.Result.transform.localRotation != Quaternion.identity
                        || handle.Result.transform.localScale != Vector3.one)
                        throw new InvalidOperationException("Review original pickup ancestor transforms: " + location);
                    if (rewardOwner) { rewardOwner.gameObject.SetActive(false); Object.Destroy(rewardOwner.gameObject); }
                    rewardOwner = factory.Instantiate(original.gameObject, rewardSlot, false).GetComponent<HomeRandomReward>();
                    rewardGroundLocation = location;
                }
                if (weather != rewardWeather) {
                    rewardWeather = weather;
                    rewardWeatherChanged?.Invoke(HomeEnvironmentType.Weather, weather);
                }
                if (tree != rewardFruitTree) {
                    rewardFruitTree = tree;
                    rewardFurnitureChanged?.Invoke(EFurniture.FruitTree, tree);
                }
                rewardBindings.Synchronize();
            }

            void InstallNativeRandomRewards(GameObject root)
            {
                foreach (var owner in root.GetComponentsInChildren<HomeRandomReward>(true)) owner.Services = rewardBindings;
                foreach (var item in root.GetComponentsInChildren<HomeRandomRewardItem>(true)) item.Services = this;
            }

            void DisposeNativeRandomRewards()
            {
                if (rewardOwner) { rewardOwner.gameObject.SetActive(false); Object.Destroy(rewardOwner.gameObject); }
                rewardOwner = null;
                rewardBindings?.Dispose(); rewardBindings = null;
                rewardWeatherChanged = null; rewardFurnitureChanged = null;
            }

            IHomeEntitySkinData IHomeRandomRewardItemServices.PlayerData => new RewardSkinData(this);
            HomeSkinConfig IHomeRandomRewardItemServices.SkinConfiguration => rewardSkinConfiguration;
            IProfessionImageResourceLoader IHomeRandomRewardItemServices.Resources => rewardLeafResources;
            IHomeWeaponAnimationBindings IHomeRandomRewardItemServices.AnimationBindings => this;
            Func<int, int, int> IHomeRandomRewardItemServices.RandomRange => UnityEngine.Random.Range;
            IDisposable IHomeRandomRewardItemServices.SubscribeEnvironmentSkinChanged(Action<HomeEnvironmentType, int> callback)
            { rewardWeatherChanged += callback; return new ActionDisposable(() => rewardWeatherChanged -= callback); }
            IDisposable IHomeRandomRewardItemServices.SubscribeFurnitureSkinChanged(Action<EFurniture, int> callback)
            { rewardFurnitureChanged += callback; return new ActionDisposable(() => rewardFurnitureChanged -= callback); }

            sealed class RewardSkinData : IHomeEntitySkinData
            {
                readonly NativeFurniture owner;
                internal RewardSkinData(NativeFurniture owner) { this.owner = owner; }
                public int GetFurnitureSkinId(EFurniture type) => type == EFurniture.FruitTree && owner.RewardPreviewFruitTree != 0
                    ? owner.RewardPreviewFruitTree : owner.GetFurnitureSkinId(type);
                public int GetThemeSkinId(HomeThemeType type) => owner.GetThemeSkinId(type);
                public int GetEnvironmentSkinId(HomeEnvironmentType type) => type == HomeEnvironmentType.Weather && owner.PreviewWeatherId != 0
                    ? owner.PreviewWeatherId : owner.GetEnvironmentSkinId(type);
            }
        }
    }
}
