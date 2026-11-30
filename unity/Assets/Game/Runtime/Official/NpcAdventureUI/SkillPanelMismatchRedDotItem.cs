namespace Zjcs.Official.NpcAdventureUI
{
using System.Collections.Generic;
using Player = Zjcs.Official.NpcAdventureUI.INpcSelectionSkillPlayer;
using PlayerItemDataWrap = Zjcs.Official.ProfessionUI.IProfessionItemData;
using RedDotItemBase = Zjcs.Official.ProfessionUI.ProfessionRedDotItemBase;

public class SkillPanelMismatchRedDotItem : RedDotItemBase
{
    public INpcSelectionSkillBindings SkillBindings { get; set; }
    private INpcSelectionSkillBindings Services => SkillBindings ?? throw new System.InvalidOperationException("Bind native skill availability before activation.");
    protected override bool PlayerAvailable => Services.Player != null;
    protected override bool PlayerManagerAvailable => Services.ManagerAvailable;
    protected override Zjcs.Official.ProfessionUI.SafeAction PlayerUpdateEvent => Services.OnPlayerUpdate;
    protected override Zjcs.Official.ProfessionUI.IProfessionTipDotSystem TipDotSystem => Services.TipDots;

	private int mSkillId = -1;

	public bool ConsiderPlan;

	public int Plan;

	public bool AllEquippedSkills;

	private Profession mProfession;

	private SkillSlotInfo mSkillInfo;

	public Profession Profession
	{
		get
		{
			if (mProfession != Profession.None)
			{
				return mProfession;
			}
			return Services.Player.Profession;
		}
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		Player mainPlayer = Services.Player;
		mainPlayer.OnProfessionChange += MainPlayer_OnProfessionChange;
		mainPlayer.OnSkillUpdate += Player_OnSkillUpdate;
		mainPlayer.OnProfessionPromote += MainPlayer_OnProfessionPromote;
		mainPlayer.OnSkillExchange += MainPlayer_OnSkillExchange;
		mainPlayer.OnEquipUpdate += MainPlayer_OnEquipUpdate;
	}

	protected override void OnDisableAndInited()
	{
		base.OnDisableAndInited();
		Player mainPlayer = Services.Player;
		if (mainPlayer != null)
		{
			mainPlayer.OnSkillUpdate -= Player_OnSkillUpdate;
			mainPlayer.OnProfessionChange -= MainPlayer_OnProfessionChange;
			mainPlayer.OnSkillExchange -= MainPlayer_OnSkillExchange;
			mainPlayer.OnProfessionPromote -= MainPlayer_OnProfessionPromote;
			mainPlayer.OnEquipUpdate -= MainPlayer_OnEquipUpdate;
		}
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
			int classId = Services.Player.GetItem(toItem).Info.ClassId;
			SetSkillId(classId);
		}
		else
		{
			Refresh();
		}
	}

	private void MainPlayer_OnProfessionChange(Profession arg1, Profession arg2)
	{
		Refresh();
	}

	private void MainPlayer_OnProfessionPromote(Profession arg1)
	{
		Refresh();
	}

	private void MainPlayer_OnEquipUpdate(EquipPos pos, ulong itemIndex, ulong toItemIndex)
	{
		if (pos == EquipPos.Weapon)
		{
			Refresh();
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
		Refresh();
	}

	public void SetSkillSlot(int skillPlan, ItemType skillKind, int slot)
	{
		mSkillInfo.SkillKind = skillKind;
		mSkillInfo.Slot = slot;
		Plan = skillPlan;
		PlayerItemDataWrap playerItemDataWrap = Services.Player.GetEquipSkills(skillPlan)[skillKind][slot];
		int skillId = -1;
		if (playerItemDataWrap != null)
		{
			skillId = playerItemDataWrap.Info.ClassId;
		}
		SetSkillId(skillId);
	}

	public void SetSkillId(int skillId, Profession profession = Profession.None)
	{
		mProfession = profession;
		mSkillId = skillId;
		Refresh();
	}

	public void ClearSkillId()
	{
		mSkillId = -1;
		mProfession = Profession.None;
		Refresh();
	}

	public void SetPlan(int plan)
	{
		ConsiderPlan = true;
		Plan = plan;
		Refresh();
	}

	public override bool ShowRedDot()
	{
		Player mainPlayer = Services.Player;
		if (AllEquippedSkills)
		{
			List<PlayerItemDataWrap> list = new List<PlayerItemDataWrap>();
			for (int i = 0; i < Services.SkillPlanMaxCount; i++)
			{
				if (ConsiderPlan && i != Plan)
				{
					continue;
				}
				mainPlayer.GetSkillItems(i, list);
				foreach (PlayerItemDataWrap item in list)
				{
					if (!CheckAvailable(item.Id))
					{
						return true;
					}
				}
			}
			return false;
		}
		if (mSkillId <= 0)
		{
			return false;
		}
		return !CheckAvailable(mSkillId);
	}

	private bool CheckAvailable(int skillId)
	{
		if (mProfession != Profession.None)
		{
			return Services.IsSkillAvailableForProfession(skillId, Profession);
		}
		return Services.Player.IsSkillAvailableForCurProfession(skillId);
	}
}

}
