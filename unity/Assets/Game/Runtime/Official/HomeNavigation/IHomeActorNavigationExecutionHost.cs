// Current official navigation implementation; see the source manifest.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeEntityBindings;
namespace Zjcs.Official.HomeNavigation
{
public interface IHomeActorNavigationExecutionHost : IHomeActorHost
{
	string MoveAnim { get; }

	bool TrySnapToPos(Vector3 worldPosition);

	bool TryPlayAnimation(string trigger);

	bool TryApplyRenderState(HomeActorRenderState renderState);

	HomeAsyncRequestStartResult BeginChannelAction(HomeActorChannelActionRequest request);

	HomeAsyncRequestStatus PollChannelAction(int requestId);

	void AbortChannelAction(int requestId);
}
}
