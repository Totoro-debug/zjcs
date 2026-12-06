using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeFunctionMenuUI;
using RedDotType = Zjcs.Official.BagTipDots.RedDotType;

namespace Zjcs.Official.HomeActivityEntryUI
{
    public sealed class HomeActivityEntryInfo
    {
        public int ActivityCategoryType { get; }
        public string EntryPrefabPath { get; }
        public HomeActivityEntryInfo(int category, string prefabPath)
        { ActivityCategoryType = category; EntryPrefabPath = prefabPath; }
    }

    public interface IActivityEntryRedDotBaseAgent
    {
        event Action OnShowUpdate;
        void Init();
        bool IsShow();
        void Release();
    }

    public interface IHomeActivityEntryData : IHomeMenuActivityEntryData
    {
        HomeActivityEntryInfo Info { get; }
        DateTime? EndDateTime { get; }
        string CustomMainTitleKey { get; }
        string CustomTimeKey { get; }
        IReadOnlyDictionary<RedDotType, IActivityEntryRedDotBaseAgent> ActivityEntryRedDotAgents { get; }
        void FireActivityEntryClick();
    }

    public sealed class HomeActivityNavigateResult
    {
        public bool IsSuccess;
        public string TipMsg;
    }

    // Resource creation binds the native tree before activating it; the local
    // owner retains the loaded prefab handles until its complete window closes.
    public interface IHomeActivityEntryServices
    {
        bool HasPlayer { get; }
        IReadOnlyList<IHomeActivityEntryData> ActivityEntryDatas { get; }
        event Action ActivitiesUpdated;
        DateTime Now { get; }
        int TopUpRebateShowTimeBeforeEndDays { get; }
        string GetEntryMainTitleKey(ActivityEntryType type, int id);
        string GetEntrySubTitleKey(ActivityEntryType type, int id);
        bool CheckActivityDisabled(int activityType, int id);
        bool CheckFunctionDisabled(string function);
        void ShowError(int id, object args, bool translate);
        void Navigate(string key, Action<HomeActivityNavigateResult> callback);
        bool IsValidNavigateTip(string text);
        void BroadcastNavigateTip(string text);
        void OpenIntroduction();
        void OpenTake();
        void RefreshProducts();
        ActivityEntryBaseItem InstantiateEntry(string originalPath, Transform parent);
    }

    public static class HomeActivityEntryIdentity
    {
        public static (ActivityEntryType, int) GetKey(this IHomeMenuActivityEntryData data)
            => (data.Type, data.Id);
    }

    public interface IHomeActivityEntryTipServices
    {
        bool HasPlayer { get; }
        IReadOnlyList<IHomeActivityEntryData> ActivityEntryDatas { get; }
        event Action ActivitiesUpdated;
        event Action<IHomeActivityEntryData> ActivityAdded;
        event Action<IHomeActivityEntryData> ActivityRemoved;
    }
}
