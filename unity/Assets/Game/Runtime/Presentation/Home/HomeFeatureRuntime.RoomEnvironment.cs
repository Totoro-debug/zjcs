using System;
using UnityEngine;
using Zjcs.Official.HomeModelEnvironment;
using Zjcs.Official.HomeEnvironmentTime;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeFeatureRuntime
    {
        public GameObject NativeHouseInstance => storage?.NativeHouse;

        internal sealed partial class NativeFurniture : IHomeModelEnvironmentServices
        {
            HomeModelEnvironmentCatalog.Payload modelEnvironment;
            string currentPlayerBehaviour = string.Empty;
            Action<PlayerBehaviourNotifyData> playerBehaviourEvents;
            internal GameObject NativeHouse => room?.House;

            void InstallRoomEnvironment(GameObject root)
            {
                foreach (var light in root.GetComponentsInChildren<HomeLightController>(true)) {
                    light.Services = this;
                    light.HomeEntityManager = entityRegistry;
                }
                foreach (var clock in root.GetComponentsInChildren<HomeTimeDriveClock>(true)) clock.Services = this;
            }

            internal void NotifyPlayerBehaviour(string behaviour, BehaviourActTiming timing, bool immediately)
            {
                currentPlayerBehaviour = behaviour;
                playerBehaviourEvents?.Invoke(new PlayerBehaviourNotifyData {
                    BehaviourId = behaviour, ActTiming = timing, Immediately = immediately
                });
            }

            HomeDayTime IHomeModelEnvironmentServices.HomeDayTime =>
                home.environment.StageHomeDayTime;
            Zjcs.Official.HomeEnvironmentTime.HomeEnvironmentConfig IHomeModelEnvironmentServices.TimeConfiguration =>
                ((IHomeEnvironmentManager)home.environment).Config.Value;
            HomeModelLightConfiguration IHomeModelEnvironmentServices.LightConfiguration => modelEnvironment.Lights;
            string IHomeModelEnvironmentServices.CurrentPlayerBehaviour => currentPlayerBehaviour;
            float IHomeModelEnvironmentServices.PlayableDeltaTime => home.environment.PlayableDeltaTime;
            bool IHomeModelEnvironmentServices.IsHomeTimeLimit => home.naturalTimeLimit.IsLimited;
            IDisposable IHomeModelEnvironmentServices.SubscribePlayerBehaviour(Action<PlayerBehaviourNotifyData> callback)
            {
                playerBehaviourEvents += callback;
                return new ActionDisposable(() => playerBehaviourEvents -= callback);
            }
        }
    }
}
