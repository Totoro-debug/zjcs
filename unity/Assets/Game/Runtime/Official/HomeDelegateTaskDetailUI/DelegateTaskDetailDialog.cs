using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.HomeTaskUI;
using Zjcs.Official.PartnersUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using NativeIcon = Zjcs.Official.ProfessionUI.ItemIcon;

namespace Zjcs.Official.HomeDelegateTaskDetailUI
{
    // client-source/DelegateTaskDetailDialog.cs. Keep the original refresh order,
    // status precedence, NPC friendship preview and success-only close callbacks.
    public sealed class DelegateTaskDetailDialog : UIBase
    {
        public enum TaskStatus { CanReceive, GoTo, Finished, Limit, HandIn }

        [SerializeField] NpcFriendshipLevelContent mFriendshipContent;
        [SerializeField] GameObject mFriendshipContentSlot;
        [SerializeField] WorldMultiLanguageText mDescText;
        [SerializeField] Transform mAwardSlot;
        [SerializeField] Transform mModelSlot;
        [SerializeField] Button mReceiveBtn;
        [SerializeField] Button mGotoBtn;
        [SerializeField] Button mHandInBtn;
        [SerializeField] TaskGoal mTaskGoal;
        [SerializeField] WorldStateSwitcher<TaskStatus> mStateSwitcher;
        [SerializeField] WorldStateSwitcher<NpcRoleType> mNpcRoleStateSwitcher;

        PlayerTask mTaskData;
        readonly ICondition.DataHub mDataHub = new ICondition.DataHub();
        readonly List<NativeIcon> mItemIcons = new List<NativeIcon>();
        ProfessionResourceOperationBag modelHandles;
        public IHomeDelegateTaskDetailServices Services { private get; set; }

        void Awake()
        {
            mReceiveBtn.onClick.AddListener(OnClickReceiveBtn);
            mGotoBtn.onClick.AddListener(OnClickGotoBtn);
            mHandInBtn.onClick.AddListener(OnHandInClick);
        }

        protected override void OnEnableAndInited()
        {
            base.OnEnableAndInited();
            modelHandles = new ProfessionResourceOperationBag();
            Refresh();
        }

        protected override void OnDisableAndInited()
        {
            RecycleItemIcons();
            modelHandles.Dispose();
            base.OnDisableAndInited();
        }

        public void Init(PlayerTask data) => InitWrapper(() => mTaskData = data);

        void Refresh()
        {
            mDescText.SetKey(Services.Description(mTaskData));
            mDataHub.Supply(ConditionDataType.Player, Services.Tasks.Player);
            mDataHub.Supply(ConditionDataType.TaskData, mTaskData.DataWrap);
            ShowGoals();
            ShowNpcContent();
            ShowAward();
            mStateSwitcher.SetState(GetCurrentStatus());
        }

        void ShowNpcContent()
        {
            int id = Services.PublishNpcId(mTaskData);
            if (id <= 0)
            {
                Debug.LogError("task.csv配置有误，委托任务奖励处没有配置对应的NpcClassId");
                return;
            }
            var info = Services.NpcInfo(id);
            for (int i = mModelSlot.childCount - 1; i >= 0; i--)
                Destroy(mModelSlot.GetChild(i).gameObject);
            var operation = modelHandles.Add(Services.LoadNpcFigure(id));
            var model = Services.InstantiateNpcFigure(operation.Result, mModelSlot);
            Services.InitializeNpcFigureAnimation(model, id);
            var npc = Services.Friendship.Player.GetNpcByClassId(id);
            bool hasMet = npc != null;
            mFriendshipContentSlot.SetActive(hasMet);
            if (hasMet) mFriendshipContent.Init(npc, info);
            mNpcRoleStateSwitcher.SetState(Services.NpcRole(id));
            if (!Services.TryFriendshipReward(mTaskData, id, out int value))
                Debug.LogError($"task.csv配置有误，委托任务的Npc好感度奖励配置错误, TaskId:{mTaskData.TaskClassId}, NpcId:{id}");
            else mFriendshipContent.ShowExpPreview(value);
        }

        void ShowGoals() => mTaskGoal.Init(mTaskData, new List<ICondition> { mTaskData.Info().FinishCondition });
        void OnClickReceiveBtn() => Services.Submit(mTaskData, 1, CloseWindow);
        void OnClickGotoBtn() => mTaskData.Navigate(Services.Tasks.mMapInput, Services.Tasks.NavigateManager, null);
        void OnHandInClick()
        {
            if (Services.IsHandInCondition(mTaskData.Info().FinishCondition))
                Services.HandIn(mTaskData, CloseWindow);
        }

        TaskStatus GetCurrentStatus()
        {
            if (Services.IsFinished(mTaskData)) return TaskStatus.Finished;
            if (mTaskData.CanGetReward(Services.Tasks.Player)) return TaskStatus.CanReceive;
            _ = mTaskData.Info().FinishCondition;
            if (mTaskData.CanNavigate())
            {
                if (Services.CanHandIn(mTaskData)) return TaskStatus.HandIn;
                if (mGotoBtn) return TaskStatus.GoTo;
            }
            return TaskStatus.Limit;
        }

        void ShowAward()
        {
            RecycleItemIcons();
            foreach (var item in Services.SortedRewards(mTaskData))
            {
                var icon = Services.GetRewardIcon(item.Key, mAwardSlot);
                icon.SetClickPopupInfoDialog();
                icon.SetCountTextScale(NativeIcon.sTextScale);
                icon.SetCount(item.Value);
                mItemIcons.Add(icon);
            }
        }

        void RecycleItemIcons()
        {
            if (Services != null)
                foreach (var icon in mItemIcons) Services.RecycleRewardIcon(icon);
            mItemIcons.Clear();
        }
        void CloseWindow() => Services.Close(gameObject);
    }
}
