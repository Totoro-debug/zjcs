namespace Zjcs.Official.BattleHudUI
{
using Object = UnityEngine.Object;
using UIBase = Zjcs.Official.ProfessionUI.UIBase;
using DisposableBag = Zjcs.Official.WorldUI.WorldStatusDisposableBag;
using System.Collections.Generic;

public interface IFightPanelBusinessModule
{
	void Init(IFightMainPanel panel);

	void OnActivate();

	void OnDeactivate();

	void OnDispose();

	IReadOnlyList<CommonMutexConfig> GetCommonModuleMutexConfigs();
}

}
