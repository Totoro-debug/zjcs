using System;
using UnityEngine;
using UnityEngine.Rendering;
using Zjcs.Official.HomeActorSchedule;
using Zjcs.Official.HomeEntityBindings;
using Zjcs.Official.HomeEnvironmentTime;
using Zjcs.Official.HomeModelEnvironment;
using Zjcs.Official.HomeNavigation;
using Zjcs.Official.HomeUI;

namespace Zjcs.Official.HomeActorGraphs
{
    // The original HomePlayerBehaviour's native rendering operations cross this
    // boundary. Its orchestration, navigation and sleep branches remain shared.
    public interface IHomePlayerGraphView
    {
        GameObject GameObject { get; }
        void RefreshAppearance();
        bool TryPlayAnimation(string trigger);
        bool TryPlayClip(AnimationClip clip);
        bool TrySetFadeAlpha(float alpha);
        void FlushTrigger();
        bool SetSleepClothAppearance(bool isWear);
        bool IsWearingSleepCloth();
    }

    public sealed class HomePlayerGraphHost : IHomeActorExecutionHost, IHomeActorSleepExecutionHost,
        IHomeActorPlayClipExecutionHost, IHomeActorExecutionRuntimeContext, IDisposable
    {
        private readonly IHomePlayerGraphView view;
        private readonly IHomeBehaviourServiceCenter services;
        private readonly IHomeActorGraphLoader loader;
        private readonly string defaultSpace, defaultRoute;
        private readonly HomeDayTime putOnSleepClothes, putOffSleepClothes;
        private readonly Vector3 playerLocalScale;
        private readonly HomeActorBlackboard blackboard;
        private readonly HomeBehaviourGraphOrchestrator orchestrator;
        private readonly HomeActorChannelActionRuntime channel;
        private readonly HomeActorMoveRuntime movement;
        private readonly HomeActorRenderStateController render;
        private readonly Func<HomeActorRenderState, HomeActorRenderState> mapRenderState;
        private IHomeActionGraphOperationHandle actionGraphHandle;
        private bool enabled, disposed;

        public HomePlayerGraphHost(IHomePlayerGraphView view, IHomeBehaviourServiceCenter services,
            IHomeActorGraphLoader loader, HomeDecisionGraph decision, HomeActionBehaviourCatalog behaviours,
            string defaultSpace, string defaultRoute, HomeDayTime putOnSleepClothes, HomeDayTime putOffSleepClothes,
            Action<string, BehaviourActTiming, bool> notify,
            Func<HomeActorRenderState, HomeActorRenderState> mapRenderState = null)
        {
            this.view = view ?? throw new ArgumentNullException(nameof(view));
            this.services = services ?? throw new ArgumentNullException(nameof(services));
            this.loader = loader ?? throw new ArgumentNullException(nameof(loader));
            this.defaultSpace = defaultSpace; this.defaultRoute = defaultRoute;
            this.putOnSleepClothes = putOnSleepClothes; this.putOffSleepClothes = putOffSleepClothes;
            this.mapRenderState = mapRenderState;
            blackboard = new HomeActorBlackboard {
                ActorType = HomeCharacterType.Player, ActorId = 10001,
                BindingProfile = EHomeActorBindingProfile.Ground, CurrentSpaceId = defaultSpace,
                CurrentRouteNodeId = defaultRoute, BehaviourCatalog = behaviours
            };
            var space = services.RuntimeBindingCacheService.GetSnapshot(blackboard.BindingProfile).FindSpace(defaultSpace);
            if (space != null && space.RuntimeRoute.TryGetBaseRouteNode(defaultRoute, out var routeNode))
                GameObject.transform.localPosition = routeNode.WorldPosition;
            playerLocalScale = GameObject.transform.localScale;
            render = new HomeActorRenderStateController(GameObject.GetComponent<SortingGroup>(), null);
            view.RefreshAppearance();
            orchestrator = new HomeBehaviourGraphOrchestrator(decision, blackboard, services, ResolveAction, notify);
            orchestrator.Start();
            channel = new HomeActorChannelActionRuntime(this);
            movement = new HomeActorMoveRuntime(this);
        }

        public GameObject GameObject => view.GameObject;
        public string MoveAnim => "walk";
        public HomeCharacterType ActorType => HomeCharacterType.Player;
        public long ActorId => 10001;
        public EHomeActorBindingProfile BindingProfile => EHomeActorBindingProfile.Ground;
        public HomeActorBlackboard Blackboard => blackboard;
        public HomeBehaviourGraphPhase Phase => orchestrator.Phase;
        Transform IHomeActorExecutionRuntimeContext.ActorTransform => GameObject.transform;
        float IHomeActorExecutionRuntimeContext.ActorPlayableDeltaTime => services.HomeEnvironmentManager.PlayableDeltaTime;
        HomeActorBlackboard IHomeActorExecutionRuntimeContext.ActorBlackboard => blackboard;
        IHomeBehaviourServiceCenter IHomeActorExecutionRuntimeContext.ExecutionBehaviourServiceCenter => services;
        IHomeActorGraphLoader IHomeActorExecutionRuntimeContext.ExecutionResourceLoader => loader;
        string IHomeActorExecutionRuntimeContext.ExecutionLogName => "HomePlayerBehaviour";
        float IHomeActorExecutionRuntimeContext.ResolveMoveSpeed(float requested) => HomePlayerMovementPolicy.ResolveMoveSpeed(requested);
        void IHomeActorExecutionRuntimeContext.OnChannelActionSucceeded(HomeActorChannelActionRequest request) { }

        public void Enable()
        {
            if (disposed) throw new ObjectDisposedException(nameof(HomePlayerGraphHost));
            if (enabled) return;
            SetSleepClothAppearance(NeedWearSleepCloth());
            view.RefreshAppearance();
            services.ActorHostRegistry.RegisterHost(this);
            enabled = true;
        }
        public void Disable()
        {
            if (!enabled) return;
            services.ActorHostRegistry.UnregisterHost(this); enabled = false;
        }
        public void Tick()
        {
            if (disposed || !enabled) return;
            if (orchestrator.IsRunning) orchestrator.Tick();
            view.FlushTrigger();
        }
        public bool ForceBehaviour(string behaviour, HomeForceSwitchMode mode = HomeForceSwitchMode.Immediate)
            => orchestrator.ForceSwitchToBehaviour(behaviour, mode);
        public void FinishForcedBehaviour(string behaviour) => orchestrator.ForceFinishBehaviour(behaviour);
        public void OnPostHomeChange()
        {
            view.RefreshAppearance(); GameObject.transform.localScale = playerLocalScale;
            var space = services.RuntimeBindingCacheService.GetSnapshot(blackboard.BindingProfile).FindSpace(defaultSpace);
            if (space.RuntimeRoute.TryGetBaseRouteNode(defaultRoute, out var routeNode))
            {
                blackboard.SetCurrentStableRouteNode(defaultSpace, defaultRoute);
                GameObject.transform.localPosition = routeNode.WorldPosition;
            }
            orchestrator.RestartWithImmediateEntry();
        }
        public void OnRefreshDay() => blackboard.FrequencyData?.TryClear(services.HomeEnvironmentManager.HomeDateTime.TotalDays);
        private HomeActionGraph ResolveAction(AssetGuidProxy<ScriptableObject> proxy)
        {
            actionGraphHandle?.Release(true);
            actionGraphHandle = loader.LoadActionGraph(proxy.AssetGuid);
            return actionGraphHandle.Result;
        }
        public bool TryPlayAnimation(string trigger) => view.TryPlayAnimation(trigger);
        public bool TryPlayClip(AnimationClip clip) => view.TryPlayClip(clip);
        public bool TrySetFadeAlpha(float alpha) => view.TrySetFadeAlpha(alpha);
        public void SetDirection(HorizontalDir direction) => movement.SetDirection(direction);
        public HomeAsyncRequestStartResult BeginMove(HomeActorMoveRequest request) => movement.BeginMove(request);
        public HomeAsyncRequestStatus PollMove(int requestId) => movement.PollMove(requestId);
        public void AbortMove(int requestId) => movement.AbortMove(requestId);
        public HomeAsyncRequestStartResult BeginChannelAction(HomeActorChannelActionRequest request) => channel.BeginChannelAction(request);
        public HomeAsyncRequestStatus PollChannelAction(int requestId) => channel.PollChannelAction(requestId);
        public void AbortChannelAction(int requestId) => channel.AbortChannelAction(requestId);
        public bool TrySnapToPos(Vector3 position) => movement.TrySnapToPos(position);
        public bool TryApplyRenderState(HomeActorRenderState state) => render.TryApply(mapRenderState?.Invoke(state) ?? state);
        public bool SetSleepClothAppearance(bool isWear) => view.SetSleepClothAppearance(isWear);
        public bool IsWearingSleepCloth() => view.IsWearingSleepCloth();
        public bool NeedWearSleepCloth()
        {
            if (services.HomeData.PlayerData == null) { Debug.LogError("Official HomePlayerBehaviour.NeedWearSleepCloth"); return false; }
            if (services.MainPlayerNaturalTimeLimited == true || !services.HomeData.PlayerData.HasFurniture(EFurniture.Bed)) return false;
            var time = services.HomeEnvironmentManager.StageHomeDayTime;
            if (!(time <= putOffSleepClothes)) return time >= putOnSleepClothes;
            return true;
        }
        public void Dispose()
        {
            if (disposed) return;
            Disable(); actionGraphHandle?.Release(true); actionGraphHandle = null;
            channel.Cleanup(); movement.Cleanup(); disposed = true;
        }
    }
}
