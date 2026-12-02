using System;
using System.Collections.Generic;
using UnityEngine;

namespace Zjcs.Official.MainlandUI
{
    [Serializable] public sealed class GmGameObjectVisibilityData
    {
        [SerializeField] private string mShowName;
        [SerializeField] private List<GameObject> mNeedControlVisibilityNodes;
        public bool IsShow { get; private set; } = true;
        public string ShowName => mShowName;
        public void SetShow(bool value)
        {
            if (value == IsShow) return; IsShow = value;
            foreach (var item in mNeedControlVisibilityNodes)
                if (!item) Debug.LogError("GmGameObjectVisibilityData配置存在空物件 " + ShowName);
                else item.SetActive(IsShow);
        }
    }
    public sealed class GmGameobjectVisibilitySwitcherByKeySupport : MonoBehaviour
    {
        [SerializeField] private List<GmGameObjectVisibilityData> mConfigs;
        private bool mIsAdd;
        public IMainlandAuxiliaryServices Services { get; set; }
        private void Awake()
        {
            if (!Services.Gm) return;
            foreach (var item in mConfigs) Services.AddVisibility(item);
            mIsAdd = true;
        }
        private void OnDestroy()
        {
            if (!mIsAdd) return;
            foreach (var item in mConfigs) Services.RemoveVisibility(item);
            mIsAdd = false;
        }
    }
}
