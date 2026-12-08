using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeEntityBindings;
using Zjcs.Official.HomeEntityCreation;
using Zjcs.Official.HomeEntityRuntime;
using Zjcs.Official.HomeUI;

namespace Zjcs.Offline.HomeNativeAssets
{
    // Local instance boundary for HomeEntityManager/Mono's provider registration
    // and keyed furniture/theme lookup. The original creators own the instances.
    public sealed class HomeNativeEntityRegistry : Zjcs.Official.HomeEntityRuntime.IHomeEntityManager, IHomeEntityDataAgent
    {
        readonly Func<EFurniture, GameObject> furniture;
        readonly Func<HomeThemeType, GameObject> themes;
        readonly Dictionary<Type, HashSet<HomeEntityData>> data = new Dictionary<Type, HashSet<HomeEntityData>>();

        public HomeNativeEntityRegistry(Func<EFurniture, GameObject> furniture, Func<HomeThemeType, GameObject> themes)
        {
            this.furniture = furniture ?? throw new ArgumentNullException(nameof(furniture));
            this.themes = themes ?? throw new ArgumentNullException(nameof(themes));
        }

        public HomeEntityManagerMono Mono { get; private set; }
        public event Action<HomeEntityData> DataAdded;
        public IHomeEntityDataAgent EntityDataAgent => this;
        public void BindMono(HomeEntityManagerMono mono) => Mono = mono;

        public void Add(GameObject instance)
        {
            if (!instance || !instance.TryGetComponent<HomeEntityDataProvider>(out var provider)) return;
            foreach (var pair in provider.DataDic) {
                if (!data.TryGetValue(pair.Key, out var values)) data.Add(pair.Key, values = new HashSet<HomeEntityData>());
                foreach (var value in pair.Value)
                    if (values.Add(value)) DataAdded?.Invoke(value);
            }
        }

        public void Remove(GameObject instance)
        {
            if (!instance || !instance.TryGetComponent<HomeEntityDataProvider>(out var provider)) return;
            foreach (var pair in provider.DataDic)
                if (data.TryGetValue(pair.Key, out var values))
                    foreach (var value in pair.Value) values.Remove(value);
        }

        public void GetDatas<T>(List<T> target) where T : HomeEntityData
        {
            target.Clear();
            if (data.TryGetValue(typeof(T), out var values))
                foreach (var value in values) target.Add((T)value);
        }

        static GameObject Resolve(GameObject instance, string key)
            => !instance ? null : string.IsNullOrEmpty(key) ? instance
                : instance.TryGetComponent<HomeEntityNodeRegister>(out var nodes) ? nodes.GetGameObject(key) : null;

        public GameObject GetFurnitureGameObject(FurnitureBindInfo info) => Resolve(furniture(info.FurnitureType), info.Key);
        public GameObject GetThemeGameObject(ThemeBindInfo info) => Resolve(themes(info.ThemeType), info.Key);
        public T GetFurnitureComponent<T>(FurnitureBindInfo info) where T : Component
        {
            var instance = GetFurnitureGameObject(info);
            if (!instance) return null;
            var component = instance.GetComponent<T>();
            return component ? component : instance.GetComponent<IFurnitureProxy<T>>()?.GetComponent(info.FurnitureType);
        }

        public void Dispose() { data.Clear(); Mono = null; DataAdded = null; }
    }
}
