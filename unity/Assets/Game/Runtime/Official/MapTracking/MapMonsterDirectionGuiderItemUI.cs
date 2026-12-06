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
using UnityEngine.UI;

public class MapMonsterDirectionGuiderItemUI : ADirectionGuiderItemUIBase

{
	[SerializeField]
	private Image mIconImage;

	private TrackingDisposableBag mDisposableBag;

	public void ShowIconImage(int monsterId)
	{
		mDisposableBag = default;
		string monsterIcon = Facts.MonsterIcon(monsterId);
		Sprite result = TrackingResources.AddSprite(ResourceLoader, monsterIcon, ref mDisposableBag).Result;
		mIconImage.sprite = result;
	}

	public void HideItemIcon()
	{
		mDisposableBag.Dispose();
	}
}

}
