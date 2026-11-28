namespace Zjcs.Official.BattleHudUI
{
using Object = UnityEngine.Object;
using UIBase = Zjcs.Official.ProfessionUI.UIBase;
using DisposableBag = Zjcs.Official.WorldUI.WorldStatusDisposableBag;
public interface IFightMainPanelChatModule : IFightPanelModuleService
{
	void EnableChat(bool enable);
}

}
