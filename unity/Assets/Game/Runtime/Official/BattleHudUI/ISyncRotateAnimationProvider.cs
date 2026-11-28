namespace Zjcs.Official.BattleHudUI
{
using Object = UnityEngine.Object;
using UIBase = Zjcs.Official.ProfessionUI.UIBase;
using DisposableBag = Zjcs.Official.WorldUI.WorldStatusDisposableBag;
using UnityEngine;

public interface ISyncRotateAnimationProvider
{
	Transform GetSyncObject();
}

}
