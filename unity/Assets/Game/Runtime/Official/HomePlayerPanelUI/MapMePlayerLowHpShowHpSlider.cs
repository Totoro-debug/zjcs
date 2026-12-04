// Complete current original class; see map-player-low-hp receipt.
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.World.NativeCamera;
using Zjcs.Official.WorldUI;
using Object=UnityEngine.Object;
using StateSwitcherBool=Zjcs.Official.WorldUI.WorldStateSwitcher<bool>;
namespace Zjcs.Official.HomePlayerPanelUI
{
using UnityEngine;

public class MapMePlayerLowHpShowHpSlider : MapMeCharacterUIBase
{
    private IHomePlayerPanelBindings PlayerServices { get; set; }
    public void Configure(IHomePlayerPanelBindings services,ICameraMapCharacters characters)
    {
        if(gameObject.activeInHierarchy)throw new System.InvalidOperationException("Bind the inactive original map HP widget.");
        PlayerServices=services??throw new System.ArgumentNullException(nameof(services));
        MapMyCharacterManager=characters??throw new System.ArgumentNullException(nameof(characters));
    }

	[SerializeField]
	private MyCharacter mMyCharacter;

	[SerializeField]
	private StateSwitcherBool mStateSwitcher;

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		if (!((Object)(object)mMyCharacter == (Object)null) && mMyCharacter.Component != null && mMyCharacter.Component.PlayerId == PlayerServices.MainPlayer.Id)
		{
			PlayerServices.MainPlayer.OnHpUpdate += OnPlayerHpUpdate;
			Refresh();
		}
	}

	protected override void OnDisableAndInited()
	{
		base.OnDisableAndInited();
		if (PlayerServices.MainPlayer != null)
		{
			PlayerServices.MainPlayer.OnHpUpdate -= OnPlayerHpUpdate;
		}
	}

	private void OnPlayerHpUpdate(float hp)
	{
		Refresh();
	}

	private void Refresh()
	{
		bool state = PlayerServices.MainPlayer.HpPercent < PlayerServices.PlayerHpRedDotThreshold;
		mStateSwitcher.SetState(state);
	}
}
}
