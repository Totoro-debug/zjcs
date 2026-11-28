namespace Zjcs.Official.BattleHudUI
{
using Object = UnityEngine.Object;
using UIBase = Zjcs.Official.ProfessionUI.UIBase;
using DisposableBag = Zjcs.Official.WorldUI.WorldStatusDisposableBag;
public interface IFightPanelModule
{
	EVisibilityOwner VisibilityOwner { get; }

	void Init(IFightMainPanelCommonContext panel);

	void OnActivate();

	void OnDeactivate();

	void OnDispose();

	bool EvaluateVisible();

	void ApplyVisible(bool visible);

	void OnVisibleChanged(bool visible);
}

}
