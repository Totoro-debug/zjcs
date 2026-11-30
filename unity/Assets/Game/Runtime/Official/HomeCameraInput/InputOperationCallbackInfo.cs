using System;
namespace Zjcs.Official.HomeCamera
{
public struct InputOperationCallbackInfo
{
	public Delegate Callback { get; private set; }
	public string TraceInfo { get; private set; }
	public InputOperationCallbackInfo(Delegate callback, string traceInfo)
	{
		Callback = callback;
		TraceInfo = traceInfo;
	}
	public InputOperationCallbackInfo(Delegate callback)
	{
		Callback = callback;
		TraceInfo = null;
	}
}
}
