namespace Zjcs.Official.BattleHudUI
{
using Object = UnityEngine.Object;
using UIBase = Zjcs.Official.ProfessionUI.UIBase;
using DisposableBag = Zjcs.Official.WorldUI.WorldStatusDisposableBag;
using UnityEngine;

public abstract class BulletScreenMutexConfigBase : CommonMutexConfig
{
	protected static bool HasBulletScreen(IFightMainPanel panel)
	{
		if (panel != null && (Object)(object)panel.MyGame != (Object)null)
		{
			return BattleHudFightUtils.GetShowBulletScreenId(panel) > 0;
		}
		return false;
	}
}

}
