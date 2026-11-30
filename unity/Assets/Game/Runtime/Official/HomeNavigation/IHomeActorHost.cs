// Current official navigation implementation; see the source manifest.
using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeEntityBindings;
namespace Zjcs.Official.HomeNavigation
{
public interface IHomeActorHost
{
	HomeCharacterType ActorType { get; }

	long ActorId { get; }

	EHomeActorBindingProfile BindingProfile { get; }
}
}
