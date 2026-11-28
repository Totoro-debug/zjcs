namespace Zjcs.Official.BattleHudUI
{
using Object = UnityEngine.Object;
using UIBase = Zjcs.Official.ProfessionUI.UIBase;
using DisposableBag = Zjcs.Official.WorldUI.WorldStatusDisposableBag;
public interface IFightMainPanelSkillModule : IFightPanelModuleService
{
	bool Visible { get; }

	void SetVisibleIntent(bool visible);

	void SetDataProvider(object provider);

	void RefreshSkillPlanClickTip();
}

}
