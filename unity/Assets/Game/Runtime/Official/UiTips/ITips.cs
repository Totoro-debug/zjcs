// Complete current original class; see current-ui-tips receipt.
namespace Zjcs.Official.UiTips
{
using Object=UnityEngine.Object;
using Zjcs.Official.StoryBubbles;
using System;
using System.Collections.Generic;
using UnityEngine;

public abstract class ITips : MonoBehaviour
{
	[SerializeField]
	protected AnimationFinishedEvent myAnimation;

	[SerializeField]
	protected float myAnimationTime = 1f;

	private Action myFinsishCallback;

	protected virtual void OnEnable()
	{
	}

	protected virtual void OnDisable()
	{
		myFinsishCallback = null;
	}

	protected virtual void MyAnimation_OnFinish()
	{
		myFinsishCallback?.Invoke();
	}

	public ITips SetCloseCallback(Action callback)
	{
		myFinsishCallback = callback;
		return this;
	}

	public ITips AttachTo(GameObject go, Vector3 offset)
	{
		AttachToObjUI component = ((Component)this).GetComponent<AttachToObjUI>();
		if ((Object)(object)component != (Object)null)
		{
			component.myOffset = offset;
			component.AttachObject = go;
		}
		return this;
	}

	public ITips SetOffset(Vector3 offset)
	{
		Transform transform = ((Component)this).transform;
		transform.position += offset;
		return this;
	}

	public virtual void Show(float durationS = -1f)
	{
		SetAnimSpeed((durationS <= 0f) ? myAnimationTime : durationS);
		((Component)this).gameObject.SetActive(true);
	}

	public virtual void ShowWithConsume(Dictionary<int, long> consumes)
	{
		Show();
	}

	protected virtual void SetAnimSpeed(float animationTime)
	{
		float speed = myAnimationTime / animationTime;
		myAnimation.OnFinish -= MyAnimation_OnFinish;
		myAnimation.OnFinish += MyAnimation_OnFinish;
		foreach (AnimationState item in ((Component)myAnimation).GetComponent<Animation>())
		{
			item.speed = speed;
		}
	}
}
}
