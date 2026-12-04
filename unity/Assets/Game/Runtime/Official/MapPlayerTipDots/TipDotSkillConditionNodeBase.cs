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
public abstract class TipDotSkillConditionNodeBase : TipDotConditionNodeBase
{
	public IMapPlayerTipDotContext Context { get; set; }

	private MapTipItem mItemDataWrap;

	protected int SkillId => (NodeKey.InstanceInfo as SkillItemNodeInstanceInfo)?.SkillId ?? 0;

	protected MapTipItem GetItemDataWrap()
	{
		if (mItemDataWrap == null && SkillId > 0)
		{
			mItemDataWrap = Context.MainPlayer.GetItemById(SkillId);
		}
		return mItemDataWrap;
	}
}

}
