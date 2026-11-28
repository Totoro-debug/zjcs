namespace Zjcs.Official.BattleHudUI
{
using Object = UnityEngine.Object;
using UIBase = Zjcs.Official.ProfessionUI.UIBase;
using DisposableBag = Zjcs.Official.WorldUI.WorldStatusDisposableBag;
using System;

public abstract class CommonMutexConfig
{
	public abstract Type TargetModuleType { get; }

	public abstract bool IsVisibleAllowed(IFightMainPanel panel);
}

}
