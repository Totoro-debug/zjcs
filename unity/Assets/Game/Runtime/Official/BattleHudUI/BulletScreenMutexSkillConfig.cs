namespace Zjcs.Official.BattleHudUI
{
using Object = UnityEngine.Object;
using UIBase = Zjcs.Official.ProfessionUI.UIBase;
using DisposableBag = Zjcs.Official.WorldUI.WorldStatusDisposableBag;
using System;

public class BulletScreenMutexSkillConfig : BulletScreenMutexConfigBase
{
	public override Type TargetModuleType => typeof(IFightMainPanelSkillModule);

	public override bool IsVisibleAllowed(IFightMainPanel panel)
	{
		if (!BulletScreenMutexConfigBase.HasBulletScreen(panel))
		{
			return !panel.Host.GameData.IsGamePlayback;
		}
		return false;
	}
}

}
