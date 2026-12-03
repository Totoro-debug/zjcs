using System;
using UnityEngine;

namespace Zjcs.Official.World.NativeLabelUI
{
    public sealed class RegionLabelLifecycle
    {
        private Action releaseMapSubscription;

        public static bool IsReady(bool initialized, MonoBehaviour owner) => initialized && owner.isActiveAndEnabled;

        public static void InitStart(bool initialized, MonoBehaviour owner, Action disable, Action<Exception> report)
        {
            if (IsReady(initialized, owner)) Invoke(disable, report);
        }

        public static void InitFinish(ref bool initialized, MonoBehaviour owner, Action enable, Action<Exception> report)
        {
            initialized = true;
            OnEnable(initialized, owner, enable, report);
        }

        public static void OnEnable(bool initialized, MonoBehaviour owner, Action enable, Action<Exception> report)
        {
            if (IsReady(initialized, owner)) Invoke(enable, report);
        }

        public static void OnDisable(bool initialized, Action disable, Action<Exception> report)
        {
            if (initialized) Invoke(disable, report);
        }

        public static void Reset(ref bool initialized, bool needDisable, MonoBehaviour owner,
            Action disable, Action<Exception> report)
        {
            if (!initialized) return;
            initialized = false;
            if (needDisable && owner.gameObject.activeInHierarchy) Invoke(disable, report);
        }

        public void ObserveMapInitialization(Func<bool> isReady, Action initialize,
            Action<Action> subscribe, Action<Action> unsubscribe)
        {
            void OnMapInitialized()
            {
                if (isReady()) initialize();
            }

            OnMapInitialized();
            subscribe(OnMapInitialized);
            releaseMapSubscription = () => unsubscribe(OnMapInitialized);
        }

        public void ReleaseMapSubscription()
        {
            releaseMapSubscription?.Invoke();
            releaseMapSubscription = null;
        }

        public static void InitializeDescriptionAtPosition(ref bool initialized, MonoBehaviour owner,
            Func<Vector3, int> queryRegion, Action<int> initialize)
        {
            int region = queryRegion(owner.transform.position);
            if (region == -1)
                Debug.LogError("prefab[" + owner.name + "]超出地图范围", owner.gameObject);
            else if (!initialized)
            {
                initialize(region);
                initialized = true;
            }
        }

        private static void Invoke(Action callback, Action<Exception> report)
        {
            try { callback(); }
            catch (Exception exception) { report(exception); }
        }
    }
}
