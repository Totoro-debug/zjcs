using System;
using System.Collections.Generic;
using Zjcs.Official.HomeSceneUiControls;

namespace Zjcs.Official.HomeVisitorPresenceTips
{
    public enum VisitorTipFunctionType { HomeVisit=118, HomeBless=119 }
    public enum VisitorTipActivityType { ActivityHomeVisit=38 }
    public interface IHomeVisitorTipActivityData { VisitorTipActivityType ActivityType { get; } }
    public interface IHomeVisitorTipRelations
    {
        int FriendCount { get; }
        event Action<object> OnAddRelation;
        event Action<long> OnRemoveRelation;
    }
    public interface IHomeVisitorBlessingTipPlayer
    {
        IHomeVisitorTipRelations RelationshipData { get; }
        bool InLegion { get; }
        bool IsHomeVisitFuncionLimited();
        bool IsHomeBlessingFunctionLimited();
        long GetItemAmount(int itemId);
        event Action<object,long,object> OnItemCountUpdate;
        event Action<long,long> OnLegionUpdate;
    }
    public interface IHomeVisitorTipServer
    {
        bool CheckFunctionDisabled(IHomeVisitorBlessingTipPlayer player,VisitorTipFunctionType type);
        event Action<VisitorTipFunctionType,bool,object> OnFunctionDisabledUpdate;
    }
    public interface IHomeVisitorTipActivities
    {
        event Action<VisitorTipActivityType> OnActivitiesUpdate;
        event Action<IHomeVisitorTipActivityData> OnActivityOpen;
        event Action<IHomeVisitorTipActivityData> OnActivityClose;
    }
    public interface IHomeVisitorBlessingTipServices
    {
        IHomeVisitorBlessingTipPlayer MainPlayer { get; }
        IHomeVisitorTipServer ServerInfo { get; }
        IHomeVisitorTipActivities Activities { get; }
        IEnumerable<int> GetAllCardItemIds();
    }

    public interface IHomeVisitorPresenceNpc { NpcType NpcType { get; } }

    public interface IHomeVisitorPresenceTipServices
    {
        IReadOnlyList<IHomeVisitorPresenceNpc> HomeNpcDatas { get; }
        event Action<IHomeVisitorPresenceNpc> OnPlayerHomeNpcDataAdd;
        event Action OnPlayerHomeNpcDataRemove;
    }
}
