namespace Zjcs.Official.BattleHudUI
{
using Object = UnityEngine.Object;
using UIBase = Zjcs.Official.ProfessionUI.UIBase;
using DisposableBag = Zjcs.Official.WorldUI.WorldStatusDisposableBag;
using System;
using UnityEngine;

public class BulletScreenMutexChatConfig : BulletScreenMutexConfigBase
{
	public override Type TargetModuleType => typeof(IFightMainPanelChatModule);

	public override bool IsVisibleAllowed(IFightMainPanel panel)
	{
		if (BulletScreenMutexConfigBase.HasBulletScreen(panel))
		{
			return false;
		}
		if (panel == null || (Object)(object)panel.MyGame == (Object)null)
		{
			return true;
		}
		return !panel.FightSettings.IsChatInvalid(panel.MyGame.Component.StageInfo.Type);
	}
}

}
