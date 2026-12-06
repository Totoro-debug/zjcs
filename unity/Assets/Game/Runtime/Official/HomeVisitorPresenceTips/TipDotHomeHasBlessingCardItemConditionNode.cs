// Selected original visitor tip condition; explicit local data owners.
using System;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.HomeSceneUiControls;
using ServerFunctionType=Zjcs.Official.HomeVisitorPresenceTips.VisitorTipFunctionType;
using ActivityType=Zjcs.Official.HomeVisitorPresenceTips.VisitorTipActivityType;
namespace Zjcs.Official.HomeVisitorPresenceTips
{
[Serializable]
public class TipDotHomeHasBlessingCardItemConditionNode : TipDotConditionNodeBase
{
    public IHomeVisitorBlessingTipServices Services { get; set; }
	public override void Init()
	{
		base.Init();
		Services.MainPlayer.OnItemCountUpdate += OnItemCountUpdate;
		Services.MainPlayer.RelationshipData.OnAddRelation += OnAddRelation;
		Services.MainPlayer.RelationshipData.OnRemoveRelation += OnRemoveRelation;
		Services.MainPlayer.OnLegionUpdate += new Action<long, long>(OnLegionUpdate);
		Services.ServerInfo.OnFunctionDisabledUpdate += OnFunctionDisabledUpdate;
		Services.Activities.OnActivitiesUpdate += new Action<ActivityType>(OnActivitiesUpdate);
		Services.Activities.OnActivityOpen += new Action<IHomeVisitorTipActivityData>(OnActivityStateUpdate);
		Services.Activities.OnActivityClose += new Action<IHomeVisitorTipActivityData>(OnActivityStateUpdate);
	}

	public override void Release()
	{
		if (Services.MainPlayer != null)
		{
			Services.MainPlayer.OnItemCountUpdate -= OnItemCountUpdate;
			Services.MainPlayer.RelationshipData.OnAddRelation -= OnAddRelation;
			Services.MainPlayer.RelationshipData.OnRemoveRelation -= OnRemoveRelation;
			Services.MainPlayer.OnLegionUpdate -= new Action<long, long>(OnLegionUpdate);
		}
		if (Services.ServerInfo != null)
		{
			Services.ServerInfo.OnFunctionDisabledUpdate -= OnFunctionDisabledUpdate;
		}
		if (Services.Activities != null)
		{
			Services.Activities.OnActivitiesUpdate -= new Action<ActivityType>(OnActivitiesUpdate);
			Services.Activities.OnActivityOpen -= new Action<IHomeVisitorTipActivityData>(OnActivityStateUpdate);
			Services.Activities.OnActivityClose -= new Action<IHomeVisitorTipActivityData>(OnActivityStateUpdate);
		}
		base.Release();
	}

	public override bool CheckShowTip()
	{
		IHomeVisitorBlessingTipPlayer mainPlayer = Services.MainPlayer;
		if (mainPlayer == null)
		{
			return false;
		}
		if (Services.ServerInfo.CheckFunctionDisabled(mainPlayer, ServerFunctionType.HomeVisit))
		{
			return false;
		}
		if (mainPlayer.IsHomeVisitFuncionLimited())
		{
			return false;
		}
		if (Services.ServerInfo.CheckFunctionDisabled(mainPlayer, ServerFunctionType.HomeBless))
		{
			return false;
		}
		if (mainPlayer.IsHomeBlessingFunctionLimited())
		{
			return false;
		}
		if (mainPlayer.RelationshipData.FriendCount <= 0 && !mainPlayer.InLegion)
		{
			return false;
		}
		foreach (int allCardItemId in Services.GetAllCardItemIds())
		{
			if (mainPlayer.GetItemAmount(allCardItemId) > 0)
			{
				return true;
			}
		}
		return false;
	}

	private void OnItemCountUpdate(object wrap, long arg2, object data)
	{
		SetDirty();
	}

	private void OnFunctionDisabledUpdate(ServerFunctionType type, bool arg2, object set)
	{
		if (type == ServerFunctionType.HomeBless || type == ServerFunctionType.HomeVisit)
		{
			SetDirty();
		}
	}

	private void OnActivitiesUpdate(ActivityType type)
	{
		if (type == ActivityType.ActivityHomeVisit)
		{
			SetDirty();
		}
	}

	private void OnActivityStateUpdate(IHomeVisitorTipActivityData data)
	{
		if (data.ActivityType == ActivityType.ActivityHomeVisit)
		{
			SetDirty();
		}
	}

	private void OnRemoveRelation(long obj)
	{
		SetDirty();
	}

	private void OnAddRelation(object obj)
	{
		SetDirty();
	}

	private void OnLegionUpdate(long arg1, long arg2)
	{
		SetDirty();
	}

	public override TipDotNodeBase Clone()
	{
		TipDotHomeHasBlessingCardItemConditionNode tipDotHomeHasBlessingCardItemConditionNode = new TipDotHomeHasBlessingCardItemConditionNode();
		tipDotHomeHasBlessingCardItemConditionNode.Fill(this);
        tipDotHomeHasBlessingCardItemConditionNode.Services = Services;
		return tipDotHomeHasBlessingCardItemConditionNode;
	}

	public virtual void Fill(TipDotNodeBase source)
	{
		TipDotHomeHasBlessingCardItemConditionNode tipDotHomeHasBlessingCardItemConditionNode = source as TipDotHomeHasBlessingCardItemConditionNode;
		if (tipDotHomeHasBlessingCardItemConditionNode == null)
		{
			throw new ArgumentException(GetType().Name, nameof(source));
		}
		Fill(tipDotHomeHasBlessingCardItemConditionNode);
	}

	public void Fill(TipDotHomeHasBlessingCardItemConditionNode obj)
	{
	}
}
}
