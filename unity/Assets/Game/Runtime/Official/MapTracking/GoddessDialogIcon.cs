using Object = UnityEngine.Object;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeLabelUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using Zjcs.Official.World.NativeTerrain.Common;
using EcEntityIdentifier = Zjcs.Official.StoryPlayables.EcEntityIdentifier;
namespace Zjcs.Official.MapTracking
{
using Object = UnityEngine.Object;
using UnityEngine;

public class GoddessDialogIcon : MonoBehaviour
{
	[SerializeField]
	private Zjcs.Official.WorldUI.WorldStateSwitcher<bool> mActivedStateSwitcher;

	public void UpdateState(bool currentState)
	{
		mActivedStateSwitcher.SetState(currentState);
	}
}

}
