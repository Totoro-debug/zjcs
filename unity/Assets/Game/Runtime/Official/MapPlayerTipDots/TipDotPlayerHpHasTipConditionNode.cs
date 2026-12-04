// Complete selected original node; only player/parser/clone SDK boundaries differ.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.BagTipDots;
using EquipPos = Zjcs.Official.BagTipDots.EquipPos;

namespace Zjcs.Official.MapPlayerTipDots
{
[Serializable]
public class TipDotPlayerHpHasTipConditionNode : TipDotConditionNodeBase
{
	public IMapPlayerTipDotContext Context { get; set; }

	public override void Init()
	{
		base.Init();
		Context.MainPlayer.OnHpUpdate += MainPlayer_OnHpUpdate;
		Context.MainPlayer.OnItemCountUpdate += MainPlayer_OnItemCountUpdate;
	}

	public override void Release()
	{
		if (Context.MainPlayer != null)
		{
			Context.MainPlayer.OnHpUpdate -= MainPlayer_OnHpUpdate;
			Context.MainPlayer.OnItemCountUpdate -= MainPlayer_OnItemCountUpdate;
		}
		base.Release();
	}

	private void MainPlayer_OnItemCountUpdate(MapTipItem itemData, long preCount, object sourceData)
	{
		if (itemData.Info.ItemType == ItemType.Cooking && (itemData.Info.PartInfo as MapTipCookingInfo).Type == CookingType.Recovery)
		{
			SetDirty();
		}
	}

	private void MainPlayer_OnHpUpdate(float obj)
	{
		SetDirty();
	}

	public override bool CheckShowTip()
	{
		if (Context.MainPlayer.HpPercent >= Context.GameSettings.PlayerHpRedDotThreshold)
		{
			return false;
		}
		if (!Context.MainPlayer.HasCureItem())
		{
			return false;
		}
		return true;
	}

	public override TipDotNodeBase Clone()
	{
		TipDotPlayerHpHasTipConditionNode tipDotPlayerHpHasTipConditionNode = new TipDotPlayerHpHasTipConditionNode();
		tipDotPlayerHpHasTipConditionNode.Fill(this);
		return tipDotPlayerHpHasTipConditionNode;
	}

	public virtual void Fill(TipDotNodeBase source)
	{
		TipDotPlayerHpHasTipConditionNode tipDotPlayerHpHasTipConditionNode = source as TipDotPlayerHpHasTipConditionNode;
		if (tipDotPlayerHpHasTipConditionNode == null)
		{
			throw new ArgumentException(GetType().Name, nameof(source));
		}
		Fill(tipDotPlayerHpHasTipConditionNode);
	}

	public void Fill(TipDotPlayerHpHasTipConditionNode obj)
	{
	}
}

}
