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

public class MapEntityGuider : MonoBehaviour
{
	public ITrackingFacts Facts { get; set; }
	public enum HeadUIType
	{
		Icon,
		Spine
	}

	[SerializeField]
	private GameObject mRootSlot;

	[SerializeField]
	private Image mIcon;

		[SerializeField]
	private TrackingHeadSlot mSpineSlot;

	[SerializeField]
	private Zjcs.Official.WorldUI.WorldStateSwitcher<HeadUIType> mHeadUI;

	private TrackingDisposableBag mDisposableBag;
	public ITrackingResources ResourceLoader { get; set; }

	private void Awake()
	{
		mDisposableBag = default;
	}

	private void OnDestroy()
	{
		mDisposableBag.Dispose();
	}

	public bool SetIcon(string icon)
	{
		mHeadUI.SetState(HeadUIType.Icon);
		mIcon.sprite = TrackingResources.AddSprite(ResourceLoader, icon, ref mDisposableBag).Result;
		return (Object)(object)mIcon.sprite != (Object)null;
	}

	public bool SetSpine(int mapClassId, int logicEntityId)
	{
		mHeadUI.SetState(HeadUIType.Spine);
		TrackingHead.DestroyActiveChildren(mSpineSlot.PreviewSlot);
		GameObject val = TrackingHead.Create(ResourceLoader, Facts.EntityHeadPath(mapClassId, logicEntityId), mSpineSlot, ref mDisposableBag);
		if ((Object)(object)val == (Object)null)
		{
			val = TrackingHead.Create(ResourceLoader, Facts.DefaultHeadPath, mSpineSlot, ref mDisposableBag);
		}
		return (Object)(object)val != (Object)null;
	}

	public void Show()
	{
		mRootSlot.SetActive(true);
	}

	public void Hide()
	{
		mRootSlot.SetActive(false);
	}
}

}
