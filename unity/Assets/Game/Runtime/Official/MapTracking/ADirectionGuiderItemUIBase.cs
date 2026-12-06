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
using UnityEngine.Events;
using UnityEngine.UI;

public abstract class ADirectionGuiderItemUIBase : UIBase, IGameObjectPoolItem
{
	public ITrackingFacts Facts { get; set; }
	public enum UIShowStatus
	{
		None,
		Map,
		UI
	}

	[SerializeField]
	private string mItemKey;

	[SerializeField]
	private GameObject mContentGo;

	[SerializeField]
	private Button mButton;

	[SerializeField]
	private Transform mBgIcon;

	public string ItemKey => mItemKey;

	public Button Button => mButton;

	public Transform BgIcon => mBgIcon;

	public virtual UIShowStatus ShowStatus { get; set; }

	public IDirectionGuiderItemProvider Provider { get; private set; }
	public ITrackingCamera CameraControlManager { get; set; }
	public ITrackingResources ResourceLoader { get; set; }

	public virtual void Init(IDirectionGuiderItemProvider provider)
	{
		InitWrapper(() =>
		{
			Provider = provider;
		});
	}

	protected override void Start()
	{
		base.Start();
		((UnityEvent)mButton.onClick).AddListener((UnityAction)OnClick);
		RectTransform component = ((Component)this).GetComponent<RectTransform>();
		component.anchorMin = Vector2.zero;
		component.anchorMax = Vector2.zero;
		component.anchoredPosition = Vector2.zero;
	}

	protected override void OnDestroy()
	{
		((UnityEvent)mButton.onClick).RemoveListener((UnityAction)OnClick);
		base.OnDestroy();
	}

	public virtual void OnGameObjectPoolReset()
	{
	}

	public virtual void OnGameObjectPoolClear()
	{
		ShowStatus = UIShowStatus.None;
		ResetInitState();
	}

	protected virtual void OnClick()
	{
		FocusViewPos();
	}

	public void FocusViewPos()
	{
		CameraControlManager.SetViewPos(Provider.GetPosition());
	}

	public (float width, float height) GetGuiderWidthAndHeight()
	{
		Vector2 sizeDelta = ((Component)mButton).GetComponent<RectTransform>().sizeDelta;
		float item = sizeDelta.x * 0.75f;
		float item2 = sizeDelta.y * 0.75f;
		return (width: item, height: item2);
	}

	public void SetContentActive(bool value)
	{
		mContentGo.SetActive(value);
	}
}

}
