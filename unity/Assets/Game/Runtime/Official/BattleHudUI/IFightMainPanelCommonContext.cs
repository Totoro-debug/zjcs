namespace Zjcs.Official.BattleHudUI
{
using Object = UnityEngine.Object;
using UIBase = Zjcs.Official.ProfessionUI.UIBase;
using DisposableBag = Zjcs.Official.WorldUI.WorldStatusDisposableBag;
public interface IFightMainPanelCommonContext
{
	FightMainPanelExtBehaviour ExtBehaviour { get; }

	void AddSyncRotateAnimationProvider(ISyncRotateAnimationProvider provider);

	void RemoveSyncRotateAnimationProvider(ISyncRotateAnimationProvider provider);

	void RequestFlushVisibility();
}

}
