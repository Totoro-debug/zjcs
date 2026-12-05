// Complete current original class; see current-ui-tips receipt.
namespace Zjcs.Official.UiTips
{
using Object=UnityEngine.Object;
using Zjcs.Official.StoryBubbles;
using System;
using System.Collections;
using UnityEngine;

[RequireComponent(typeof(Animation))]
public class AnimationFinishedEvent : MonoBehaviour
{
	private Animation mAnimation;

	public event Action OnFinish;

	private void Validate()
	{
		mAnimation = ((Component)this).GetComponent<Animation>();
		if (!mAnimation.playAutomatically)
		{
			Debug.LogError("无法处理不是自动播放的动画 "+name);
			return;
		}
		AnimationClip clip = mAnimation.clip;
		if ((Object)(object)clip == (Object)null)
		{
			Debug.LogError("AnimationFinishedEvent["+name+"] 需要指定默认 clip");
		}
		else if ((int)clip.wrapMode == 2 || (int)clip.wrapMode == 4)
		{
			Debug.LogError("动画不可为循环播放类型！ "+name);
		}
	}

	private void Awake()
	{
		mAnimation = ((Component)this).GetComponent<Animation>();
	}

	protected void OnEnable()
	{
		((MonoBehaviour)this).StartCoroutine(OnAnmiationFinished());
	}

	private IEnumerator OnAnmiationFinished()
	{
		do
		{
			yield return 0;
		}
		while (mAnimation.isPlaying);
		OnFinish?.Invoke();
	}
}
}
