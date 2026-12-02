using System;
using UnityEngine.UI;
using Zjcs.Official.HomeMainPanelUI;

namespace Zjcs.Official.MainlandUI
{
    // Original client-source/MainlandPanel.cs, with scoped subscriptions and
    // local player/RPC boundaries. Branches and request/subscription order stay
    // with the original panel, including a null entry-operation result.
    public sealed class MainlandPanel : MainUIPanelWithAnimator
    {
        public Button ProcessAwardListBtn;
        [NonSerialized] public int ExpectEntryId;
        public IMainlandPanelServices Services { get; set; }
        public override ESceneUIGraphicType SceneUIGraphicType => ESceneUIGraphicType.Dialog;

        protected override void Start()
        {
            base.Start();
            Services.MapSelected += OnMapSelected;
            ProcessAwardListBtn.onClick.AddListener(OnProcessAwardsClick);
        }

        protected override void OnDestroy()
        {
            if (Services != null) Services.MapSelected -= OnMapSelected;
            if (ProcessAwardListBtn) ProcessAwardListBtn.onClick.RemoveListener(OnProcessAwardsClick);
            base.OnDestroy();
        }

        private void OnMapSelected(int mapClassId)
        {
            if (!CanEnterWorld(mapClassId)) return;
            Services.JudgeProfessionEquipAndDoAction(() =>
            {
                var request = Services.EnterMap(mapClassId, ExpectEntryId);
                if (request != null && Services.ShowNewOnMapUI(mapClassId))
                    request.OnSuccess += _ => Services.RemoveMapNewFunction(mapClassId);
            }, true);
        }

        private bool CanEnterWorld(int mapClassId)
        {
            if (!Services.IsMapAccessible(mapClassId))
            {
                Services.SystemMessage("MainlandPanel.MapUnLockLimit");
                return false;
            }
            return true;
        }

        private void OnProcessAwardsClick() => Services.OpenProcessAwards(this);
    }
}
