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
public class TipDotSkillCanEquipConditionNode : TipDotSkillConditionNodeBase
{
	public IMapTipNodeEventCenter EventCenter { get; set; }

	public int PlanIndex;

	public List<ItemType> SkillTypes;

	public bool IsListenerSkillPlanChanged;

	private int mMaxTypeSkillSlotCount = 4;

	public override void Init()
	{
		base.Init();
		AddEventListener();
	}

	public override void Release()
	{
		RemoveEventListener();
		base.Release();
	}

	private void AddEventListener()
	{
		if (IsListenerSkillPlanChanged)
		{
			IMapTipNodeEventCenter eventCenter = EventCenter;
			eventCenter.OnSkillPlanChanged = (Action<int>)Delegate.Combine(eventCenter.OnSkillPlanChanged, new Action<int>(OnSkillPlanChanged));
		}
		Context.MainPlayer.OnSkillUpdate += MainPlayer_OnSkillUpdated;
		Context.MainPlayer.OnItemCountUpdate += MainPlayer_OnItemCountUpdate;
	}

	private void RemoveEventListener()
	{
		if (IsListenerSkillPlanChanged)
		{
			IMapTipNodeEventCenter eventCenter = EventCenter;
			eventCenter.OnSkillPlanChanged = (Action<int>)Delegate.Remove(eventCenter.OnSkillPlanChanged, new Action<int>(OnSkillPlanChanged));
		}
		if (Context.MainPlayer != null)
		{
			Context.MainPlayer.OnSkillUpdate -= MainPlayer_OnSkillUpdated;
			Context.MainPlayer.OnItemCountUpdate -= MainPlayer_OnItemCountUpdate;
		}
	}

	private void MainPlayer_OnItemCountUpdate(MapTipItem itemData, long preCount, object sourceData)
	{
		if (SkillTypes.Contains(itemData.Info.ItemType))
		{
			SetDirty();
		}
	}

	private void MainPlayer_OnSkillUpdated(int planIndex, ItemType skillType, int slotIndex, ulong fromSkillIndex, ulong toSkillIndex)
	{
		SetDirty();
	}

	private void OnSkillPlanChanged(int planIndex)
	{
		PlanIndex = planIndex;
		SetDirty();
	}

	public override bool CheckShowTip()
	{
		foreach (ItemType skillType in SkillTypes)
		{
			foreach (MapTipItem item in Context.MainPlayer.FindItemsByType(skillType))
			{
				if (Context.MainPlayer.IsSkillAvailableForCurProfession(item.Id) && !Context.MainPlayer.IsSkillEquippedInPlan(item.Id, PlanIndex) && Context.MainPlayer.GetSkillSlotData(PlanIndex, skillType).Values.Count((ulong index) => index >= 0) < mMaxTypeSkillSlotCount)
				{
					return true;
				}
			}
		}
		return false;
	}

	public override TipDotNodeBase Clone()
	{
		TipDotSkillCanEquipConditionNode tipDotSkillCanEquipConditionNode = new TipDotSkillCanEquipConditionNode();
		tipDotSkillCanEquipConditionNode.Fill(this);
		return tipDotSkillCanEquipConditionNode;
	}

	public virtual void Fill(TipDotNodeBase source)
	{
		TipDotSkillCanEquipConditionNode tipDotSkillCanEquipConditionNode = source as TipDotSkillCanEquipConditionNode;
		if (tipDotSkillCanEquipConditionNode == null)
		{
			throw new ArgumentException(GetType().Name, nameof(source));
		}
		Fill(tipDotSkillCanEquipConditionNode);
	}

	public void Fill(TipDotSkillCanEquipConditionNode obj)
	{
		PlanIndex = obj.PlanIndex;
		EnumListClone.Fill<ItemType>(ref SkillTypes, obj.SkillTypes);
		IsListenerSkillPlanChanged = obj.IsListenerSkillPlanChanged;
	}
}

}
