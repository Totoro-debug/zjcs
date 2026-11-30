// Complete current official declaration; local player/resource/service boundaries only.
using System;
using System.Collections.Generic;
using Zjcs.Official.ProfessionUI;
using Object = UnityEngine.Object;
using ItemInfo = Zjcs.Official.ProfessionUI.IProfessionItemInfo;
using PlayerItemDataWrap = Zjcs.Official.ProfessionUI.IProfessionItemData;
namespace Zjcs.Official.EquipmentUI
{
using UnityEngine;
using UnityEngine.UI;

public class ItemIconMiniGem : UIBase
{
	public Image MiniGemIcon;

	private int mGemType;

	private bool mHasInlayGem;


	public IEquipmentIconServices Services { get; set; }
	private readonly List<IDisposable> resourceHandles = new List<IDisposable>();
	private T Keep<T>(IProfessionAssetOperation<T> handle) where T : UnityEngine.Object { resourceHandles.Add(handle); return handle.Result; }
	private void ReleaseResources() { foreach (var handle in resourceHandles) handle.Dispose(); resourceHandles.Clear(); }

	public void Init()
	{
		mHasInlayGem = false;
		InitWrapper(null);
	}

	public void Init(int gemClassId)
	{
		EquipmentIconGemInfo gemPartInfo = Services.GemInfo(gemClassId);
		if (gemPartInfo != null)
		{
			mGemType = gemPartInfo.GemType;
			mHasInlayGem = true;
		}
		else
		{
			mHasInlayGem = false;
		}
		InitWrapper(null);
	}

	protected override void OnEnableAndInited()
	{

		base.OnEnableAndInited();
		Refresh();
	}

	protected override void OnDisableAndInited()
	{
		ReleaseResources();
		base.OnDisableAndInited();
	}

	public void Refresh()
	{
		if (!mHasInlayGem)
		{
			((Component)MiniGemIcon).gameObject.SetActive(false);
			return;
		}
		((Component)MiniGemIcon).gameObject.SetActive(true);
		MiniGemIcon.sprite = Keep(Services.LoadSprite(Services.MiniGemIconPath(mGemType)));
	}
}

}
