using System;
using UnityEngine;
using System.Collections.Generic;
using Zjcs.Official.HomeEntityCreation;
using Zjcs.Official.HomeSceneUiControls;
using Zjcs.Official.HomeModelEnvironment;
using Zjcs.Official.HomeEnvironmentTime;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeFeatureRuntime
    {
        public GameObject NativeHouseInstance => storage?.NativeHouse;
        public GameObject NativeHouseOutsideInstance => storage?.NativeHouseOutside;

        internal sealed partial class NativeFurniture : IHomeModelEnvironmentServices
        {
            HomeModelEnvironmentCatalog.Payload modelEnvironment;
            string currentPlayerBehaviour = string.Empty;
            Action<PlayerBehaviourNotifyData> playerBehaviourEvents;
            internal GameObject NativeHouse => room?.House;
            internal GameObject NativeHouseOutside { get; private set; }
            ThemeEntityCreator outdoorThemes;
            Transform houseOutsideSlot;

            void OpenOutdoorThemes(HomeNativeSceneSlots slots)
            {
                houseOutsideSlot = slots.Find("HouseOutsideSlot");
                outdoorThemes = new ThemeEntityCreator(new Dictionary<HomeThemeType, Transform> {
                    { HomeThemeType.HouseOutside, houseOutsideSlot }
                });
                if (!outdoorThemes.GetOrCreate(HomeThemeType.HouseOutside, this))
                    throw new InvalidOperationException("The original native house exterior is missing.");
            }

            bool IsHouseOutside(GameObject root) => root && houseOutsideSlot && root.transform.parent == houseOutsideSlot;

            void BindNativeOutside(GameObject root)
            {
                NativeHouseOutside = root;
                home.scene.BindNativeTheme((int)HomeThemeType.HouseOutside, root);
            }

            void InstallRoomEnvironment(GameObject root)
            {
                foreach (var follower in root.GetComponentsInChildren<HomeCameraFollower>(true))
                    if (!follower.Target) follower.Target = home.scene.Camera.transform;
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
            string IHomeModelEnvironmentServices.CurrentPlayerBehaviour =>
                home.homePlayer?.CurrentPlayerBehaviour ?? currentPlayerBehaviour;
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
