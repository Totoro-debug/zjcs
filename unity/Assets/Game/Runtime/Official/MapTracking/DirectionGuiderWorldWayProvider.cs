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

public class DirectionGuiderWorldWayProvider : UIBase, IDirectionGuiderWayProvider
{
	[SerializeField]
	private Transform mUISlot;

	[SerializeField]
	private Transform mMapSlot;

	private RectTransform mSafeAreaRectTransform;

	private Camera mCamera;
	public Camera CameraOverride { get; set; }
	public RectTransform SafeAreaRect { get; set; }

	private Canvas mCanvas;
	public IDirectionGuiderDisplayManager DirectionGuiderDisplayManager { get; set; }

	public int InstanceId => ((Object)this).GetInstanceID();

	public Camera Camera => mCamera;

	public Canvas Canvas => mCanvas;

	public Transform UISlot => mUISlot;

	public Transform MapSlot => mMapSlot;

	public void BindAndInitialize()
	{
		mCamera = CameraOverride != null ? CameraOverride : Camera.main;
		mSafeAreaRectTransform = SafeAreaRect ?? throw new System.InvalidOperationException("Bind the original canvas safe area before activating tracking.");
		mCanvas = ((Component)this).GetComponentInParent<Canvas>();
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		DirectionGuiderDisplayManager.SetWayProvider(this);
	}

	protected override void OnDisableAndInited()
	{
		DirectionGuiderDisplayManager.ClearWayProvider(InstanceId);
		base.OnDisableAndInited();
	}

	public void Init() => InitWrapper(null);

	public (float width, float height) GetSafeAreaWidthAndHeight()
	{
		Rect rect = mSafeAreaRectTransform.rect;
		float width = rect.width;
		rect = mSafeAreaRectTransform.rect;
		float height = rect.height;
		return (width: width, height: height);
	}
}

}
