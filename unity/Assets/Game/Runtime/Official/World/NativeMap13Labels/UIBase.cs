using System;
using System.Collections.Generic;
using System.Text;
using UnityEngine;
using Zjcs.Official.World.NativeLabelUI;

namespace Zjcs.Official.World.NativeMap13Labels
{
    public class UIBase : MonoBehaviour
    {
        private readonly RegionLabelLifecycle lifecycle = new RegionLabelLifecycle();
        protected bool _Inited;

        public IMap13LabelServices Services { get; set; }

        public GameObject Operator => gameObject;

        public string GetFullName(GameObject target)
        {
            var hierarchy = new List<Transform>();
            for (Transform node = target.transform; node != null; node = node.parent)
                hierarchy.Add(node);

            var path = new StringBuilder();
            for (int index = hierarchy.Count - 1; index >= 0; index--)
                path.Append('/').Append(hierarchy[index].gameObject.name);
            return path.ToString();
        }

        private void ReportLifecycleException(Exception exception) => Debug.LogException(exception);

        protected virtual void Start() { }
        protected virtual void OnDestroy() => lifecycle.ReleaseMapSubscription();

        protected void InitWrapper(Action callback)
        {
            InitStart();
            callback?.Invoke();
            InitFinish();
        }

        protected bool IsEnableAndInited() => RegionLabelLifecycle.IsReady(_Inited, this);
        protected void InitStart() => RegionLabelLifecycle.InitStart(_Inited, this, OnDisableAndInited, ReportLifecycleException);
        protected void InitFinish() => RegionLabelLifecycle.InitFinish(ref _Inited, this, OnEnableAndInited, ReportLifecycleException);
        protected virtual void OnEnable() => RegionLabelLifecycle.OnEnable(_Inited, this, OnEnableAndInited, ReportLifecycleException);
        protected virtual void OnDisable() => RegionLabelLifecycle.OnDisable(_Inited, OnDisableAndInited, ReportLifecycleException);
        protected virtual void OnEnableAndInited() { }
        protected virtual void OnDisableAndInited() { }

        public virtual void ResetInitState() => ResetInitState(true);
        public void ResetInitState(bool needDisable) =>
            RegionLabelLifecycle.Reset(ref _Inited, needDisable, this, OnDisableAndInited, ReportLifecycleException);

        protected void ObserveMapInitialization(Func<bool> isReady, Action initialize,
            Action<Action> subscribe, Action<Action> unsubscribe) =>
            lifecycle.ObserveMapInitialization(isReady, () => InitWrapper(initialize), subscribe, unsubscribe);
    }
}
