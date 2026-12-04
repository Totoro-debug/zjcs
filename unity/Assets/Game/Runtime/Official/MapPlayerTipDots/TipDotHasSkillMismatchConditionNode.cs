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
public class TipDotHasSkillMismatchConditionNode : TipDotConditionNodeBase
{
	public IMapPlayerTipDotContext Context { get; set; }

	public int SkillId;

	public bool AllEquippedSkills;

	public bool ConsiderPlan;

	public int Plan;

	private IMapTipPlayer mPlayer;

	private MapTipSkillInfo mSkillInfo;

	public override void Init()
	{
		base.Init();
		mPlayer = Context.MainPlayer;
		AddEventListener();
	}

	public override void Release()
	{
		RemoveEventListener();
		mPlayer = null;
		base.Release();
	}

	private void AddEventListener()
	{
		if (mPlayer != null)
		{
			mPlayer.OnProfessionChange += MainPlayer_OnProfessionChange;
			mPlayer.OnSkillUpdate += Player_OnSkillUpdate;
			mPlayer.OnProfessionPromote += MainPlayer_OnProfessionPromote;
			mPlayer.OnSkillExchange += MainPlayer_OnSkillExchange;
			mPlayer.OnEquipUpdate += MainPlayer_OnEquipUpdate;
		}
	}

	private void RemoveEventListener()
	{
		if (mPlayer != null)
		{
			mPlayer.OnSkillUpdate -= Player_OnSkillUpdate;
			mPlayer.OnProfessionChange -= MainPlayer_OnProfessionChange;
			mPlayer.OnSkillExchange -= MainPlayer_OnSkillExchange;
			mPlayer.OnProfessionPromote -= MainPlayer_OnProfessionPromote;
			mPlayer.OnEquipUpdate -= MainPlayer_OnEquipUpdate;
		}
	}

	private void MainPlayer_OnProfessionChange(Profession arg1, Profession arg2)
	{
		SetDirty();
	}

	private void MainPlayer_OnProfessionPromote(Profession arg1)
	{
		SetDirty();
	}

	private void MainPlayer_OnEquipUpdate(EquipPos pos, ulong itemIndex, ulong toItemIndex)
	{
		if (pos == EquipPos.Weapon)
		{
			SetDirty();
		}
	}

	private void MainPlayer_OnSkillExchange(int planIndex, ItemType skillKind, int fromSlot, int toSlot)
	{
		if (ConsiderPlan && mSkillInfo.SkillKind == skillKind)
		{
			int slot = mSkillInfo.Slot;
			if (slot == fromSlot || slot == toSlot)
			{
				SetSkillSlot(Plan, skillKind, slot);
				return;
			}
		}
		SetDirty();
	}

	private void Player_OnSkillUpdate(int arg1, ItemType skillKind, int slot, ulong fromItem, ulong toItem)
	{
		if (mSkillInfo.SkillKind == skillKind && mSkillInfo.Slot == slot)
		{
			if (toItem == 0)
			{
				SetSkillId(-1);
				return;
			}
			int classId = Context.MainPlayer.GetItem(toItem).Info.ClassId;
			SetSkillId(classId);
		}
		else
		{
			SetDirty();
		}
	}

	public void SetSkillId(int skillId)
	{
		SkillId = skillId;
		SetDirty();
	}

	public void SetSkillSlot(int skillPlan, ItemType skillKind, int slot)
	{
		mSkillInfo.SkillKind = skillKind;
		mSkillInfo.Slot = slot;
		Plan = skillPlan;
		MapTipItem playerItemDataWrap = Context.MainPlayer.GetEquipSkills(skillPlan)[skillKind][slot];
		int skillId = -1;
		if (playerItemDataWrap != null)
		{
			skillId = playerItemDataWrap.Info.ClassId;
		}
		SetSkillId(skillId);
	}

	public override bool CheckShowTip()
	{
		IMapTipPlayer mainPlayer = Context.MainPlayer;
		if (AllEquippedSkills)
		{
			List<MapTipItem> list = new List<MapTipItem>();
			for (int i = 0; i < Context.GameSettings.SkillPlanMaxCount; i++)
			{
				if (ConsiderPlan && i != Plan)
				{
					continue;
				}
				mainPlayer.GetSkillItems(i, list);
				foreach (MapTipItem item in list)
				{
					if (!CheckAvailable(item.Id))
					{
						return true;
					}
				}
			}
			return false;
		}
		if (SkillId <= 0)
		{
			return false;
		}
		return !CheckAvailable(SkillId);
	}

	private bool CheckAvailable(int skillId)
	{
		if (mPlayer.Profession != Profession.None)
		{
			return Context.ProfessionBaseInfoParser.IsSkillAvailableForProfession(skillId, mPlayer.Profession);
		}
		return Context.MainPlayer.IsSkillAvailableForCurProfession(skillId);
	}

	public override TipDotNodeBase Clone()
	{
		TipDotHasSkillMismatchConditionNode tipDotHasSkillMismatchConditionNode = new TipDotHasSkillMismatchConditionNode();
		tipDotHasSkillMismatchConditionNode.Fill(this);
		return tipDotHasSkillMismatchConditionNode;
	}

	public virtual void Fill(TipDotNodeBase source)
	{
		TipDotHasSkillMismatchConditionNode tipDotHasSkillMismatchConditionNode = source as TipDotHasSkillMismatchConditionNode;
		if (tipDotHasSkillMismatchConditionNode == null)
		{
			throw new ArgumentException(GetType().Name, nameof(source));
		}
		Fill(tipDotHasSkillMismatchConditionNode);
	}

	public void Fill(TipDotHasSkillMismatchConditionNode obj)
	{
		SkillId = obj.SkillId;
		AllEquippedSkills = obj.AllEquippedSkills;
		ConsiderPlan = obj.ConsiderPlan;
		Plan = obj.Plan;
	}
}

}
