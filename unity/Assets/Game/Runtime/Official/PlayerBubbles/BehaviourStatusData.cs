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

public class BehaviourStatusData : MonoBehaviour
{
	public float Duration = 1f;
}
}
