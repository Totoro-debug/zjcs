public interface IHomeGraphPlayerData : IHomeScheduleFurnitureAvailability
{
    Sex Sex { get; }
    Profession BaseProfession { get; }
}
public interface IHomeGraphHomeData
{
    IHomeGraphPlayerData PlayerData { get; }
}
public sealed class HomeGraphScheduleData : Zjcs.Official.HomeActorSchedule.IHomeData
{
    private readonly IHomeGraphHomeData source;
    public HomeGraphScheduleData(IHomeGraphHomeData source) { this.source=source; }
    public static Zjcs.Official.HomeActorSchedule.IHomeData Wrap(IHomeGraphHomeData source)
        => source==null ? null : new HomeGraphScheduleData(source);
    public IHomeScheduleFurnitureAvailability PlayerData => source.PlayerData;
}
public interface IHomeEnvironmentManager
{
    HomeDayTime StageHomeDayTime { get; }
    HomeDateTime HomeDateTime { get; }
    float HomeRuntimeSeconds { get; }
    float PlayableDeltaTime { get; }
    float HomeTimeScaleRuntime { get; }
    string CurrentPlayerBehaviour { get; set; }
}
public interface IHomeGraphActionEventPublisher { void Publish(ActionEventData value); }
public interface IHomeActionGraphOperationHandle
{
    HomeActionGraph Result { get; }
    void Release(bool tryUnloadAsset);
}
public interface IHomeActorGraphLoader
{
    IHomeActionGraphOperationHandle LoadActionGraph(string guid);
}
public interface IHomeGraphPlayableManager { UnityEngine.Object Play(GameObject prefab, GameObject source, GameObject target); }
public interface IHomeBehaviourServiceCenter
{
    IHomeActorHostRegistry ActorHostRegistry { get; }
    IHomeNavigatorService NavigatorService { get; }
    IHomeActorRenderStateService ActorRenderStateService { get; }
    IHomeRuntimeBindingCacheService RuntimeBindingCacheService { get; }
    IHomeGraphPlayableManager PlayableManager { get; }
    IHomeGraphHomeData HomeData { get; }
    IHomeEnvironmentManager HomeEnvironmentManager { get; }
    IHomeGraphActionEventPublisher ActionEventPublisher { get; }
    Func<int,int,int> RandomRange { get; }
    bool IsPlaying { get; }
    bool? MainPlayerNaturalTimeLimited { get; }
}
