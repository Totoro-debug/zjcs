// Current official navigation implementation; see the source manifest.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeEntityBindings;
namespace Zjcs.Official.HomeNavigation
{
public readonly struct HomeAsyncRequestStatus
{
	public HomeAsyncRequestState State { get; }

	public HomeFailureReason FailureReason { get; }

	public HomeAsyncRequestStatus(HomeAsyncRequestState state, HomeFailureReason failureReason = HomeFailureReason.None)
	{
		State = state;
		FailureReason = failureReason;
	}
}
}
