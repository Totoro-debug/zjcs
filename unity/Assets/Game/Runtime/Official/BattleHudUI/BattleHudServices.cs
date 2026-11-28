using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Object=UnityEngine.Object;
using DisposableBag=Zjcs.Official.WorldUI.WorldStatusDisposableBag;

namespace Zjcs.Official.BattleHudUI
{
    // These projections expose the fields consumed by the selected official HUD.
    // The fight host owns the actual checkpoint, settings and resource operations.
    public interface IBattleHudFightComponent { IBattleHudStageInfo StageInfo {get;} }
    public interface IBattleHudStageInfo { int Type {get;} }
    public interface IBattleHudFightRoot
    {
        bool HasFightRoot {get;}
        bool Initialized {get;}
        BattleHudFight Fight {get;}
        event Action OnInitialized;
    }
    public interface IBattleHudGameData { bool IsGamePlayback {get;} long BulletScreenId {get;} }
    public interface IBattleHudFightSettings { bool IsChatInvalid(int stageType); }
    public interface IBattleHudSettingsConfig { IBattleHudFightSettings Value {get;} }
    public interface IBattleHudAssetHandle<out T> : IDisposable where T:Object { T Result {get;} }
    public interface IBattleHudResourceLoader
    {
        IBattleHudAssetHandle<T> LoadAssetByGuid<T>(string guid) where T:Object;
    }
    public interface IBattleHudServices
    {
        IBattleHudFightRoot FightRoot {get;}
        IBattleHudSettingsConfig Settings {get;}
        IBattleHudResourceLoader Resources {get;}
        IBattleHudGameData GameData {get;}
        IReadOnlyCollection<int> OpenBulletScreenStageTypes {get;}
        void Inject(GameObject instance);
    }

    public sealed class BattleHudChatSettings : IBattleHudFightSettings
    {
        readonly IReadOnlyCollection<int> chatInvalidSettings;
        public BattleHudChatSettings(IReadOnlyCollection<int> stages)
        { chatInvalidSettings=stages ?? throw new ArgumentNullException(nameof(stages)); }
        // FightSettings.IsChatInvalid: preserve exact configured membership.
        public bool IsChatInvalid(int stageType) => chatInvalidSettings.Contains(stageType);
    }

    public static class BattleHudDisposable
    {
        public static T AddTo<T>(T handle,ref DisposableBag bag) where T:IDisposable
        { bag.Add(handle);return handle; }
    }

    public static class BattleHudFightUtils
    {
        // FightUtils.GetShowBulletScreenId: null, stage membership, then player data.
        public static long GetShowBulletScreenId(IFightMainPanel panel)
        {
            var fight=panel.MyGame;
            if(fight==null) return 0L;
            var openStages=panel.Host.OpenBulletScreenStageTypes;
            int type=fight.Component.StageInfo.Type;
            if(!openStages.Contains(type)) return 0L;
            return panel.Host.GameData?.BulletScreenId ?? 0L;
        }
    }

    public static class BattleHudUIUtils
    {
        public static void ResetUI(GameObject go,EUIInstantiateFlag flag=EUIInstantiateFlag.All)
        {
            Transform transform=go.transform;
            if((flag&EUIInstantiateFlag.Position)!=0) transform.localPosition=Vector3.zero;
            if((flag&EUIInstantiateFlag.Rotation)!=0) transform.localRotation=Quaternion.identity;
            if((flag&EUIInstantiateFlag.Scale)!=0) transform.localScale=Vector3.one;
            if((flag&EUIInstantiateFlag.AutoActive)!=0) go.SetActive(true);
        }
        public static GameObject Instantiate(GameObject prefab,Transform parent,EUIInstantiateFlag flag=EUIInstantiateFlag.All)
        {
            var scope=parent.GetComponentInParent<BattleHudServiceScope>(true);
            if(scope==null) throw new InvalidOperationException("The current native HUD requires its scene service scope.");
            var instance=Object.Instantiate(prefab,parent,false);
            scope.Bind(instance);
            ResetUI(instance,flag);
            return instance;
        }
        public static T Instantiate<T>(GameObject prefab,Transform parent,EUIInstantiateFlag flag=EUIInstantiateFlag.All) where T:Component
        { return Instantiate(prefab,parent,flag).GetComponent<T>(); }
    }
}
