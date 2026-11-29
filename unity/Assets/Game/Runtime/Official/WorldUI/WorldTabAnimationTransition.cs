using UnityEngine;
namespace Zjcs.Official.WorldUI
{

public class WorldTabAnimationTransition : WorldTabTransition
{
	public Animation Animation;

	public AnimationClip ToggleOn;

	public AnimationClip ToggleOff;

	public override void PlayEffect(bool value, bool instant = false)
	{

		if ((Object)(object)Animation == (Object)null)
		{
			return;
		}
		string text = (value ? ((Object)ToggleOn).name : ((Object)ToggleOff).name);
		Animation.Play(text);
		foreach (AnimationState item in Animation)
		{
			item.normalizedTime = (instant ? 1 : 0);
		}
	}
}

}
