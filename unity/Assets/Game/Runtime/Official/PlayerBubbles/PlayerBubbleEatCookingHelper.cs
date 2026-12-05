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
using UnityEngine;

public class PlayerBubbleEatCookingHelper : MonoBehaviour
{
	public WorldStateSwitcher<bool> EatCookingStateSwitcher;

	public Animator EatCookingSpineAnimator;

	public string EatCookingSpineTrigger;

	public GameObject CookingDisappearEffect;

	public GameObject PlayerEatEffect;

	public SpriteRenderer CookingIcon;

	public float CookingEffectAppearDelayTime;

	public float EatEffectAppearDelayTime;

	private int mCookingId = -1;

	private DisposableBag mDisposableBag;

    private IPlayerBubbleCookingResources ResourceLoader { get; set; }
    public void Configure(IPlayerBubbleCookingResources resources)
    { ResourceLoader=resources??throw new System.ArgumentNullException(nameof(resources)); }

	private void Awake()
	{
		mDisposableBag = default;
	}

	private void OnDestroy()
	{
		mDisposableBag.Dispose();
	}

	private void OnEnable()
	{
		EatCookingSpineAnimator.SetTrigger(EatCookingSpineTrigger);
		((MonoBehaviour)this).StartCoroutine(DelayHideBubble());
	}

	private void OnDisable()
	{
		((MonoBehaviour)this).StopAllCoroutines();
		CookingDisappearEffect.SetActive(false);
		PlayerEatEffect.SetActive(false);
	}

	public void SetCookingId(int cookingId)
	{
		if (mCookingId != cookingId)
		{
			string itemIcon = ResourceLoader.ItemIcon(cookingId);
			CookingIcon.sprite = Disposable.AddTo<IPlayerBubbleSpriteHandle>(ResourceLoader.LoadSprite(itemIcon), ref mDisposableBag).Result;
			mCookingId = cookingId;
		}
	}

	private IEnumerator DelayHideBubble()
	{
		WaitForSeconds val = new WaitForSeconds(CookingEffectAppearDelayTime);
		EatCookingStateSwitcher.SetState(state: true);
		yield return val;
		WaitForSeconds val2 = new WaitForSeconds(EatEffectAppearDelayTime);
		CookingDisappearEffect.SetActive(true);
		yield return val2;
		PlayerEatEffect.SetActive(true);
		EatCookingStateSwitcher.SetState(state: false);
	}
}
}
