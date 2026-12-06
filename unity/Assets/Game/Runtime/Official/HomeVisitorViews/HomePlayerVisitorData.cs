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
public class HomePlayerVisitorData : IHomePlayerVisitorData, IHomeVisitorData
{
	public int Index { get; }

	public int CardId { get; }

	public long PlayerId { get; }

	public DateTime VisitTime { get; }

	public HomeVisitorType VisitorType => HomeVisitorType.Player;

	public bool IsSelf { get; }

	public Dictionary<int, long> AwardDict { get; }

	public HomePlayerVisitorData(int index, int cardId, long playerId, DateTime visitTime, Dictionary<int, long> awardDict, long mainPlayerId)
	{
		Index = index;
		CardId = cardId;
		PlayerId = playerId;
		VisitTime = visitTime;
		IsSelf = mainPlayerId == playerId;
		AwardDict = awardDict;
	}
}
}
