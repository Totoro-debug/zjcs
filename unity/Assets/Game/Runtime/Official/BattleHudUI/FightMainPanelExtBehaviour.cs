namespace Zjcs.Official.BattleHudUI
{
using Object = UnityEngine.Object;
using UIBase = Zjcs.Official.ProfessionUI.UIBase;
using DisposableBag = Zjcs.Official.WorldUI.WorldStatusDisposableBag;
using UnityEngine;

public class FightMainPanelExtBehaviour : MonoBehaviour
{
	public virtual bool IsShowCameraUI(out bool isShow)
	{
		isShow = false;
		return false;
	}

	public virtual bool IsShowSpeedUI(out bool isShow)
	{
		isShow = false;
		return false;
	}

	public virtual bool IsCameraUIFollowAtPlay(out bool isFollow)
	{
		isFollow = false;
		return false;
	}

	public virtual bool IsWatchDelayPopResultPanel(out bool isWatchDelayPopResult)
	{
		isWatchDelayPopResult = false;
		return false;
	}

	public virtual bool IsShowEndPanel(out bool isShowEndPanel)
	{
		isShowEndPanel = false;
		return false;
	}

	public virtual bool CustomPopGameEndPanel(object fightResult)
	{
		return false;
	}
}

}
