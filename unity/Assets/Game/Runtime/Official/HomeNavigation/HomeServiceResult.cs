// Current official navigation implementation; see the source manifest.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeEntityBindings;
namespace Zjcs.Official.HomeNavigation
{
public readonly struct HomeServiceResult<T>
{
	public bool IsSuccess { get; }

	public T Value { get; }

	public HomeFailureReason FailureReason { get; }

	private HomeServiceResult(bool isSuccess, T value, HomeFailureReason failureReason)
	{
		IsSuccess = isSuccess;
		Value = value;
		FailureReason = failureReason;
	}

	public static HomeServiceResult<T> Success(T value)
	{
		return new HomeServiceResult<T>(isSuccess: true, value, HomeFailureReason.None);
	}

	public static HomeServiceResult<T> Failure(HomeFailureReason failureReason)
	{
		return new HomeServiceResult<T>(isSuccess: false, default, failureReason);
	}
}
}
