// Original property tooltip controllers; explicit scene input, resource and window boundaries.
using System;
using System.Collections.Generic;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.HomePlayerPanelUI;
using Zjcs.Official.PartnersUI;
using Zjcs.Official.SkillsUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Object = UnityEngine.Object;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using Rank = System.Int32;
namespace Zjcs.Official.PropertyTooltipUI {

public class EntryDetailDialog : UIBase, LoopScrollDataSource
{
    public IPropertyTooltipServices Services { get; set; }
    public struct EntryDetailData {
        public string IconSpritePath, BgSpritePath;
        public int StackCount;
        public ProfessionItemText NameStr, DescStr;
        public Dictionary<EntryDetailAdditionInfoType,EntryDetailAdditionBaseInfo> AdditionInfoDic;
        public EntryDetailData(string spritePath, ProfessionItemText nameStr, ProfessionItemText descStr,
            string bgSpritePath=null, Dictionary<EntryDetailAdditionInfoType,EntryDetailAdditionBaseInfo> additionInfoDic=null, int stackCount=0) {
            IconSpritePath=spritePath;BgSpritePath=bgSpritePath;StackCount=stackCount;
            NameStr=nameStr;DescStr=descStr;AdditionInfoDic=additionInfoDic;
        }
    }

	public RectTransform Rect;

	[SerializeField]
	private LoopVerticalScrollWithMaxHeight mLoopVerticalScrollRect;

	private Canvas mCanvas;

	private CanvasScaler mCanvasScaler;

	private bool mControlXPos;

	private bool mControlYPos;

	private bool mShowTitleSplit;

	private List<EntryDetailData> mItemDatas = new List<EntryDetailData>();

	private CancellationTokenSource mCancellationTokenSource;

	private void Awake()
	{
		mCanvas = ((Component)this).GetComponentInParent<Canvas>();
		mCanvasScaler = ((Component)this).GetComponentInParent<CanvasScaler>();
	}

	public void Init(EntryDetailData data, bool controlXPos = true, bool controlYPos = true, bool showTitleSplit = false)
	{
		InitWrapper(() =>
		{
			mItemDatas.Clear();
			mItemDatas.Add(data);
			Init(controlXPos, controlYPos, showTitleSplit);
		});
	}

	public void Init(List<EntryDetailData> datas, bool controlXPos = true, bool controlYPos = true, bool showTitleSplit = false)
	{
		InitWrapper(() =>
		{
			mItemDatas.Clear();
			mItemDatas.AddRange(datas);
			Init(controlXPos, controlYPos, showTitleSplit);
		});
	}

	private void Init(bool controlXPos, bool controlYPos, bool showTitleSplit)
	{
		mControlXPos = controlXPos;
		mControlYPos = controlYPos;
		mShowTitleSplit = showTitleSplit;
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		Services.HookGlobalPointerDown(OnGameObjectPointerDown);
		Refresh();
	}

	protected override void OnDisableAndInited()
	{
		Services.UnhookGlobalPointerDown(OnGameObjectPointerDown);
        mCancellationTokenSource?.Cancel();mCancellationTokenSource?.Dispose();mCancellationTokenSource=null;
		base.OnDisableAndInited();
	}

	public void Refresh(bool resetPos = true)
	{
		if ((Object)(object)mLoopVerticalScrollRect != (Object)null)
		{
			mCancellationTokenSource = new CancellationTokenSource();
			UniTaskVoid val = Refresh(mCancellationTokenSource.Token);
			val.Forget();
		}
		if (resetPos)
		{
			SetDialogPos();
		}
	}
		private async UniTaskVoid Refresh(CancellationToken cancellationToken)
    {
        while (!mLoopVerticalScrollRect.isActiveAndEnabled)
            await UniTask.Yield((PlayerLoopTiming)8, cancellationToken);
        mLoopVerticalScrollRect.dataSource=this;
        mLoopVerticalScrollRect.totalCount=mItemDatas.Count;
        mLoopVerticalScrollRect.RefillCells();
    }

	public void RefreshByData(List<EntryDetailData> datas)
	{
		mItemDatas.Clear();
		mItemDatas.AddRange(datas);
		Refresh(resetPos: false);
	}

	private void SetDialogPos()
	{
		Vector2 realCanvasSize = PartnerAdventureUiUtils.GetRealCanvasSize(mCanvas, mCanvasScaler, out var _);
		Transform transform = ((Component)this).transform;
		Vector2 pos = default;
		RectTransformUtility.ScreenPointToLocalPointInRectangle((RectTransform)(object)((transform is RectTransform) ? transform : null), Services.PointerPosition, mCanvas.worldCamera, out pos);
		PartnerAdventureUiUtils.SetRectPopPosInScreen(Rect, pos, realCanvasSize);
	}

	private void OnGameObjectPointerDown(Vector2 screenPosition)
	{
		if (!PartnerAdventureUiUtils.CheckIfClickInsideUI(Rect, screenPosition, mCanvas.worldCamera))
		{
			Services.Close(((Component)this).gameObject);
		}
	}

	public void ProvideData(Transform transform, int idx)
	{
		if (idx < 0 || idx >= mItemDatas.Count)
		{
			return;
		}
		EntryDetailData data = mItemDatas[idx];
		EntryDetailDialogItem component = ((Component)transform).GetComponent<EntryDetailDialogItem>();
		if ((Object)(object)component == (Object)null)
		{
			Debug.LogWarning("无法获取组件EntryDetailDialogItem:" + transform.name);
		}
		else
		{
			component.Init(data, idx == mItemDatas.Count - 1, mShowTitleSplit, idx == 0);
		}
	}
}

}
