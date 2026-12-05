// Original activity-entry tip node; explicit local event/profile ports.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.ActivityBattleUI;
using TipDotDynamicLinkNodeBase = Zjcs.Official.HomeTipDots.TipDotDynamicLinkNodeBase;
using ActivityCategoryType = Zjcs.Official.HomeFunctionMenuUI.HomeMenuConfigurationRules.ActivityCategoryType;
using RedDotType = Zjcs.Official.BagTipDots.RedDotType;
using Object = UnityEngine.Object;

namespace Zjcs.Official.HomeActivityEntryUI
{
[Serializable]
public class TipDotLinkActivityNode : TipDotDynamicLinkNodeBase
{
	public IHomeActivityEntryTipServices Services { get; set; }

	public ActivityCategoryType CategoryType;

	public TipDotActivityEntryBinderSO NodeBinder;

	public override void Init()
	{
		base.Init();
		Services.ActivityAdded += OnActivitiesAdd;
		Services.ActivityRemoved += OnActivitiesRemove;
		InitLinkNode();
	}

	public override void Release()
	{
		Services.ActivityAdded -= OnActivitiesAdd;
		Services.ActivityRemoved -= OnActivitiesRemove;
		base.Release();
	}

	public override void InitLinkNode()
	{
		if (!Services.HasPlayer)
		{
			return;
		}
		List<TipDotNodeKey> list = new List<TipDotNodeKey>();
		foreach (IHomeActivityEntryData activityEntryData in Services.ActivityEntryDatas)
		{
			if (activityEntryData.Info.ActivityCategoryType == (int)CategoryType)
			{
				TipDotGraphNode node = NodeBinder.GetNode(activityEntryData.Type, activityEntryData.Id);
				if (!((Object)(object)node == (Object)null))
				{
					TipDotNodeKey nodeKey = node.GetNodeKey();
					TipDotNodeKey item = new TipDotNodeKey(nodeKey.GraphName, nodeKey.NodeName, new ActivityNodeInstanceInfo(activityEntryData.Id));
					list.Add(item);
				}
			}
		}
		if (list.Count > 0)
		{
			((IDynamicTipDotNodeManager)NodeManager).ConnectNodes(NodeKey, list);
		}
	}

	private void OnActivitiesAdd(IHomeActivityEntryData activityEntryData)
	{
		if (activityEntryData.Info.ActivityCategoryType == (int)CategoryType)
		{
			TipDotGraphNode node = NodeBinder.GetNode(activityEntryData.Type, activityEntryData.Id);
			if (!((Object)(object)node == (Object)null))
			{
				TipDotNodeKey nodeKey = node.GetNodeKey();
				TipDotNodeKey childNodeKey = new TipDotNodeKey(nodeKey.GraphName, nodeKey.NodeName, new ActivityNodeInstanceInfo(activityEntryData.Id));
				((IDynamicTipDotNodeManager)NodeManager).ConnectNode(NodeKey, childNodeKey);
			}
		}
	}

	private void OnActivitiesRemove(IHomeActivityEntryData activityEntryData)
	{
		if (activityEntryData.Info.ActivityCategoryType == (int)CategoryType)
		{
			TipDotGraphNode node = NodeBinder.GetNode(activityEntryData.Type, activityEntryData.Id);
			if (!((Object)(object)node == (Object)null))
			{
				TipDotNodeKey nodeKey = node.GetNodeKey();
				TipDotNodeKey childNodeKey = new TipDotNodeKey(nodeKey.GraphName, nodeKey.NodeName, new ActivityNodeInstanceInfo(activityEntryData.Id));
				((IDynamicTipDotNodeManager)NodeManager).DisconnectNode(NodeKey, childNodeKey);
			}
		}
	}

	public override TipDotNodeBase Clone()
	{
		TipDotLinkActivityNode tipDotLinkActivityNode = new TipDotLinkActivityNode();
		tipDotLinkActivityNode.Fill(this);
		return tipDotLinkActivityNode;
	}

	public override void Fill(TipDotNodeBase source)
	{
		TipDotLinkActivityNode tipDotLinkActivityNode = source as TipDotLinkActivityNode;
		if (tipDotLinkActivityNode == null)
		{
			throw new ArgumentException("Use the original activity-entry node type.", nameof(source));
		}
		Fill(tipDotLinkActivityNode);
	}

	public void Fill(TipDotLinkActivityNode obj)
	{
		CategoryType = obj.CategoryType;
		NodeBinder = obj.NodeBinder;
		mNodeSelector = obj.mNodeSelector?.Clone();
	}
}
}
