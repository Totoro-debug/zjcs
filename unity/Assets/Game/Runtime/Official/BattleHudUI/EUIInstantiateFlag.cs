namespace Zjcs.Official.BattleHudUI
{
using Object = UnityEngine.Object;
using UIBase = Zjcs.Official.ProfessionUI.UIBase;
using DisposableBag = Zjcs.Official.WorldUI.WorldStatusDisposableBag;
public enum EUIInstantiateFlag
{
	None = 0,
	Position = 1,
	Rotation = 2,
	Scale = 4,
	AutoActive = 8,
	Transform = 7,
	KeepScale = 11,
	All = 15
}

}
