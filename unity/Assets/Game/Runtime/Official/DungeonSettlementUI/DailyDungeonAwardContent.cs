using System;
using System.Collections;
using System.Collections.Generic;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.BattleResultUI;
using Zjcs.Official.WorldUI;
using ItemAwardIcon = Zjcs.Official.HomeAwardUI.HomeAwardIcon;
using Object = UnityEngine.Object;
using UnityEngine;
using UnityEngine.UI;

namespace Zjcs.Official.DungeonSettlementUI
{
public class DailyDungeonAwardContent : MonoBehaviour, LoopScrollDataSource
{
	public IDailyDungeonAwardContentHost Host { get; set; }
	public enum ShowItemStateType
	{
		WaitingShow,
		Showing,
		ShowFinished
	}

	[SerializeField]
	private float mPlayIntervalSeconds;

	[SerializeField]
	private float mShowItemIconTime;

	[SerializeField]
	private LoopScrollRect mAwardLoopScroll;

	[SerializeField]
	private AwardPanelLayoutElement mAwardLayoutElement;

	private ShowItemStateType mShowItemState;

	private bool mIsSelf;

	private List<AwardData> mAwardList = new List<AwardData>();

	private Action<ItemAwardIcon, AwardData> mInitItemIcon;


	private Queue<AwardPanelItem> mItemsWaitingShowQueue;

	public ShowItemStateType ShowItemState => mShowItemState;

	public event Action<ShowItemStateType> OnShowItemStateUpdate;

	public void Init(List<AwardData> awardList, bool needMergeItem = true, Action<ItemAwardIcon, AwardData> initItemIcon = null, bool isSelf = true)
	{
		if (mItemsWaitingShowQueue == null)
		{
			mItemsWaitingShowQueue = new Queue<AwardPanelItem>();
		}
		LoopScrollRect loopScrollRect = mAwardLoopScroll;
		if (loopScrollRect.dataSource == null)
		{
			loopScrollRect.dataSource = this;
		}
		mIsSelf = isSelf;
		ProcesAwardList(awardList, needMergeItem);
		mInitItemIcon = initItemIcon;
		((MonoBehaviour)this).StartCoroutine(ShowIn());
	}

	public void Clear()
	{
		((MonoBehaviour)this).StopAllCoroutines();
		mInitItemIcon = null;
		mAwardLoopScroll.ClearCells();
		mItemsWaitingShowQueue.Clear();
	}

	private void ProcesAwardList(List<AwardData> awardList, bool needMergeItem)
	{
		mAwardList.Clear();
		mAwardList.AddRange(awardList);
		if (needMergeItem)
		{
			Host.MergeAwardData(mAwardList);
		}
		for (int num = mAwardList.Count - 1; num >= 0; num--)
		{
			AwardData awardData = mAwardList[num];
			if (Host.IsIgnoreShowAward((awardData.AgiotageId > 0) ? awardData.AgiotageId : awardData.AwardId))
			{
				mAwardList.RemoveAt(num);
			}
		}
	}

	public void ProvideData(Transform transform, int idx)
	{
		AwardPanelItem component = ((Component)transform).GetComponent<AwardPanelItem>();
		Host.InitAwardItem(component, mAwardList[idx], mInitItemIcon, mIsSelf);
		if (mPlayIntervalSeconds > 0f)
		{
			component.Hide();
			mItemsWaitingShowQueue.Enqueue(component);
		}
	}

	private IEnumerator ShowIn()
	{
		if ((Object)(object)mAwardLayoutElement != (Object)null)
		{
			mAwardLayoutElement.SetCurrentRowNumByCellNum(mAwardList.Count);
			yield return null;
		}
		yield return (object)new WaitForSeconds(mShowItemIconTime);
		WaitForSeconds intervalSecond = new WaitForSeconds(mPlayIntervalSeconds);
		if (Host.HasLocalPlayer)
		{
			Refresh();
			yield return null;
			SetState(ShowItemStateType.Showing);
			AwardPanelItem awardItem = default;
			while (mItemsWaitingShowQueue.TryDequeue(out awardItem))
			{
				yield return intervalSecond;
				awardItem.Show();
			}
			SetState(ShowItemStateType.ShowFinished);
		}
	}

	private void Refresh()
	{
		SetState(ShowItemStateType.WaitingShow);
		mAwardLoopScroll.dataSource = this;
		mAwardLoopScroll.totalCount = mAwardList.Count;
		mAwardLoopScroll.RefillCells();
	}

	private void SetState(ShowItemStateType stateType)
	{
		if (mShowItemState != stateType)
		{
			mShowItemState = stateType;
			OnShowItemStateUpdate?.Invoke(mShowItemState);
		}
	}
}
}
