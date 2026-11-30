using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeEntityCreation;
using Zjcs.Official.HomeEntityRuntime;
using Zjcs.Official.HomeUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.HomeNativeAssets
{
    // The original HomeEntityManagerMono binds clips/data, replaces the shared
    // slots, then recreates furniture. Removing room data restores base slots
    // and releases furniture before the old theme instance is destroyed.
    public sealed class HomeNativeRoomBinding : IHomeEntityManagerContext, IDisposable
    {
        readonly IHomeEntityManagerContext owner;
        readonly Dictionary<EFurniture, Transform> slots;
        readonly Dictionary<EFurniture, Transform> originalSlots;
        readonly HashSet<EFurniture> supported;
        readonly FurnitureEntityCreator furniture;
        readonly ThemeEntityCreator themes;
        HomeSlotEntityData room;
        bool disposed;

        public HomeNativeRoomBinding(IHomeEntityManagerContext owner,
            Dictionary<EFurniture, Transform> furnitureSlots, IEnumerable<EFurniture> supportedFurniture,
            Transform houseSlot)
        {
            this.owner = owner ?? throw new ArgumentNullException(nameof(owner));
            slots = furnitureSlots ?? throw new ArgumentNullException(nameof(furnitureSlots));
            originalSlots = new Dictionary<EFurniture, Transform>(slots);
            supported = new HashSet<EFurniture>(supportedFurniture ?? throw new ArgumentNullException(nameof(supportedFurniture)));
            if (!houseSlot) throw new ArgumentNullException(nameof(houseSlot));
            furniture = new FurnitureEntityCreator(slots, null);
            themes = new ThemeEntityCreator(new Dictionary<HomeThemeType, Transform> { { HomeThemeType.House, houseSlot } });
        }

        public GameObject House { get; private set; }
        public HomeSlotEntityData Room => room;
        public GameObject Open()
        {
            if (disposed) throw new ObjectDisposedException(nameof(HomeNativeRoomBinding));
            return themes.GetOrCreate(HomeThemeType.House, this);
        }
        public void ChangeHouse(int skinId)
        {
            if (disposed) throw new ObjectDisposedException(nameof(HomeNativeRoomBinding));
            themes.OnSkinChanged(HomeThemeType.House, skinId, this, out _);
        }
        public GameObject GetFurniture(EFurniture type)
        {
            if (disposed) throw new ObjectDisposedException(nameof(HomeNativeRoomBinding));
            if (!supported.Contains(type)) throw new ArgumentOutOfRangeException(nameof(type));
            return furniture.GetOrCreate(type, this);
        }
        public void ChangeFurniture(EFurniture type, int skinId)
        {
            if (disposed) throw new ObjectDisposedException(nameof(HomeNativeRoomBinding));
            if (!supported.Contains(type)) throw new ArgumentOutOfRangeException(nameof(type));
            furniture.OnSkinChanged(type, skinId, this, out _);
        }
        public void RefreshWeather()
        {
            if (disposed) throw new ObjectDisposedException(nameof(HomeNativeRoomBinding));
            themes.ReCreateAll(this);
            furniture.ReCreateAll(this);
        }
        public void OnEntityCreated(GameObject instance)
        {
            owner.OnEntityCreated(instance);
            if (!instance.TryGetComponent<HomeSlotEntityData>(out var data)) return;
            House = instance;
            room = data;
            foreach (var pair in data.FurnitureDict)
                if (supported.Contains(pair.Key)) slots[pair.Key] = pair.Value;
            furniture.ReCreateAll(this);
        }
        public void OnEntityWillDestroy(GameObject instance)
        {
            owner.OnEntityWillDestroy(instance);
            if (!instance || instance != House) return;
            foreach (var pair in room.FurnitureDict) {
                if (!supported.Contains(pair.Key)) continue;
                if (originalSlots.TryGetValue(pair.Key, out var slot)) slots[pair.Key] = slot;
                else slots.Remove(pair.Key);
            }
            furniture.ReleaseAll(this);
            room = null;
            House = null;
        }
        public IHomeEntityResourceLoader ResourceLoader => owner.ResourceLoader;
        public IHomeFurnitureChangePublisher FurnitureChangePublisher => owner.FurnitureChangePublisher;
        public IHomeEntitySkinData PlayerData => owner.PlayerData;
        public IHomeEntityPrefabTables Tables => owner.Tables;
        public HomeEntityPrefabPaths PrefabPaths => owner.PrefabPaths;
        public int PreviewWeatherId => owner.PreviewWeatherId;
        public GameObject Instantiate(GameObject prefab, Transform parent, bool worldPositionStays)
            => owner.Instantiate(prefab, parent, worldPositionStays);
        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            themes.ReleaseAll(this);
            furniture.ReleaseAll(this);
        }
    }
}
