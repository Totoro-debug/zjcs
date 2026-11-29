// Original decoration panel orchestration; explicit existing host services.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.Events;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.HomeCamera;
using Zjcs.Official.HomeEntityBindings;
using Object = UnityEngine.Object;
using TabGroup = Zjcs.Official.WorldUI.WorldTabGroup;
using TabItem = Zjcs.Official.WorldUI.WorldTabItem;
using DragControllerBase = Zjcs.Official.HomeCamera.DragControllerBase;
using CameraUtils = Zjcs.Official.HomeCamera.CameraUtils;
using CameraSceneLayerCuller = Zjcs.Official.HomeCamera.CameraSceneLayerCuller;
using CameraAttrs = Zjcs.Official.HomeCamera.CameraAttrs;
using ItemType = Zjcs.Official.HomeDecorationUI.HomeDecorationItemType;
namespace Zjcs.Official.HomeDecorationUI
{

public class HomeSkinPanel : UIBase
{
	public IHomeDecorationPanelServices Services { private get; set; }

	public Button CloseBtn;

	public TabGroup MainTabGroup;

	public WorldStateSwitcher<HomeSkinType> SkinTypeStateSwitcher;

	public MonoDictionary<HomeSkinType, UIBase> SkinContentDict;

	public HomeViewController ViewController;

	public List<HomeSkinMainTabItem> MainTabItems;

	public string PlayerBehaviour;

	[SerializeField]
	private string mPetBehaviour;

	private Dictionary<HomeSkinType, IHomeSkinContent> mSkinContentDict;

	private Camera mCamera;

	private IDisposable mCameraAttrForwarder;

	private DragControllerBase mDragController;

	private int mPreviewItem;

	private HomeSkinType mHomeSkinType;

	private long mInputBlockId;










	private bool HasPreview => mPreviewItem > 0;

	public void Init(int previewItemId = -1)
	{
		InitWrapper(() =>
		{
			mPreviewItem = previewItemId;
			mDragController = Services.CurrentDragController;
		});
	}

	private void Awake()
	{
		((UnityEvent)CloseBtn.onClick).AddListener((UnityAction)OnCloseBtnClick);
		((UnityEvent<TabItem, bool>)MainTabGroup.OnTabItemChanged).AddListener((UnityAction<TabItem, bool>)OnMainTabChanged);
		mSkinContentDict = new Dictionary<HomeSkinType, IHomeSkinContent>();
		foreach (KeyValuePair<HomeSkinType, UIBase> item in SkinContentDict)
		{
			mSkinContentDict.Add(item.Key, ((Component)item.Value).GetComponent<IHomeSkinContent>());
		}
	}

	protected override void OnDestroy()
	{
		mDragController = null;
		base.OnDestroy();
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		mCamera = CameraUtils.GetMainCamera();
		CameraSceneLayerCuller cameraSceneLayerCuller = default;
		if ((Object)(object)mCamera != (Object)null && ((Component)mCamera).TryGetComponent<CameraSceneLayerCuller>(out cameraSceneLayerCuller))
		{
			mCameraAttrForwarder = cameraSceneLayerCuller.TakeOverCameraAttrs("HomeSkinPanel");
			cameraSceneLayerCuller.SetCamAttrs(new CameraAttrs
			{
				CullingMaskValue = LayerMask.GetMask(new string[2] { "Default", "Bloom" }),
				EnableRenderPostProcessing = Services.BloomEnabled
			});
		}
		Services.ForceExecuteBehaviour(PlayerBehaviour, HomeCharacterType.Player);
		Services.ForceExecuteBehaviour(mPetBehaviour, HomeCharacterType.Pet);
		Services.SetHomeSceneUIActive(false);
		Services.SetActiveUIVisible(this, visible: false);
		Services.SetShowTipDot(show: false);
		mInputBlockId = Services.BlockGameObjectInput();
		SetMainTabStatus();
		ViewController.InitView(Services.ViewControlConfig.SkinViewControlData, mDragController);
	}

	protected override void OnDisableAndInited()
	{
		foreach (KeyValuePair<HomeSkinType, IHomeSkinContent> item in mSkinContentDict)
		{
			item.Value.Close();
		}
		Services.SetHomeSceneUIActive(true);
		Services.SetActiveUIVisible(this, visible: true);
		Services.SetShowTipDot(show: true);
		Services.UnblockInput(mInputBlockId);
		mHomeSkinType = HomeSkinType.None;
		mPreviewItem = -1;
		if (mCameraAttrForwarder != null)
		{
			mCameraAttrForwarder.Dispose();
			mCameraAttrForwarder = null;
		}
		Services.ForceExecuteBehaviour(PlayerBehaviour, HomeCharacterType.Player, 0, isFinish: true);
		Services.ForceExecuteBehaviour(mPetBehaviour, HomeCharacterType.Pet, 0, isFinish: true);
		base.OnDisableAndInited();
	}

	private void OnCloseBtnClick()
	{
		ViewController.BackOriginal(() =>
		{
			Services.CloseWindow(((Component)this).gameObject);
		});
	}

	private void OnMainTabChanged(TabItem tabItem, bool isOn)
	{
		if (isOn)
		{
			HomeSkinMainTabItem component = ((Component)tabItem).GetComponent<HomeSkinMainTabItem>();
			SetMainType(component);
		}
	}

	private void SetMainTabStatus()
	{
		HomeSkinMainTabItem homeSkinMainTabItem = null;
		ItemType itemType = ItemType.None;
		if (HasPreview)
		{
			itemType = Services.GetItemType(Services.GetItemInfo(mPreviewItem));
		}
		foreach (HomeSkinMainTabItem mainTabItem in MainTabItems)
		{
			bool flag = itemType == mainTabItem.ItemType;
			bool flag2 = !Services.IsFunctionLimit(mainTabItem.FunctionType) | flag;
			((Component)mainTabItem).gameObject.SetActive(flag2);
			if (flag2 && (((Object)(object)homeSkinMainTabItem == (Object)null) | flag))
			{
				homeSkinMainTabItem = mainTabItem;
			}
		}
		if ((Object)(object)homeSkinMainTabItem != (Object)null)
		{
			((Component)homeSkinMainTabItem).GetComponent<TabItem>().isOn = true;
			SetMainType(homeSkinMainTabItem);
		}
	}

	private void SetMainType(HomeSkinMainTabItem item)
	{
		if (mHomeSkinType != item.TabType && mSkinContentDict.TryGetValue(item.TabType, out var value))
		{
			mHomeSkinType = item.TabType;
			SkinTypeStateSwitcher.SetState(item.TabType);
			value.Init(item.ItemType, mPreviewItem);
		}
	}
}

}
