using System;
using UnityEngine;
using Zjcs.Official.HomeEntityCreation;
using Zjcs.Official.HomeEntityBindings;
using System.Collections.Generic;
using Zjcs.Official.HomeFurniture;
using Zjcs.Official.HomeSkinConfiguration;
using Zjcs.Official.HomeUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.HomeRandomRewardItems
{
    public interface IHomeRandomRewardServices
    {
        bool InMyHome { get; }
        Func<int,int,int> RandomRange { get; }
        bool TryGetRewardItem(int slot, out int itemId);
        IDisposable SubscribeRewardGenerated(Action<int> callback);
        IDisposable SubscribePostHomeChange(Action callback);
        IDisposable SubscribeEntityDataAdded(Action<HomeEntityData> callback);
        void GetSlotData(List<HomeRandomRewardSlotData> destination);
        GameObject Instantiate(GameObject prefab, Transform parent, bool worldPositionStays);
        void Claim(List<int> slots, Action<int> completed);
    }

    public interface IHomeRandomRewardItemServices
    {
        IHomeEntitySkinData PlayerData { get; }
        HomeSkinConfig SkinConfiguration { get; }
        IProfessionImageResourceLoader Resources { get; }
        IHomeWeaponAnimationBindings AnimationBindings { get; }
        Func<int,int,int> RandomRange { get; }
        IDisposable SubscribeEnvironmentSkinChanged(Action<HomeEnvironmentType,int> callback);
        IDisposable SubscribeFurnitureSkinChanged(Action<EFurniture,int> callback);
        GameObject Instantiate(GameObject prefab, Transform parent, bool worldPositionStays);
    }
}
