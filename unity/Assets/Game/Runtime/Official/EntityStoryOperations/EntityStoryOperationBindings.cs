using System;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityWorldStages;
using Zjcs.Official.EntityStageOperations;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.StoryPlayables;
using ClientContainer = Zjcs.Official.EntityContainers.MyContainer;
namespace Zjcs.Official.EntityStoryOperations
{
    public sealed class MapEntityBehaviorMatchInfo { public string Tag; public int ConditionId; }
    public interface IEntityMapCondition { bool IsMet(object player); }
    public interface IEntityBehaviorParser { MapEntityBehaviorMatchInfo Get(int id); }
    public interface IEntityConditionParser { IEntityMapCondition GetCondition(int id); }
    public interface IEntityMapConditionContext
    {
        int CurrentMapClassId { get; }
        object MainPlayer { get; }
        int ResolveLogicEntityId(EcEntityIdentifier id);
        string GetEntityTag(ECViewEntityData entity);
        IEntityBehaviorParser MapEntityBehMatchInfoParser { get; }
        IEntityConditionParser ConditionInfoParser { get; }
    }
    public interface IEntityStoryDataHub { void SupplyMapClassId(int mapClassId); }
    public interface IEntityStoryExtraData { bool TryGetShopLevelGroupId(out int value); }
    public interface IEntityStoryMapRoot
    {
        int CurrentMapClassId { get; }
        ClientContainer MyContainer { get; }
        IEntityStoryDataHub CreateDataHub();
        IDisposable SubscribeHookMapInput(EcEntityIdentifier id);
    }
    public interface IEntityStoryFocus
    {
        void SetEntityFocusPlayer();
        void RemoveEntityFocusPlayer();
    }
    public interface IEntityStoryPerformance
    {
        MyEntity FindMyEntityByEcEntity(ECViewEntityData entity);
        IEntityStoryFocus GetFocusView(MyEntity entity);
    }
    public interface IEntityStoryPlayback
    {
        UniTask Play(ECViewEntityData entity, MapTalkScenario scenario, IEntityStoryDataHub dataHub,
            Action initialize, IServiceProvider provider, CancellationToken token,
            IStoryInputParams storyParam, IDialogInitiator initiator);
    }
}
