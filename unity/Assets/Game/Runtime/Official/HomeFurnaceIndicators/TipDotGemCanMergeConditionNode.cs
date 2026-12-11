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
public class TipDotGemCanMergeConditionNode : TipDotConditionNodeBase
{
    [NonSerialized] public IFurnaceTipNodeServices Services;

	private IFurnaceGemTipScope GemMergeManager => Services.GemScope;

	public override void Init()
	{
		base.Init();
		GemMergeManager?.OnCanMergeStateChanged.AddListener(Instance_OnCanMergeStateChanged);
	}

	public override void Release()
	{
		GemMergeManager?.OnCanMergeStateChanged.RemoveListener(Instance_OnCanMergeStateChanged);
		base.Release();
	}

	protected override void AddScopeDataCollector()
	{
		base.AddScopeDataCollector();
		GemMergeManager?.OnCanMergeStateChanged.AddListener(Instance_OnCanMergeStateChanged);
		SetDirty();
	}

	protected override void RemoveScopeDataCollector()
	{
		GemMergeManager?.OnCanMergeStateChanged.RemoveListener(Instance_OnCanMergeStateChanged);
		SetDirty();
		base.RemoveScopeDataCollector();
	}

	private void Instance_OnCanMergeStateChanged()
	{
		SetDirty();
	}

	public override bool CheckShowTip()
	{
		if (Services.GemMergeLimited)
		{
			return false;
		}
		if (GemMergeManager == null)
		{
			return false;
		}
		return GemMergeManager.CanMergeState;
	}

	public override TipDotNodeBase Clone()
	{
		TipDotGemCanMergeConditionNode tipDotGemCanMergeConditionNode = new TipDotGemCanMergeConditionNode();
		tipDotGemCanMergeConditionNode.Fill(this);
		return tipDotGemCanMergeConditionNode;
	}

	public virtual void Fill(TipDotNodeBase source)
	{
		TipDotGemCanMergeConditionNode tipDotGemCanMergeConditionNode = source as TipDotGemCanMergeConditionNode;
		if (tipDotGemCanMergeConditionNode == null)
		{
			throw new ArgumentException(GetType().Name, nameof(source));
		}
		Fill(tipDotGemCanMergeConditionNode);
	}

	public void Fill(TipDotGemCanMergeConditionNode obj)
	{
	}
}
}
