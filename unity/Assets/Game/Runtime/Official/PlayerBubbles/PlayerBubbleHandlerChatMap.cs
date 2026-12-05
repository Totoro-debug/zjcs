// Complete current original class; see player-bubble-chat-handlers receipt.
namespace Zjcs.Official.PlayerBubbles
{
using Object=UnityEngine.Object;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.ChatTips;
using ChatInfo=Zjcs.Official.ChatTips.IChatInfo;
using ChatContentDataSystem=Zjcs.Official.ChatTips.IChatContentDataSystem;
using ChatSystemMsgRuleInfo=Zjcs.Official.ChatTips.IChatSystemRule;
using GridTransformComponent=Zjcs.Official.EntityTransformViews.ECGridTransformData;
using Pos2d=Zjcs.Official.World.NativeTerrain.Common.Pos2d;

public class PlayerBubbleHandlerChatMap : PlayerBubbleHandlerChat
{
    private IPlayerBubbleMapCharacters MapMyCharacterManager { get; set; }
    public void ConfigureChatMap(IPlayerBubbleMapCharacters characters)
    {
        if(gameObject.activeInHierarchy)throw new System.InvalidOperationException("Bind the inactive original map chat handler.");
        MapMyCharacterManager=characters??throw new System.ArgumentNullException(nameof(characters));
    }

	protected override GridTransformComponent GetMainPlayerGrid()
	{
		if (MapMyCharacterManager.MyMeUiCharacter != null)
		{
			return MapMyCharacterManager.MyMeUiCharacter.MyEntity.Entity.GetComponent<GridTransformComponent>();
		}
		return null;
	}
}
}
