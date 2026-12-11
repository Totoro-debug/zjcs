// Fixed official source current source; shared original award presentation.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.HomeFurniture;
using Zjcs.Official.ProfessionUI;
using Object=UnityEngine.Object;
using MultiLanguageText=Zjcs.Official.WorldUI.WorldMultiLanguageText;
using ItemAwardIcon=Zjcs.Official.HomeAwardUI.HomeAwardIcon;
using ItemInfo=Zjcs.Official.HomeAwardUI.ItemInfo;
using ItemType=Zjcs.Official.HomeAwardUI.ItemType;
namespace Zjcs.Official.HomeCartWindowsUI
{
public class AwardPanelItem : AwardPanelItemBase, IGameObjectPoolItem
{
	[SerializeField]
	private Transform mAnchor;

	[SerializeField]
	private Animation mShowAnimation;

	private ItemAwardIcon mAwardIcon;

	private bool mIsActive;

	public override void Init(AwardData awardData, Action<ItemAwardIcon, AwardData> initItemIcon, bool isSelf = true)
	{
		if ((Object)mAwardIcon == (Object)null)
		{
			mAwardIcon = AwardServices.AwardItemServices.InstantiateAward(mAnchor, awardData, initItemIcon, autoTransition: true, isSelf, showOutputAddition: true);
		}
		else
		{
			mAwardIcon.Init(awardData, initItemIcon, autoTransition: true, isSelf);
		}
	}

	private void OnDisable()
	{
		if ((Object)mAwardIcon != (Object)null)
		{
			mAwardIcon.Clear();
		}
	}

	public override void Show()
	{
		if (!mIsActive)
		{
			mIsActive = true;
			mAnchor.gameObject.SetActive(true);
			mShowAnimation.Play();
		}
	}

	public override void Hide()
	{
		mIsActive = false;
		mAnchor.gameObject.SetActive(false);
	}

	public void OnGameObjectPoolReset()
	{
		mIsActive = false;
	}

	public void OnGameObjectPoolClear()
	{
	}
}
}
