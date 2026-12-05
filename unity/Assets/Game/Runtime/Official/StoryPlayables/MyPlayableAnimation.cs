namespace Zjcs.Official.StoryPlayables
{
using Object=UnityEngine.Object;
using System;
using UnityEngine;

[MyPlayableApply(new Type[] { typeof(Animation) })]
public class MyPlayableAnimation : MyPlayable
{
	[Header("需要播放的Animation")]
	[SerializeField]
	private string mAnimationName;

	[SerializeField]
	private float mDuration;

	protected override void PlayImpl()
	{
		base.PlayImpl();
		Component val = myApplyComponent;
		Animation val2 = (Animation)(object)((val is Animation) ? val : null);
		if ((Object)(object)val2 != (Object)null)
		{
			val2.Play(mAnimationName);
		}
	}

	public override float GetDuration()
	{
		return mDuration;
	}
}

}
