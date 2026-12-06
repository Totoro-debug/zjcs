// Selected original visitor tip condition; explicit local data owners.
using System;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.HomeSceneUiControls;
using ServerFunctionType=Zjcs.Official.HomeVisitorPresenceTips.VisitorTipFunctionType;
using ActivityType=Zjcs.Official.HomeVisitorPresenceTips.VisitorTipActivityType;
namespace Zjcs.Official.HomeVisitorPresenceTips
{
[Serializable]
public class TipDotHomeHasNpcConditionNode : TipDotConditionNodeBase
{
    public IHomeVisitorPresenceTipServices Services { get; set; }
	public override void Init()
	{
		base.Init();
		Services.OnPlayerHomeNpcDataAdd += Instance_OnPlayerHomeNpcDataAdd;
		Services.OnPlayerHomeNpcDataRemove += Instance_OnPlayerHomeNpcDataRemove;
	}

	public override void Release()
	{
		base.Release();
		if (Services != null)
		{
			Services.OnPlayerHomeNpcDataAdd -= Instance_OnPlayerHomeNpcDataAdd;
			Services.OnPlayerHomeNpcDataRemove -= Instance_OnPlayerHomeNpcDataRemove;
		}
	}

	public override bool CheckShowTip()
	{
		if (Services.HomeNpcDatas.Count <= 0)
		{
			return false;
		}
		foreach (IHomeVisitorPresenceNpc homeNpcData in Services.HomeNpcDatas)
		{
			if (homeNpcData.NpcType != NpcType.AwardRetrieve)
			{
				return true;
			}
		}
		return false;
	}

	private void Instance_OnPlayerHomeNpcDataAdd(IHomeVisitorPresenceNpc data)
	{
		SetDirty();
	}

	private void Instance_OnPlayerHomeNpcDataRemove()
	{
		SetDirty();
	}

	public override TipDotNodeBase Clone()
	{
		TipDotHomeHasNpcConditionNode tipDotHomeHasNpcConditionNode = new TipDotHomeHasNpcConditionNode();
		tipDotHomeHasNpcConditionNode.Fill(this);
        tipDotHomeHasNpcConditionNode.Services = Services;
		return tipDotHomeHasNpcConditionNode;
	}

	public virtual void Fill(TipDotNodeBase source)
	{
		TipDotHomeHasNpcConditionNode tipDotHomeHasNpcConditionNode = source as TipDotHomeHasNpcConditionNode;
		if (tipDotHomeHasNpcConditionNode == null)
		{
			throw new ArgumentException(GetType().Name, nameof(source));
		}
		Fill(tipDotHomeHasNpcConditionNode);
	}

	public void Fill(TipDotHomeHasNpcConditionNode obj)
	{
	}
}
}
