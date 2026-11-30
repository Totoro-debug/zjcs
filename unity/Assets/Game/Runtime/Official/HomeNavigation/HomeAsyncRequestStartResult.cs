// Current official navigation implementation; see the source manifest.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeEntityBindings;
namespace Zjcs.Official.HomeNavigation
{
public readonly struct HomeAsyncRequestStartResult
{
	public bool IsAccepted { get; }

	public int RequestId { get; }

	public HomeFailureReason FailureReason { get; }

	private HomeAsyncRequestStartResult(bool isAccepted, int requestId, HomeFailureReason failureReason)
	{
		IsAccepted = isAccepted;
		RequestId = requestId;
		FailureReason = failureReason;
	}

	public static HomeAsyncRequestStartResult Accepted(int requestId)
	{
		return new HomeAsyncRequestStartResult(isAccepted: true, requestId, HomeFailureReason.None);
	}

	public static HomeAsyncRequestStartResult Rejected(HomeFailureReason failureReason)
	{
		return new HomeAsyncRequestStartResult(isAccepted: false, 0, failureReason);
	}
}
}
