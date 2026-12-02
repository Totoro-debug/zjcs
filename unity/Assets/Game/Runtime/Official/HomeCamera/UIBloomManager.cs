using System;
using UnityEngine;

namespace Zjcs.Official.HomeCamera
{
    // Fixed client source: activation follows the bloom setting and the actual
    // number of UI requesters. The owning scene supplies the shared setting.
    public sealed class UIBloomManager : IUIBloomManager, IDisposable
    {
        private readonly IBloomIntensityService bloom;
        private Action<bool> mActiveChanged;
        private bool mActive;
        private int mRequireCount;
        public UIBloomManager(IBloomIntensityService bloom)
        {
            this.bloom = bloom ?? throw new ArgumentNullException(nameof(bloom));
            bloom.OnBloomChange += OnBloomSwitchChange; OnBloomSwitchChange();
        }
        public bool BloomActive => mActive;
        public void Dispose() => bloom.OnBloomChange -= OnBloomSwitchChange;
        private void OnBloomSwitchChange() => SetActive(bloom.BloomEnabled && mRequireCount > 0);
        public void RegisterActiveListener(Action<bool> callback) => mActiveChanged += callback;
        public void UnregisterActiveListener(Action<bool> callback) => mActiveChanged -= callback;
        public void RegisterRequirer(object requirer)
        { mRequireCount++; if (!mActive && bloom.BloomEnabled) SetActive(true); }
        public void UnregisterRequirer(object requirer)
        { mRequireCount--; if (mRequireCount <= 0) SetActive(false); }
        private void SetActive(bool value)
        {
            if (mActive == value) return;
            try { mActiveChanged?.Invoke(value); }
            catch (Exception error) { Debug.LogError("调用激活失败 " + error); }
            mActive = value;
        }
    }
}
