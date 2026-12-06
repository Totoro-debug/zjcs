// Selected official visitor view/data; see its source receipt.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using Zjcs.Official.HomeEntityBindings;
using Zjcs.Official.HomeVisitorMotion;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeVisitorViews
{
public class HomePlayerVisitorView : HomeVisitorView
{
	[Header("玩家")]
	[SerializeField]
	private Component mPlayerAppearance;

	[SerializeField]
	private GameObject mClickObject;

	[SerializeField]
	private Animator mAnimator;

	private bool mLoadComplete;

	private Action mOnLoadCompleteCallback;

	protected override Animator Animator => mAnimator;

	public override void Init(IHomeVisitorData visitorData)
	{
		base.Init(visitorData);
		HomePlayerVisitorData homePlayerVisitorData = (HomePlayerVisitorData)visitorData;
		mLoadComplete = false;
		Services.InitPlayerAppearance(mPlayerAppearance, homePlayerVisitorData.PlayerId, forceUpdateInfo: false, OnLoadComplete);
	}

	private void OnLoadComplete()
	{
		mLoadComplete = true;
		mOnLoadCompleteCallback?.Invoke();
		mOnLoadCompleteCallback = null;
		ShowGift();
	}

	public override void CallWhenLoadComplete(Action action)
	{
		if (mLoadComplete)
		{
			action?.Invoke();
		}
		else
		{
			mOnLoadCompleteCallback = action;
		}
	}

	protected override bool IsClickThis(GameObject go)
	{
		return (Object)(object)go == (Object)(object)mClickObject;
	}

	protected override void SetClickable(bool clickable)
	{
		mClickObject.SetActive(false);
	}
}
}
