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
public class HomeNpcVisitorView : HomeVisitorView
{
	[Header("Npc")]
	[SerializeField]
	private Transform mSlot;

	[SerializeField]
	private Transform mGiftTransform;

	private Animator mAnimator;

	private IHomeVisitorAsset<GameObject> mHandle;

	private GameObject mClickObj;

	private GameObject mNpc;

	protected override Animator Animator => mAnimator;

	public override void Init(IHomeVisitorData visitorData)
	{
		base.Init(visitorData);
		for (int i = mSlot.childCount - 1; i >= 0; i--) Object.Destroy(mSlot.GetChild(i).gameObject);
		if (mHandle != null)
		{
			mHandle?.Release(tryUnloadAsset: true);
			mHandle = null;
		}
		HomeNpcVisitorData homeNpcVisitorData = (HomeNpcVisitorData)visitorData;
		HomeVisitorNpcInfo npcInfo = Services.GetNpcInfo(homeNpcVisitorData.NpcId);


		if (npcInfo == null)
		{
			Debug.LogError("npcInfo is null : " + (homeNpcVisitorData.NpcId));
			return;
		}
		mHandle = Services.LoadPrefab(npcInfo.HomeFigureModel);
		mNpc = Services.Instantiate(mHandle.Result, mSlot, false);
		mGiftTransform.localPosition = Services.Config.GetNpcGiftOffset(npcInfo.BodyType);
		mAnimator = mNpc.GetComponentInChildren<Animator>();
		Collider componentInChildren = mNpc.GetComponentInChildren<Collider>();
		if ((Object)(object)componentInChildren == (Object)null)
		{
			Debug.LogError("npc has no collider!" + (((Object)mNpc).name));
		}
		else
		{
			mClickObj = ((Component)componentInChildren).gameObject;
		}
		ShowGift();
	}

	public override void CallWhenLoadComplete(Action action)
	{
		action?.Invoke();
	}

	protected override void OnDestroy()
	{
		mHandle?.Release(tryUnloadAsset: true);
		mHandle = null;
		base.OnDestroy();
	}

	protected override bool IsClickThis(GameObject go)
	{
		return (Object)(object)mClickObj == (Object)(object)go;
	}

	protected override void SetClickable(bool clickable)
	{
		mClickObj.SetActive(false);
	}
}
}
