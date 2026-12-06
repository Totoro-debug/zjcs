using System;
using System.Collections.Generic;
using Zjcs.Official.HomeFurniture;
using ConditionType = Zjcs.Official.HomeConditions.HomeConditionRules.ConditionType;
using ItemType = Zjcs.Official.HomeConditions.HomeConditionRules.ItemType;
using Rank = Zjcs.Official.HomeConditions.HomeConditionRules.Rank;
using SubRank = Zjcs.Official.HomeConditions.HomeConditionRules.SubRank;

namespace Zjcs.Official.HomeConditionNotices
{
    public interface IHomeNoticeCondition
    {
        ConditionType Type { get; }
        bool IsComposite { get; }
        bool IsMet();
        (long current, long target) GetProgress();
        List<IHomeNoticeCondition> GetConditions();
        int Day { get; }
        SubRank SubRank { get; }
        Rank Rank { get; }
        ItemType ItemType { get; }
    }

    public interface IConditionNotice : IHomeFurnitureConditionNotice
    {
        ConditionType ConditionType { get; }
        bool IsMet();
    }

    public interface IHomeNoticeServices
    {
        HomeNoticeSettings Settings { get; }
        DateTime CreateTime { get; }
        DateTime GetDateTime();
        Rank MyPlanesRank { get; }
        string Text(string key);
        string Format(string key, params object[] args);
        object CultureTextArg(string key);
        void ReportFailure(Exception failure);
        void UnsupportedCondition(ConditionType type);
    }

    public static class HomeNoticeLanguage
    {
        public static string EnumKey(object value) => $"{value.GetType().Name}.{value}";
    }
}
