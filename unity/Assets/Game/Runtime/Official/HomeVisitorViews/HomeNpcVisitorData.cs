// Selected official visitor view/data; see its source receipt.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;
using Zjcs.Official.HomeEntityBindings;
using Zjcs.Official.HomeVisitorMotion;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeVisitorViews
{
public class HomeNpcVisitorData : IHomeNpcVisitorData, IHomeVisitorData
{
	public int Index { get; }

	public int CardId { get; }

	public int NpcId { get; }

	public DateTime VisitTime { get; }

	public HomeVisitorType VisitorType => HomeVisitorType.Npc;

	public Dictionary<int, long> AwardDict { get; }

	public HomeNpcVisitorData(int index, int cardId, int npcId, DateTime visitTime, Dictionary<int, long> awardDict)
	{
		CardId = cardId;
		Index = index;
		NpcId = npcId;
		VisitTime = visitTime;
		AwardDict = awardDict;
	}
}
}
