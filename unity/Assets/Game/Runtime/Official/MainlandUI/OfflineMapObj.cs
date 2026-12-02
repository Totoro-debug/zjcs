using System;
using UnityEngine;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.MainlandUI
{
    public sealed class OfflineMapObj : UIBase
    {
        public int myMapType;
        public GameObject[] myOfflineObjs, myNoOffnlineObjs;
        public event Action<bool> OnUpdate;
        public IMainlandAuxiliaryServices Services { get; set; }
        public void Init() => InitWrapper(() => { });
        protected override void OnEnableAndInited()
        {
            Services.MapDataAdded += UpdateUI; Services.MapDataRemoved += UpdateUI; UpdateUI();
        }
        protected override void OnDisableAndInited()
        {
            if (Services.PlayerAvailable) { Services.MapDataAdded -= UpdateUI; Services.MapDataRemoved -= UpdateUI; }
        }
        private void UpdateUI()
        {
            bool present = Services.HasMapType(myMapType);
            foreach (var item in myNoOffnlineObjs) item.SetActive(!present);
            foreach (var item in myOfflineObjs) item.SetActive(present);
            OnUpdate?.Invoke(present);
        }
    }
}
