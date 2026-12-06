// Selected original native pickup item; see its source receipt.
using System;
using System.Collections.Generic;
using System.Threading;
using UnityEngine;
using UnityEngine.Rendering;
using Cysharp.Threading.Tasks;
using Spine;
using Spine.Unity;
using Zjcs.Official.HomeActorSchedule;
using Zjcs.Official.HomeEntityBindings;
using Zjcs.Official.HomeEntityCreation;
using Zjcs.Official.HomeFurniture;
using Zjcs.Official.HomeSceneInput;
using Zjcs.Official.HomeUI;
using Object=UnityEngine.Object;
using Random=UnityEngine.Random;
namespace Zjcs.Official.HomeRandomRewardItems
{
public class HomeRandomRewardItem : ClickableHomeObj
{
    public IHomeRandomRewardItemServices Services { get; set; }
	[SerializeField]
	protected Transform mModel;

	[NonSerialized]
	protected HomeRandomRewardSlot mSlot;

	private Action<int> mGetAward;

	private bool mIsGetAward;

	public void Init(HomeRandomRewardSlot slot, Action<int> getAward, bool immediately)
	{
		mSlot = slot;
		mGetAward = getAward;
		Appear(immediately);
	}

	protected virtual void Appear(bool immediately)
	{
		SetOrder(mSlot.SortingOrder);
		SetDir(mSlot.Dir);
	}

	public virtual void Disappear()
	{
	}

	public void SetGetAwardStatus(bool isGetAward)
	{
		mIsGetAward = isGetAward;
	}

	protected virtual void SetOrder(int order)
	{
	}

	protected override void OnValidClick()
	{
		if (!mIsGetAward)
		{
			mGetAward(mSlot.Index);
		}
	}

	protected void SetDir(HomeRewardDir dir)
	{
		Vector3 localScale = mModel.localScale;
		switch (dir)
		{
		case HomeRewardDir.None:
			return;
		case HomeRewardDir.Random:
			localScale.x *= ((HomeScheduleRandom.Range(0, 100, Services.RandomRange) % 2 == 0) ? 1 : (-1));
			break;
		case HomeRewardDir.Left:
			if (localScale.x > 0f)
			{
				localScale.x *= -1f;
			}
			break;
		case HomeRewardDir.Right:
			if (localScale.x < 0f)
			{
				localScale.x *= -1f;
			}
			break;
		}
		mModel.localScale = localScale;
	}
}
}
