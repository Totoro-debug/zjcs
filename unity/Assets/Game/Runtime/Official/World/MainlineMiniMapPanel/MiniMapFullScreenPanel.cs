using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;
using Object = UnityEngine.Object;
using Zjcs.Official.World.NativeLabelUI;
using Zjcs.Official.World.NativeMap13Labels;
using Zjcs.Official.World.NativeTerrain.Common;
namespace Zjcs.Official.World.Map13MiniMap
{

public class MiniMapFullScreenPanel : MonoBehaviour, LoopScrollDataSource, IMiniMapHudFullScreenPanel
{
	public MiniMapFullScreenContext Context { get; set; }
	public Func<int, Transform, MainlineMiniMapRoot> MountVisitedMap { private get; set; }
	public Action<MainlineMiniMapRoot> ReleaseVisitedMap { private get; set; }

	private const float kTabSwitchCooldownS = 0.5f;

	public Action<int> OnMiniMapChange;

	public Slider Slider;

	public MiniMapCameraController CameraController;

	public MiniMapPanelTitle PanelTitle;

	public LoopHorizontalScrollRect ScrollRect;

	[Header("打勾表示需要显示切换小地图标签的情况下显示的gameobject")]
	[SerializeField]
	private StateSwitcher<bool> mChangeMapTabSwitcher;

	[SerializeField]
	private MiniMapMarkUIFilter mMiniMapMarkUIFilter;

	private List<int> mActivedMapClassIdList = new List<int>();

	private int mMiniMapSwitchTabGroup;

	private PanelMapSelection mapSelection;

	private Action<int> mSwitchMiniMap;

	private long mTabSwitchTick;

	private readonly Dictionary<int, MiniMapSwitchTabItem> mMiniMapItemDict = new Dictionary<int, MiniMapSwitchTabItem>();

	private MiniMapSpawnDisposableBag mDisposableBag;




	public int CurrentMapClassId { get; private set; }

	public void Init(int openFromMapClassId)
	{
		mMiniMapSwitchTabGroup = Context.GetMapInfo(openFromMapClassId)?.MiniMapSwitchTabGroup ?? (-1);
	}

	private void Awake()
	{
		//IL_0006: Unknown result type (might be due to invalid IL or missing references)
		mDisposableBag = default;
		MiniMapCameraController cameraController = CameraController;
		cameraController.OnCameraOrthographicSizeUpdate = (Action<MiniMapCameraController>)Delegate.Combine(cameraController.OnCameraOrthographicSizeUpdate, new Action<MiniMapCameraController>(OnCameraOrthographicSizeUpdate));
		CurrentMapClassId = Context.CurrentMapClassId;
		RefreshActivedMapClassIdList();
		void RefreshActivedMapClassIdList()
		{
			foreach (MiniMapPanelMapInfo mapInfo in MiniMapFullScreenContext.GetVisitedTabs(Context.GetAllMapInfos(),
				mMiniMapSwitchTabGroup, map => map.ClassId, map => map.MiniMapSwitchTabGroup, Context.IsWorldMapVisited))
			{
				mActivedMapClassIdList.Add(mapInfo.ClassId);
			}
			mSwitchMiniMap = OnTabClicked;
			ScrollRect.dataSource = this;
			ScrollRect.totalCount = mActivedMapClassIdList.Count;
			ScrollRect.RefillCells();
		}
	}

	private void OnDestroy()
	{
		MiniMapCameraController cameraController = CameraController;
		cameraController.OnCameraOrthographicSizeUpdate = (Action<MiniMapCameraController>)Delegate.Remove(cameraController.OnCameraOrthographicSizeUpdate, new Action<MiniMapCameraController>(OnCameraOrthographicSizeUpdate));
		mMiniMapItemDict.Clear();
		mDisposableBag.Dispose();
	}

	private void OnEnable()
	{
		mapSelection = new PanelMapSelection(this);
		SwitchMiniMap(Context.CurrentMapClassId);
		((UnityEvent<float>)(object)Slider.onValueChanged).AddListener((UnityAction<float>)OnSliderChangeValue);
		MainlineMiniMapRoot minimap = Context.CurrentMiniMap;
		if ((Object)(object)minimap.NonMaskableManager != (Object)null)
		{
			minimap.NonMaskableManager.OnShow(CameraController);
		}
		Context.HideWorldUI();
		mChangeMapTabSwitcher.SetState(minimap.MiniMapSetting.ShowMapSwitch);
	}

