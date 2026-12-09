// Port of current Common.QuickBuyLimitUtils; table, region and player state are injected.
using System;
using System.Collections.Generic;

namespace Zjcs.Official.HomeCurrencyWindowsUI
{
    [Serializable]
    public sealed class HomeQuickBuyLimitGroupInfo
    {
        public int Id, NormalItemId, EnhancedItemId;
        public long UnlockBuyCount, DailyMaxBuyCount;
        public List<int> EnabledRegions;
    }

    public sealed class HomeQuickBuyLimitRules
    {
        readonly Dictionary<int,HomeQuickBuyLimitGroupInfo> byItem=new Dictionary<int,HomeQuickBuyLimitGroupInfo>();
        public int Region { get; }
        public HomeQuickBuyLimitRules(IEnumerable<HomeQuickBuyLimitGroupInfo> groups,int region)
        {
            Region=region;
            foreach(var group in groups) { byItem.Add(group.NormalItemId,group);byItem.Add(group.EnhancedItemId,group); }
        }
        public HomeQuickBuyLimitGroupInfo GetGroup(int itemId)=>byItem.TryGetValue(itemId,out var group)?group:null;
        public bool IsEnabled(HomeQuickBuyLimitGroupInfo group)=>group!=null&&group.EnabledRegions!=null&&group.EnabledRegions.Contains(Region);
        public EQuickBuyRefreshType GetRefreshType(QuickBuyInfo info)
        {
            if(info==null)return EQuickBuyRefreshType.None;
            if(!IsEnabled(GetGroup(info.ItemId)))return info.RefreshType;
            return EQuickBuyRefreshType.Daily;
        }
        public bool IsUnlocked(HomeQuickBuyData player,HomeQuickBuyLimitGroupInfo group)=>group!=null&&player.UnlockedGroups.Contains(group.Id);
        public long GetBought(HomeQuickBuyData player,HomeQuickBuyLimitGroupInfo group,DateTime time)
            =>player.QuickBuyGetItemBuyCount(group.NormalItemId,EQuickBuyRefreshType.Daily,time)+player.QuickBuyGetItemBuyCount(group.EnhancedItemId,EQuickBuyRefreshType.Daily,time);
        public long GetRemaining(HomeQuickBuyData player,int itemId,DateTime time)
        {
            var group=GetGroup(itemId);
            if(group==null)return long.MaxValue;
            if(!IsEnabled(group))return itemId!=group.EnhancedItemId?long.MaxValue:0L;
            long remaining=Math.Max(0L,group.DailyMaxBuyCount-GetBought(player,group,time));
            if(IsUnlocked(player,group))return remaining;
            if(itemId==group.EnhancedItemId)return 0L;
            long normalBought=player.QuickBuyGetItemBuyCount(group.NormalItemId,EQuickBuyRefreshType.Daily,time);
            return Math.Max(0L,Math.Min(remaining,group.UnlockBuyCount-normalBought));
        }
        public int CheckPurchase(HomeQuickBuyData player,int itemId,long count,DateTime time)
        {
            var group=GetGroup(itemId);
            if(group==null)return 0;
            if(itemId==group.EnhancedItemId&&(!IsEnabled(group)||!IsUnlocked(player,group)))return 24201;
            if(count>GetRemaining(player,itemId,time))return 24206;
            return 0;
        }
        public void UpdateUnlock(HomeQuickBuyData player,int itemId,DateTime time)
        {
            var group=GetGroup(itemId);
            if(IsEnabled(group)&&!IsUnlocked(player,group)&&player.QuickBuyGetItemBuyCount(group.NormalItemId,EQuickBuyRefreshType.Daily,time)>=group.UnlockBuyCount)
                player.UnlockedGroups.Add(group.Id);
        }
    }

    public interface IHomeQuickBuyGroupWindowServicesProvider
    {
        IHomeQuickBuyGroupWindowServices QuickBuyGroupServices { get; }
    }

    public interface IHomeQuickBuyGroupWindowServices
    {
        HomeQuickBuyLimitRules QuickBuyGroups { get; }
        HomeQuickBuyData GetQuickBuyData();
        DateTime QuickBuyTime { get; }
        IDisposable SubscribeQuickBuyCount(Action<int> listener);
        bool CheckQuickBuyPurchaseLimit(int itemId,long count);
    }
}
