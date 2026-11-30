namespace Zjcs.Official.NpcAdventureUI
{
using System;
using System.Collections.Generic;
using System.Linq;
using UIBase = Zjcs.Official.ProfessionUI.UIBase;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

public class NpcAdventureSelectNpcDialog : UIBase, LoopScrollDataSource
{
    public const string WindowName = "NpcAdventure/NpcAdventureSelectNpcDialog";
    private INpcAdventureSelectionBindings mBindings;
    private INpcAdventureSelectionBindings Bindings => mBindings ?? throw new InvalidOperationException("Bind current NPC selection services before initialization.");
    public void Bind(INpcAdventureSelectionBindings bindings)
    {
        mBindings = bindings ?? throw new ArgumentNullException(nameof(bindings));
        bindings.BindWidgets(gameObject);
    }

	[SerializeField]
	private LoopVerticalScrollRect mScrollRect;

	[SerializeField]
	private Button mCancelBtn;

	[SerializeField]
	private Button mConfirmBtn;

	[SerializeField]
	private MultiLanguageText mNpcCountText;

	private int mMaximumPlayers;

	private List<PlayerBriefInfo> mBriefInfos;

	private List<int> mSelectedNpcIds = new List<int>();

	private Func<int, (bool, int)> mSelectction;

	private Action<List<int>> mConfirmAction;

	private void Awake()
	{
		//IL_0024: Unknown result type (might be due to invalid IL or missing references)
		//IL_002e: Expected Obj, but got Unknown
		//IL_0040: Unknown result type (might be due to invalid IL or missing references)
		//IL_004a: Expected Obj, but got Unknown
		mSelectction = SelectNpcCallBack;
		((UnityEvent)mCancelBtn.onClick).AddListener((UnityAction)OnClickCancelBtn);
		((UnityEvent)mConfirmBtn.onClick).AddListener((UnityAction)OnClickConfirmBtn);
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		InitContent();
	}

	public void Init(List<int> npcIds, List<PlayerBriefInfo> playerBriefInfos, Action<List<int>> action)
	{
		InitWrapper(() =>
		{
			mConfirmAction = action;
			mSelectedNpcIds.Clear();
			mSelectedNpcIds.AddRange(npcIds);
			mBriefInfos = playerBriefInfos;
			mMaximumPlayers = Bindings.MaximumPlayers;
		});
	}

	private void InitContent()
	{
		mNpcCountText.Format(mSelectedNpcIds.Count, mMaximumPlayers);
		mScrollRect.dataSource = this;
		mScrollRect.totalCount = mBriefInfos.Count;
		mScrollRect.RefillCells();
	}

	public void ProvideData(Transform transform, int idx)
	{
		PlayerBriefInfo playerBriefInfo = mBriefInfos[idx];
		int npcClassId = playerBriefInfo.NpcClassId;
		bool flag = mSelectedNpcIds.Contains(npcClassId);
		int index = (flag ? mSelectedNpcIds.IndexOf(npcClassId) : (-1));
		var item = ((Component)transform).GetComponent<NpcAdventureSelectNpcItem>();
		item.Bind(Bindings);
		item.Init(index, flag, playerBriefInfo, mSelectction);
	}

	private (bool, int) SelectNpcCallBack(int npcId)
	{
		if (mSelectedNpcIds.Contains(npcId))
		{
			int removeIndex = mSelectedNpcIds.IndexOf(npcId);
			mSelectedNpcIds.Remove(npcId);
			mNpcCountText.Format(mSelectedNpcIds.Count, mMaximumPlayers);
			RemoveIndex(removeIndex);
			return (true, -1);
		}
		if (mSelectedNpcIds.Count >= mMaximumPlayers)
		{
			return (false, -1);
		}
		mSelectedNpcIds.Add(npcId);
		mNpcCountText.Format(mSelectedNpcIds.Count, mMaximumPlayers);
		int item = mSelectedNpcIds.IndexOf(npcId);
		return (true, item);
	}

	private void RemoveIndex(int removeIndex)
	{
		NpcAdventureSelectNpcItem[] componentsInChildren = ((Component)mScrollRect.content).GetComponentsInChildren<NpcAdventureSelectNpcItem>();
		for (int i = 0; i < componentsInChildren.Length; i++)
		{
			componentsInChildren[i].RemoveIndex(removeIndex);
		}
	}

	private void CloseWindow()
	{
		Bindings.Close(((Component)this).gameObject);
	}

	private void OnClickCancelBtn()
	{
		CloseWindow();
	}

	private void OnClickConfirmBtn()
	{
		Bindings.CommitAssistSelection(mSelectedNpcIds, () =>
        {
            mConfirmAction?.Invoke(mSelectedNpcIds);
            CloseWindow();
        });
	}
}

}