	private void OnDisable()
	{
		((UnityEvent<float>)(object)Slider.onValueChanged).RemoveListener((UnityAction<float>)OnSliderChangeValue);
		MainlineMiniMapRoot minimap = Context.CurrentMiniMap;
		mapSelection?.Close();
		mapSelection = null;
		if (minimap != null)
		{
			if (minimap.NonMaskableManager != null)
				minimap.NonMaskableManager.OnHide(CameraController);
		}
		if (Context != null)
		{
			Context.ShowWorldUI();
		}
	}

	private void OnTabClicked(int mapClassId)
	{
		if (!(Context.CalcElapsedSecond(mTabSwitchTick) < 0.5))
		{
			mTabSwitchTick = Context.GetTick();
			SwitchMiniMap(mapClassId);
		}
	}

	private void SwitchMiniMap(int mapClassId)
	{
		if (!mapSelection.TrySelect(mapClassId))
			return;

		PanelTitle.SetKey(MiniMapPanelLanguage.GetMapNameKey(mapClassId));
		CurrentMapClassId = mapClassId;
		foreach (var item in mMiniMapItemDict.Values)
			item.OnMiniMapChange(mapClassId);
		OnMiniMapChange?.Invoke(mapClassId);
	}

	private sealed class PanelMapSelection : MiniMapFullScreenSelection<MainlineMiniMapRoot>
	{
		private readonly MiniMapFullScreenPanel panel;

		public PanelMapSelection(MiniMapFullScreenPanel panel)
			: base(panel.Context.CurrentMapClassId, panel.Context.CurrentMiniMap, panel)
		{
			this.panel = panel;
		}

		protected override MainlineMiniMapRoot MountPreview(int mapClassId, MainlineMiniMapRoot current)
		{
			var preview = panel.MountVisitedMap(mapClassId, current.transform.parent);
			if (preview != null)
				preview.transform.position = current.transform.position;
			return preview;
		}

		protected override void Show(MainlineMiniMapRoot view, int mapClassId)
		{
			view.gameObject.SetActive(true);
			view.OnWantToCloseFullScreen += panel.Close;
			view.OnShowFullScreenMiniMap(panel.CameraController);
			panel.mMiniMapMarkUIFilter.Refresh(view, view.GetComponentInChildren<MiniMapMarkSpawnManager>(true));
		}

		protected override void Hide(MainlineMiniMapRoot view, bool isCurrent, bool closing)
		{
			view.OnHideFullScreenMiniMap(panel.CameraController);
			view.OnWantToCloseFullScreen -= panel.Close;
			if (isCurrent && !closing)
				view.SetActive(false);
		}

		protected override void ReleasePreview(MainlineMiniMapRoot view) => panel.ReleaseVisitedMap(view);

		protected override void RestoreCurrent(MainlineMiniMapRoot view)
		{
			if (view != null)
				view.SetActive(true);
		}
	}

	private void OnSliderChangeValue(float value)
	{
		CameraController.SetCameraOrthographicSize(CameraController.mySizeMin + (CameraController.mySizeMax - CameraController.mySizeMin) * value);
	}

	private void OnCameraOrthographicSizeUpdate(MiniMapCameraController cameraController)
	{
		Slider.SetValueWithoutNotify(cameraController.GetZoomRate());
	}

	private void Close()
	{
		Context.CloseWindow(gameObject);
	}

	public void ProvideData(Transform transform, int idx)
	{
		int num = mActivedMapClassIdList[idx];
		MiniMapSwitchTabItem component = ((Component)transform).GetComponent<MiniMapSwitchTabItem>();
		mMiniMapItemDict[num] = component;
		MiniMapPanelMapInfo mapInfo = Context.GetMapInfo(num);
		Sprite result = LoadTabSprite(mapInfo.MiniMapIcon);
		component.Init(num, CurrentMapClassId, result, mSwitchMiniMap);
	}

    private Sprite LoadTabSprite(string path)
    {
        var lease = Context.LoadSprite(path);
        mDisposableBag.Add(lease);
        return lease.Result;
    }
}
}
