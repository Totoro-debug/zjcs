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
public class TipDotEquipMissConditionNode : TipDotConditionNodeBase
{
	public IMapPlayerTipDotContext Context { get; set; }

	public bool AllEquip;

	public List<EquipPos> EquipPosList;

	public override void Init()
	{
		base.Init();
		if (NodeKey.InstanceInfo is EquipSlotNodeInstanceInfo equipSlotNodeInstanceInfo)
		{
			EquipPosList = new List<EquipPos> { equipSlotNodeInstanceInfo.EquipPos };
		}
		AddEventListener();
	}

	public override void Release()
	{
		RemoveEventListener();
		base.Release();
	}

	private void AddEventListener()
	{
		Context.MainPlayer.OnEquipUpdate += MainPlayer_OnEquipUpdate;
		Context.MainPlayer.OnItemCountUpdate += MainPlayer_OnItemCountUpdate;
	}

	private void RemoveEventListener()
	{
		if (Context.MainPlayer != null)
		{
			Context.MainPlayer.OnEquipUpdate -= MainPlayer_OnEquipUpdate;
			Context.MainPlayer.OnItemCountUpdate -= MainPlayer_OnItemCountUpdate;
		}
	}

	private void MainPlayer_OnItemCountUpdate(MapTipItem itemWarp, long arg2, object arg3)
	{
		if (itemWarp == null)
		{
			return;
		}
		ItemType itemType = itemWarp.Info.ItemType;
		if (Context.GameSettings.EquipTypes.Contains(itemType))
		{
			EquipPos equipPosByItemType = Context.EquipTypeInfoParser.GetEquipPosByItemType(itemType);
			if (AllEquip || EquipPosList.Contains(equipPosByItemType))
			{
				SetDirty();
			}
		}
	}

	private void MainPlayer_OnEquipUpdate(EquipPos equipPos, ulong arg2, ulong toItemIndex)
	{
		if (AllEquip || EquipPosList.Contains(equipPos))
		{
			SetDirty();
		}
	}

	public override bool CheckShowTip()
	{
		IMapTipPlayer mainPlayer = Context.MainPlayer;
		IMapTipEquipParser equipTypeInfoParser = Context.EquipTypeInfoParser;
		IEnumerable enumerable;
		if (!AllEquip)
		{
			IEnumerable equipPosList = EquipPosList;
			enumerable = equipPosList;
		}
		else
		{
			IEnumerable equipPosList = Enum.GetValues(typeof(EquipPos));
			enumerable = equipPosList;
		}
		foreach (EquipPos item in enumerable)
		{
			if (!mainPlayer.TryGetEquip(item, out var _))
			{
				List<ItemType> supportEquipTypeByProfession = equipTypeInfoParser.GetSupportEquipTypeByProfession(item, mainPlayer.Profession);
				if (mainPlayer.HasItemByType(supportEquipTypeByProfession))
				{
					return true;
				}
			}
		}
		return false;
	}

	public override TipDotNodeBase Clone()
	{
		TipDotEquipMissConditionNode tipDotEquipMissConditionNode = new TipDotEquipMissConditionNode();
		tipDotEquipMissConditionNode.Fill(this);
		return tipDotEquipMissConditionNode;
	}

	public virtual void Fill(TipDotNodeBase source)
	{
		TipDotEquipMissConditionNode tipDotEquipMissConditionNode = source as TipDotEquipMissConditionNode;
		if (tipDotEquipMissConditionNode == null)
		{
			throw new ArgumentException(GetType().Name, nameof(source));
		}
		Fill(tipDotEquipMissConditionNode);
	}

	public void Fill(TipDotEquipMissConditionNode obj)
	{
		AllEquip = obj.AllEquip;
		EnumListClone.Fill<EquipPos>(ref EquipPosList, obj.EquipPosList);
	}
}

}
