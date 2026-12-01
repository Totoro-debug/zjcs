using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeTaskUI;

namespace Zjcs.Official.HomeTaskActivityUI
{
    public sealed class HomeTaskActivityData { public int ActivityType; }
    public sealed class HomeTaskPiggyBankInfo { public int PiggyItemId; }
    public sealed class HomeTaskPiggyBankData
    {
        public int ActivityId;
        public long TotalSavedCount;
        public bool IsClaimed;
        public HomeTaskPiggyBankInfo Info;
    }
    public sealed class HomeTaskActivityAward { public object SourceData; public object NativeAward; }
    public sealed class HomeTaskActivityItemData { public int Id; }
    public sealed class HomeTaskActivityAwardItem
    {
        public Component View;
        public int AwardId;
        public object SourceData;
    }
    public interface IHomeTaskActivityServices
    {
        event Action<int> OnActivitiesUpdate;
        event Action<HomeTaskActivityData> OnActivityOpen;
        event Action<HomeTaskActivityData> OnActivityClose;
        event Action<HomeTaskActivityItemData, long, object> OnItemCountUpdate;
        bool HasActivity(int activityType);
        HomeTaskPiggyBankData OpenPiggyBank { get; }
        void Navigate(string key);
        IDisposable SubscribeAwardItemDisappear(Action<HomeTaskActivityAwardItem> callback);
        IDisposable SubscribePiggyBankUpdate(Action<HomeTaskPiggyBankData> callback);
        IDisposable RegisterAwardHandler(Func<HomeTaskActivityAward, bool> handler);
        bool IsTaskStarFlySource(object source, IReadOnlyList<TaskType> types);
        bool IsPiggyBankRewardSource(object source);
        // AwardManager boundary: original normal award rows, no merge, with the
        // piggy item last, then the ordinary comparator and original row index.
        void ShowPiggyAwards(HomeTaskActivityAward award, int piggyItemId);
    }
    public interface IHomeTaskActivityPrefabHandle : IDisposable { GameObject Result { get; } }
    public interface IHomeTaskActivityEffectResources
    {
        IHomeTaskActivityPrefabHandle LoadPrefabByGuid(string assetGuid);
        int NextRandom(int exclusiveMaximum);
    }
}
