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
public interface IHomeVisitorData
{
	int Index { get; }

	int CardId { get; }

	DateTime VisitTime { get; }

	HomeVisitorType VisitorType { get; }

	Dictionary<int, long> AwardDict { get; }
}
}
