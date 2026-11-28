namespace Zjcs.Official.BattleHudUI
{
using Object = UnityEngine.Object;
using UIBase = Zjcs.Official.ProfessionUI.UIBase;
using DisposableBag = Zjcs.Official.WorldUI.WorldStatusDisposableBag;
public interface IFightMainPanel : IFightMainPanelCommonContext
{
	IBattleHudServices Host { get; }
	BattleHudFight MyGame { get; }

	IBattleHudFightSettings FightSettings { get; }

	T GetModule<T>() where T : class, IFightPanelModuleService;
}

}
