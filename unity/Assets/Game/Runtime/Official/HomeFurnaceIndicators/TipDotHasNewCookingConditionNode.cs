// Fixed official furnace entry controls; explicit shared role services.
using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.Events;
using Zjcs.Official.CookingUI;
using Zjcs.Official.ProfessionUI;
using RedDotItemBase = Zjcs.Official.ProfessionUI.ProfessionRedDotItemBase;
using CookingInfo = Zjcs.Official.CookingUI.ICookingViewRecipe;
using CookingInfoParser = Zjcs.Official.CookingUI.ICookingViewCatalog;
using Player = Zjcs.Official.CookingUI.ICookingViewPlayer;
using PlayerItemDataWrap = Zjcs.Official.ProfessionUI.IProfessionItemData;
using AwardSourceData = System.Object;
using ItemType = Zjcs.Official.TreasurePanelData.ItemType;
using EquipPos = System.Int32;
namespace Zjcs.Official.HomeFurnaceIndicators {

[Serializable]
public class TipDotHasNewCookingConditionNode : TipDotConditionNodeBase
{
    [NonSerialized] public IFurnaceTipNodeServices Services;

	public List<CookingType> EffectType;

	private List<CookingInfo> mUnlockedList = new List<CookingInfo>();

	private IDisposable mEventDisposable;



	public override void Init()
	{
		base.Init();
		mEventDisposable = null;
		mEventDisposable = Services.SubscribeNewMarks(OnNewMarkUpdate);
	}

	public override void Release()
	{
		mEventDisposable?.Dispose();
		base.Release();
	}

	private void OnNewMarkUpdate()
	{
		SetDirty();
	}

	public override bool CheckShowTip()
	{
		foreach (CookingType item in EffectType)
		{
			Services.GetUnlockedCookingByEffectType((int)item, Services.Player, ref mUnlockedList);
			if (mUnlockedList.Count <= 0)
			{
				return false;
			}
			foreach (CookingInfo mUnlocked in mUnlockedList)
			{
				if (Services.NewMarks.IsNew(mUnlocked.Id))
				{
					return true;
				}
			}
		}
		return false;
	}

	public override TipDotNodeBase Clone()
	{
		TipDotHasNewCookingConditionNode tipDotHasNewCookingConditionNode = new TipDotHasNewCookingConditionNode();
		tipDotHasNewCookingConditionNode.Fill(this);
		return tipDotHasNewCookingConditionNode;
	}

	public virtual void Fill(TipDotNodeBase source)
	{
		TipDotHasNewCookingConditionNode tipDotHasNewCookingConditionNode = source as TipDotHasNewCookingConditionNode;
		if (tipDotHasNewCookingConditionNode == null)
		{
			throw new ArgumentException(GetType().Name, nameof(source));
		}
		Fill(tipDotHasNewCookingConditionNode);
	}

	public void Fill(TipDotHasNewCookingConditionNode obj)
	{
		EffectType = obj.EffectType == null ? null : new List<CookingType>(obj.EffectType);
	}
}
}
