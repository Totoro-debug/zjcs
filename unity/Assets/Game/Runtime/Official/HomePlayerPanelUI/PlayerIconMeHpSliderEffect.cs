// Complete current original class; see map-player-hp-subscription receipt.
using Zjcs.Official.BattleUnitUI;
namespace Zjcs.Official.HomePlayerPanelUI
{
public class PlayerIconMeHpSliderEffect : PlayerIconMeHpSlider
{
	public HpSliderEffect HpSlider;

	private void Awake()
	{
	}

	public override void Init()
	{
		HpSlider.Init(PanelBindings.MainPlayer.HpPercent);
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		PanelBindings.MainPlayer.OnHpUpdate += OnHpUpdate;
	}

	protected override void OnDisableAndInited()
	{
		if (PanelBindings.MainPlayer != null)
		{
			PanelBindings.MainPlayer.OnHpUpdate -= OnHpUpdate;
		}
		base.OnDisableAndInited();
	}

	private void OnHpUpdate(float hp)
	{
		HpSlider.Value = hp;
	}
}
}
