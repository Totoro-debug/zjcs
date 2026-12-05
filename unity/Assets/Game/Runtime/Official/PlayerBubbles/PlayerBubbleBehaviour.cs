// Complete current original class; see player-bubble-behaviour receipt.
namespace Zjcs.Official.PlayerBubbles
{
using Object=UnityEngine.Object;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.WorldToUI;
using Event=Zjcs.Official.ProfessionUI.OfficialWwiseEvent;
using DisposableBag=Zjcs.Official.WorldUI.WorldStatusDisposableBag;
using Disposable=Zjcs.Official.WorldUI.WorldStatusDisposable;
using PlayerBehaviourStatusData=Zjcs.Official.PlayerBubbles.IPlayerBubbleBehaviourData;
using PlayerEatCookingStatusData=Zjcs.Official.PlayerBubbles.IPlayerBubbleEatCookingData;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;

public class PlayerBubbleBehaviour : PlayerBubbleBase
{
	public Animation Animation;

	public string AnimShowName;

	public string AnimHideName;

	public Transform Content;

	public WorldToUIFollowerAttachment FollowerAttachment;

	public Vector3 Offset;

	[SerializeField]
	private MonoDictionary<PlayerBehaviourStatus, Event> mBubbleSoundDict;

	private Dictionary<PlayerBehaviourStatus, GameObject> mStatusGoDict = new Dictionary<PlayerBehaviourStatus, GameObject>();

	private Coroutine mDelayHideCoroutine;

	private Coroutine mFireFinishedCallbackCoroutine;

	private WaitForSeconds mWaitForFireFinishedCallbackSeconds;

	private DisposableBag mDisposableBag;

	public PlayerBehaviourStatus Status => BehaviourStatusData.Status;

	public PlayerBehaviourStatusData BehaviourStatusData { get; protected set; }

    private IPlayerBubblePrefabLoader ResourceLoader { get; set; }
    private IWorldToUIManager WorldToUIManager { get; set; }
    public void Configure(IPlayerBubblePrefabLoader resources,IWorldToUIManager followers)
    {
        ResourceLoader=resources??throw new System.ArgumentNullException(nameof(resources));
        WorldToUIManager=followers??throw new System.ArgumentNullException(nameof(followers));
    }

	private void Awake()
	{
		mWaitForFireFinishedCallbackSeconds = new WaitForSeconds(Animation.GetClip(AnimHideName).length + 1f);
		mDisposableBag = default;
	}

	private void OnDestroy()
	{
		mDisposableBag.Dispose();
	}

	public override void Play()
	{
		base.Play();
		if ((Object)(object)Content == (Object)null)
		{
			return;
		}
		((Component)Content).gameObject.SetActive(true);
		Animation.Play(AnimShowName);
		if (!mStatusGoDict.TryGetValue(Status, out var value))
		{
			string path = $"UI/Bubble/BehaviourStatus{Status}";
			GameObject result = Disposable.AddTo<IPlayerBubblePrefabHandle>(ResourceLoader.LoadPrefab(path), ref mDisposableBag).Result;
			if ((Object)(object)result == (Object)null)
			{
				Debug.LogError($"PlayerBubbleBehaviour can't find gameobject of {Status}");
				return;
			}
			value = ProfessionGameObjectPoolBridge.Instantiate(Content, result, Content, false);
			mStatusGoDict.Add(Status, value);
		}
		value.SetActive(true);
		WorldToUIManager.GetLastUpdater().AddAttachment(AttachTarget.transform, FollowerAttachment);
		((Component)FollowerAttachment).transform.localPosition = Offset;
		if (Trigger)
		{
			float duration = value.GetComponent<BehaviourStatusData>().Duration;
			mDelayHideCoroutine = ((MonoBehaviour)this).StartCoroutine(DelayHideBubble(duration));
		}
		PlaySound();
	}

	public override void Stop(bool instant = false)
	{
		base.Stop(instant);
		if (instant)
		{
			StopEffect();
			FireOnStop();
		}
		else if (!Trigger)
		{
			PlayHideAnim();
		}
	}

	public override void Pause()
	{
		StopEffect();
		if (Trigger)
		{
			FireOnStop();
		}
	}

	private void StopEffect()
	{
		if (mDelayHideCoroutine != null)
		{
			((MonoBehaviour)this).StopCoroutine(mDelayHideCoroutine);
		}
		if (mFireFinishedCallbackCoroutine != null)
		{
			((MonoBehaviour)this).StopCoroutine(mFireFinishedCallbackCoroutine);
		}
		((Component)Content).gameObject.SetActive(false);
		((Component)FollowerAttachment).transform.SetParent(((Component)this).transform);
		if (WorldToUIManager != null)
		{
			WorldToUIManager.Recycle(FollowerAttachment);
		}
	}

	public PlayerBubbleBehaviour SetData(PlayerBehaviourStatusData behaviourStatusData)
	{
		BehaviourStatusData = behaviourStatusData;
		return this;
	}

	private IEnumerator DelayHideBubble(float delayTime)
	{
		yield return (object)new WaitForSeconds(delayTime);
		PlayHideAnim();
	}

	private void PlayHideAnim()
	{
		Animation.Play(AnimHideName);
		if (mFireFinishedCallbackCoroutine != null)
		{
			((MonoBehaviour)this).StopCoroutine(mFireFinishedCallbackCoroutine);
		}
		mFireFinishedCallbackCoroutine = ((MonoBehaviour)this).StartCoroutine(DelayFireFinishedCallback());
	}

	private IEnumerator DelayFireFinishedCallback()
	{
		yield return mWaitForFireFinishedCallbackSeconds;
		StopEffect();
		FireOnStop();
	}

	public override void OnGameObjectPoolReset()
	{
		foreach (GameObject value in mStatusGoDict.Values)
		{
			value.SetActive(false);
		}
	}

	private void PlaySound()
	{
		if (mBubbleSoundDict.TryGetValue(Status, out var value))
		{
			value.Post(AttachTarget);
		}
	}
}
}
