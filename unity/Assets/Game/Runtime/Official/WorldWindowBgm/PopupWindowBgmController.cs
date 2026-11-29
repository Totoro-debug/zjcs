using System;
using Zjcs.Official.BattleBgm;
using Zjcs.Official.WorldUI;
using Object = UnityEngine.Object;
using UnityEngine;

namespace Zjcs.Official.WorldWindowBgm
{
public class PopupWindowBgmController : MonoBehaviour
{
	[SerializeField]
	private BgmEventConfig mBgmConfig;

	private IDisposable mDisposable;

	private WorldPopupWindow mPopupWindow;

	public IBgmManager BgmManager { get; set; }

	public WorldPopupWindow WorldPopupWindow
	{
		get
		{
			if ((Object)(object)mPopupWindow == (Object)null)
			{
				mPopupWindow = ((Component)this).GetComponentInParent<WorldPopupWindow>();
			}
			return mPopupWindow;
		}
	}

	private void Awake()
	{
		WorldPopupWindow.OnShowing += new Action<WorldPopupWindow>(OnShowing);
		WorldPopupWindow.OnHiding += new Action<WorldPopupWindow>(OnHiding);
	}

	private void OnDestroy()
	{
		WorldPopupWindow.OnShowing -= new Action<WorldPopupWindow>(OnShowing);
		WorldPopupWindow.OnHiding -= new Action<WorldPopupWindow>(OnHiding);
		mDisposable?.Dispose();
		mDisposable = null;
	}

	public void OnShowing(WorldPopupWindow window)
	{
		mDisposable = BgmManager.Play(window.WindowName, mBgmConfig);
	}

	public void OnHiding(WorldPopupWindow window)
	{
		mDisposable?.Dispose();
		mDisposable = null;
	}
}
}
