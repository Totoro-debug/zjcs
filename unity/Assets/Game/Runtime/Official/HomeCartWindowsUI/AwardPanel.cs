// Fixed official source current source; shared original award presentation.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.HomeFurniture;
using Zjcs.Official.ProfessionUI;
using Object=UnityEngine.Object;
using MultiLanguageText=Zjcs.Official.WorldUI.WorldMultiLanguageText;
using ItemAwardIcon=Zjcs.Official.HomeAwardUI.HomeAwardIcon;
using ItemInfo=Zjcs.Official.HomeAwardUI.ItemInfo;
using ItemType=Zjcs.Official.HomeAwardUI.ItemType;
namespace Zjcs.Official.HomeCartWindowsUI
{
public class AwardPanel : UIBase
{
    public IHomeAwardPanelServices AwardServices { protected get; set; }
    // Existing cart hosts retain their original binding API.
    public IHomeCartWindowServices Services {
        set => AwardServices=value==null?null:new HomeCartAwardPanelServices(value);
    }
	[SerializeField]
	private WorldStateSwitcher<AwardContent.ShowItemStateType> mItemStateSwitcher;

	[SerializeField]
	private AwardContent mAwardContent;

	[SerializeField]
	private MultiLanguageText mTitleText;

	[SerializeField]
	private List<ItemType> mShowEffectItemTypes;

	[SerializeField]
	private float mCanCloseTime;

	[SerializeField]
	private Button mCloseBtn;

	private string mTitleKey;

	private bool mCanClose;

	private List<AwardData> mAwardList;

	private bool mNeedMergeItem;

	private Action<ItemAwardIcon, AwardData> mInitItemIcon;

	private Action mOnCloseClick;

	private Action<ItemAwardIcon, AwardData> mDefaultInitItemIcon;

	private void Awake()
	{
		mDefaultInitItemIcon = DefaultInit;
	}

	protected override void Start()
	{
		base.Start();
		mAwardContent.OnShowItemStateUpdate += OnAwardContentShowItemStateUpdate;
		mCloseBtn.onClick.AddListener(OnClick);
	}

	protected override void OnDestroy()
	{
		mCloseBtn.onClick.RemoveListener(OnClick);
		mAwardContent.OnShowItemStateUpdate -= OnAwardContentShowItemStateUpdate;
		base.OnDestroy();
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		mCanClose = false;
		Refresh();
		mAwardContent.Init(mAwardList, mNeedMergeItem, mInitItemIcon);
		this.StartCoroutine(ShowIn());
	}

	protected override void OnDisableAndInited()
	{
		mAwardContent.Clear();
		this.StopAllCoroutines();
		base.OnDisableAndInited();
	}

	private void OnClick()
	{
		if (mCanClose)
		{
			mCanClose = false;
			AwardServices.Close(this.gameObject);
			mOnCloseClick?.Invoke();
		}
	}

	public void Init(IHomeHangUpAwardMessage msg, string titleKey = null, bool needMergeItem = true, Action onClose = null)
	{
		Init(msg.DataList.Cast<AwardData>().ToList(), titleKey, needMergeItem, mDefaultInitItemIcon, onClose);
	}

	public void Init(List<AwardData> awardList, string title, bool needMergeItem = true)
	{
		Init(awardList, title, needMergeItem, mDefaultInitItemIcon);
	}

	public void Init(List<AwardData> awardList, string titleKey = null, bool needMergeItem = true, Action<ItemAwardIcon, AwardData> initItemIcon = null, Action onClose = null)
	{
		InitWrapper(() =>
		{
			mTitleKey = titleKey;
			mAwardList = awardList;
			mNeedMergeItem = needMergeItem;
			mInitItemIcon = initItemIcon;
			mOnCloseClick = onClose;
		});
	}

	private void DefaultInit(ItemAwardIcon itemIcon, AwardData data)
	{
		ItemInfo itemInfo = AwardServices.GetAwardItemInfo(data.AwardId);
		if (data.Agiotage > 0 || mShowEffectItemTypes.Contains(itemInfo.ItemType))
		{
			itemIcon.SetFrameEffect();
		}
		if (AwardServices.CanUseItem(data.AwardId))
		{
			itemIcon.ItemIcon.SetClickPopupInfoDialog(PopupItemDetailDialogCallBack);
		}
	}

	private void Refresh()
	{
		mTitleText.SetKey(mTitleKey ?? "AwardPanel.CommonTitle");
	}

	public void SetCanClose()
	{
		mCanClose = true;
	}

	private IEnumerator ShowIn()
	{
		yield return (object)new WaitForSeconds(mCanCloseTime);
		SetCanClose();
	}

	private void OnAwardContentShowItemStateUpdate(AwardContent.ShowItemStateType state)
	{
		mItemStateSwitcher.SetState(state);
	}

	private void PopupItemDetailDialogCallBack(GameObject go)
	{
		AwardServices.EnableAwardItemDetailUseButton(go);
	}
}
}
