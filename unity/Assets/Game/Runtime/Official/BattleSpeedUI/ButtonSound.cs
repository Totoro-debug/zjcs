namespace Zjcs.Official.BattleSpeedUI
{
using Object=UnityEngine.Object;
using GameUIBase=Zjcs.Official.BattleHudUI.GameUIBase;
using FightPanelModuleBase=Zjcs.Official.BattleHudUI.FightPanelModuleBase;
using IFightMainPanelCommonContext=Zjcs.Official.BattleHudUI.IFightMainPanelCommonContext;
using FightMainPanelExtBehaviour=Zjcs.Official.BattleHudUI.FightMainPanelExtBehaviour;
using EVisibilityOwner=Zjcs.Official.BattleHudUI.EVisibilityOwner;
using ISyncRotateAnimationProvider=Zjcs.Official.BattleHudUI.ISyncRotateAnimationProvider;
using MyFight=Zjcs.Official.BattleHudUI.BattleHudFight;
using UIBase=Zjcs.Official.ProfessionUI.UIBase;
using MultiLanguageText=Zjcs.Official.WorldUI.WorldMultiLanguageText;
using CountRedDotImage=Zjcs.Official.WorldUI.WorldCountRedDotImage;
using IStateConfig=Zjcs.Official.World.NativeLabelUI.IStateConfig;
using StateConfigValue=Zjcs.Official.World.NativeLabelUI.StateConfigValue;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

[RequireComponent(typeof(Button))]
public class ButtonSound : MonoBehaviour, IBattleSpeedBound
{
	public IBattleSpeedServices SpeedServices { protected get; set; }
	public BattleSpeedEventValue ClickEvent;

	private Button mBtn;

	private void Start()
	{
		mBtn = ((Component)this).GetComponent<Button>();
		((UnityEvent)mBtn.onClick).AddListener((UnityAction)onBtnClick);
	}

	private void onBtnClick()
	{
		BattleSpeedEventValue clickEvent = ClickEvent;
		if (clickEvent != null)
		{
			clickEvent.Post(((Component)this).gameObject, SpeedServices.Audio);
		}
	}
}

}
