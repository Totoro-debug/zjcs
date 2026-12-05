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
using UnityEngine;

public class EatCookingBehaviourEffect : MonoBehaviour
{
	public PlayerBubbleEatCookingHelper EatCookingEffectContent;

	public Vector3 PlayerEatEffectLocalPos;

	private void OnEnable()
	{
		PlayerBubbleBehaviour componentInParent = ((Component)this).GetComponentInParent<PlayerBubbleBehaviour>();
		((Component)EatCookingEffectContent).transform.SetParent(componentInParent.AttachTarget.transform);
		((Component)EatCookingEffectContent).transform.localPosition = PlayerEatEffectLocalPos;
		((Component)EatCookingEffectContent).transform.localScale = new Vector3(1f, 1f, 1f);
		PlayerEatCookingStatusData playerEatCookingStatusData = componentInParent.BehaviourStatusData as PlayerEatCookingStatusData;
		EatCookingEffectContent.SetCookingId(playerEatCookingStatusData.UseItemId);
		((Component)EatCookingEffectContent).gameObject.SetActive(true);
	}

	private void OnDisable()
	{
		((Component)EatCookingEffectContent).gameObject.SetActive(false);
	}
}
}
