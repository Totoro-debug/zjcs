using System;
using System.Collections.Generic;
using UnityEngine;
using Cysharp.Threading.Tasks;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.EntityWorldInput;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeTerrain.Common;
using Object = UnityEngine.Object;
namespace Zjcs.Official.WorldPlayerInput
{
public class WorldPlayerInput : WorldActorInputBase, IWorldPlayerInput
{
	[SerializeField]
	private bool mIgnoreClick;

	public IWorldPlayerClickHandlerManager PlayerClickHandlerManager { get; set; }

	public IMapPlayerInputContext PlayerContext { get; set; }
	public IMapPlayerInputTargets ActorTargets { get; set; }

	public override bool ClickOverriden => true;

	public override WorldEntityInputPriority Priority => WorldEntityInputPriority.Medium;

	public long PlayerId => TargetData?.TargetId ?? (-1);

	public bool IsMyself => PlayerId == PlayerContext.MainPlayer.Id;

	public override Sprite GetEntitySprite()
	{
		if (IsMyself)
		{
			return ((IMapPlayerInputIcons)mMyMapCharacter.MyIcon).MeInfoUI.PlayerIconSprite.sprite;
		}
		return ((IMapPlayerInputIcons)mMyMapCharacter.MyIcon).OtherInfoUI.PlayerIconSprite.sprite;
	}

	public override void OnClick(Pos2d pos, bool isLogicClick)
	{
		if (mIgnoreClick)
		{
			return;
		}
		MyCharacter component = ((Component)this).GetComponent<MyCharacter>();
		if (!((Behaviour)this).isActiveAndEnabled || (Object)(object)component == (Object)null || PlayerClickHandlerManager.TryHandleClick(PlayerId, IsMyself))
		{
			return;
		}
		((IMapPlayerInputMap)MapInput).FireOnClickEntityInput(mMyEntity.Entity, pos, isLogicClick);
		IMapActorInputTarget targetData = ActorTargets.GetTargetData(component.Component);
		if (targetData.IsPlayer)
		{
			UniTaskVoid val = OnClickPlayer(targetData, pos);
			val.Forget();
			return;
		}
		UnityEngine.Debug.LogWarning("Official playable diagnostic");
	}


    // Reconstructed from the complete original OnClickPlayer state machine.
    private async UniTaskVoid OnClickPlayer(IMapActorInputTarget playerTarget, Pos2d pos)
    {
        if (!IsMyself)
        {
            object info = await PlayerContext.GetPlayerBriefInfo(PlayerId);
            if (info != null && (Object)gameObject != (Object)null && gameObject.activeInHierarchy)
                PlayerContext.Popup(panel => panel.Init(info, (int)PanelPopupSceneType.Map,
                    PlayerContext.GetSkillGroupId(StageType.PlayerDuel, -1L, -1L))).Forget();
            return;
        }
        foreach (KeyValuePair<long, IMapPlayerInputFight> current in PlayerContext.MainPlayer.CurrentGames)
        {
            if (current.Value.GameMapId == 0L) continue;
            await PlayerContext.SwitchInGame(current.Key);
            return;
        }
        PlayerContext.Popup(panel => panel.Init(
            PlayerContext.BuildPlayerBriefInfo(PlayerContext.MainPlayer, isOnline: true),
            (int)PanelPopupSceneType.Detail, PlayerContext.GetSkillGroupId(StageType.Main, -1L, -1L))).Forget();
    }

}
}
