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
public class TipDotEquipMismatchConditionNode : TipDotConditionNodeBase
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
		Context.MainPlayer.OnProfessionChange += MainPlayer_OnProfessionChange;
		Context.MainPlayer.OnEquipUpdate += MainPlayer_OnEquipUpdate;
	}

	private void RemoveEventListener()
	{
		if (Context.MainPlayer != null)
		{
			Context.MainPlayer.OnProfessionChange -= MainPlayer_OnProfessionChange;
			Context.MainPlayer.OnEquipUpdate -= MainPlayer_OnEquipUpdate;
		}
	}

	private void MainPlayer_OnEquipUpdate(EquipPos arg1, ulong arg2, ulong toItemIndex)
	{
		SetDirty();
	}

	private void MainPlayer_OnProfessionChange(Profession arg1, Profession arg2)
	{
		SetDirty();
	}

	public override bool CheckShowTip()
	{
		IMapTipPlayer mainPlayer = Context.MainPlayer;
		if (AllEquip && EquipPosList.Count == 0)
		{
			EquipPosList.Add(EquipPos.Weapon);
			Profession profession = mainPlayer.Profession;
			MapTipProfessionInfo professionBaseInfo = Context.ProfessionBaseInfoParser.Get(profession);
			if (professionBaseInfo != null && professionBaseInfo.Rank > 1)
			{
				EquipPosList.Add(EquipPos.SecondWeapon);
			}
		}
		foreach (EquipPos equipPos in EquipPosList)
		{
			if (Context.MainPlayer.TryGetEquip(equipPos, out var itemData))
			{
				Profession profession2 = Context.MainPlayer.Profession;
				ItemType itemType = itemData.Info.ItemType;
				if (Context.EquipTypeInfoParser.CanEquip(profession2, itemType, equipPos) != 0)
				{
					return true;
				}
			}
		}
		return false;
	}

	public override TipDotNodeBase Clone()
	{
		TipDotEquipMismatchConditionNode tipDotEquipMismatchConditionNode = new TipDotEquipMismatchConditionNode();
		tipDotEquipMismatchConditionNode.Fill(this);
		return tipDotEquipMismatchConditionNode;
	}

	public virtual void Fill(TipDotNodeBase source)
	{
		TipDotEquipMismatchConditionNode tipDotEquipMismatchConditionNode = source as TipDotEquipMismatchConditionNode;
		if (tipDotEquipMismatchConditionNode == null)
		{
			throw new ArgumentException(GetType().Name, nameof(source));
		}
		Fill(tipDotEquipMismatchConditionNode);
	}

	public void Fill(TipDotEquipMismatchConditionNode obj)
	{
		AllEquip = obj.AllEquip;
		EnumListClone.Fill<EquipPos>(ref EquipPosList, obj.EquipPosList);
	}
}

}
