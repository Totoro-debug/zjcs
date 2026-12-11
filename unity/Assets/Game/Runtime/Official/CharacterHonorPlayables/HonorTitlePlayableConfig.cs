// Complete selected original current source class; explicit shared-state and resource boundaries.
namespace Zjcs.Official.CharacterHonorPlayables
{
using Object=UnityEngine.Object;
using Zjcs.Official.CharacterAppearPlayables;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityViewPlayables;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryPlayableManager;
using Zjcs.Official.StorySourceFade;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.WorldPlayerInput;
using GAction=Zjcs.Official.ProfessionUI.GAction;
using UnityEngine;

public class HonorTitlePlayableConfig : ScriptableObject
{
	[SerializeField]
	public MonoDictionary<int, AssetGuidProxy<GameObject>> HonorTitlePlayables;

	[SerializeField]
	public MonoDictionary<int, AssetGuidProxy<GameObject>> HonorTitleUIPlayables;
}

}
