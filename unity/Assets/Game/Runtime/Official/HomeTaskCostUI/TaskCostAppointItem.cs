// Fixed official completion-cost view; the host supplies committed daily/inventory state.
using Zjcs.Official.HomeTaskUI;
using Zjcs.Official.HomeCurrencyWindowsUI;
namespace Zjcs.Official.HomeTaskCostUI
{
using UnityEngine;

public class TaskCostAppointItem : MonoBehaviour
{
	public IHomeTaskCostServices Services { get; set; }
	public enum ETaskItemStatus
	{
		None,
		UseFreeCount,
		UseItemEnough,
		UseItemNotEnough
	}

	[SerializeField]
	public TaskType mTaskType;

	[SerializeField]
	public Zjcs.Official.WorldUI.WorldStateSwitcher<ETaskItemStatus> mShowStateSwitcher;

	[SerializeField]
	public PlayerCostMoneyContent mCostMoneyContent;

	protected void OnEnable()
	{
		Services.Player.OnItemCountUpdate += MainPlayer_OnItemCountUpdate;
		Refresh();
	}

	protected void OnDisable()
	{
		if (Services.Player != null)
		{
			Services.Player.OnItemCountUpdate -= MainPlayer_OnItemCountUpdate;
		}
	}

	private void MainPlayer_OnItemCountUpdate(PlayerItemDataWrap itemData, long preCount, AwardSourceData sourceData)
	{
		if (itemData.Info.ClassId == Services.DelegateTaskAddCountItemId)
		{
			Refresh();
		}
	}

	private void Refresh()
	{
		ETaskItemStatus showStatus = ETaskItemStatus.None;
		int num = 0;
		int num2 = 0;
		if (mTaskType == TaskType.Delegate)
		{
			if (Services.GetTaskRemainCompleteCount(mTaskType) <= 0)
			{
				num = Services.DelegateTaskAddCountItemId;
				num2 = 1;
				showStatus = ((!Services.HasItem(num, num2)) ? ETaskItemStatus.UseItemNotEnough : ETaskItemStatus.UseItemEnough);
			}
			else
			{
				showStatus = ETaskItemStatus.UseFreeCount;
			}
		}
		RefreshItem(showStatus, num, num2);
	}

	private void RefreshItem(ETaskItemStatus showStatus, int itemClassId, int itemRequestCnt)
	{
		mShowStateSwitcher.SetState(showStatus);
		mCostMoneyContent.Init(itemClassId, itemRequestCnt);
	}
}
}
