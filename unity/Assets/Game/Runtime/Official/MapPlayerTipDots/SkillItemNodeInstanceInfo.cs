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
public class SkillItemNodeInstanceInfo : BaseNodeInstanceInfo
{
	public IMapPlayerTipDotContext Context { get; set; }

	public int SkillId;

	public SkillItemNodeInstanceInfo(int skillId)
	{
		SkillId = skillId;
	}

	public override string GetInstanceDesc()
	{
		string text = Context.GetItemNameText(SkillId);
		return $"{SkillId} {text}";
	}

	public override bool Equals(object obj)
	{
		if (obj is SkillItemNodeInstanceInfo skillItemNodeInstanceInfo)
		{
			return SkillId == skillItemNodeInstanceInfo.SkillId;
		}
		return false;
	}

	public override int GetHashCode()
	{
		return HashCode.Combine<int>(SkillId);
	}
}

}
